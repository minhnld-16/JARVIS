"""Single-use, chat-bound confirmations delivered by the Telegram bridge."""
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
import secrets
import threading
import time

_origin = ContextVar("confirmation_chat", default=None)
_lock = threading.RLock()
_pending = {}
_ask = _tell = _log = None
_active = None
_local = threading.local()
TIMEOUT_SECONDS = 60


def bind(ask, tell, log=None):
    global _ask, _tell, _log
    with _lock:
        _ask, _tell, _log = ask, tell, log


def unbind(ask):
    global _ask, _tell
    with _lock:
        if _ask is not ask:
            return
        _ask = _tell = None
        items = list(_pending.values())
        _pending.clear()
    for item in items:
        _callback(item.get("on_cancel"))


def context_chat():
    return _origin.get()


@contextmanager
def origin(chat):
    token = _origin.set(chat)
    try:
        yield
    finally:
        _origin.reset(token)


def can_ask():
    return callable(_ask)


def begin(chat, text=""):
    global _active
    _active = chat


def end(chat=None):
    global _active
    if chat is None or chat == _active:
        _active = None


def active():
    return context_chat()


def confirmed_run():
    return bool(getattr(_local, "confirmed", False))


def _callback(fn, *args):
    if fn:
        try:
            fn(*args)
        except Exception as exc:
            if _log:
                _log("ERR: Phone confirmation callback failed: " + str(exc))


def _allowed(chat):
    from memory.config_manager import get_plugin_config
    cfg = get_plugin_config("telegram_remote")
    ids = {part.strip() for part in str(cfg.get("allowed_chat_ids", "")).replace(";", ",").split(",")}
    return str(chat) in ids and cfg.get("phone_control") is not False and cfg.get("accept_commands") is not False


def _expire(nonce):
    with _lock:
        item = _pending.pop(nonce, None)
    if item:
        _callback(item.get("on_cancel"))


def ask(chat, title, detail, run, report=None, on_cancel=None, tool="", action="", times=None):
    if not can_ask() or not _allowed(chat):
        _callback(on_cancel)
        return "[NOT_DONE] Telegram confirmation is unavailable or remote control is disabled. Nothing was done."
    nonce = secrets.token_hex(12)
    item = dict(chat=chat, title=title, detail=detail, run=run, report=report,
                on_cancel=on_cancel, until=time.monotonic() + TIMEOUT_SECONDS)
    with _lock:
        replaced = [v for v in _pending.values() if v["chat"] == chat]
        for key in [k for k, v in _pending.items() if v["chat"] == chat]:
            _pending.pop(key)
        _pending[nonce] = item
    for old in replaced:
        _callback(old.get("on_cancel"))
    try:
        sent = _ask(chat, nonce, 1, 1, title, detail)
    except Exception:
        sent = False
    if not sent:
        with _lock:
            _pending.pop(nonce, None)
        _callback(on_cancel)
        return "[NOT_DONE] Could not send the confirmation to Telegram. Nothing was done."
    timer = threading.Timer(TIMEOUT_SECONDS, _expire, args=(nonce,))
    timer.daemon = True
    timer.start()
    return ("[CONFIRMATION_PENDING] Confirmation sent to the requesting Telegram chat for: " + title +
            ". Ask the user to confirm/cancel on Telegram, using its buttons or a short voice/text reply. Do not ask them to use the computer. Nothing has run yet.")


def answer(chat, nonce, step, yes):
    if step != 1:
        return "stale"
    with _lock:
        item = _pending.get(nonce)
        if item is None or item["chat"] != chat:
            return "stale"
        _pending.pop(nonce)
    if time.monotonic() > item["until"] or not _allowed(chat) or not can_ask():
        _callback(item.get("on_cancel"))
        return "stale"
    if not yes:
        _callback(item.get("on_cancel"))
        return "cancelled"

    def worker():
        if not _allowed(chat) or not can_ask():
            _callback(item.get("on_cancel"))
            return
        _local.confirmed = True
        try:
            with origin(chat):
                result = item["run"]() or "Done."
        except Exception as exc:
            result = "Failed: " + str(exc)
        finally:
            _local.confirmed = False
        _callback(item.get("report"), str(result))
        _callback(_tell, chat, item["title"], str(result))
    threading.Thread(target=worker, daemon=True, name="phone-confirm").start()
    return "done"


def reply(chat, text):
    from core.confirm import classify_reply
    decision = classify_reply(text)
    if decision is None:
        return None
    with _lock:
        keys = [key for key, item in _pending.items() if item["chat"] == chat]
    if len(keys) != 1:
        return None
    return answer(chat, keys[0], 1, decision)


def cancel_all():
    with _lock:
        items = list(_pending.values())
        _pending.clear()
    for item in items:
        _callback(item.get("on_cancel"))


def pending_count():
    with _lock:
        return sum(item["until"] >= time.monotonic() for item in _pending.values())


def describe(decl):
    return ""


def review(name, args, describe="", asked=""):
    return {}


def gate(name, args, run, describe=""):
    return None
