"""Opt-in live Windows tests. Sends real local JARVIS input, never submits a draft.

Run python tests/live_desktop.py --live "Mở ..." on an unlocked test desktop.
"""
import argparse
import asyncio
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import desktop
from core.desktop_routines import match_request


class Reporter:
    def write_log(self, text):
        print(text, flush=True)

    def desktop_event(self, data):
        print("event", data["event"], flush=True)


def audit(run, previous, command, result):
    import json
    from datetime import datetime
    status, image = result
    record = dict(time=datetime.now().isoformat(timespec="seconds"), route=run.route,
                  before=previous, command=command, after=run.token,
                  status=image[2].split(" Frame ")[0] if image else status,
                  buttons=[name[:45] for name,_ in getattr(run,"buttons",[])] if image else [],
                  controls=[(idx, role, label[:45]) for idx,(role,label,*_) in run.controls.items()
                            if role.startswith(("Edit","Button"))] if image else [])
    with Path("cache/vision-steps.jsonl").open("a",encoding="utf-8") as f:
        print(json.dumps(record,ensure_ascii=False),file=f)
    print("STEP",command[:70],record["status"][:75], flush=True)


async def live_session(request, vision=False):
    """The real text entry path and Live model. No test input driver or injected actions."""
    from types import SimpleNamespace
    from main import JarvisLive, types
    from core import gemini

    live = JarvisLive.__new__(JarvisLive)
    live.ui = Reporter()
    live.ui.muted = True
    live._presence = SimpleNamespace(note_activity=lambda source: None)
    live._plugin_registry = live._action_registry = SimpleNamespace(has=lambda name: False)
    live.desktop = desktop.Desktop(live.ui, vision_only=vision, audit=audit)
    live._pending_vision = live._engine_caps = None
    live._wake_enabled = live._enhanced_live = live._vision_cam_active = live._phone_active = False
    live._loop = asyncio.get_running_loop()
    live._typed_pending = ""
    tool = {k:v for k,v in desktop.TOOL.items() if k not in ("brief", "tier")}
    config = types.LiveConnectConfig(response_modalities=["AUDIO"], output_audio_transcription={},
        system_instruction="You are JARVIS.\\n" + desktop.GUIDANCE,
        tools=[{"function_declarations":[tool]}])
    try:
        async with live._open_session(gemini.live_model(), config) as session:
            live.session = session
            await asyncio.to_thread(live._local_desktop_input, request)
            while live.desktop.pending or (live.desktop.active and live.desktop.active.busy.locked()):
                await asyncio.sleep(.1)
            op = live.desktop.active
            if not op or (not vision and not op.completed):
                print("FAIL: no verified result")
                return False
            print("WINDOW", op.completed, flush=True)
            for _ in range(41):
                async for response in session.receive():
                    if not response.tool_call:
                        continue
                    calls = response.tool_call.function_calls
                    if not all(fc.name == "operate_screen" for fc in calls):
                        raise RuntimeError("Unexpected tool")
                    await live._run_tool_calls(calls, session)
                    if not live.desktop.active:
                        finished = any(fc.args.get("command") == "finish" and fc.args.get("frame") == op.token
                                       for fc in calls)
                        print(("VISION FINISHED - CHECK STATE" if vision else "PASS LIVE") if finished else "FAIL LIVE", op.completed)
                        return finished
            return False
    finally:
        live.desktop.stop()


async def run(request, with_model=False, vision=False):
    from core.presence import _win_idle
    task = None if vision else match_request(request)
    if not task and not vision:
        raise ValueError("Lệnh nằm ngoài nhóm bài thử")
    print("VISION ONLY" if vision else f"TEST {task.app} {task.site}", flush=True)
    session = object()
    control = desktop.Desktop(Reporter())
    deadline = time.monotonic()+120
    while not request.startswith("Trong nền,") and (_win_idle() or 0)<6:
        if time.monotonic()>deadline:
            raise RuntimeError("Máy đang có người thao tác")
        await asyncio.sleep(.5)
    if with_model or vision:
        return await asyncio.wait_for(live_session(request, vision), 180)
    control.arm(request, session)
    try:
        result, image = await control.call({"command":"observe"}, session)
        if not image or not control.active or not control.active.completed:
            print("FAIL", result, flush=True)
            return False
        print("PASS", control.active.completed, len(image[0]), flush=True)
        await control.call({"command":"finish", "frame":control.active.token},session)
        return True
    finally:
        control.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--session", action="store_true", help="Send the result image to the configured JARVIS Live session")
    parser.add_argument("--vision-only", action="store_true", help="No routines, record observed controls and model actions")
    parser.add_argument("requests", nargs="+")
    args = parser.parse_args()
    ok = True
    for request in args.requests:
        if not asyncio.run(run(request, args.session, args.vision_only)):
            ok = False
            break
    sys.exit(0 if ok else 1)
