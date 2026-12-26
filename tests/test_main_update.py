"""Compatibility regressions for main 61d9c3a; no account or desktop actions."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from memory import config_manager


class MainUpdateTests(unittest.TestCase):
    def test_legacy_and_new_key_pools_survive_migration_and_removal(self):
        from core import gemini
        from gui.api_config_overlay import ApiConfigOverlay
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api_keys.json"
            with patch.object(config_manager, "CONFIG_DIR", Path(directory)), \
                 patch.object(config_manager, "CONFIG_FILE", path):
                config_manager.update_config(gemini_api_key="primary",
                    gemini_api_keys=["primary", "legacy"],
                    gemini_fallback_keys=["new", "legacy"], keep="setting")
                self.assertEqual(gemini.key_pool(), ["primary", "new", "legacy"])
                ApiConfigOverlay._write(["primary", "legacy"], "", "")
                self.assertEqual(gemini.key_pool(), ["primary", "legacy"])
                self.assertEqual(config_manager.load_api_keys()["gemini_fallback_keys"], ["legacy"])
                config_manager.save_gemini_keys([])
                self.assertEqual(gemini.key_pool(), [])
                self.assertEqual(config_manager.load_api_keys()["keep"], "setting")

    def test_key_network_error_does_not_rotate_or_rest_keys(self):
        from core import gemini
        with patch.object(gemini, "_key_rest", {}):
            self.assertFalse(gemini.rotate_key("a", "connection timed out"))
            self.assertEqual(gemini._key_rest, {})

    def test_call_search_uses_existing_search_priority(self):
        import jarvis_brain_worker as worker
        with patch("actions.web_search.web_search", return_value="CLI answer") as search:
            self.assertEqual(worker.fast_web_search("latest information"), "CLI answer")
        search.assert_called_once_with({"query": "latest information", "mode": "search"})

    def test_call_model_uses_shared_provider_gateway(self):
        import jarvis_brain_worker as worker
        brain = worker.JarvisBrain.__new__(worker.JarvisBrain)
        brain.gemini = SimpleNamespace(text=Mock(return_value="answer"))
        self.assertEqual(brain._ask_fast_llm("prompt"), "answer")
        brain.gemini.text.assert_called_once_with("prompt", timeout_ms=7000)

    def test_call_panel_cleans_only_recorded_child_processes(self):
        from gui.telegram_call_overlay import TelegramCallOverlay
        child = Mock()
        panel = SimpleNamespace(_owned_children={123: child})
        with patch("psutil.wait_procs") as wait:
            TelegramCallOverlay._cleanup_children(panel)
        child.kill.assert_called_once()
        wait.assert_called_once_with([child], timeout=.5)
        self.assertEqual(panel._owned_children, {})

    def test_call_transcription_forwards_vietnamese_language(self):
        import jarvis_brain_worker as worker
        create = Mock(return_value=SimpleNamespace(text="xin chào"))
        client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            path.write_bytes(b"test audio")
            self.assertEqual(worker.transcribe_wav(str(path), "vi-VN", client), "xin chào")
        self.assertEqual(create.call_args.kwargs["language"], "vi")

    def test_radial_actions_honor_dry_run_and_execute_only_requested_hotkey(self):
        from brahma.controller import BrahmaNeuralController
        from brahma.core.config import NeuralAirConfig
        with patch("brahma.controller.NeuralAirConfig.load", return_value=NeuralAirConfig()), \
             patch("brahma.controller.UIAutomationMagnet"), \
             patch("pyautogui.hotkey") as hotkey:
            dry = BrahmaNeuralController(use_reticle=False, dry_run=True)
            self.assertFalse(dry.trigger_radial_action("UP")["executed"])
            hotkey.assert_not_called()
            live = BrahmaNeuralController(use_reticle=False, dry_run=False)
            self.assertTrue(live.trigger_radial_action("UP")["executed"])
            hotkey.assert_called_once_with("ctrl", "c")


class CallProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_diagnostics_do_not_break_worker_json_protocol(self):
        import asyncio
        from jarvis_call_bridge import BrainWorkerClient
        reader = asyncio.StreamReader()
        reader.feed_data(b'plugin diagnostic\n{"event":"done","ok":true}\n')
        client = BrainWorkerClient()
        client.proc = SimpleNamespace(stdout=reader)
        with patch("jarvis_call_bridge.log") as log:
            self.assertEqual(await client._next_event(.2), {"event": "done", "ok": True})
        log.assert_called_once_with("BRAIN", "plugin diagnostic")

    async def test_silent_worker_has_bounded_read_timeout(self):
        import asyncio
        from jarvis_call_bridge import BrainWorkerClient
        client = BrainWorkerClient()
        client.proc = SimpleNamespace(stdout=asyncio.StreamReader())
        with self.assertRaises(asyncio.TimeoutError):
            await client._next_event(.02)


if __name__ == "__main__":
    unittest.main()
