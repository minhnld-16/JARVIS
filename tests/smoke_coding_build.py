"""Opt-in live CLI calls using synthetic requests and empty temporary projects."""
import asyncio
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from main import JarvisLive
from actions import dev_agent
from core.action_loader import discover_actions


async def run():
    live = JarvisLive.__new__(JarvisLive)
    live.ui = Mock(current_file=None)
    live._action_registry = discover_actions(ROOT / "actions", logger=lambda msg: None)
    for title, prefix, stack, command in [
        ("Claude Code", "Dùng Claude Code ", "Node.js", ["node", "main.js"]),
        ("Codex", "", "Python", [sys.executable, "main.py"]),
        ("Antigravity", "Sử dụng Antigravity để ", "Node.js", ["node", "main.js"]),
    ]:
        if sys.argv[1:] and title not in sys.argv[1:]:
            continue
        with tempfile.TemporaryDirectory() as tmp, patch.object(dev_agent, "PROJECTS_DIR", Path(tmp)):
            notices = []
            live.speak = notices.append
            request = live._local_coding_request(
                f"{prefix}xây dựng ứng dụng CLI bằng {stack} trong file {command[1]} "
                "cộng hai số nguyên từ tham số dòng lệnh, chỉ in kết quả. Chạy thử 3 + 4. "
                "Không cài thêm thư viện. Báo cáo ngắn.")
            await live._direct_coding(request)
            async with asyncio.timeout(360):
                while not notices:
                    await asyncio.sleep(.2)
            job = dev_agent._job_snapshot()
            print(title, job["status"], job["result"][:300], flush=True)
            assert job["model"] == title and job["pid"]
            if title == "Claude Code" and "chưa đăng nhập" in job["result"]:
                assert job["status"] == "failed"
                print("CLAUDE_LOGIN_REQUIRED")
                continue
            assert job["status"] == "reported"
            check = subprocess.run(command + ["19", "23"], cwd=job["path"], timeout=10,
                                   check=True, capture_output=True, text=True)
            assert check.stdout.strip() == "42", check
            print(title, "INDEPENDENT_TEST_OK")


if __name__ == "__main__":
    asyncio.run(run())
