"""Integration regressions: exercise dispatch and real offline artifacts.

No account calls, messages, power commands, webcam or desktop automation.
"""
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from core.action_loader import discover_actions, _call_handler
from memory import config_manager

ROOT = Path(__file__).resolve().parents[1]


class UpstreamIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = discover_actions(ROOT / "actions", logger=lambda _: None)

    def test_all_upstream_actions_load_and_bind_to_dispatch_contract(self):
        self.assertGreaterEqual(len(self.registry.names()), 64)
        self.assertFalse([r for r in self.registry._all_records if not r.valid])
        for record in self.registry._actions.values():
            with self.subTest(tool=record.name):
                signature = inspect.signature(record.handler)
                context = {key: None for key in ("player", "speak", "response", "session_memory")
                           if key in signature.parameters or any(p.kind == p.VAR_KEYWORD for p in signature.parameters.values())}
                signature.bind(parameters={}, **context)

    def test_all_schemas_are_accepted_by_live_sdk(self):
        from google.genai.types import FunctionDeclaration
        for record in self.registry._actions.values():
            with self.subTest(tool=record.name):
                FunctionDeclaration(name=record.name, description=record.description, parameters=record.parameters)

    def test_default_plugins_are_not_shadowed_by_advanced_actions(self):
        for name in ("calorie_counter", "code_helper", "flight_finder", "game_updater", "pushup_counter"):
            self.assertNotIn(name, self.registry.names())
            self.assertIn(name + "_advanced", self.registry.names())
        self.assertIn("spotify_mcp", self.registry.names())
        self.assertNotIn("spotify_control", self.registry.names())

    def test_spotify_mcp_receives_flat_arguments_once(self):
        from actions import spotify_controller
        parameters = {"action": "pause", "device_id": "test-device"}
        with patch.object(spotify_controller, "_spotify_mcp_action", return_value="paused") as backend:
            result = _call_handler(self.registry._actions["spotify_mcp"].handler, parameters, {})
        self.assertEqual(result, "paused")
        backend.assert_called_once_with(parameters)

    def test_instagram_receives_only_action_arguments(self):
        from actions import instagram_mcp
        with patch.object(instagram_mcp, "instagram_mcp_action", return_value="read") as backend:
            result = _call_handler(self.registry._actions["instagram_mcp"].handler,
                                   {"action":"recent", "limit":2}, {"player":object()})
        backend.assert_called_once_with(action="recent", limit=2)
        self.assertEqual(result, "read")

    def test_feature_hub_forwards_requested_coin(self):
        from actions import jarvis_features_hub
        from unittest.mock import Mock
        execute = Mock(return_value={"summary":"mock quote"})
        with patch.object(jarvis_features_hub.importlib, "import_module", return_value=SimpleNamespace(execute=execute)):
            result = _call_handler(self.registry._actions["jarvis_features_hub"].handler,
                                   {"feature":"crypto", "query":"ethereum"}, {})
        execute.assert_called_once_with(coin_id="ethereum")
        self.assertEqual(result, "mock quote")

    def test_real_office_files_are_created_and_can_be_reopened(self):
        from openpyxl import load_workbook
        from pptx import Presentation
        from docx import Document
        import pdfplumber
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            cases = [
                ("office_builder", {"type":"spreadsheet", "title":"Integration", "worksheets":[{"name":"Data","headers":["Name","Count"],"rows":[["Jarvis",7]]}], "output_path":str(output/"test.xlsx"),"auto_open":False}),
                ("office_builder", {"type":"presentation", "title":"Integration", "slides":[{"title":"Integration","bullets":["Verified"]}], "output_path":str(output/"test.pptx"),"auto_open":False}),
                ("docx_tools", {"action":"create","title":"Integration","content":"Verified Jarvis content", "output_path":str(output/"test.docx"),"open_after":False}),
                ("pdf_tools", {"action":"create","title":"Integration","content":"Verified Jarvis content", "output_path":str(output/"test.pdf"),"auto_open":False}),
            ]
            for name, parameters in cases:
                result = _call_handler(self.registry._actions[name].handler, parameters, {})
                self.assertIn("created", result.lower(), result)
            workbook = load_workbook(output/"test.xlsx")
            self.assertIn(7, [cell.value for row in workbook["Data"] for cell in row])
            workbook.close()
            self.assertGreater(len(Presentation(output/"test.pptx").slides), 0)
            self.assertIn("Verified Jarvis content", "\n".join(p.text for p in Document(output/"test.docx").paragraphs))
            with pdfplumber.open(output/"test.pdf") as pdf:
                self.assertIn("Verified Jarvis content", "\n".join(p.extract_text() or "" for p in pdf.pages))

    def test_shared_config_root_and_atomic_key_pool(self):
        from core.user_paths import get_user_data_dir
        self.assertEqual(get_user_data_dir(), config_manager.get_base_dir())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"api_keys.json"
            with patch.object(config_manager,"CONFIG_DIR",Path(directory)), patch.object(config_manager,"CONFIG_FILE",path):
                config_manager.update_config(keep="untouched")
                keys = config_manager.save_gemini_keys("test-a, test-b; test-a")
                self.assertEqual(keys, ["test-a", "test-b"])
                self.assertEqual(config_manager.get_gemini_keys(), keys)
                self.assertEqual(config_manager.load_api_keys()["keep"], "untouched")

    def test_sdk_compat_uses_bounded_gateway_and_handles_none(self):
        from core import model_compat, gemini
        with patch.object(gemini,"call",return_value=SimpleNamespace(text="ok")) as call:
            self.assertEqual(model_compat.GenerativeModel("model").generate_content("prompt").text,"ok")
            self.assertEqual(call.call_args.kwargs["timeout_ms"],45000)
        with patch.object(gemini,"call",return_value=None):
            with self.assertRaises(RuntimeError):
                model_compat.Client().models.generate_content(contents="prompt")

    def test_focus_timer_preserves_pause_and_never_claims_camera_metrics(self):
        from core.study_guard import FocusTimer
        timer = FocusTimer()
        self.assertFalse(timer.start_session(timer_only=False)["success"])
        try:
            self.assertTrue(timer.start_session(timer_only=True)["success"])
            self.assertTrue(timer.get_status()["is_active"])
            timer.pause_session()
            self.assertTrue(timer.get_status()["paused"])
            timer.resume_session()
            self.assertFalse(timer.get_status()["paused"])
            result = timer.stop_session()
            self.assertTrue(result["success"])
            self.assertNotIn("focus_score", result["stats"])
        finally:
            timer.stop_session()

    def test_original_topic_monitor_api_is_preserved(self):
        from actions import background_monitor, _topic_monitor
        with patch.object(_topic_monitor,"add_monitor",return_value="topic added") as add:
            self.assertEqual(background_monitor.add_monitor("space news"),"topic added")
            add.assert_called_once_with("space news")
        with patch.object(_topic_monitor,"check_all",return_value=["headline"]):
            self.assertEqual(background_monitor.check_all(),["headline"])

    def test_mcp_status_does_not_spawn_a_server(self):
        from actions import playwright_mcp_client, rea_mcp_client
        from unittest.mock import Mock
        for module in (playwright_mcp_client,rea_mcp_client):
            with self.subTest(module=module.__name__):
                client=Mock()
                client.is_alive.return_value=False
                getter="get_playwright_mcp_client" if module is playwright_mcp_client else "get_rea_client"
                with patch.object(module,getter,return_value=client):
                    self.assertIn("stopped",module.control_client({"action":"status"}))
                    client.start.assert_not_called()

    def test_spotify_stdio_timeout_kills_owned_child_without_replay(self):
        import subprocess
        import shutil
        from actions import spotify_controller as spotify
        if not shutil.which("node"):
            self.skipTest("Node.js is needed for the real stdio cleanup test")
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            helper=folder/"hung.mjs"
            helper.write_text('''import readline from 'node:readline';
import fs from 'node:fs';
const rl=readline.createInterface({input:process.stdin});
rl.on('line',line=>{const m=JSON.parse(line);
if(m.method==='initialize') console.log(JSON.stringify({jsonrpc:'2.0',id:m.id,result:{}}));
if(m.method==='tools/call') fs.appendFileSync('calls.txt','called\\n');
});
''',encoding="utf-8")
            owned=[]
            original=subprocess.Popen
            def spawn(*args,**kwargs):
                child=original(*args,**kwargs)
                owned.append(child)
                return child
            with patch.object(spotify,"MCP_BUILD_INDEX",helper), \
                 patch.object(spotify,"MCP_SERVER_DIR",folder), \
                 patch.object(spotify,"get_user_data_dir",return_value=folder), \
                 patch.object(spotify.subprocess,"Popen",side_effect=spawn):
                result=spotify._spotify_mcp_call("testTool",timeout=.6)
            self.assertFalse(result["success"])
            self.assertIn("unknown",result["error"])
            self.assertEqual((folder/"calls.txt").read_text(),"called\n")
            self.assertEqual(len(owned),1)
            self.assertIsNotNone(owned[0].poll())

    def test_spotify_settings_use_same_config_file_as_controller(self):
        from actions import spotify_controller as spotify
        from plugins import mcp_bridge
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"spotify-config.json"
            with patch.object(spotify,"SPOTIFY_CONFIG_PATH",path):
                result=mcp_bridge._sync_mcp_config({"spotify_client_id":"test-client","spotify_client_secret":"test-secret"})
                self.assertIn("saved",result)
                self.assertTrue(spotify.is_spotify_configured())
                self.assertEqual(spotify.get_spotify_config()["clientId"],"test-client")

    def test_spotify_does_not_guess_a_track_after_search_failure(self):
        from actions import spotify_controller as spotify
        with patch.object(spotify,"is_spotify_configured",return_value=True), \
             patch.object(spotify,"_spotify_mcp_call",return_value={"success":False,"error":"offline"}) as backend:
            result=spotify.spotify_mcp_controller({"action":"search_play","query":"requested song"})
        self.assertIn("not requested",result)
        backend.assert_called_once()

    def test_live_key_rotation_cools_only_the_failed_key(self):
        from core import gemini
        with patch.object(gemini,"key_pool",return_value=["test-a","test-b"]), \
             patch.object(gemini,"_key_rest",{}), \
             patch.object(gemini,"_active_key",""):
            self.assertEqual(gemini.api_key(),"test-a")
            self.assertTrue(gemini.rotate_key("test-a", "429 RESOURCE_EXHAUSTED quota"))
            self.assertIn("test-a",gemini._key_rest)
            self.assertNotIn("test-b",gemini._key_rest)
            self.assertEqual(gemini.api_key(),"test-b")
            self.assertEqual(gemini.api_key(),"test-b")

    def test_new_launcher_detector_recognizes_gestures_and_rejects_speech(self):
        import importlib.machinery
        import importlib.util
        from core._clap_tests import seq, syllable, knock, RATE
        from tools.v13_omega_benchmark import _synth_clap
        import numpy as np
        rng = np.random.default_rng(2026)
        def clap():
            return _synth_clap(rng, 0.20)
        loader=importlib.machinery.SourceFileLoader("launcher_integration_probe",str(ROOT/"clap_launcher.pyw"))
        spec=importlib.util.spec_from_loader(loader.name,loader)
        launcher=importlib.util.module_from_spec(spec)
        loader.exec_module(launcher)
        cases=[
            (seq(2.,clap(),.35,clap(),1.2),["double_clap"]),
            (seq(2.,clap(),1.2),[]),
            (seq(2.,syllable(),.2,syllable(),1.2),[]),
            (seq(2.,knock(),.35,knock(),1.2),[]),
        ]
        for audio,expected in cases:
            detector=launcher.SupremeV13ProEngine(profile=None)
            events=[]
            for offset in range(0,len(audio),512):
                event=detector.feed(audio[offset:offset+512],now_ts=100+offset/RATE)
                if event: events.append(event)
            self.assertEqual(events,expected)
