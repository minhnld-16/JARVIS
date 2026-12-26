"""Telegram regressions. No network, real power changes or configuration writes.

Run: python -m unittest core._telegram_tests -v
"""
from __future__ import annotations

import io
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from memory import config_manager

# Import without launching the plugin's auto-start thread.
with patch.object(config_manager, "get_plugin_config", return_value={}):
    from plugins import telegram_remote as tr
from plugins import _telegram_ops as ops
from core import remote_power, undo


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.saved = dict(tr._state)
        self.cfg = {"allowed_chat_ids": "123", "accept_commands": True}
        tr._state.update(running=True, repeat=None, floor_ts=0, skew=0, player=None,
                         started=time.monotonic(), menu_sig={}, confirmations={})
        tr._rate.clear()
        self.player = SimpleNamespace(write_log=Mock(), on_text_command=Mock())
        self.enqueue = self.enter(patch.object(tr, "_enqueue"))
        self.jobs = self.enter(patch.object(tr, "_put"))
        self.spawn = self.enter(patch.object(tr, "_spawn"))
        self.enter(patch.object(tr, "_cfg", side_effect=lambda: dict(self.cfg)))
        self.enter(patch.object(config_manager, "get_plugin_config", side_effect=lambda ns: dict(self.cfg)))
        self.enter(patch.object(remote_power, "supported", return_value=True))
        self.enter(patch.object(tr, "_refresh_menu"))
        self.enter(patch.object(undo, "peek", return_value="test change"))

    def enter(self, p):
        value = p.start()
        self.addCleanup(p.stop)
        return value

    def tearDown(self):
        tr._state.clear()
        tr._state.update(self.saved)
        tr._rate.clear()

    def send(self, cmd, cid=123):
        tr._handle(self.player, {"chat": {"id": cid, "type": "private"},
                   "from": {"id": cid}, "text": cmd, "date": time.time()}, "unused")

    def click(self, nonce, yes=True, cid=123):
        tr._handle_button(self.player, {"id": "callback", "from": {"id": cid},
            "message": {"chat": {"id": cid, "type": "private"}, "message_id": 9},
            "data": f"tgconfirm:{nonce}:{int(yes)}"})

    def nonce(self):
        return next(iter(tr._state["confirmations"]))

    def test_all_risky_commands_require_buttons_not_repetition(self):
        for cmd in ("shutdown", "restart", "undo"):
            self.send("/" + cmd)
            self.send("/" + cmd)
            self.spawn.assert_not_called()
            self.assertEqual(len(tr._state["confirmations"]), 1)
            job = self.jobs.call_args.args[0]
            self.assertIn("60", job["text"])
            self.assertEqual(len(job["markup"]["inline_keyboard"][0]), 2)

    def test_button_approval_runs_once(self):
        self.send("/shutdown")
        token = self.nonce()
        self.click(token)
        self.click(token)
        self.spawn.assert_called_once()
        self.assertEqual(self.spawn.call_args.args[0], tr._run_confirmed)

    def test_expiration_after_60_seconds(self):
        self.send("/restart")
        token = self.nonce()
        item = tr._state["confirmations"][token]
        self.assertGreater(item["until"] - time.monotonic(), 59)
        item["until"] = time.monotonic() - 0.01
        self.click(token)
        self.spawn.assert_not_called()
        self.assertIn("hết hạn", self.enqueue.call_args.args[1])

    def test_cancel_never_executes(self):
        self.send("/restart")
        self.click(self.nonce(), yes=False)
        self.spawn.assert_not_called()
        self.assertFalse(tr._state["confirmations"])

    def test_other_phone_cannot_consume_approval(self):
        self.cfg["allowed_chat_ids"] = "123,456"
        self.send("/undo")
        token = self.nonce()
        self.click(token, cid=456)
        self.spawn.assert_not_called()
        self.assertIn(token, tr._state["confirmations"])
        self.click(token)
        self.spawn.assert_called_once()

    def test_unapproved_phone_cannot_approve(self):
        self.send("/shutdown")
        self.click(self.nonce(), cid=999)
        self.spawn.assert_not_called()

    def test_replaced_nonce_is_invalid(self):
        self.send("/shutdown")
        old = self.nonce()
        self.send("/restart")
        self.click(old)
        self.spawn.assert_not_called()
        self.click(self.nonce())
        self.assertEqual(self.spawn.call_args.args[2]["op"]["action"], "restart")

    def test_permissions_rechecked_at_click_and_execution(self):
        self.send("/shutdown")
        item = dict(tr._state["confirmations"][self.nonce()])
        self.cfg["accept_commands"] = False
        self.click(self.nonce())
        self.spawn.assert_not_called()
        with patch.object(tr, "_run_op") as run:
            tr._run_confirmed(self.player, item)
        run.assert_not_called()

    def test_undo_changed_since_preview_requires_new_approval(self):
        self.send("/undo")
        item = tr._state["confirmations"][self.nonce()]
        with patch.object(undo, "peek", return_value="different change"), patch.object(tr, "_run_op") as run:
            tr._run_confirmed(self.player, item)
        run.assert_not_called()

    def test_empty_undo_has_no_confirmation(self):
        with patch.object(undo, "peek", return_value=""):
            self.send("/undo")
        self.assertFalse(tr._state["confirmations"])
        self.assertIn("nothing to undo", self.enqueue.call_args.args[1])

    def test_pending_shows_telegram_question(self):
        self.send("/shutdown")
        self.send("/pending")
        self.assertIn("chờ xác nhận trên Telegram", self.enqueue.call_args.args[1])

    def test_stop_invalidates_all_approvals(self):
        self.send("/shutdown")
        token = self.nonce()
        self.send("/stop")
        self.click(token)
        self.spawn.assert_not_called()

    def test_unsupported_commands_hidden_and_explained(self):
        with patch.object(remote_power, "supported", return_value=False):
            names = {x["command"] for x in tr._menu(self.cfg)}
            self.assertNotIn("off", names)
            self.assertNotIn("on", names)
            self.assertNotIn("shutdown", names)
            self.send("/shutdown")
        self.assertIn("unavailable", self.enqueue.call_args.args[1])

    def test_cloud_proxy_keeps_power_commands(self):
        tr._state["player"] = SimpleNamespace(remote_power=Mock())
        with patch.object(remote_power, "supported", return_value=False):
            self.assertIn("restart", {x["command"] for x in tr._menu(self.cfg)})

    def test_unapproved_chat_cannot_execute(self):
        with patch.object(tr, "_try_pair") as pair:
            self.send("/off", 999)
        pair.assert_called_once()
        self.spawn.assert_not_called()

    def test_master_switch_blocks_commands(self):
        self.cfg["phone_control"] = False
        self.send("/off")
        self.spawn.assert_not_called()

    def test_basic_commands_and_text_dispatch(self):
        for cmd in ("sys", "pending", "pc"):
            self.send("/" + cmd)
        self.assertEqual(self.spawn.call_count, 3)
        for cmd in ("status", "id", "help"):
            self.send("/" + cmd)
        self.assertTrue(self.jobs.called)
        self.send("Xin chào")
        self.player.on_text_command.assert_called_once()

    def test_stop_sets_event_without_unpairing(self):
        event = threading.Event()
        tr._state["stop"] = event
        self.send("/stop")
        self.assertTrue(event.is_set())
        self.assertEqual(self.cfg["allowed_chat_ids"], "123")

    def test_panic_clears_chats_and_stops(self):
        event = threading.Event()
        tr._state["stop"] = event
        with patch.object(tr, "save_plugin_config") as save:
            self.send("/panic")
        save.assert_called_once_with("telegram_remote", {"allowed_chat_ids": ""})
        self.assertTrue(event.is_set())

    def test_panic_write_failure_still_stops_without_false_success(self):
        event = threading.Event()
        tr._state["stop"] = event
        with patch.object(tr, "save_plugin_config", side_effect=OSError("disk full")):
            self.send("/panic")
        self.assertTrue(event.is_set())
        self.assertIn("could not be erased", self.enqueue.call_args.args[1])


class PowerTests(unittest.TestCase):
    def test_shutdown_checks_exit_code(self):
        with patch.object(remote_power, "supported", return_value=True), \
             patch.object(remote_power.subprocess, "run", return_value=SimpleNamespace(
                 returncode=5, stdout="", stderr="Access denied")):
            with self.assertRaisesRegex(RuntimeError, "Access denied"):
                remote_power.shutdown()

    def test_shutdown_success_is_checked_and_has_delay(self):
        with patch.object(remote_power, "supported", return_value=True), \
             patch.object(remote_power.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            remote_power.shutdown(1)
        self.assertEqual(run.call_args.args[0], ["shutdown.exe", "/s", "/t", "30"])
        self.assertTrue(run.call_args.kwargs["capture_output"])

    def test_power_permissions_rechecked_at_execution(self):
        with patch.object(remote_power, "shutdown") as shut, patch.object(remote_power, "restart") as restart:
            for action in ("shutdown", "restart"):
                with self.assertRaisesRegex(RuntimeError, "switched off"):
                    ops.produce(action, cfg={"accept_commands": False})
        shut.assert_not_called()
        restart.assert_not_called()

    def test_restart_uses_restart_flag(self):
        with patch.object(remote_power, "supported", return_value=True), \
             patch.object(remote_power.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            remote_power.restart()
        self.assertEqual(run.call_args.args[0], ["shutdown.exe", "/r", "/t", "30"])

    def test_menu_has_only_shutdown_restart_power_changes(self):
        with patch.object(remote_power, "supported", return_value=True):
            commands = {x["command"] for x in tr._menu({})}
        self.assertTrue({"shutdown", "restart"} <= commands)
        self.assertFalse({"off", "on"} & commands)


class VoiceTests(unittest.TestCase):
    def test_transcription_handles_model_none(self):
        from core import gemini
        with patch.object(gemini, "text", return_value=None):
            self.assertEqual(ops._transcribe_gemini(b"test", "audio/ogg"), "")

    def test_ogg_round_trip_without_ffmpeg(self):
        import av
        from providers import audio
        pcm = b"\x00\x01" * 24_000
        ogg = ops._encode_voice(audio.to_wav(pcm, 24_000))
        self.assertTrue(ogg.startswith(b"OggS"))
        with av.open(io.BytesIO(ogg)) as source:
            self.assertEqual(source.streams.audio[0].codec_context.name, "opus")
            self.assertGreater(sum(f.samples for f in source.decode(audio=0)), 0)


if __name__ == "__main__":
    unittest.main()
