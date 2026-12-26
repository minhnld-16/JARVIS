"""
plugins/google-workspace.py — Unified Gmail & Google Calendar voice plugin for JARVIS.

Merges _google_core.py, gmail_control.py, and calendar_control.py into a single
standalone plugin with shared OAuth Client ID / Client Secret settings and separate
per-service browser authorization buttons for Gmail and Google Calendar.
"""
from __future__ import annotations

# ── Embedded helper module loader (auto-generated single-file bundle) ─────────


# ─────────────────────────────────────────────────────────────────────────────

from memory.config_manager import get_plugin_config, save_plugin_config
from plugins import _google_core as gc
from plugins import gmail_control as _gmail
from plugins import calendar_control as _cal

_WS_NS = "google_workspace"
_GMAIL_NS = _gmail._NS
_CALENDAR_NS = _cal._NS
_GMAIL_SCOPES = list(_gmail._SCOPES)
_CALENDAR_SCOPES = list(_cal._SCOPES)


def _resolve_shared_client(values: dict | None = None) -> tuple[str, str]:
    """Read OAuth Client ID & Secret from `values`, `google_workspace`, or legacy gmail/calendar configs."""
    vals = values or {}
    ws = get_plugin_config(_WS_NS) or {}
    gm = get_plugin_config(_GMAIL_NS) or {}
    ca = get_plugin_config(_CALENDAR_NS) or {}

    for src in (vals, ws, gm, ca):
        cid, sec, err = gc.read_client(src)
        if cid and sec and not err:
            return cid, sec

    raw_cid = gc._clean(vals.get("client_id") or ws.get("client_id") or gm.get("client_id") or ca.get("client_id"))
    raw_sec = gc._clean(vals.get("client_secret") or ws.get("client_secret") or gm.get("client_secret") or ca.get("client_secret"))
    return raw_cid, raw_sec


def _sync_client_to(target_ns: str, values: dict | None = None) -> dict:
    """Sync shared OAuth Client ID & Secret into `google_workspace` and `target_ns`."""
    cid, sec = _resolve_shared_client(values)
    if cid or sec:
        for ns in (_WS_NS, target_ns):
            existing = get_plugin_config(ns) or {}
            if gc._clean(existing.get("client_id")) != cid or gc._clean(existing.get("client_secret")) != sec:
                save_plugin_config(ns, {"client_id": cid, "client_secret": sec})
    return {"client_id": cid, "client_secret": sec}


def _authorize_gmail(values: dict):
    merged = _sync_client_to(_GMAIL_NS, values)
    return gc.authorize(_GMAIL_NS, _GMAIL_SCOPES, merged)


def _authorize_calendar(values: dict):
    merged = _sync_client_to(_CALENDAR_NS, values)
    return gc.authorize(_CALENDAR_NS, _CALENDAR_SCOPES, merged)


def _authorize_both(values: dict):
    ok_g, msg_g = _authorize_gmail(values)
    if not ok_g:
        return False, f"Gmail: {msg_g}"
    ok_c, msg_c = _authorize_calendar(values)
    if not ok_c:
        return False, f"Gmail OK; Calendar: {msg_c}"
    return True, "Authorized ✓ — Gmail and Google Calendar are both connected."


PLUGIN = {
    "level": "advanced",
    "label": "Google Workspace (Gmail & Calendar)",
    "summary": "Reads, searches, drafts and sends Gmail, and reads or adds Google Calendar events.",
    "setup": [
        "Uses a single Google Cloud OAuth Desktop App Client ID & Secret for both Gmail and Calendar.",
        "Go to console.cloud.google.com → APIs & Services → Library and enable both the Gmail API and Google Calendar API.",
        "Configure OAuth consent screen (External, add yourself under Test users or publish), then create a Desktop app OAuth client ID.",
        "Paste Client ID and Client Secret once below, Save, then click Authorize Gmail and Authorize Calendar.",
    ],
    "name": "google_workspace_mail_calendar",
    "description": (
        "Manages the user's GMAIL and GOOGLE CALENDAR by voice. Set 'service' to 'gmail' or 'calendar'. "
        "1) GMAIL (service='gmail'): action='check' (unread summary), 'read' (one email), 'search' "
        "(find mail via query), 'send' (requires recipient 'to' + user confirmation), 'draft' (save draft), "
        "'mark_read'. Prefer 'draft' unless the user clearly says send. "
        "2) GOOGLE CALENDAR (service='calendar'): action='agenda' (events on a day, default today; pass ISO 'date'), "
        "'next' (upcoming events), 'add' (create event; convert spoken date/time to ISO-8601 'start', optional "
        "'title', 'duration_minutes', 'all_day'='true'), 'search' (find upcoming events via 'query')."
    ),
    "brief": (
        "Gmail (check/read/search/send/draft/mark_read) and Google Calendar (agenda/next/add/search). "
        "Pass service='gmail' or service='calendar' plus action."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "service": {
                "type": "STRING",
                "description": "Which Google service to use: 'gmail' or 'calendar'.",
                "enum": ["gmail", "calendar"],
            },
            "action": {
                "type": "STRING",
                "description": (
                    "Gmail: 'check', 'read', 'search', 'send', 'draft', 'mark_read'. "
                    "Calendar: 'agenda', 'next', 'add', 'search'."
                ),
                "enum": [
                    "check", "read", "send", "draft", "mark_read",
                    "agenda", "next", "add",
                    "search",
                ],
            },
            "query": {
                "type": "STRING",
                "description": "Search terms (Gmail query like 'from:ali' or Calendar event text).",
            },
            "to": {"type": "STRING", "description": "Gmail send/draft: recipient email address(es)."},
            "subject": {"type": "STRING", "description": "Gmail send/draft: subject line."},
            "body": {"type": "STRING", "description": "Gmail send/draft: message body."},
            "title": {"type": "STRING", "description": "Calendar add: event title/summary."},
            "start": {
                "type": "STRING",
                "description": "Calendar add: ISO-8601 start (e.g. '2026-08-09T15:00' or '2026-08-09' for all-day).",
            },
            "duration_minutes": {"type": "INTEGER", "description": "Calendar add: duration in minutes (default 60)."},
            "all_day": {"type": "STRING", "description": "Calendar add: 'true' for an all-day event."},
            "date": {"type": "STRING", "description": "Calendar agenda: ISO date to inspect (default today)."},
            "count": {"type": "INTEGER", "description": "How many emails or events to return (default 5)."},
        },
        "required": [],
    },
}

PLUGIN_SETTINGS = {
    "namespace": _WS_NS,
    "title": "🔗  GOOGLE WORKSPACE (GMAIL & CALENDAR)",
    "fields": [
        {"key": "client_id", "label": "OAuth Client ID", "type": "text",
         "placeholder": "…apps.googleusercontent.com  (Google Cloud → Desktop app)"},
        {"key": "client_secret", "label": "OAuth Client Secret", "type": "password",
         "placeholder": "GOCSPX-…  (from the same OAuth client)"},
    ],
    "actions": [
        {"label": "AUTHORIZE GMAIL (opens your browser)", "run": _authorize_gmail},
        {"label": "AUTHORIZE CALENDAR (opens your browser)", "run": _authorize_calendar},
    ],
    "action": {"label": "AUTHORIZE GMAIL & CALENDAR", "run": _authorize_both},
}

_GMAIL_ONLY_ACTIONS = {"check", "read", "send", "draft", "mark_read"}
_CALENDAR_ONLY_ACTIONS = {"agenda", "day", "list", "next", "upcoming", "add", "create"}


def _infer_service(p: dict) -> str:
    svc = str(p.get("service") or "").strip().lower()
    if svc in ("gmail", "mail", "email"):
        return "gmail"
    if svc in ("calendar", "cal", "gcal"):
        return "calendar"

    action = str(p.get("action") or "").strip().lower()
    if action in _GMAIL_ONLY_ACTIONS:
        return "gmail"
    if action in _CALENDAR_ONLY_ACTIONS:
        return "calendar"

    if any(p.get(k) for k in ("to", "subject", "body")):
        return "gmail"
    if any(p.get(k) for k in ("title", "start", "date", "duration_minutes", "all_day")):
        return "calendar"

    if action == "search":
        return "both"
    return "gmail"


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        return _run(parameters, player, session_memory)
    except Exception as exc:
        return "Google Workspace could not complete: " + str(exc)


def _run(parameters: dict, player=None, session_memory=None) -> str:
    p = dict(parameters or {})
    target = _infer_service(p)

    if target == "gmail":
        _sync_client_to(_GMAIL_NS)
        return _gmail.run(p, player=player, session_memory=session_memory)

    if target == "calendar":
        _sync_client_to(_CALENDAR_NS)
        return _cal.run(p, player=player, session_memory=session_memory)

    # Ambiguous search with no service hint: search connected services cleanly
    gm_ok = gc.is_configured(_GMAIL_NS)
    ca_ok = gc.is_configured(_CALENDAR_NS)
    if ca_ok and not gm_ok:
        _sync_client_to(_CALENDAR_NS)
        return _cal.run(p, player=player, session_memory=session_memory)
    if gm_ok and not ca_ok:
        _sync_client_to(_GMAIL_NS)
        return _gmail.run(p, player=player, session_memory=session_memory)
    if gm_ok and ca_ok:
        _sync_client_to(_GMAIL_NS)
        _sync_client_to(_CALENDAR_NS)
        g_res = _gmail.run(p, player=player, session_memory=session_memory)
        c_res = _cal.run(p, player=player, session_memory=session_memory)
        return f"Gmail: {g_res} Calendar: {c_res}"

    _sync_client_to(_GMAIL_NS)
    return _gmail.run(p, player=player, session_memory=session_memory)