"""Offline tests for the Windows Qt bridge. Never open an audio device."""
import asyncio
from contextlib import nullcontext
import json
from unittest.mock import AsyncMock

from freefall.config import Config
from freefall.server import jarvis
from freefall.server.session import Session
from freefall.types import Frame


def test_desktop_live_audio_and_cleanup(monkeypatch, tmp_path):
    import sounddevice

    async def run():
        cfg = Config(provider="fake:demo", decider="local", stt="off", data_dir=str(tmp_path))
        ws = AsyncMock()
        ws.close_code = None
        s = Session(cfg, ws)
        s.owner = True
        monkeypatch.setenv("JARVIS_FREEFALL_PROMPT", "1")
        monkeypatch.setenv("JARVIS_FF_LIVE", "fake:fixture")
        await s.create({"mode": "dry-run", "platform": "windows"})
        assert s.desktop and not s.desktop.runner
        received = []

        async def mic(rate):
            assert rate == 24000 and s.live
            for _ in range(3):
                yield bytes(960), rate
                await asyncio.sleep(.03)
            received.append(s.live.metrics.audio_s)
            await s.emit_media(3, b"ab")
            out = bytearray(4)
            outputs[0](out, 2, None, None)
            assert out == b"ab\0\0"
            received.append("played")

        outputs = []
        def speaker(**kwargs):
            outputs.append(kwargs["callback"])
            return nullcontext()

        monkeypatch.setattr(jarvis, "mic_chunks", mic)
        monkeypatch.setattr(sounddevice, "RawOutputStream", speaker)
        s.ring.push(Frame(b"fixture", 50, 50, s.clock.now()))
        try:
            s.desktop.frame()
            await asyncio.wait_for(s.desktop.runner, 6)
            assert received[0] > 0 and received[1] == "played"
            ws.close.assert_awaited()
        finally:
            await s.close()

    asyncio.run(run())


def test_routine_only_loads_for_verified_session(monkeypatch, tmp_path):
    async def run():
        plan = dict(target="notepad", request="Press save", steps=[
            dict(action="press", role="button", label="Save")])
        monkeypatch.setenv("JARVIS_FREEFALL_PROMPT", "1")
        monkeypatch.setenv("JARVIS_FF_PLAN", json.dumps(plan))
        for owner in [False, True]:
            s = Session(Config(provider="fake:demo", decider="local", data_dir=str(tmp_path)), AsyncMock())
            s.owner = owner
            try:
                await s.create({"mode":"dry-run","platform":"windows","target_app":"notepad"})
                assert bool(s.desktop) == owner
                assert ("jarvis" in s.routines) == owner
            finally:
                await s.close()
    asyncio.run(run())
