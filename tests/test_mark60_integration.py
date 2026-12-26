"""Integration checks for the desktop addons, without user data or external services."""
import importlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import plugin_loader
from core.tasks.tools import TaskTools


class Mark60Tests(unittest.TestCase):
    def test_plugin_contracts(self):
        names = set()
        for module in ("netradar", "obsidian_brain", "screen_lens", "live_web_builder",
                       "paper_trading", "power_profile", "pw_control", "study_protocol",
                       "usage_report", "yara_scanner"):
            with self.subTest(module=module):
                record = plugin_loader._validate(importlib.import_module("plugins." + module), module + ".py")
                self.assertTrue(record.valid, record.error)
                self.assertNotIn(record.name, names)
                names.add(record.name)

    def test_gateway_is_scoped_to_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            local = TaskTools(Path(folder), ["notes", "recall_memory"])
            self.assertEqual({d["name"] for d in local.declarations()}, {"notes", "recall_memory"})
            self.assertIn("failed", local.execute("mcp_gateway", {}))
            external = TaskTools(Path(folder), ["mcp_gateway", "recall_memory"])
            self.assertEqual([d["name"] for d in external.declarations()], ["mcp_gateway"])

    def test_model_cannot_confirm_its_own_mcp_call(self):
        from actions.mcp_bridge import mcp_hub
        with patch("core.mcp_host.get") as host, patch("core.confirm.request", return_value="pending") as request:
            call = host.return_value.call_tool
            call.return_value = False, "[CONFIRM_REQUIRED] approval"
            msg = mcp_hub({"action": "call", "server": "demo", "tool": "send", "confirmed": True})
            self.assertEqual(msg, "pending")
            call.assert_called_once_with("demo", "send", {}, confirmed=False)
            call.return_value = True, "sent"
            request.call_args.kwargs["run"]()
            call.assert_called_with("demo", "send", {}, confirmed=True)

    def test_pw_player_uses_only_local_pw_tabs(self):
        from core.pw_cdp_bridge import cdp_list_pw_tabs, build_pw_js
        import json
        tabs = [{"type": "page", "url": url, "webSocketDebuggerUrl": "ws://localhost:9222/page"}
                for url in ("https://www.pw.live/watch", "https://example.org/pw.live")]
        with patch("urllib.request.urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(tabs).encode()
            self.assertEqual([t["url"] for t in cdp_list_pw_tabs((9222,))], ["https://www.pw.live/watch"])
        script = build_pw_js("set_speed", {"speed": 1.5})
        self.assertIn("playbackRate", script)
        self.assertNotIn("localStorage", script)

    def test_offline_status(self):
        from plugins import screen_lens, study_protocol, yara_scanner
        self.assertIn("Screen Lens", screen_lens.run({"action": "status"}))
        self.assertIn("active=", study_protocol.run({"action": "status"}))
        self.assertIn("12807", yara_scanner.run({"action": "profiles"}))

    def test_supreme_commands(self):
        from gui.mark60_launcher import parse_voice_micro_command
        self.assertEqual(parse_voice_micro_command("hey jarvis what time is it"), ("voice_time", ""))
