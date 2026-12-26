"""Manual, headless desktop check: python tests/smoke_mark60_ui.py."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["QT_QPA_PLATFORM"] = "offscreen"


def main():
    from ui import JarvisUI
    from gui.look import LOOK
    from memory.config_manager import HUD_STYLES
    from core import action_loader, plugin_loader
    from gui import screen_lens, netradar
    errors = []
    def capture(*args):
        errors.append(args[1])
        sys.__excepthook__(*args)
    sys.excepthook = capture
    LOOK.update(boot=True, cinematic=True, air_pro=True)
    ui = JarvisUI("face.png", defer=True)
    win = ui._win
    win.resize(1366, 768)
    assert win._gesture_card is not None
    assert win._intro is not None
    win._intro.voice_hook = None
    win._intro.start()
    for t in [0.3, 2.5, 4.9, 5.6]:
        win._intro.t0 = time.monotonic() - t
        win._intro.grab()
        win._intro.tick()
    assert win.intro_done.is_set()
    assert not win.grab().isNull()
    win._open_appearance()
    assert set(win._appearance_overlay._centre._btns) == set(HUD_STYLES)
    for name in HUD_STYLES:
        win.hud.hud_style = name
        win.hud._step()
        assert not win.hud.grab().isNull()
    print(len(HUD_STYLES), "HUD styles rendered")
    with TemporaryDirectory() as td, patch("core.user_paths.get_user_data_dir", return_value=Path(td)), \
         patch("core.mcp_host._config_path", return_value=Path(td)/"mcp.json"), \
         patch("core.plugin_loader.get_plugin_enabled", return_value=True), \
         patch.object(netradar, "scan", return_value=[]), \
         ThreadPoolExecutor(max_workers=1) as worker:
        win._open_mcp_host()
        assert not win._mcp_host_overlay.grab().isNull()
        actions = action_loader.discover_actions(Path("actions"), logger=lambda s: None)
        assert actions.has("mcp_hub") and actions.has("audit_status")
        plugins = plugin_loader.discover_plugins(Path("plugins"), actions.names(), logger=lambda s: None)
        for name in ("live_web_builder", "paper_trading", "power_profile", "pw_controller",
                     "study_protocol", "usage_report", "yara_scanner"):
            assert plugins.has(name), name
        for name in ("screen_lens", "netradar", "obsidian_brain"):
            for action in (["start", "stop"] if name == "screen_lens" else ["open", "close"]):
                future = worker.submit(plugins.run, name, {"action": action}, ui)
                deadline = time.monotonic() + 6
                while not future.done() and time.monotonic() < deadline:
                    ui._app.processEvents()
                    time.sleep(.01)
                result = future.result(timeout=1)
                print(name, result)
                assert not any(word in result.lower() for word in ("error", "unavailable", "failed", "timeout"))
                if action == "start":
                    panel = screen_lens._L.panel
                    panel.show_answer("Question", "Answer", [], None, screen_lens._L.geom)
                    panel.grab()
                    panel.show_quiz({"title":"Test","questions":[{"q":"Test?", "options":["A","B","C","D"],"answer":0}]}, None, screen_lens._L.geom)
                    panel.grab()
    assert not errors, errors


if __name__ == "__main__":
    main()
