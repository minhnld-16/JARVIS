"""Jarvis-specific media adapter, active only in a verified desktop session."""
import asyncio
import json
import os
import secrets
import threading
from contextlib import aclosing, suppress

from ..audio.sources import mic_chunks
from . import routines


class Desktop:
    def __init__(self, session):
        self.session = session
        self.live = os.getenv("JARVIS_FF_LIVE")
        self.runner = None
        self.audio = bytearray()
        session.capabilities.update(("routines", "draw"))
        if plan := os.getenv("JARVIS_FF_PLAN"):
            session.routines = routines.catalog({"routines": [{"name": "jarvis", "plan": json.loads(plan)}]})
        # Do not involve a second vision provider without the user's selection.
        if self.live:
            session.cfg.grounder = session.cfg.provider

    async def draw(self, cmd, frame):
        from ..draw import base_verb
        verb = base_verb(cmd.verb)
        a = dict(cmd.args)
        if el := a.pop("element", None):
            x, y, w, h = [el[key] for key in ("x", "y", "w", "h")]
            cx, cy = x + w/2, y + h/2
            if verb in ("box", "highlight", "ellipse"):
                a.update(x=x, y=y, w=w, h=h)
            elif verb == "arrow":
                a.update(x1=max(0, cx-64), y1=max(0, cy-64), x2=cx, y2=cy)
            else:
                a.update(x=cx, y=cy, r=max(w, h)/2)
                if verb == "el_point":
                    verb = "point_at"
        if not frame:
            return False
        key = secrets.token_hex(12)
        job = asyncio.get_running_loop().create_future()
        self.session.pending[key] = job
        try:
            data = dict(key=key, verb=verb, args=a, width=frame.width, height=frame.height,
                        region=frame.meta.get("region"))
            print(os.getenv("JARVIS_FF_CHANNEL", ""), "JARVIS_DRAW", json.dumps(data), flush=True)
            return await asyncio.wait_for(job, 3)
        except TimeoutError:
            return False
        finally:
            self.session.pending.pop(key, None)

    def event(self, kind, data):
        if kind == "task.updated" and data.get("state") in ("done", "stopped"):
            result = {"state": data["state"], "notes": (data.get("notes") or [])[-1:]}
            print(os.getenv("JARVIS_FF_CHANNEL", ""), "JARVIS_OUTCOME", json.dumps(result), flush=True)
        if kind == "task.updated" and "routine" in data:
            print(os.getenv("JARVIS_FF_CHANNEL", ""), "JARVIS_PLAN", json.dumps(data["routine"]), flush=True)
        elif kind == "live.activity" and data.get("interrupted"):
            self.audio.clear()
        elif kind in ("say", "live.state", "live.transcript", "error", "ink.draw"):
            print(kind + " " + json.dumps(data, ensure_ascii=False), flush=True)

    def frame(self):
        if self.live and not self.runner and self.session.ring.newest():
            self.runner = asyncio.create_task(self.listen())

    async def listen(self):
        s = self.session
        try:
            import sounddevice as sd
            await s.live_start(self.live, speak=True)
            if not s.live:
                return

            def playback(out, frames, timing, status):
                need = frames * 2
                chunk = bytes(self.audio[:need])
                del self.audio[:need]
                out[:] = chunk.ljust(need, b"\0")

            with sd.RawOutputStream(channels=1, dtype="int16", samplerate=24000, callback=playback):
                async with aclosing(mic_chunks(24000)) as stream:
                    async for pcm, _ in stream:
                        if not s.live:
                            break
                        s.live.feed_audio(pcm)
        except Exception as exc:
            from ..redact import redact
            print("Live: " + redact(str(exc)), flush=True)
        finally:
            if not s.ws.close_code:
                await s.ws.close()

    async def close(self):
        if self.runner:
            self.runner.cancel()
            with suppress(asyncio.CancelledError):
                await self.runner


def watch_parent(hub):
    from ..jarvis_prompt import _lines
    loop = asyncio.get_running_loop()
    stopped = asyncio.Event()

    def ack(line):
        for session in tuple(hub.sessions):
            if session.desktop:
                session.resolve(line, True)

    def read():
        try:
            for line in _lines():
                if len(line) == 24:
                    loop.call_soon_threadsafe(ack, line.decode("ascii", "ignore"))
        finally:
            if not loop.is_closed():
                loop.call_soon_threadsafe(stopped.set)

    threading.Thread(target=read, daemon=True).start()
    return stopped
