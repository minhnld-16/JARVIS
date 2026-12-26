import asyncio
import ast
import concurrent.futures
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from actions.browser_control import _BrowserSession
from plugins._mcp_core import MCPServerConfig, MCPServerConnection, MCPManager


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        def serve():
            asyncio.set_event_loop(self.loop)
            self.loop.call_soon(self.ready.set)
            self.loop.run_forever()
        self.thread = threading.Thread(target=serve, daemon=True)
        self.thread.start()
        self.assertTrue(self.ready.wait(1))

    def tearDown(self):
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(1)
        self.loop.close()

    def test_browser_timeout_cancels_coroutine(self):
        session = _BrowserSession.__new__(_BrowserSession)
        session._loop = self.loop
        session._operation_lock = asyncio.Lock()
        session.browser_name = "fake"
        cleaned = threading.Event()
        async def work():
            try:
                await asyncio.sleep(60)
            finally:
                cleaned.set()
        with self.assertRaises(concurrent.futures.TimeoutError):
            session.run(work(), timeout=.02)
        self.assertTrue(cleaned.wait(1))
        self.assertEqual(session.run(asyncio.sleep(0, result="ok")), "ok")

    def test_mcp_outer_timeout_cancels_coroutine(self):
        manager = MCPManager.__new__(MCPManager)
        manager._loop, manager._started = self.loop, True
        cleaned = threading.Event()
        async def work():
            try:
                await asyncio.sleep(60)
            finally:
                cleaned.set()
        with self.assertRaises(TimeoutError):
            manager._run_coro(work(), timeout=.02)
        self.assertTrue(cleaned.wait(1))


class BrowserCleanupTests(unittest.TestCase):
    def test_failed_close_keeps_session_and_never_claims_success(self):
        from actions.browser_control import _SessionRegistry
        registry = _SessionRegistry()
        session = SimpleNamespace(close=Mock(side_effect=RuntimeError("still closing")))
        registry._sessions["fake"] = session
        result = registry.close_all()
        self.assertIn("incomplete", result)
        self.assertNotIn("All browsers closed", result)
        self.assertTrue(registry.has("fake"))



class MCPTests(unittest.IsolatedAsyncioTestCase):
    def connection(self):
        conn = MCPServerConnection(MCPServerConfig(name="test"))
        conn.connected = True
        conn._stack = SimpleNamespace(aclose=AsyncMock())
        conn._session = SimpleNamespace(call_tool=AsyncMock())
        return conn

    async def test_transport_error_never_replays_side_effect(self):
        conn = self.connection()
        session, stack = conn._session, conn._stack
        session.call_tool.side_effect = OSError("disconnected after sending")
        conn.connect = AsyncMock()
        ok, text = await conn.call_tool("send", {})
        self.assertFalse(ok)
        session.call_tool.assert_awaited_once()
        conn.connect.assert_not_awaited()
        stack.aclose.assert_awaited_once()
        self.assertFalse(conn.connected)

    async def test_timeout_closes_session(self):
        conn = self.connection()
        stack = conn._stack
        async def slow(*args, **kwargs):
            await asyncio.sleep(60)
        conn._session.call_tool.side_effect = slow
        ok, text = await conn.call_tool("slow", {}, timeout=.01)
        self.assertFalse(ok)
        self.assertIn("timed out", text)
        stack.aclose.assert_awaited_once()
        self.assertIsNone(conn._session)

    async def test_cancellation_closes_session(self):
        conn = self.connection()
        stack = conn._stack
        conn._session.call_tool.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await conn.call_tool("cancel", {})
        stack.aclose.assert_awaited_once()

    async def test_watchdog_waits_for_old_worker(self):
        source = ast.parse(Path("main.py").read_text(encoding="utf-8"))
        node = next(n for n in ast.walk(source) if isinstance(n, ast.AsyncFunctionDef) and n.name == "_watch_stall")
        namespace = {"asyncio": SimpleNamespace(sleep=AsyncMock()), "time": time, "_STALL_LIMIT": 1, "print": Mock()}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), "main.py", "exec"), namespace)
        state = SimpleNamespace(_rx_deadline=0, _clear_stall=Mock(), ui=SimpleNamespace(write_log=Mock()), request_reconnect=Mock())
        with patch("core.tool_runtime.active_names", side_effect=[["old"], []]) as names:
            await namespace["_watch_stall"](state)
        self.assertEqual(names.call_count, 2)
        state.request_reconnect.assert_called_once()


class GameTests(unittest.TestCase):
    def test_stuck_uia_rejects_more_work(self):
        from plugins import game_updater as game
        gate = threading.Event()
        started = threading.Event()
        def slow():
            started.set()
            gate.wait(2)
        try:
            pending = game._submit(slow)
            self.assertTrue(started.wait(2))
            with patch.object(game, "_submit", return_value=pending):
                self.assertEqual(game._budget(lambda: None, .01, "timeout"), "timeout")
            fn = Mock()
            self.assertEqual(game._budget(fn, .01, "busy"), "busy")
            fn.assert_not_called()
        finally:
            gate.set()
        game._uia_pending.result(timeout=1)


if __name__ == "__main__":
    unittest.main()
