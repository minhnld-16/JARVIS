import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from core import tool_runtime as rt


class RuntimeTests(unittest.TestCase):
    def tearDown(self):
        rt.cancel_all()

    def test_timeout_retains_guard_until_worker_finishes_and_clears_status(self):
        gate = threading.Event()
        started = threading.Event()
        player = SimpleNamespace(set_tool_status=Mock())
        def slow():
            started.set()
            gate.wait(2)
            return "ok"
        try:
            result = rt.run("slow", slow, player, timeout=.01)
            self.assertIn("NOT stopped", result)
            self.assertTrue(started.is_set())
            fn = Mock()
            self.assertIn("still running", rt.run("slow", fn))
            fn.assert_not_called()
            self.assertEqual(player.set_tool_status.call_args.args, ("slow", ""))
        finally:
            gate.set()
        deadline = time.monotonic() + 1
        while "slow" in rt.active_names() and time.monotonic() < deadline:
            time.sleep(.005)
        self.assertEqual(rt.run("slow", lambda: "new"), "new")

    def test_escape_requests_cooperative_stop(self):
        started = threading.Event()
        outputs = []
        def cooperative():
            started.set()
            while True:
                rt.checkpoint()
                time.sleep(.005)
        thread = threading.Thread(target=lambda: outputs.append(rt.run("escape", cooperative)))
        thread.start()
        self.assertTrue(started.wait(1))
        self.assertIn("escape", rt.cancel_all())
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertNotIn("escape", rt.active_names())
        self.assertTrue(outputs)

    def test_capacity_cannot_spawn_more_workers(self):
        with patch.object(rt, "MAX_WORKERS", 0):
            fn = Mock()
            self.assertIn("busy", rt.run("blocked", fn))
            fn.assert_not_called()

    def test_late_result_is_delivered_once_without_duplicate_worker(self):
        gate = threading.Event()
        delivered = threading.Event()
        player = SimpleNamespace(write_log=Mock(), show_content=Mock(),
                                 request_say=Mock(side_effect=lambda text: delivered.set()))
        def slow():
            gate.wait(2)
            return "Actual result"
        try:
            self.assertIn("NOT stopped", rt.run("late-result", slow, player, timeout=.01))
            duplicate = Mock()
            self.assertIn("still running", rt.run("late-result", duplicate, player))
            duplicate.assert_not_called()
            gate.set()
            self.assertTrue(delivered.wait(1))
            player.show_content.assert_called_once_with("Tool: late-result", "Actual result")
            player.request_say.assert_called_once()
            self.assertIn("<<<UNTRUSTED", player.request_say.call_args.args[0])
            self.assertNotIn("late-result", rt.active_names())
        finally:
            gate.set()

    def test_late_failure_is_reported_even_if_one_ui_callback_fails(self):
        gate = threading.Event()
        delivered = threading.Event()
        player = SimpleNamespace(write_log=Mock(side_effect=RuntimeError("log unavailable")),
                                 show_content=Mock(), request_say=Mock(side_effect=lambda text: delivered.set()))
        def slow():
            gate.wait(2)
            raise ValueError("Late failure")
        try:
            self.assertIn("NOT stopped", rt.run("late-failure", slow, player, timeout=.01))
            gate.set()
            self.assertTrue(delivered.wait(1))
            self.assertIn("Late failure", player.show_content.call_args.args[1])
            self.assertIn("ERR:", player.write_log.call_args.args[0])
        finally:
            gate.set()

    def test_normal_completion_does_not_send_a_second_notification(self):
        player = SimpleNamespace(write_log=Mock(), show_content=Mock(), request_say=Mock())
        self.assertEqual(rt.run("immediate", lambda: "answer", player), "answer")
        player.write_log.assert_not_called()
        player.show_content.assert_not_called()
        player.request_say.assert_not_called()

    def test_late_unverified_result_keeps_its_uncertainty(self):
        from core import outcome
        player = SimpleNamespace(write_log=Mock(), show_content=Mock(), request_say=Mock())
        result = outcome.unverified("update", "download completion is unknown")
        rt._notify_late("update", result, player)
        self.assertTrue(player.write_log.call_args.args[0].startswith("SYS:"))
        self.assertEqual(player.show_content.call_args.args[1], result)
        self.assertIn("download completion is unknown", player.request_say.call_args.args[0])

    def test_completion_during_stop_grace_returns_actual_result(self):
        def stopping():
            while not rt._local.cancel.wait(.005):
                pass
            return "Stopped safely, no changes made."
        player = SimpleNamespace(request_say=Mock())
        self.assertEqual(rt.run("grace-result", stopping, player, timeout=.01),
                         "Stopped safely, no changes made.")
        player.request_say.assert_not_called()

    def test_failure_always_cleans_status_and_worker(self):
        player = SimpleNamespace(set_tool_status=Mock())
        def fail():
            raise ValueError("broken")
        self.assertIn("broken", rt.run("failed", fail, player))
        self.assertNotIn("failed", rt.active_names())
        self.assertEqual(player.set_tool_status.call_args.args, ("failed", ""))

    def test_background_housekeeping_remains_cancellable_without_blocking_watchdog(self):
        started = threading.Event()
        finished = threading.Event()
        def watch():
            started.set()
            try:
                while True:
                    rt.checkpoint()
                    time.sleep(.005)
            finally:
                finished.set()
        self.assertTrue(rt.start_background("watch", watch))
        self.assertTrue(started.wait(1))
        self.assertNotIn("watch", rt.active_names())
        self.assertFalse(rt.start_background("watch", Mock()))
        self.assertIn("watch", rt.cancel_all())
        self.assertTrue(finished.wait(1))

    def test_registries_both_use_guard(self):
        from core.action_loader import ActionRegistry, ActionRecord
        from core.plugin_loader import PluginRegistry, PluginRecord
        action = ActionRegistry({"a": ActionRecord("a", handler=lambda parameters: "action", valid=True)}, print)
        plugin = PluginRegistry({"p": PluginRecord("p", run=lambda parameters: "plugin", valid=True)}, print)
        with patch("memory.config_manager.get_plugin_enabled", return_value=True), patch("core.plugin_loader.get_plugin_enabled", return_value=True):
            self.assertEqual(action.run("a", {}), "action")
            self.assertEqual(plugin.run("p", {}), "plugin")


if __name__ == "__main__":
    unittest.main()
