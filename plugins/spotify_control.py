"""Spotify Desktop controls shared by voice and authenticated Telegram commands."""
from __future__ import annotations

import json
import logging
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import unicodedata

_LOG = logging.getLogger(__name__)
_DESKTOP_TIMEOUT = 24.0


def _norm(text):
    return unicodedata.normalize("NFC", str(text)).strip().casefold()


def _execute_unlocked(parameters: dict) -> str:
    """Isolate UI Automation: kill/reap only our helper on timeout or ESC."""
    if sys.platform != "win32":
        return "Điều khiển Spotify Desktop hiện hỗ trợ Windows."
    p = dict(parameters or {})
    action = str(p.get("action") or "current").lower()
    if action == "authorize":
        return "Spotify Desktop không cần Client ID và sẽ tự mở khi có lệnh nhạc; chỉ cần đăng nhập tài khoản một lần."
    if action not in {"play", "search", "playlist", "next", "previous", "pause", "resume", "current"}:
        return "Lệnh Spotify không hợp lệ."
    p["action"] = action
    if action in {"play", "search"} and not str(p.get("song") or "").strip():
        return "Bạn muốn tìm hoặc phát bài nào?"
    if action == "playlist" and not str(p.get("playlist") or "").strip():
        return "Bạn muốn phát playlist nào?"
    if getattr(sys, "frozen", False):
        return "Bản đóng gói này chưa hỗ trợ helper Spotify Desktop; hãy chạy bản Python của Jarvis."
    executable = Path(sys.executable)
    if executable.name.lower() == "pythonw.exe":
        executable = executable.with_name("python.exe")
    timeout = _DESKTOP_TIMEOUT * (3 if p.get("playlist") else 1)
    process = None
    try:
        from core.tool_runtime import checkpoint
        checkpoint()
        process = subprocess.Popen(
            [str(executable), "-I", str(Path(__file__).with_name("_spotify_desktop.py"))],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        p["_timeout_s"] = max(1, timeout - 4)
        payload = json.dumps(p, ensure_ascii=False)
        deadline = time.monotonic() + timeout
        while True:
            checkpoint()
            if time.monotonic() >= deadline:
                raise TimeoutError("Spotify Desktop hết thời gian chờ; helper đã dừng. Chưa xác nhận kết quả thao tác; không tự thử lại.")
            try:
                stdout, stderr = process.communicate(input=payload, timeout=.1)
                break
            except subprocess.TimeoutExpired:
                payload = None  # communicate resumes reading; never resend a command
        if stderr.strip():
            _LOG.warning("Spotify Desktop helper: %s", stderr.strip()[-2000:])
        if process.returncode:
            return "Spotify Desktop gặp lỗi; chưa xác nhận thao tác hoàn tất."
        result = json.loads(stdout)
        if not isinstance(result, dict) or not isinstance(result.get("message"), str):
            raise ValueError("Invalid helper response")
        return result["message"]
    except (RuntimeError, TimeoutError) as exc:
        return str(exc)
    except Exception:
        _LOG.exception("Spotify Desktop helper failed")
        return "Không điều khiển được Spotify Desktop; chưa xác nhận thao tác hoàn tất."
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            stdout, stderr = process.communicate()
            if stderr.strip():
                _LOG.debug("Spotify helper cleanup: %s", stderr.strip()[-2000:])


_request_lock = threading.Lock()
_last_result = "Spotify chưa có kết quả trước đó."


def execute_sync(parameters):
    """Used by Telegram's existing background sender; never blocks its poll loop."""
    global _last_result
    if not _request_lock.acquire(blocking=False):
        return "Spotify đang xử lý lệnh trước; chưa chạy thêm lệnh."
    try:
        _last_result = _execute_unlocked(parameters)
        return _last_result
    except Exception:
        _LOG.exception("Spotify Desktop command failed")
        _last_result = "Spotify Desktop gặp lỗi; chưa xác nhận thao tác hoàn tất."
        return _last_result
    finally:
        _request_lock.release()


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Return within two seconds; publish slower desktop results through the player."""
    global _last_result
    try:
        p = dict(parameters or {})
    except (TypeError, ValueError):
        return "Tham số lệnh Spotify không hợp lệ."
    if p.get("action") == "authorize":
        return "Spotify dùng ứng dụng Desktop đang đăng nhập; không cần Client ID hay kết nối API."
    if p.get("action") == "status":
        return _last_result
    from core.tool_runtime import start_background
    finished = threading.Event()
    outcome_lock = threading.Lock()
    outcome = {"pending": False, "result": "Spotify chưa xác nhận kết quả."}

    def work():
        outcome["result"] = execute_sync(p)

    def report():
        with outcome_lock:
            pending = outcome["pending"]
            finished.set()
        if pending and player is not None:
            player.show_content("Spotify", outcome["result"])
            player.write_log(outcome["result"])
            say = getattr(player, "request_say", None)
            if callable(say):
                say(outcome["result"])

    if not start_background("spotify_request", work, on_finish=report, blocks_watchdog=True):
        return "Spotify đang xử lý lệnh trước hoặc worker đang bận; chưa chạy thêm lệnh."
    finished.wait(2)
    with outcome_lock:
        if finished.is_set():
            return outcome["result"]
        outcome["pending"] = True
    return "Spotify đang xử lý; kết quả sẽ hiện khi xong. Có thể hỏi trạng thái Spotify để lấy kết quả."


def parse_command(text):
    """Telegram shortcut accepts the same Vietnamese phrases as voice."""
    text = str(text).strip().rstrip(".?!")
    text = re.sub(r"^jarvis[, :]*", "", text, flags=re.I).strip()
    text = re.sub(r"^mở bài\b", "phát bài", text, flags=re.I)
    text = re.sub(r"\s+của ca sĩ\s+", " của ", text, flags=re.I)
    text = re.sub(r"\s+trên spotify$", "", text, flags=re.I).strip()
    commands = {"chuyển bài": "next", "bài trước": "previous", "tạm dừng nhạc": "pause",
                "tiếp tục nhạc": "resume", "đang phát bài gì": "current", "kết nối spotify": "authorize",
                "next": "next", "previous": "previous", "pause": "pause", "resume": "resume", "current": "current", "status": "status", "trạng thái spotify": "status"}
    if _norm(text) in commands:
        return {"action": commands[_norm(text)]}
    m = re.fullmatch(r'(phát|tìm) bài\s+["“](.+?)["”](?:\s+của\s+["“](.+?)["”])?(?:\s+trong playlist\s+["“](.+?)["”])?', text, re.I)
    if m:
        return {"action": "search" if m[1].casefold() == "tìm" else "play", "song": m[2],
                "artist": m[3] or "", "playlist": m[4] or ""}
    m = re.fullmatch(r'phát playlist\s+(.+)', text, re.I)
    if m:
        return {"action": "playlist", "playlist": m[1].strip('"“”')}
    m = re.fullmatch(r'(phát|tìm)?\s*bài\s+(.+?)(?:\s+của\s+(.+?))?(?:\s+trong playlist\s+(.+))?', text, re.I)
    if m:
        return {"action": "search" if (m[1] or "").casefold() == "tìm" else "play",
                "song": m[2].strip(), "artist": (m[3] or "").strip(), "playlist": (m[4] or "").strip()}
    raise ValueError('Dùng /spotify phát bài "tên bài" của "ca sĩ", /spotify phát playlist "tên", hoặc /spotify next|previous|pause|resume|current.')


PLUGIN = {
    "name": "spotify_control", "tier": "core",
    "brief": "Spotify: play/search song by artist, play playlist or song in playlist, next/previous/pause/resume/current.",
    "description": "Control the logged-in Windows Spotify DESKTOP app directly for voice AND Telegram requests. No Client ID, OAuth or Web API. song must contain only the song title, without command words like bài, bài hát, phát bài. Use song and artist for named tracks; playlist for the name as spoken or a URL. Resolve approximate names from the saved library; iu/yêu and emm/em are equivalent. Ask only if several matches are ambiguous. "
        "Use play for mở bài, phát bài or requests to search and play. Use search only for finding without playback. playlist plays the whole playlist, including 'iu đời iu cả emm <3'. "
        "play with song and playlist scrolls the full playlist to find that song, then starts it in playlist context so following tracks remain queued. Never use the small playlist search filter for playback. next='chuyển bài', previous='bài trước', "
        "pause='tạm dừng nhạc', resume='tiếp tục nhạc', current='đang phát bài gì?'. status returns the last completed request result. If a command is still pending, wait or use status rather than resubmitting it. Report a failed command once; retry playback only after a new user request. authorize explains that no API setup is needed. Automatically opens or restores Spotify Desktop, waits until ready, then performs the command. User must be signed in; never ask them to open Spotify manually.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["authorize", "play", "search", "playlist", "next", "previous", "pause", "resume", "current", "status"]},
        "song": {"type": "STRING"}, "artist": {"type": "STRING"}, "playlist": {"type": "STRING"}}, "required": ["action"]}}
