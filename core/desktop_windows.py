"""Windows observation and hit-testing. Runs on a tool worker, never on Qt."""
import ctypes
import io
import os
import json
import subprocess
import sys
from pathlib import Path
from ctypes import wintypes
import time

import win32gui
import win32process
from PIL import Image

from core.desktop import DesktopError
from vendor.freefall.src.freefall.act.mapping import Mapping
from vendor.freefall.src.freefall.capture.backends import MSSBackend
from vendor.freefall.src.freefall.capture.displays import pick_display
from vendor.freefall.src.freefall.capture.gate import diff_score, downscale, encode_jpeg, thumbnail
from vendor.freefall.src.freefall.types import DisplayGeometry, Frame


def named_window(task):
    """Resolve only an exact visible title actually contained in the request."""
    import re
    matches = []
    def visit(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd):
            title = win32gui.GetWindowText(hwnd).strip()
            if len(title) >= 3:
                for match in re.finditer(r"(?<!\w)" + re.escape(title) + r"(?!\w)", task, re.I):
                    matches.append((title, match.start(), match.end()))
    win32gui.EnumWindows(visit, None)
    # Ignore a shorter title only when wholly inside a longer title.
    full = [t for t, a, b in matches if not any(
        x <= a and b <= y and y-x > b-a for _, x, y in matches)]
    return full[0] if len(full) == 1 else ""


class Surface:
    def __init__(self, window, display):
        self.window = window
        self.focus = None
        if window:
            matches = []
            def visit(h, _):
                if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) == window:
                    matches.append(h)
            win32gui.EnumWindows(visit, None)
            if len(matches) != 1 or win32gui.IsIconic(matches[0]):
                raise DesktopError("cửa sổ không duy nhất hoặc đang thu nhỏ")
            self.hwnd = matches[0]
            self.pid = win32process.GetWindowThreadProcessId(self.hwnd)[1]
            self.label = f'cửa sổ “{window[:70]}”'
        else:
            self.display = pick_display(display)
            self.backend = MSSBackend()
            self.label = f"toàn màn hình {self.display.display_id}"

    def check_window(self):
        h = self.hwnd
        if (not win32gui.IsWindow(h) or win32gui.IsIconic(h) or win32gui.GetWindowText(h) != self.window
                or win32process.GetWindowThreadProcessId(h)[1] != self.pid):
            raise DesktopError("cửa sổ đã thay đổi")

    def grab(self):
        if not self.window:
            return self.backend.grab(self.display, 1280)
        import win32ui
        self.check_window()
        h = self.hwnd
        l,t,r,b = win32gui.GetWindowRect(h)
        w,height = r-l,b-t
        if not 0 < w*height <= 32000000:
            raise DesktopError("kích thước cửa sổ không hợp lệ")
        self.display = DisplayGeometry(h,l,t,w,height,1)
        dc = win32gui.GetWindowDC(h)
        src = win32ui.CreateDCFromHandle(dc)
        mem = src.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        try:
            bitmap.CreateCompatibleBitmap(src,w,height)
            mem.SelectObject(bitmap)
            if not ctypes.windll.user32.PrintWindow(wintypes.HWND(h),wintypes.HDC(mem.GetSafeHdc()),2):
                raise DesktopError("không chụp được cửa sổ")
            img = Image.frombytes("RGB",(w,height),bitmap.GetBitmapBits(True),"raw","BGRX")
            self.check_window()
            return downscale(img,1280)
        finally:
            mem.DeleteDC()
            src.DeleteDC()
            win32gui.ReleaseDC(h,dc)
            win32gui.DeleteObject(bitmap.GetHandle())

    def observe(self, clock):
        # Bounded settling, not a prediction of task success.
        previous = None
        for _ in range(5):
            time.sleep(.14)
            focus = win32gui.GetForegroundWindow()
            img = self.grab()
            thumb = thumbnail(img)
            if diff_score(previous,thumb) < 1 and focus == win32gui.GetForegroundWindow():
                break
            previous = thumb
        self.focus = focus
        return Frame(encode_jpeg(img,85), img.width,img.height,clock.now(),display=self.display)

    def fresh(self, frame, cmd, *, verified_control=False):
        if not self.window and win32gui.GetForegroundWindow() != self.focus:
            return False
        is_switcher = cmd.verb == "press" and tuple(cmd.args.get("keys", ())) in {
            ("option", "tab"), ("option", "shift", "tab"), ("cmd",), ("option", "escape")
        }
        if not self.window and cmd.verb in ("press", "type") and not is_switcher:
            if not self.focus or win32process.GetWindowThreadProcessId(self.focus)[1] == os.getpid():
                return False
        img = self.grab()
        if frame.display != self.display or img.size != (frame.width, frame.height):
            return False
        with Image.open(io.BytesIO(frame.jpeg)) as old:
            screen_diff = diff_score(thumbnail(old), thumbnail(img))
            # Playing video, animated backgrounds, or live waveforms change pixels continuously
            # even though the foreground window and target UIA control have not changed.
            max_screen_diff = 45 if (verified_control or cmd.verb == "press") else 18
            if screen_diff > max_screen_diff:
                return False
            if not verified_control:
                for x, y in (("x", "y"), ("x1", "y1"), ("x2", "y2")):
                    if x in cmd.args:
                        u, v = cmd.args[x], cmd.args[y]
                        box = (max(0, u - 22), max(0, v - 22), min(img.width, u + 23), min(img.height, v + 23))
                        if box[2] > box[0] and box[3] > box[1]:
                            if diff_score(thumbnail(old.crop(box)), thumbnail(img.crop(box))) > 16:
                                return False
        return bool(self.window) or win32gui.GetForegroundWindow() == self.focus

    def hints(self, frame):
        mapping = Mapping.for_frame(frame)
        try:
            controls = _accessibility({"visible": self.focus}, timeout=4.5)
        except (DesktopError, OSError, subprocess.TimeoutExpired, ValueError):
            # Optional hints. Vision and the pre-action safety checks still run.
            return []
        return [(role, name, *point) for role, name, x, y in controls
                if (point := mapping.to_shot(x, y)) is not None]

    def buttons(self, frame):
        self.check_window()
        mapping = Mapping.for_frame(frame)
        labels = _accessibility(dict(hwnd=self.hwnd, pid=self.pid, title=self.window, list=True))
        return [(name, point) for name, x, y in labels if (point := mapping.to_shot(x, y))]

    def _query(self, cmd, frame):
        if self.window:
            self.check_window()
            if cmd.verb != "click" or cmd.args["button"] != "left" or cmd.args["count"] != 1:
                raise DesktopError("chế độ nền chỉ hỗ trợ bấm nút bằng UI Automation")
        if cmd.verb in ("press", "type"):
            return {"focus": True}
        x, y = Mapping.for_frame(frame).to_global(cmd.args.get("x", cmd.args.get("x1")),
                                                 cmd.args.get("y", cmd.args.get("y1")))
        query = dict(x=round(x), y=round(y))
        if self.window:
            query.update(hwnd=self.hwnd, pid=self.pid, title=self.window)
        return query

    def target(self, cmd, frame):
        if self.window or cmd.verb in ("click", "double", "drag", "press", "type"):
            return _accessibility(self._query(cmd, frame))
        return ""

    def invoke(self, cmd, frame, target):
        query = self._query(cmd, frame)
        query["invoke"] = target
        _accessibility(query)


def _accessibility(query, timeout=5):
    # An unresponsive UIA provider or an STA in Qt must not hang the Live session.
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        exe = exe.with_name("python.exe")
    proc = subprocess.run(
        [str(exe), "-I", "-X", "utf8", str(Path(__file__).with_name("desktop_uia.py"))],
        input=json.dumps(query), capture_output=True, timeout=timeout, encoding="utf-8",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if proc.returncode:
        raise DesktopError("không đọc được giao diện Windows")
    data = json.loads(proc.stdout)
    if "error" in data:
        raise DesktopError(data["error"])
    return data["target"]
