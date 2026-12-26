"""Bounded requests to the existing Qt main thread, without worker-side QObjects."""
import threading
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication


def call(player, job, timeout=3.0):
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("The Jarvis desktop is not running")
    if QThread.currentThread() == app.thread():
        return job()
    dispatch = getattr(player, "dispatch_ui", None)
    if not callable(dispatch):
        raise RuntimeError("This Jarvis interface cannot display media panels")
    request = {"job": job, "done": threading.Event(), "cancelled": False}
    dispatch(request)
    if not request["done"].wait(min(3.0, max(0.05, timeout))):
        request["cancelled"] = True
        raise TimeoutError("The desktop did not respond; the panel was not confirmed open")
    if "error" in request:
        raise RuntimeError(str(request["error"]))
    return request.get("result")


def apply(request):
    try:
        if not request.get("cancelled"):
            request["result"] = request["job"]()
    except Exception as exc:
        request["error"] = exc
    finally:
        request["done"].set()
