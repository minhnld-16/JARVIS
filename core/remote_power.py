"""Local Windows shutdown/restart; callers must obtain human confirmation first."""
from __future__ import annotations

import platform
import subprocess


def supported() -> bool:
    return platform.system() == "Windows"


def _schedule(restart: bool, seconds: int) -> None:
    if not supported():
        raise RuntimeError("Telegram shutdown/restart currently supports Windows only.")
    delay = max(30, min(int(seconds), 600))
    done = subprocess.run(
        ["shutdown.exe", "/r" if restart else "/s", "/t", str(delay)],
        capture_output=True, text=True, errors="replace", timeout=10,
        creationflags=0x08000000)
    if done.returncode:
        detail = (done.stderr or done.stdout or "no details").strip()
        raise RuntimeError(f"Windows refused the power command ({done.returncode}): {detail[:300]}")


def shutdown(seconds: int = 30) -> None:
    _schedule(False, seconds)


def restart(seconds: int = 30) -> None:
    _schedule(True, seconds)
