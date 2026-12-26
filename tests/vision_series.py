"""Read-only UIA assertions around real, independent JARVIS Vision sessions."""
import argparse
import subprocess
import sys
import time


def sidebar():
    from pywinauto import Desktop
    import win32gui
    hwnd = win32gui.GetForegroundWindow()
    if win32gui.GetWindowText(hwnd) != "ChatGPT - Google Chrome":
        return None
    root = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
    names = {b.window_text() for b in root.descendants(control_type="Button") if b.is_visible()}
    if ("Ẩn thanh bên" in names) != ("Hiện thanh bên" in names):
        return "ẩn" if "Ẩn thanh bên" in names else "hiện"


def series():
    streak = {"ẩn": 0, "hiện": 0}
    for _ in range(12):
        action = sidebar()
        if not action:
            break
        goal = f"Điều khiển máy tính, {action} thanh bên của ChatGPT trong Chrome."
        result = subprocess.run([sys.executable, "tests/live_desktop.py", "--live", "--vision-only", goal])
        time.sleep(.6)
        after = sidebar()
        ok = result.returncode == 0 and after and action != after
        streak[action] = streak[action]+1 if ok else 0
        print(time.strftime("%T"), action, "next button", after, streak, flush=True)
        if min(streak.values()) >= 3:
            return True
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", required=True)
    parser.parse_args()
    sys.exit(0 if series() else 1)
