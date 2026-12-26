"""Bounded Windows clipboard reads.

GetClipboardData can block on another application's delayed rendering while
holding the system clipboard open. A thread timeout cannot release that lock.
Read in a short-lived process which can be terminated, never on Qt's thread.
"""
from __future__ import annotations

import base64
import ctypes
import json
import logging
from pathlib import Path
import subprocess
import sys
import threading

_READ_LOCK = threading.Lock()
_LOG = logging.getLogger(__name__)


def sequence_number() -> int:
    if sys.platform != 'win32':
        return 0
    return int(ctypes.windll.user32.GetClipboardSequenceNumber())


def _request(mode: str, timeout: float = 1.0):
    if sys.platform != 'win32' or getattr(sys, 'frozen', False):
        return None
    if not _READ_LOCK.acquire(blocking=False):
        return None
    try:
        executable = Path(sys.executable)
        if executable.name.lower() == 'pythonw.exe':
            executable = executable.with_name('python.exe')
        result = subprocess.run(
            [str(executable), '-I', str(Path(__file__).resolve()), mode],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            _LOG.warning('Clipboard reader failed (exit %s)', result.returncode)
            return None
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        # subprocess.run kills and reaps its child before raising. Windows
        # releases the child's clipboard lock even when native code is stuck.
        _LOG.warning('Clipboard read timed out; reader terminated and lock released')
        return None
    except (OSError, ValueError):
        _LOG.warning('Clipboard reader unavailable', exc_info=True)
        return None
    finally:
        _READ_LOCK.release()


def read_text(timeout: float = 1.0) -> str:
    result = _request('--text', timeout)
    return result if isinstance(result, str) else ''


def snapshot(timeout: float = 1.0):
    """Supported byte/text formats, or None when busy; never clear on failure."""
    rows = _request('--snapshot', timeout)
    if not isinstance(rows, list):
        return None
    return [(fmt, base64.b64decode(data) if kind == 'bytes' else data)
            for fmt, kind, data in rows]


def _child(mode: str):
    import win32clipboard as cb
    try:
        cb.OpenClipboard()
    except Exception:
        return None
    try:
        if mode == '--text':
            if not cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT):
                return ''
            return cb.GetClipboardData(cb.CF_UNICODETEXT)[:20000]
        rows = []
        fmt = cb.EnumClipboardFormats(0)
        while fmt:
            try:
                data = cb.GetClipboardData(fmt)
                if isinstance(data, bytes):
                    rows.append([fmt, 'bytes', base64.b64encode(data).decode('ascii')])
                elif isinstance(data, str):
                    rows.append([fmt, 'text', data])
                else:
                    # A process-local handle cannot be restored by the parent.
                    return None
            except Exception:
                return None  # preserve clipboard by declining to overwrite it
            fmt = cb.EnumClipboardFormats(fmt)
        return rows
    finally:
        cb.CloseClipboard()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(_child(sys.argv[1]), ensure_ascii=True))
