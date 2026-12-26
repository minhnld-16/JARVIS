"""Opt-in real CLI smoke test. Sends only synthetic projects to coding tools."""
import asyncio
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from main import JarvisLive
from core.action_loader import discover_actions
from actions import dev_agent


async def run():
    live = JarvisLive.__new__(JarvisLive)
    live.ui = Mock(muted=False)
    live._presence = Mock()
    live._interrupted = live._vision_close_pending = False
    live._dashboard = live._turn_done_event = live._pending_vision = None
    live._session_log = []
    live._typed_pending = ""
    live._remember_exchange = Mock()
    live._action_registry = discover_actions(ROOT / "actions", logger=lambda msg: None)
    live._plugin_registry = NS(get_tool_declarations=lambda: [], scheduling=lambda name: None)
    live._engine_caps = live._resume_handle = None
    live._enhanced_live = live._tuned_live = False
    assert "Default to Codex" in live._build_config().system_instruction
    queue = asyncio.Queue()
    replies, notices = [], []
    live.speak = notices.append

    async def receive():
        while True:
            yield await queue.get()

    async def reply(function_responses):
        replies.extend(r.response["result"] for r in function_responses)

    live.session = NS(receive=receive, send_tool_response=reply)
    task = asyncio.create_task(live._receive_audio())
    try:
        for name, prefix in [("Claude Code", "Dùng Claude Code "), ("Codex", ""),
                             ("Antigravity", "Dùng Anti Gravity ")]:
            with tempfile.TemporaryDirectory() as path:
                live.ui.current_file = path
                folder = Path(path)
                (folder / "calc.py").write_text("def add(a,b): return a-b\n")
                (folder / "check.py").write_text("from calc import add\nassert add(1,2)==3\n")
                desc = "Sửa hàm add trong calc.py rồi chạy python check.py"
                sc = NS(input_transcription=NS(text=prefix+desc, finished=True),
                        output_transcription=None, turn_complete=False)
                queue.put_nowait(NS(server_content=sc, data=None, tool_call=None))
                fc = NS(name="dev_agent", id="code", args={"description": desc, "mode": "improve"})
                queue.put_nowait(NS(server_content=None, data=None, tool_call=NS(function_calls=[fc])))
                queue.put_nowait(NS(data=None, tool_call=None, server_content=NS(
                    input_transcription=None, output_transcription=None, turn_complete=True)))
                async with asyncio.timeout(300):
                    while not notices or not replies:
                        if task.done():
                            task.result()
                        if replies:
                            assert "[STARTED]" in replies[0], replies
                        await asyncio.sleep(.1)
                assert name in replies.pop() and name in notices.pop()
                job = dev_agent._job_snapshot()
                assert job["model"] == name
                print(name, job["status"], job["result"][:350], flush=True)
                if name == "Claude Code" and "chưa đăng nhập" in job["result"]:
                    assert job["status"] == "failed"
                    continue
                assert job["status"] in ("reported", "done")
                subprocess.run([sys.executable, "check.py"], cwd=path, check=True)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(run())
