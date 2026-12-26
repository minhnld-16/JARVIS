"""Offline regressions for check-ins, alert delivery and shared AI routing."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from actions import background_monitor as monitors, flight_finder, proactive, youtube_video
from core import gemini, outcome


def main_method(name):
    tree = ast.parse(Path(__file__).resolve().parents[1].joinpath("main.py").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "JarvisLive")
    node = next(n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    env = {"asyncio": asyncio, "load_memory": lambda: {}, "list_monitors": lambda: [], "outcome": outcome}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "main.py", "exec"), env)
    return env[name]


class CheckinTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_routine_sends_custom_focus_and_keeps_screen_context(self):
        engine = proactive.ProactiveEngine()
        session = SimpleNamespace(send_client_content=AsyncMock())
        state = SimpleNamespace(session=session, _proactive=engine, _session_log=["Tôi đang học Python"])
        sensor = SimpleNamespace(get_snapshot=lambda: {
            "window_title": "Editor", "process_name": "code.exe", "dwell_seconds": 120})
        with patch("core.sensorium.sensorium", sensor):
            await main_method("_routine_checkin")(state, {"focuses": ["Hỏi về bài tập Python"]})
        session.send_client_content.assert_awaited_once()
        prompt = session.send_client_content.call_args.kwargs["turns"]["parts"][0]["text"]
        for text in ("Hỏi về bài tập Python", "Editor", "Tôi đang học Python", "Do not default to English"):
            self.assertIn(text, prompt)

    def test_custom_focus_rotates_and_empty_focus_keeps_default(self):
        engine = proactive.ProactiveEngine()
        args = {"memory": {}, "sensor_snapshot": {}}
        self.assertIn("First custom focus", engine.build_prompt(**args, focuses=["First custom focus", "Second custom focus"]))
        engine.mark_triggered()
        self.assertIn("Second custom focus", engine.build_prompt(**args, focuses=["First custom focus", "Second custom focus"]))
        self.assertIn("wellbeing", engine.build_prompt(**args, focuses=[" "]))


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.entry = {"type": "system", "target": "cpu", "threshold": 80, "condition": "above"}
        self.registry = patch.object(monitors, "_monitors", {"test": self.entry})
        self.registry.start()
        self.addCleanup(self.registry.stop)
        health = patch.object(monitors, "get_system_health", return_value={"cpu_usage_percent": 99})
        health.start()
        self.addCleanup(health.stop)

    def test_undelivered_alert_is_retained_for_retry(self):
        for sink in (None, Mock(return_value=False), Mock(side_effect=RuntimeError("UI unavailable"))):
            with self.subTest(sink=sink), patch.object(monitors, "_speech_sink", sink):
                monitors._run_check("test", self.entry)
                self.assertIn("test", monitors._monitors)

    def test_real_sink_logs_alert_even_without_voice_then_removes_monitor(self):
        app = SimpleNamespace(ui=SimpleNamespace(write_log=Mock()), plugin_say=Mock(side_effect=RuntimeError("disconnected")))
        sink = lambda text: main_method("_monitor_alert")(app, text)
        with patch.object(monitors, "_speech_sink", sink):
            monitors._run_check("test", self.entry)
        app.ui.write_log.assert_called_once()
        self.assertIn("99%", app.ui.write_log.call_args.args[0])
        self.assertNotIn("test", monitors._monitors)

    def test_failed_ui_delivery_retains_alert(self):
        app = SimpleNamespace(ui=SimpleNamespace(write_log=Mock(side_effect=RuntimeError("closed"))), plugin_say=Mock())
        with patch.object(monitors, "_speech_sink", lambda text: main_method("_monitor_alert")(app, text)):
            monitors._run_check("test", self.entry)
        self.assertIn("test", monitors._monitors)
        app.plugin_say.assert_not_called()

    def test_delivered_alert_notifies_once(self):
        sink = Mock(return_value=True)
        with patch.object(monitors, "_speech_sink", sink):
            monitors._run_check("test", self.entry)
            self.assertNotIn("test", monitors._monitors)
        sink.assert_called_once()


class SharedAITests(unittest.TestCase):
    def test_youtube_uses_shared_provider_and_bounds_transcript(self):
        with patch.object(gemini, "call", return_value=SimpleNamespace(text="  Summary  ")) as call:
            self.assertEqual(youtube_video._summarize_with_gemini("A" * 90000, "https://youtube.com"), "Summary")
        self.assertEqual(call.call_args.kwargs["tier"], gemini.SMART)
        self.assertEqual(call.call_args.kwargs["total_timeout_ms"], 60000)
        self.assertNotIn("A" * 80001, call.call_args.args[0])

    def test_no_youtube_answer_is_failure_and_never_saved(self):
        with patch.object(gemini, "call", return_value=None), self.assertRaises(RuntimeError):
            youtube_video._summarize_with_gemini("Transcript", "url")
        with patch.object(youtube_video, "_TRANSCRIPT_OK", True), patch.object(
                youtube_video, "_ask_for_url", return_value="https://www.youtube.com/watch?v=abcdefghijk"), patch.object(
                youtube_video, "_get_transcript", return_value="Transcript"), patch.object(
                gemini, "call", return_value=None), patch.object(youtube_video, "_save_summary") as save:
            self.assertIn("failed", youtube_video._handle_summarize({"save": True}, None, None))
        save.assert_not_called()

    def test_flight_date_uses_shared_fast_model_and_keeps_offline_fallback(self):
        with patch.object(gemini, "call", return_value=SimpleNamespace(text="2030-02-03")) as call:
            self.assertEqual(flight_finder._parse_date("ngày ba tháng hai"), "2030-02-03")
        self.assertEqual(call.call_args.kwargs["tier"], gemini.FAST)
        with patch.object(gemini, "call", return_value=None):
            self.assertTrue(flight_finder._parse_date("7 January").endswith("-01-07"))

    def test_flights_accept_json_arrays_and_handle_missing_or_invalid_reply(self):
        for reply, expected in ((None, []), (SimpleNamespace(text="invalid"), []),
                                (SimpleNamespace(text='{"wrong": true}'), []),
                                (SimpleNamespace(text='```json\n[{"airline":"Test"}]\n```'), [{"airline": "Test"}])):
            with self.subTest(reply=reply), patch.object(gemini, "call", return_value=reply) as call:
                self.assertEqual(flight_finder._parse_flights_with_gemini("page", "A", "B", "2030-01-01"), expected)
            self.assertEqual(call.call_args.kwargs["tier"], gemini.SMART)


if __name__ == "__main__":
    unittest.main()
