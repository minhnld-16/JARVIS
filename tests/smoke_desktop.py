"""Exercise desktop registration, local input, HUD and Live image transfer offline."""
import asyncio
import os
from unittest.mock import AsyncMock
from types import SimpleNamespace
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
        from core import desktop, local_turn
        from vendor.freefall.src.freefall.types import DisplayGeometry, Frame

        def declarations():
            return [d.name for t in live._build_config().tools for d in t.function_declarations]

        names = declarations()
        assert names.count("operate_screen") == 1 and "desktop_control" in names
        assert "freefall" not in names and "screen_agent" not in names
        assert not live._plugin_registry.has("operate_screen")
        live._engine_caps = {"vision": False, "tools": True}
        assert "operate_screen" not in declarations()
        live._engine_caps = None

        async def check():
            session = live.session = SimpleNamespace(send_tool_response=AsyncMock(),
                                                      send_client_content=AsyncMock())
            live._loop = asyncio.get_running_loop()
            live._wake_enabled = False
            live._phone_active = False
            with patch.object(live, "_on_text_command") as send:
                ui._win._input.setText("Bấm nút phát trên màn hình")
                ui._win._send()
                for _ in range(100):
                    if send.called:
                        break
                    await asyncio.sleep(.01)
                send.assert_called_once()
                assert live.desktop.pending[0] is session
            live.desktop.stop()

            def call(command):
                args = {"command":command}
                if live.desktop.active:
                    args["frame"] = live.desktop.active.token
                return SimpleNamespace(id="test", name="operate_screen", args=args)

            async def invoke(command):
                await live._run_tool_calls([call(command)], session)
                ui._app.processEvents()

            with patch("core.desktop_routines.match_request", return_value=None), \
                 patch.object(desktop.Operation, "ask"), patch("core.desktop_windows.Surface") as surface, \
                 patch("vendor.freefall.src.freefall.act.interrupt.UserInputMonitor") as monitor, \
                 patch("vendor.freefall.src.freefall.act.windows.WindowsBackend") as backend:
                monitor.return_value.start.return_value.error = None
                surface.return_value.hints.return_value = []
                surface.return_value.observe.return_value = Frame(
                    b"image", 200, 100, 1, display=DisplayGeometry(1,0,0,200,100,1))
                turn = local_turn.VoiceTurn()
                turn.update("Khoanh nút 7 trên màn hình", finished=True)
                token = local_turn.current.set(turn)
                try:
                    await invoke("observe")
                finally:
                    local_turn.current.reset(token)
                assert turn.claimed and ui._win._desktop_stop.isVisible()
                assert session.send_client_content.await_count == 1
                parts = session.send_client_content.call_args.kwargs["turns"]["parts"]
                assert live.desktop.active.token in parts[1]["text"] and "inline_data" in parts[0]
                await live._run_tool_calls([call("press 9"), call("press 1")], session)
                assert session.send_client_content.await_count == 1
                await invoke("circle 50 30 12")
                assert ui._win._desktop_ink.items and session.send_client_content.await_count == 2
                ui._win._desktop_stop.click()
                ui._app.processEvents()
                assert live.desktop.active is None and not ui._win._desktop_stop.isVisible()
                await invoke("observe")
                assert session.send_client_content.await_count == 2
                # Wrong suggested launcher must not run, nor should arbitrary
                # voice fragments open a screen-sharing session.
                launch = SimpleNamespace(id="launch", name="open_app",
                                         args={"app_name": "Antigravity IDE"})
                with patch.object(live._action_registry, "run") as registry:
                    for phrase, count in [("game màu trắng á", 2), ("Mở ứng dụng Antigravity", 3)]:
                        request = local_turn.VoiceTurn()
                        request.update(phrase, finished=True)
                        token = local_turn.current.set(request)
                        try:
                            await live._run_tool_calls([launch], session)
                        finally:
                            local_turn.current.reset(token)
                        assert session.send_client_content.await_count == count
                    registry.assert_not_called()
                    assert live.desktop.active.task == "Mở ứng dụng Antigravity"
                    live.desktop.stop()
                    ui._app.processEvents()
                    live._local_desktop_input("Mở ChatGPT trên Google và tự điền prompt vào ô chat")
                    for _ in range(200):
                        if session.send_client_content.await_count >= 4:
                            break
                        await asyncio.sleep(.01)
                    assert session.send_client_content.await_count == 4
                    parts = session.send_client_content.call_args.kwargs["turns"]["parts"]
                    assert "Mở ChatGPT" in parts[-1]["text"]
                    assert live.desktop.pending and live.desktop.pending[0] is session
                    registry.assert_not_called()
                    live.desktop.stop()
                backend.return_value.post.assert_not_called()
                assert not any(name.endswith("freefall.brain") for name in sys.modules)
        try:
            asyncio.run(check())
        finally:
            live.desktop.stop()
            ui._win.close()
            ui._app.processEvents()
        print("DESKTOP_SMOKE_OK")


if __name__ == "__main__":
    main()
