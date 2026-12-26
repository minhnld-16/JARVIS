"""Dedicated Jarvis prompt channel. EOF cancels the task and releases input."""
import asyncio
import json
import os
import queue
import secrets
import threading

_replies = queue.Queue()
_started = False
_loop = _task = _switch = None
_stopped = threading.Event()


def _lines():
    # A blocking CRT read can deadlock the ONNX DLL loader on Windows.
    # Poll the parent's anonymous pipe and read only already available data.
    import ctypes
    import msvcrt
    import time
    from ctypes import wintypes
    peek = ctypes.WinDLL("kernel32").PeekNamedPipe
    handle = wintypes.HANDLE(msvcrt.get_osfhandle(0))
    available = wintypes.DWORD()
    buf = b""
    while peek(handle, None, 0, None, ctypes.byref(available), None):
        if not available.value:
            time.sleep(.05)
            continue
        chunk = os.read(0, min(available.value, 512))
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, _, buf = buf.partition(b"\n")
            yield line.strip()
        if len(buf) > 512:
            break


def _read():
    try:
        for line in _lines():
            if line == b"stop":
                break
            _replies.put(line.decode("ascii", "ignore"))
    finally:
        _stopped.set()
        _replies.put("")
        if _switch:
            _switch.trigger("Jarvis stop")
            if not _loop.is_closed():
                _loop.call_soon_threadsafe(_task.cancel)


def _start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_read, daemon=True).start()


def monitor(switch):
    global _switch, _loop, _task
    _loop, _task = asyncio.get_running_loop(), asyncio.current_task()
    _switch = switch
    _start()
    if _stopped.is_set():
        raise asyncio.CancelledError


def ask(prompt):
    _start()
    nonce = secrets.token_hex(12)
    from .typed_text import scrub
    live = prompt.startswith("Type 'live'")
    label = "Cho phép Drive điều khiển chuột và bàn phím ngay bây giờ?" if live else scrub(prompt)
    # Protocol messages are distinct from scrubbed human-readable logs.
    os.write(2, (os.environ["JARVIS_FF_CHANNEL"] + " JARVIS_ASK " + json.dumps([nonce, label]) + "\n").encode("ascii"))
    try:
        reply = _replies.get(timeout=58)
    except queue.Empty:
        return "no"
    if reply != nonce or _stopped.is_set():
        return "no"
    return "live" if live else "yes"



def drive_outcome(results, total, last):
    """Never report a task list as verified based only on the last task."""
    from .typed_text import scrub

    status, score = last.status, last.verified_p
    summary = scrub(last.summary or "")[:500]
    if total > 1:
        verified = [r for r in results if r.status == "done" and r.verified_p is not None and .8 <= r.verified_p <= 1]
        if len(verified) == total:
            score = min(r.verified_p for r in verified)
            summary = f"Đã hoàn thành {total} tác vụ."
        else:
            score = None
            if status not in ("asked", "stopped"):
                status = "unverified"
                summary = f"Đã xác minh {len(verified)}/{total} tác vụ."
    return dict(status=status, probability=score, summary=summary, turns=sum(r.turns for r in results))
