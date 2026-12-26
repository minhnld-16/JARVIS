import ast
import asyncio
from pathlib import Path
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import confirm, phonegate, tool_runtime


class LocalConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.saved = confirm._show_cb, confirm._hide_cb, confirm._log_cb
        confirm._pending = None
        self.show, self.hide = Mock(), Mock()
        confirm.bind(self.show, self.hide)

    def tearDown(self):
        confirm._pending = None
        confirm.bind(*self.saved)

    def test_vietnamese_whole_utterance_variants(self):
        for phrase in ["Chấp nhận", "OK", "Đồng ý", "Xác nhận", "Được", "Tiến hành", "Làm đi", "Jarvis, đồng ý!", "yes"]:
            self.assertIs(confirm.classify_reply(phrase), True, phrase)
        for phrase in ["Không", "Hủy bỏ", "Dừng lại", "Không đồng ý", "không xác nhận", "no", "cancel"]:
            self.assertIs(confirm.classify_reply(phrase), False, phrase)
        for phrase in ['nói "đồng ý"', "không biết có nên đồng ý", "được chưa", "OK nhưng đừng đóng", "đừng xác nhận", "phát bài Đồng Ý"]:
            self.assertIsNone(confirm.classify_reply(phrase), phrase)

    def test_voice_accept_runs_only_once(self):
        run = Mock(return_value="closed")
        complete = threading.Event()
        confirm.request("close", "Close app", "App", run, report=lambda _: complete.set())
        self.assertTrue(confirm.reply("Làm đi", since=time.monotonic()))
        self.assertTrue(complete.wait(1))
        self.assertFalse(confirm.reply("OK"))
        confirm.resolve(True)
        run.assert_called_once()

    def test_voice_cancel_and_pre_question_speech_never_execute(self):
        run, cancel = Mock(), Mock()
        before = time.monotonic() - 1
        confirm.request("close", "Close", "App", run, on_cancel=cancel)
        self.assertFalse(confirm.reply("OK", since=before))
        self.assertTrue(confirm.reply("Không đồng ý", since=time.monotonic()))
        run.assert_not_called()
        cancel.assert_called_once()

    def test_expired_question_cannot_be_accepted(self):
        run = Mock()
        confirm.request("close", "Close", "App", run)
        confirm._pending.at -= confirm.TIMEOUT_SECONDS + 1
        self.assertFalse(confirm.reply("Xác nhận"))
        run.assert_not_called()

    def test_local_reply_never_answers_phone_question(self):
        with phonegate.origin(None):
            self.assertFalse(confirm.reply("OK"))


class PhoneConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {"allowed_chat_ids": "123,456", "accept_commands": True, "phone_control": True}
        self.patch = patch("memory.config_manager.get_plugin_config", side_effect=lambda ns: dict(self.cfg))
        self.patch.start()
        self.ask, self.tell = Mock(return_value=True), Mock()
        phonegate.bind(self.ask, self.tell)
        phonegate.cancel_all()
        self.show = Mock()
        self.saved = confirm._show_cb, confirm._hide_cb, confirm._log_cb
        confirm.bind(self.show, Mock())

    def tearDown(self):
        phonegate.unbind(self.ask)
        phonegate.end()
        self.patch.stop()
        confirm.bind(*self.saved)

    def request(self, run=None, cancel=None):
        run = run or Mock(return_value="closed")
        with phonegate.origin(123):
            result = confirm.request("close_others", "Close 1 apps", "Codex (kept: nothing)", run, on_cancel=cancel)
        nonce = self.ask.call_args.args[1]
        return run, nonce, result

    def test_remote_close_asks_telegram_never_hud(self):
        run, nonce, result = self.request()
        self.assertIn("Telegram", result)
        self.assertNotIn("on screen", result)
        self.show.assert_not_called()
        run.assert_not_called()
        self.assertEqual(self.ask.call_args.args[0], 123)
        self.assertEqual(self.ask.call_args.args[-2:], ("Close 1 apps", "Codex (kept: nothing)"))

    def test_button_is_chat_bound_and_single_use(self):
        complete = threading.Event()
        run, nonce, _ = self.request(Mock(side_effect=lambda: complete.set() or "closed"))
        self.assertEqual(phonegate.answer(456, nonce, 1, True), "stale")
        run.assert_not_called()
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "done")
        self.assertTrue(complete.wait(1))
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "stale")
        run.assert_called_once()

    def test_telegram_voice_cancel_is_not_sent_to_model(self):
        run, nonce, _ = self.request()
        self.assertEqual(phonegate.reply(456, "Làm đi"), None)
        self.assertEqual(phonegate.reply(123, "Hủy bỏ"), "cancelled")
        run.assert_not_called()
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "stale")

    def test_permission_revoked_after_question_prevents_execution(self):
        run, nonce, _ = self.request()
        self.cfg["accept_commands"] = False
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "stale")
        run.assert_not_called()

    def test_offline_delivery_never_falls_back_to_computer(self):
        self.ask.return_value = False
        run, nonce, result = self.request()
        self.assertIn("NOT_DONE", result)
        self.show.assert_not_called()
        run.assert_not_called()
        self.assertEqual(phonegate.pending_count(), 0)

    def test_stop_and_expiration_invalidate_tokens(self):
        cancel = Mock()
        run, nonce, _ = self.request(cancel=cancel)
        phonegate.cancel_all()
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "stale")
        cancel.assert_called_once()
        run, nonce, _ = self.request()
        phonegate._pending[nonce]["until"] = 0
        self.assertEqual(phonegate.answer(123, nonce, 1, True), "stale")
        run.assert_not_called()

    def test_origin_survives_runtime_worker_without_cross_chat_leak(self):
        with phonegate.origin(123):
            result = tool_runtime.run("test-origin", lambda: confirm.request("close", "Close", "App", Mock()))
        self.assertIn("Telegram", result)
        self.show.assert_not_called()
        self.assertIsNone(phonegate.active())
        self.ask.assert_called_once()

    def test_telegram_bridge_buttons_and_voice_use_pending_question(self):
        with patch("memory.config_manager.get_plugin_config", return_value={}):
            from plugins import telegram_remote as tr
        saved = dict(tr._state)
        tr._state.update(running=True, player=None, turn_open=False, stop=threading.Event())
        tr._rate.clear()
        try:
            with patch.object(tr, "_cfg", side_effect=lambda: dict(self.cfg)), patch.object(tr, "_put") as put, patch.object(tr, "_enqueue") as enqueue, patch.object(tr, "_deliver") as deliver:
                phonegate.bind(tr._ask_phone, tr._tell_phone)
                complete = threading.Event()
                with phonegate.origin(123):
                    confirm.request("close", "Close 1 apps", "Codex (kept: nothing)", lambda: complete.set() or "Codex closed")
                question = put.call_args.args[0]
                self.assertEqual(question["chat"], 123)
                data = question["markup"]["inline_keyboard"][0][0]["callback_data"]
                tr._handle_button(None, {"from": {"id": 456}, "message": {"chat": {"id": 456, "type": "private"}}, "data": data})
                self.assertFalse(complete.is_set())
                tr._deliver_text(None, 123, "owner", "Đồng ý", spoken=True)
                self.assertTrue(complete.wait(1))
                deliver.assert_not_called()
                self.show.assert_not_called()
                self.assertEqual(phonegate.pending_count(), 0)
        finally:
            phonegate.unbind(tr._ask_phone)
            phonegate.bind(self.ask, self.tell)
            tr._state.clear()
            tr._state.update(saved)
            tr._rate.clear()

    def test_local_stt_marks_whole_utterance_finished(self):
        from providers.base import Msg
        msg = Msg.heard("Đồng ý")
        self.assertTrue(msg.server_content.input_transcription.finished)

    def test_main_tool_snapshot_preserves_request_chat(self):
        tree = ast.parse(Path("main.py").read_text(encoding="utf-8"))
        handler = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "_execute_tool")
        ns = {"types": SimpleNamespace(FunctionResponse=object)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[handler], type_ignores=[])), "main.py", "exec"), ns)
        async def scoped(fc):
            return tool_runtime.run("confirm-source", lambda: confirm.request("close", "Close", "App", Mock()))
        state = SimpleNamespace(_confirmation_chat=123, _execute_tool_scoped=scoped)
        result = asyncio.run(ns["_execute_tool"](state, SimpleNamespace(name="window_control")))
        self.assertIn("Telegram", result)
        self.show.assert_not_called()
        self.assertIsNone(phonegate.active())

    def test_typed_local_reply_resets_remote_origin(self):
        tree = ast.parse(Path("main.py").read_text(encoding="utf-8"))
        handler = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_on_text_command")
        ns = {"asyncio": SimpleNamespace(run_coroutine_threadsafe=Mock()), "time": time}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[handler], type_ignores=[])), "main.py", "exec"), ns)
        state = SimpleNamespace(_loop=object(), session=object(), _wake_enabled=False,
                                _confirmation_chat=123, ui=SimpleNamespace(write_log=Mock()))
        run = Mock(return_value="closed")
        complete = threading.Event()
        confirm.request("local", "Close local", "App", run, report=lambda _: complete.set())
        ns["_on_text_command"](state, "Xác nhận")
        self.assertTrue(complete.wait(1))
        self.assertIsNone(state._confirmation_chat)
        run.assert_called_once()
        ns["asyncio"].run_coroutine_threadsafe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
