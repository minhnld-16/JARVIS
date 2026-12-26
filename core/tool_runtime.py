"""Bounded tool workers. A timeout never means a Python thread was killed."""
import threading
import contextvars
import time

_lock = threading.RLock()
_active = {}
_local = threading.local()
MAX_WORKERS = 8
DEFAULT_TIMEOUT = 90.0


def checkpoint():
    event = getattr(_local, "cancel", None)
    if event is not None and event.is_set():
        raise RuntimeError("Tool stopped at a cancellation checkpoint.")


def wait_future(future, timeout):
    """Bounded wait which also forwards cooperative ESC to async/queued work."""
    from concurrent.futures import TimeoutError
    deadline = time.monotonic() + timeout
    try:
        while True:
            checkpoint()
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError()
            try:
                return future.result(timeout=min(left, 0.05))
            except TimeoutError:
                if future.done():
                    raise
    except BaseException:
        future.cancel()
        raise


def active_names():
    with _lock:
        return [name for name, job in _active.items() if not job.get("background")]


def cancel_all():
    with _lock:
        names = list(_active)
        for job in _active.values():
            job["cancel"].set()
    return names


def start_background(name, fn, on_finish=None, blocks_watchdog=False):
    """Keep bounded housekeeping cancellable after its foreground tool returns."""
    job = {"done": threading.Event(), "cancel": getattr(_local, "cancel", None) or threading.Event(),
           "background": not blocks_watchdog}
    with _lock:
        if name in _active or len(_active) >= MAX_WORKERS:
            return False
        _active[name] = job

    request_context = contextvars.copy_context()
    def worker():
        _local.cancel = job["cancel"]
        try:
            checkpoint()
            request_context.run(fn)
        except BaseException as exc:
            print(f"[Tools] Background {name} ended: {type(exc).__name__}")
        finally:
            with _lock:
                _active.pop(name, None)
            job["done"].set()
            if on_finish:
                try:
                    on_finish()
                except Exception as exc:
                    print(f"[Tools] Background notification failed: {type(exc).__name__}")
    try:
        threading.Thread(target=worker, daemon=True, name=name).start()
        return True
    except Exception:
        with _lock:
            _active.pop(name, None)
        return False


def _notify_late(name, result, player, failed=False):
    """Deliver a detached worker's actual outcome through thread-safe UI APIs."""
    from core import outcome
    text = str(result or "Done.")
    failed = failed or text.startswith(f"status={outcome.FAILED} ")
    label = "failed" if failed else "finished"
    print(f"[Tools] {name} {label} after waiting stopped: {text}")
    calls = (
        ("write_log", (f"{'ERR' if failed else 'SYS'}: Tool '{name}' {label} after waiting stopped.",)),
        ("show_content", (f"Tool: {name}", outcome.unwrap(text))),
        ("request_say", (
            "[TOOL FINISHED AFTER TIMEOUT OR STOP REQUEST] The worker has now ended. "
            "Tell the user briefly in their language what the result says, including any "
            "failure or uncertainty. A stop request did not guarantee that its work stopped. "
            "Do not retry or call any tools.\n" + outcome.untrusted("tool-result", text[:6000]),)),
    )
    for method, args in calls:
        callback = getattr(player, method, None)
        if callable(callback):
            try:
                callback(*args)
            except Exception as exc:
                print(f"[Tools] Late {name} {method} failed: {exc}")


def run(name, fn, player=None, timeout=None):
    limit = DEFAULT_TIMEOUT if timeout is None else timeout
    job = {"done": threading.Event(), "cancel": threading.Event()}
    with _lock:
        if name in _active:
            return f"Tool '{name}' is still running; no duplicate or retry was started."
        if len(_active) >= MAX_WORKERS:
            return "Tool workers are busy; no additional task was started."
        _active[name] = job

    def status(text):
        cb = getattr(player, "set_tool_status", None)
        if cb:
            try:
                cb(name, text)
            except Exception:
                pass

    request_context = contextvars.copy_context()
    def worker():
        _local.cancel = job["cancel"]
        try:
            checkpoint()
            job["result"] = request_context.run(fn)
        except BaseException as exc:
            job["failed"] = True
            job["result"] = f"Tool '{name}' failed: {type(exc).__name__}: {exc}"
        finally:
            with _lock:
                _active.pop(name, None)
                job["done"].set()
                detached = job.get("detached", False)
            if detached:
                request_context.run(_notify_late, name, job.get("result"), player,
                                    job.get("failed", False))

    status("running · [ESC] request stop")
    try:
        threading.Thread(target=worker, daemon=True, name=f"tool-{name}").start()
    except Exception:
        with _lock:
            _active.pop(name, None)
        status("")
        raise
    deadline = time.monotonic() + limit
    try:
        while not job["done"].wait(0.05):
            if job["cancel"].is_set() or time.monotonic() >= deadline:
                reason = "stop requested" if job["cancel"].is_set() else f"timed out after {limit:g}s"
                job["cancel"].set()
                if job["done"].wait(0.2):
                    return job.get("result") or "Done."
                with _lock:
                    if job["done"].is_set():
                        return job.get("result") or "Done."
                    job["detached"] = True
                return (f"Tool '{name}': {reason}. Stopped waiting. "
                        "Its worker has NOT stopped yet; do not retry until it finishes.")
        return job.get("result") or "Done."
    finally:
        status("")
