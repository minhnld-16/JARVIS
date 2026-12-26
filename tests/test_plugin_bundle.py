"""Verify ZIP additions through mocked backends; no mail, streams or process kills."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class PluginBundleTests(unittest.TestCase):
    def test_google_workspace_dispatch_keeps_arguments_and_old_credentials(self):
        from plugins import google_workspace_mail_calendar as workspace
        parameters = {"service": "calendar", "action": "agenda", "date": "tomorrow"}
        with patch.object(workspace, "_sync_client_to") as sync, \
             patch.object(workspace._cal, "run", return_value="calendar result") as run:
            self.assertEqual(workspace.run(parameters), "calendar result")
        sync.assert_called_once_with(workspace._CALENDAR_NS)
        run.assert_called_once_with(parameters, player=None, session_memory=None)
        self.assertNotEqual(workspace.PLUGIN["name"], "google_workspace")

    def test_task_killer_checks_exit_and_protects_jarvis(self):
        from plugins import task_killer
        protected = Mock(info={"name": "python.exe", "pid": 1})
        requested = Mock(info={"name": "frozen-game.exe", "pid": 2})
        other = Mock(info={"name": "other.exe", "pid": 3})
        with patch.object(task_killer.psutil, "process_iter", return_value=[protected, requested, other]):
            result = task_killer.run({"action": "kill", "app_name": "frozen-game"})
        self.assertIn("Force terminated 1", result)
        requested.kill.assert_called_once()
        requested.wait.assert_called_once_with(timeout=.3)
        protected.kill.assert_not_called()
        other.kill.assert_not_called()

    def test_task_killer_never_matches_empty_or_generic_names(self):
        from plugins import task_killer
        with patch.object(task_killer.psutil, "process_iter") as processes:
            self.assertEqual(task_killer._kill_by_name(""), [])
            self.assertIn("three characters", task_killer.run({"action": "kill", "app_name": "a"}))
        processes.assert_not_called()

    def test_stream_parses_playlist_metadata_and_headers(self):
        from gui.media_stream import parse_m3u
        rows = parse_m3u('#EXTM3U\n#EXTINF:-1 tvg-id="vietnam.vn" group-title="News",Test TV\nhttps://example.invalid/live.m3u8\n')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Test TV")
        self.assertEqual(rows[0]["url"], "https://example.invalid/live.m3u8")

    def test_pending_earth_suite_routes_coordinates_to_existing_planet(self):
        from plugins import _earth_suite as earth
        planet = SimpleNamespace(run=Mock(return_value="globe result"))
        with patch.dict(earth._mods, {"pw": planet}, clear=True):
            self.assertEqual(earth.run({"action": "map", "location": "Hanoi"}), "globe result")
        self.assertEqual(planet.run.call_args.args[0]["place"], "Hanoi")

    def test_pending_earth_web_does_not_claim_it_is_installed(self):
        from plugins import _earth_suite as earth
        with patch.dict(earth._mods, {}, clear=True), \
             patch.object(earth.importlib, "import_module", side_effect=ImportError("not installed")):
            self.assertIn("could not be loaded", earth.run({"action": "solar"}))

    def test_vad_collects_voice_and_finishes_after_silence(self):
        import math
        import struct
        from call_vad import AdaptiveVoiceTurnBuffer
        detector = AdaptiveVoiceTurnBuffer(sample_rate=8000, channels=1)
        silence = bytes(1600)
        voice = struct.pack("<800h", *(int(1500 * math.sin(2 * math.pi * 400 * i / 8000)) for i in range(800)))
        for _ in range(12):
            out, stats = detector.feed(silence)
            self.assertIsNone(out)
        for _ in range(4):
            out, stats = detector.feed(voice)
        self.assertTrue(stats["speaking"])
        for _ in range(4):
            out, stats = detector.feed(silence)
        self.assertIsInstance(out, bytes)
        self.assertGreater(len(out), len(voice))
        self.assertEqual(stats["reason"], "silence")
        self.assertFalse(stats["speaking"])


if __name__ == "__main__":
    unittest.main()
