"""
Study Mode safety lock: while Study Mode is on, the physical webcam is OFF-LIMITS.
The desktop screen (screen capture / OCR) stays allowed - that is how JARVIS
reads question papers and PDF books.

Pure-Python and Qt-free so main.py, ui.py, plugins and actions can all import it.
The lock is set synchronously by whoever turns Study Mode on, so there is no
window between "mode on" and "camera refused".

Any code that opens the webcam should call require_camera() first:

    from core import study_guard
    study_guard.require_camera()        # raises CameraLocked in Study Mode
"""
from __future__ import annotations

import threading

_lock = threading.Lock()
_active = False

CAMERA_REFUSAL = (
    "[STUDY_MODE_LOCK] The webcam is locked while Study Mode is on; it was not "
    "touched. Do not retry. Tell the user in one short sentence that the camera "
    "stays off in Study Mode and they can leave Study Mode first if they want it. "
    "The desktop screen can still be read: screen_process with angle='screen'."
)


class CameraLocked(RuntimeError):
    """Raised when something tries to open the webcam during Study Mode."""


def set_study_active(on: bool) -> None:
    global _active
    with _lock:
        _active = bool(on)


def study_active() -> bool:
    with _lock:
        return _active


def camera_locked() -> bool:
    return study_active()


def require_camera() -> None:
    if camera_locked():
        raise CameraLocked("webcam is locked while Study Mode is on")


class FocusTimer:
    """Camera-free focus timer. Never invents attention or health scores."""
    def __init__(self):
        self._lock = threading.RLock()
        self._running = False
        self._paused = False
        self._elapsed = 0.0
        self._at = 0.0
        self._duration = 0.0
        self._subject = ""
        self._timer = None

    def _seconds(self):
        import time
        return self._elapsed + (time.monotonic()-self._at if self._running and not self._paused else 0)

    def start_session(self, duration_minutes=25, subject="Focus", timer_only=True,
                      play_lofi=False, speak_cb=None):
        import time
        with self._lock:
            if self._running:
                return {"success":False,"message":"A focus session is already running."}
            if not timer_only:
                return {"success":False,"no_camera":True,"message":"This upstream snapshot does not include a webcam focus classifier. Use timer_only=true; no camera was opened."}
            self._duration = max(1, min(240, int(duration_minutes))) * 60
            self._subject = subject
            self._elapsed = 0.0
            self._at = time.monotonic()
            self._running, self._paused = True, False
            self._callback = speak_cb
            self._schedule()
            return {"success":True}

    def _schedule(self):
        def finish():
            with self._lock:
                if not self._running or self._paused:
                    return
                self._elapsed = min(self._duration, self._seconds())
                self._running = False
            if self._callback:
                self._callback(f"Focus session complete: {self._subject}.")
        self._timer = threading.Timer(max(.01, self._duration-self._elapsed), finish)
        self._timer.daemon = True
        self._timer.start()

    def pause_session(self):
        with self._lock:
            if not self._running: return {"message":"No focus session is running."}
            self._elapsed = self._seconds()
            self._paused = True
            if self._timer: self._timer.cancel()
            return {"message":"Focus timer paused."}

    def resume_session(self):
        import time
        with self._lock:
            if not self._running or not self._paused: return {"message":"No paused focus session."}
            self._at = time.monotonic()
            self._paused = False
            self._schedule()
            return {"message":"Focus timer resumed."}

    def get_status(self):
        with self._lock:
            return {"is_active":self._running, "paused":self._paused,
                    "stats":{"subject":self._subject,"total_seconds":self._seconds(),
                             "duration_seconds":self._duration}}

    def stop_session(self):
        with self._lock:
            if not self._running: return {"success":False,"message":"No focus session is running."}
            stats = self.get_status()["stats"]
            self._elapsed = stats["total_seconds"]
            self._running = False
            if self._timer: self._timer.cancel()
            return {"success":True,"stats":stats}


_focus_timer = FocusTimer()


def get_study_guard_manager():
    return _focus_timer
