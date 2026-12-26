"""Mount the imported Radio/IPTV panels from workers; no streams or network."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import sys
import tempfile
import threading
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from memory import config_manager


def main():
    with patch.object(config_manager, "load_api_keys", return_value={}), \
         patch.object(config_manager, "get_plugin_config", return_value={}):
        from ui import JarvisUI
        from plugins import radio, stream
        from gui import media_radio, media_stream
        ui = JarvisUI(str(ROOT / "face.png"), defer=True, fullscreen=True)
        # Windows offscreen platform has no system font discovery.
        from PyQt6.QtGui import QFontDatabase
        for font in ("segoeui.ttf", "consola.ttf", "bahnschrift.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / font))
        ui._app.processEvents()
        original_start = threading.Thread.start

        def command(plugin, action):
            replies = []
            worker = threading.Thread(target=lambda: replies.append(plugin.run({"action": action}, ui)))
            with patch("threading.Thread.start", return_value=None), \
                 patch("urllib.request.urlopen", side_effect=RuntimeError("offline smoke")):
                original_start(worker)
                deadline = time.monotonic() + 5
                while worker.is_alive() and time.monotonic() < deadline:
                    ui._app.processEvents()
                    time.sleep(.005)
                worker.join(.1)
            assert not worker.is_alive(), action
            assert replies and "couldn't" not in replies[0].lower(), replies
            return replies[0]

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(media_radio, "FAVS_FILE", Path(directory) / "radio.json"):
                command(radio, "open")
                assert media_radio._PANEL is not None
                assert media_radio._PANEL.thread() == ui._app.thread()
                assert not media_radio._PANEL.isHidden()
                media_radio._PANEL.grab().save(str(ROOT / "logs" / "radio-panel-smoke.png"))
                command(stream, "open")
                assert media_stream._PANEL is not None
                assert media_stream._PANEL.thread() == ui._app.thread()
                assert not media_stream._PANEL.isHidden()
                assert media_radio._PANEL.isHidden(), "competing radio must close"
                media_stream._PANEL.grab().save(str(ROOT / "logs" / "stream-panel-smoke.png"))
                command(stream, "close")
                assert media_stream._PANEL.isHidden()
                assert not ui._win._muted, "closing media must restore the microphone"
                with patch("threading.Thread.start", return_value=None):
                    ui._win._open_media("radio")
                assert not media_radio._PANEL.isHidden()
                command(radio, "close")
        ui._win.close()
        ui._app.processEvents()
        print("EXTRA_PANELS_SMOKE_OK: worker -> Qt signal; Radio/IPTV mount, switch, close and mic restore.")


if __name__ == "__main__":
    main()
