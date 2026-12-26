"""Offline startup smoke: full registries and Qt panels, no live session.

Run: python -X utf8 tests/smoke_startup.py
"""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memory import config_manager


def main():
    # Read no credentials; keep imports from starting account-specific services.
    with patch.object(config_manager,"load_api_keys",return_value={}), \
         patch.object(config_manager,"get_plugin_config",return_value={}), \
         patch.object(config_manager,"get_plugin_enabled",return_value=True):
        from main import JarvisLive
        from ui import JarvisUI
        ui = JarvisUI(str(ROOT/"face.png"),defer=True,fullscreen=True)
        from types import SimpleNamespace
        with patch("core.routines.desktop.attach",return_value=SimpleNamespace(shutdown=lambda: None)), \
             patch("core.tasks.desktop.attach",return_value=None), \
             patch("threading.Thread.start",return_value=None):
            live = JarvisLive(ui)
        invalid = [(record.name,record.error) for record in live._action_registry._all_records if not record.valid]
        assert not invalid, invalid
        for name in ("spotify_control","game_updater","calorie_counter","code_helper","flight_finder","pushup_counter"):
            assert live._plugin_registry.has(name), name
        from gui.key_fallback import KeyFallbackDialog
        fallback = KeyFallbackDialog(ui._win)
        assert len(fallback.boxes) == 20
        fallback.close()
        from gui import telegram_call_overlay
        with tempfile.TemporaryDirectory() as call_directory:
            with patch.object(telegram_call_overlay, "CONFIG_PATH", Path(call_directory)/"call.json"):
                ui._win._open_telegram_call()
                assert ui._win._tg_call_dlg.lang_box.findText("vi") >= 0
                ui._win._tg_call_dlg.close()
        ui._win._open_api_config()
        ui._win._open_providers()
        ui._win._open_mcp_servers()
        from smart_home import storage
        from smart_home.service import SmartHomeService
        import smart_home_page_new
        with tempfile.TemporaryDirectory() as directory:
            temporary=Path(directory)
            vault=storage.CredentialVault
            with patch.object(storage,"CONFIG_DIR",temporary), \
                 patch.object(storage,"CredentialVault",side_effect=lambda: vault(temporary/"test.key")):
                service=SmartHomeService(storage.SmartHomeStorage(temporary/"test.sqlite3"))
                with patch.object(smart_home_page_new,"SmartHomeService",return_value=service):
                    home=smart_home_page_new.BrahmaHomePage(ui._win)
                    assert home.objectName() == "BrahmaHomePageModern"
                    home.close()
        ui.set_study_mode(True)
        ui.study_solution("Startup check","First step\n\nSecond step")
        ui._app.processEvents()
        assert ui._win.isFullScreen()
        assert hasattr(ui._win,"_study_board")
        ui.set_study_mode(False)
        ui._win.close()
        ui._app.processEvents()
        print(f"STARTUP_SMOKE_OK: {len(live._action_registry.names())} actions; "
              f"{len(live._plugin_registry.get_tool_declarations())} plugins; fullscreen/API/providers/MCP/Smart Home/study/Gemini fallback/Telegram call panels.",flush=True)


if __name__ == "__main__":
    main()
