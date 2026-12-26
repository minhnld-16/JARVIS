"""Opening/voice timing without contacting a model or playing speakers."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from PyQt6.QtWidgets import QApplication, QWidget
from core import welcome_voice
from gui.intro import IntroOverlay


class WelcomeOpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_greeting_starts_with_cinematic_and_is_not_repeated(self):
        host = QWidget()
        overlay = IntroOverlay(host)
        overlay.voice_hook = Mock(return_value=True)
        with patch.object(overlay, "_take_snapshot"):
            overlay.start()
        overlay.voice_hook.assert_called_once_with()
        overlay._tick()
        overlay.voice_hook.assert_called_once_with()
        overlay._finish()
        host.close()

    def test_live_opening_uses_selected_gemini_voice(self):
        from memory import config_manager
        from core import gemini
        with patch.object(config_manager, "get_provider_mode", return_value="gemini"), \
             patch.object(config_manager, "get_voice", return_value="Charon"), \
             patch.object(gemini, "live_model", return_value="test-live"):
            pid, cfg, voice = welcome_voice._tts()
        self.assertEqual(pid, "gemini_live")
        self.assertEqual(cfg["voice"], "Charon")
        self.assertEqual(voice.voice, "Charon")

    def test_pipeline_preserves_selected_voice(self):
        from memory import config_manager
        from providers import registry
        with patch.object(config_manager, "get_provider_mode", return_value="pipeline"), \
             patch.object(config_manager, "get_pipeline", return_value={"tts": "elevenlabs"}), \
             patch.object(config_manager, "get_provider_config", return_value={"voice": "selected"}), \
             patch.object(registry, "build") as build:
            welcome_voice._tts()
        build.assert_called_once_with("elevenlabs", {"voice": "selected"})

    def test_greeting_is_cached_and_synthesis_failure_is_nonfatal(self):
        pcm = bytes(9600)
        voice = Mock()

        async def speak(text):
            yield pcm

        voice.speak = Mock(side_effect=speak)
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(welcome_voice, "_CACHE", Path(directory)), \
             patch.object(welcome_voice, "_tts", return_value=("test", {}, voice)):
            self.assertEqual(welcome_voice.prepare("Welcome home, sir."), pcm)
            self.assertEqual(welcome_voice.prepare("Welcome home, sir."), pcm)
            voice.speak.assert_called_once()
        with patch.object(welcome_voice, "_tts", side_effect=RuntimeError("offline")):
            self.assertIsNone(welcome_voice.prepare("Welcome home, sir."))

    def test_direct_launch_prepares_voice_before_showing_opening(self):
        import main
        from memory import config_manager

        def thread(**kwargs):
            # Run just boot setup synchronously; do not connect the assistant.
            return Mock(start=kwargs["target"] if kwargs.get("name") == "boot" else Mock())

        for standby, enabled in ((False, True), (True, True), (False, False)):
            with self.subTest(standby=standby, enabled=enabled):
                events = []
                ui = Mock()
                ui.set_welcome_voice.side_effect = lambda pcm: events.append("prepared")
                ui.begin.side_effect = lambda: events.append("opening")
                with patch.dict(os.environ, {"JARVIS_STANDBY": str(int(standby)),
                                             "JARVIS_WELCOME": str(int(enabled))}), \
                     patch.object(config_manager, "get_clap_launcher", return_value={
                         "greet": True, "welcome": "Welcome home, sir."}), \
                     patch.object(main, "JarvisUI", return_value=ui) as make_ui, \
                     patch.object(main.threading, "Thread", side_effect=thread), \
                     patch.object(main.audio_devices, "configure"), \
                     patch.object(main.audio_devices, "resolve"), \
                     patch.object(main, "_standby_until_go") as wait, \
                     patch.object(main, "_exit_process"), \
                     patch.object(welcome_voice, "warm_device"), \
                     patch.object(welcome_voice, "prepare", return_value=b"pcm"):
                    main.main()
                self.assertEqual(make_ui.call_args.kwargs["defer"], standby or enabled)
                self.assertEqual(events, (["prepared"] if standby else
                                          ["prepared", "opening"]) if enabled else [])
                self.assertEqual(wait.called, standby)


class GeminiGreetingTests(unittest.IsolatedAsyncioTestCase):
    async def _render(self, transcript, complete=True):
        from core import gemini

        async def responses():
            yield SimpleNamespace(data=bytes(9600), server_content=SimpleNamespace(
                output_transcription=SimpleNamespace(text=transcript),
                turn_complete=complete))

        session = SimpleNamespace(send_client_content=AsyncMock(), receive=responses)
        context = AsyncMock()
        context.__aenter__.return_value = session
        client = SimpleNamespace(aio=SimpleNamespace(
            live=SimpleNamespace(connect=Mock(return_value=context)), aclose=AsyncMock()))
        with patch.object(gemini, "api_key", return_value="test-key"), \
             patch.object(gemini, "_raw_client", return_value=client), \
             patch.object(gemini, "live_model", return_value="test-model"), \
             patch.object(gemini, "LIVE_MODELS", ["test-model"]), \
             patch.object(gemini, "_cooling", return_value=False), \
             patch.object(gemini, "rotate_key", return_value=False), \
             patch.object(gemini, "note_live_failure", return_value=False):
            result = await gemini.speech("Welcome home, sir.", "Charon")
        config = client.aio.live.connect.call_args.kwargs["config"]
        self.assertEqual(config.speech_config.voice_config.prebuilt_voice_config.voice_name, "Charon")
        client.aio.aclose.assert_awaited_once()
        return result

    async def test_exact_greeting_returns_pcm_with_charon(self):
        self.assertEqual(await self._render("Welcome home, sir."), bytes(9600))

    async def test_invented_words_are_not_cached(self):
        self.assertIsNone(await self._render("Welcome home, sir. How can I help?"))

    async def test_partial_audio_is_not_cached(self):
        self.assertIsNone(await self._render("Welcome home, sir.", complete=False))


if __name__ == "__main__":
    unittest.main()
