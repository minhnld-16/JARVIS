import ast
import base64
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import clipboard_reader as reader


class ClipboardReaderTests(unittest.TestCase):
    def test_busy_clipboard_is_not_closed_by_non_owner(self):
        cb = Mock()
        cb.OpenClipboard.side_effect = RuntimeError('busy')
        with patch.dict(sys.modules, {'win32clipboard': cb}):
            self.assertIsNone(reader._child('--text'))
        cb.CloseClipboard.assert_not_called()

    def test_read_error_always_closes_clipboard(self):
        cb = Mock()
        cb.GetClipboardData.side_effect = RuntimeError('read failed')
        with patch.dict(sys.modules, {'win32clipboard': cb}):
            with self.assertRaises(RuntimeError):
                reader._child('--text')
        cb.CloseClipboard.assert_called_once()

    def test_timeout_releases_reader_gate(self):
        with patch.object(reader.sys, 'platform', 'win32'), patch.object(
                reader.subprocess, 'run', side_effect=subprocess.TimeoutExpired('reader', .1)):
            self.assertEqual(reader.read_text(.1), '')
        self.assertTrue(reader._READ_LOCK.acquire(blocking=False))
        reader._READ_LOCK.release()

    def test_snapshot_preserves_text_and_binary_formats(self):
        rows = [[13, 'text', 'Vietnamese: tiếng Việt'],
                [8, 'bytes', base64.b64encode(b'\x00\xff').decode('ascii')]]
        with patch.object(reader, '_request', return_value=rows):
            self.assertEqual(reader.snapshot(), [(13, 'Vietnamese: tiếng Việt'), (8, b'\x00\xff')])

    def test_failed_snapshot_cannot_clear_user_clipboard(self):
        from core import openpages
        with patch.object(reader, 'snapshot', return_value=None):
            with self.assertRaises(RuntimeError):
                openpages._clipboard_save()

    def test_simultaneous_reads_do_not_queue_up(self):
        reader._READ_LOCK.acquire()
        try:
            with patch.object(reader.sys, 'platform', 'win32'), patch.object(reader.subprocess, 'run') as run:
                self.assertEqual(reader.read_text(), '')
                run.assert_not_called()
        finally:
            reader._READ_LOCK.release()

    def test_gui_callback_does_not_wait_for_reader(self):
        # Exercise the actual window method without constructing the whole UI
        # or starting any of Jarvis's devices, plugins or network connections.
        path = Path(__file__).resolve().parents[1] / 'gui/window.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'MainWindow')
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '_on_clipboard_changed')
        ns = {'sys': types.SimpleNamespace(platform='win32'), 'threading': threading}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), 'exec'), ns)
        gate, started = threading.Event(), threading.Event()
        def slow_read():
            started.set()
            gate.wait(3)
            return 'old clipboard text'
        window = types.SimpleNamespace(_clipboard_read_busy=False, _clipboard_last_sequence=0,
                                       _clipboard_sig=Mock())
        with patch.object(reader, 'read_text', side_effect=slow_read), patch.object(
                reader, 'sequence_number', return_value=1) as sequence:
            try:
                start = time.monotonic()
                ns[fn.name](window)
                self.assertLess(time.monotonic() - start, .3)
                self.assertTrue(started.wait(1))
                self.assertTrue(window._clipboard_read_busy)
                # A newer copy must not be replaced by the stale read result.
                sequence.return_value = 2
            finally:
                gate.set()
                deadline = time.monotonic() + 2
                while window._clipboard_read_busy and time.monotonic() < deadline:
                    time.sleep(.01)
            window._clipboard_sig.emit.assert_not_called()
            self.assertFalse(window._clipboard_read_busy)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows clipboard lock')
    def test_stuck_native_reader_is_killed_and_os_lock_released(self):
        u = ctypes.windll.user32
        if not u.OpenClipboard(None):
            self.skipTest('Another application currently holds the clipboard')
        u.CloseClipboard()
        real_run = subprocess.run
        diagnostics = []
        # Open/close only: this probe never reads or changes user clipboard data.
        code = ('import ctypes,time; u=ctypes.windll.user32; '
                'ok=u.OpenClipboard(None); print("LOCKED" if ok else "BUSY",flush=True); '
                'time.sleep(30)')
        def stuck_process(command, **kwargs):
            try:
                return real_run([sys.executable, '-I', '-c', code], **kwargs)
            except subprocess.TimeoutExpired as exc:
                value = exc.stdout or b''
                diagnostics.append(value.encode() if isinstance(value, str) else value)
                raise
        with patch.object(reader.subprocess, 'run', side_effect=stuck_process):
            start = time.monotonic()
            self.assertEqual(reader.read_text(timeout=.6), '')
            self.assertLess(time.monotonic() - start, 3)
        self.assertTrue(diagnostics and b'LOCKED' in diagnostics[0])
        self.assertTrue(u.OpenClipboard(None), 'Timed-out child left the clipboard locked')
        u.CloseClipboard()


if __name__ == '__main__':
    unittest.main()
