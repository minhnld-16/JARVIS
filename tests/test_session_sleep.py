"""Session expiry and auto-sleep without microphones or real network calls."""
import asyncio
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from main import JarvisLive, _ReconnectSignal


def assistant():
    live = JarvisLive.__new__(JarvisLive)
    live.ui = Mock(muted=False)
    live._speaking_lock = threading.Lock()
    live._is_speaking = False
    live._wake_enabled = True
    live._awake = True
    live._wake_detector = SimpleNamespace(ready=True)
    live._wake_sleep_timeout = 120
    live._last_user_speech = 0
    live._last_conversation_activity = 0
    live._turn_in_progress = False
    live._rx_deadline = None
    live._tail_until = 0
    live.audio_in_queue = asyncio.Queue()
    live._resume_handle = "saved-context"
    live._resume_ready = True
    live._live_renew_by = None
    return live


class SessionSleepTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_idle_still_sleeps_in_wake_word_mode(self):
        live = assistant()
        live.sleep = Mock()
        with patch("main.time.monotonic", return_value=200), \
             patch("core.tool_runtime.active_names", return_value=[]), \
             patch("main.asyncio.sleep", new=AsyncMock(side_effect=[None, asyncio.CancelledError])):
            with self.assertRaises(asyncio.CancelledError):
                await live._run_sleep_watch()
        live.sleep.assert_called_once()

    async def test_long_reply_or_tool_work_gets_new_idle_window(self):
        for busy in ("speech", "tool", "generation", "queued_audio"):
            with self.subTest(busy=busy):
                live = assistant()
                live.sleep = Mock()
                ticks = 0
                active = []

                async def tick(_):
                    nonlocal ticks
                    ticks += 1
                    live._is_speaking = busy == "speech" and ticks == 1
                    live._turn_in_progress = busy == "generation" and ticks == 1
                    active[:] = ["file_processor"] if busy == "tool" and ticks == 1 else []
                    if busy == "queued_audio":
                        if ticks == 1:
                            live.audio_in_queue.put_nowait(b"audio")
                        elif ticks == 2:
                            live.audio_in_queue.get_nowait()
                    if ticks == 3:
                        raise asyncio.CancelledError

                with patch("main.time.monotonic", return_value=200), \
                     patch("core.tool_runtime.active_names", side_effect=lambda: list(active)), \
                     patch("main.asyncio.sleep", side_effect=tick):
                    with self.assertRaises(asyncio.CancelledError):
                        await live._run_sleep_watch()
                live.sleep.assert_not_called()
                self.assertEqual(live._last_conversation_activity, 200)

    async def test_recent_typed_activity_prevents_auto_sleep(self):
        live = assistant()
        live._last_user_speech = live._last_conversation_activity = 195
        live.sleep = Mock()
        with patch("main.time.monotonic", return_value=200), \
             patch("core.tool_runtime.active_names", return_value=[]), \
             patch("main.asyncio.sleep", new=AsyncMock(side_effect=[None, asyncio.CancelledError])):
            with self.assertRaises(asyncio.CancelledError):
                await live._run_sleep_watch()
        live.sleep.assert_not_called()

    async def test_goaway_renews_with_context_when_between_turns(self):
        live = assistant()
        with patch("main.time.monotonic", return_value=200), \
             patch("core.tool_runtime.active_names", return_value=[]), \
             patch("main.asyncio.sleep", new=AsyncMock()):
            live._note_go_away(SimpleNamespace(time_left="60s"))
            self.assertEqual(live._live_renew_by, 257)
            with self.assertRaises(_ReconnectSignal) as signal:
                await live._watch_session_expiry()
        self.assertTrue(signal.exception.keep_context)
        self.assertTrue(live._awake)
        self.assertEqual(live._resume_handle, "saved-context")

    async def test_goaway_waits_for_turn_but_never_past_deadline(self):
        for deadline, expires in ((250, False), (199, True)):
            live = assistant()
            live._live_renew_by = deadline
            live._turn_in_progress = True
            with patch("main.time.monotonic", return_value=200), \
                 patch("core.tool_runtime.active_names", return_value=[]), \
                 patch("main.asyncio.sleep", new=AsyncMock(side_effect=[None, asyncio.CancelledError])):
                with self.assertRaises(_ReconnectSignal if expires else asyncio.CancelledError):
                    await live._watch_session_expiry()

    async def test_expiry_error_is_quiet_reconnect_not_sleep(self):
        live = assistant()
        live.session = Mock()

        async def receive():
            raise RuntimeError("1008: client failed to close after receiving a GoAway signal")
            yield

        live.session.receive = receive
        with self.assertRaises(_ReconnectSignal) as signal:
            await live._receive_audio()
        self.assertTrue(signal.exception.keep_context)
        self.assertTrue(live._awake)
        live.ui.set_state.assert_not_called()

    async def test_receive_records_warning_and_latest_resumable_handle(self):
        live = assistant()
        live._clear_stall = Mock()
        response = SimpleNamespace(data=None, server_content=None, tool_call=None,
                                   go_away=SimpleNamespace(time_left="30s"),
                                   session_resumption_update=SimpleNamespace(
                                       resumable=True, new_handle="latest-context"))

        async def receive():
            yield response
            raise asyncio.CancelledError

        live.session = SimpleNamespace(receive=receive)
        with patch("main.time.monotonic", return_value=200):
            with self.assertRaises(asyncio.CancelledError):
                await live._receive_audio()
        self.assertEqual(live._live_renew_by, 227)
        self.assertEqual(live._resume_handle, "latest-context")
        self.assertTrue(live._resume_ready)

    def test_reconnecting_is_sleeping_only_when_user_was_already_asleep(self):
        live = assistant()
        for wake_enabled, awake, expected in ((False, True, "THINKING"),
                                               (False, False, "THINKING"),
                                               (True, True, "THINKING"),
                                               (True, False, "SLEEPING")):
            live._wake_enabled, live._awake = wake_enabled, awake
            self.assertEqual(live._connection_wait_state(), expected)


if __name__ == "__main__":
    unittest.main()
