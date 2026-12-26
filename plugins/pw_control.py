"""Physics Wallah player controls and study reports."""
import webbrowser
from core.pw_cdp_bridge import cdp_eval_js, cdp_list_pw_tabs, build_pw_js
from core import repw_tracker

PLUGIN_SETTINGS = {"namespace": "pw_controller", "title": "Physics Wallah",
                   "fields": [{"key": "access_token", "type": "password", "label": "PW access token"}]}

PLUGIN = {
    "name": "pw_controller",
    "label": "Physics Wallah",
    "description": (
        "Controls an existing PW player on localhost or opens the PW website. "
        "Live Player Actions: play_pause, play, pause, resume, forward, rewind, seek_time, seek_percent, restart, "
        "set_speed (0.25-4.0), speed_up, speed_down, speed_reset, mute, volume_up, volume_down, set_volume, "
        "volume_boost (100-500%), ear_protection, skip_silence, set_quality (240p/360p/480p/720p/1080p/auto), "
        "fullscreen, skip_promo, close_poll, focus_mode, dark_mode, hide_timestamps, "
        "auto_pause, native_pdf, toggle_notes, toggle_timeline, toggle_doubt, toggle_chat, status, "
        "Course actions: list_batches, batch_subjects, subject_chapters, chapter_contents, "
        "announcements, dashboard_stats, recent_lectures. "
        "open_pw, diagnose, repw_analytics, sync_study_time, repw_overlay, repw_autohide, repw_dark, repw_lightbox."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "PW action to execute."},
            "seconds": {"type": "INTEGER", "description": "Seconds to forward/rewind or jump to (default 10)."},
            "timestamp": {"type": "STRING", "description": "Timestamp e.g. '45:20' or '1:12:05'."},
            "percent": {"type": "INTEGER", "description": "Percentage (0-100) for seek/volume or 100-500 for boost."},
            "speed": {"type": "NUMBER", "description": "Exact playback speed (0.25 to 4.0)."},
            "silence_speed": {"type": "NUMBER", "description": "Speed during silence (1.5 to 6.0, default 3.5)."},
            "boost_percent": {"type": "INTEGER", "description": "Volume boost 100-500% (default 200)."},
            "quality": {"type": "STRING", "description": "Quality: '240p', '360p', '480p', '720p', '1080p', or 'auto'."},
            "section": {"type": "STRING", "description": "PW section: home, batches, khazana, tests, library."},
            "batch_id": {"type": "STRING", "description": "PW batch_id for subjects/chapters/announcements/stats."},
            "sub_id": {"type": "STRING", "description": "PW subject_id for subject_chapters/chapter_contents."},
            "chapter_id": {"type": "STRING", "description": "PW chapter_id for chapter_contents."},
            "content_type": {"type": "STRING", "description": "notes, lectures, dpp_pdf, dpp, dpp_videos, or all."},
            "enabled": {"type": "BOOLEAN", "description": "True/False for toggles."},
            "steps": {"type": "INTEGER", "description": "Steps for volume/speed up/down (default 1)."},
        },
        "required": ["action"],
    },
}

TOOL = PLUGIN

PW_URLS = {
    "home": "https://www.pw.live/study/batches",
    "batches": "https://www.pw.live/study/batches/my-batches",
    "khazana": "https://www.pw.live/study/khazana",
    "tests": "https://www.pw.live/study/test-series",
    "library": "https://www.pw.live/study/library",
}

_ALIASES = {
    "play": "play", "resume": "play", "unpause": "play",
    "pause": "pause", "stop": "pause", "toggle": "play_pause", "play_pause": "play_pause",
    "forward": "forward", "ff": "forward", "rewind": "rewind", "back": "rewind",
    "seek": "seek_time", "seek_time": "seek_time", "jump": "seek_time",
    "seek_percent": "seek_percent", "restart": "restart",
    "speed": "set_speed", "set_speed": "set_speed",
    "speed_up": "speed_up", "faster": "speed_up",
    "speed_down": "speed_down", "slower": "speed_down",
    "speed_reset": "speed_reset", "normal_speed": "speed_reset",
    "mute": "mute", "unmute": "mute",
    "volume_up": "volume_up", "volume_down": "volume_down", "set_volume": "set_volume",
    "boost": "volume_boost", "volume_boost": "volume_boost", "volume_booster": "volume_boost",
    "ear_protection": "ear_protection", "volume_balancer": "ear_protection",
    "skip_silence": "skip_silence", "silence": "skip_silence",
    "quality": "set_quality", "set_quality": "set_quality",
    "fullscreen": "fullscreen", "full_screen": "fullscreen",
    "skip_ad": "skip_promo", "skip_promo": "skip_promo",
    "close_poll": "close_poll", "poll": "close_poll",
    "focus": "focus_mode", "focus_mode": "focus_mode",
    "dark": "dark_mode", "dark_mode": "dark_mode",
    "hide_timestamps": "hide_timestamps", "auto_pause": "auto_pause",
    "native_pdf": "native_pdf", "pdf": "native_pdf",
    "notes": "toggle_notes", "toggle_notes": "toggle_notes",
    "timeline": "toggle_timeline", "toggle_timeline": "toggle_timeline",
    "doubt": "toggle_doubt", "doubts": "toggle_doubt", "toggle_doubt": "toggle_doubt",
    "chat": "toggle_chat", "toggle_chat": "toggle_chat",
    "status": "status", "time_left": "status", "finish_time": "status",

    "open": "open_pw",
}


def _execute(parameters: dict, player=None, session_memory=None) -> str:
    try:
        params = parameters or {}
        key = str(params.get("action", "status")).lower()
        action = _ALIASES.get(key, key)
        if action == "open_pw":
            url = PW_URLS.get(params.get("section"), PW_URLS["batches"])
            return "PW browser launch requested." if webbrowser.open(url) else "Could not open PW."
        from core import pw_api_client as api
        batch = str(params.get("batch_id") or "")
        subject = str(params.get("sub_id") or "")
        courses = {
            "list_batches": api.list_batches,
            "recent_lectures": api.get_recent_lectures,
            "batch_subjects": lambda: api.batch_subjects(batch),
            "subject_chapters": lambda: api.subject_chapters(batch, subject),
            "chapter_contents": lambda: api.chapter_contents(batch, subject, params.get("chapter_id"), params.get("content_type") or "notes"),
            "announcements": lambda: api.get_announcements(batch),
            "dashboard_stats": lambda: api.get_dashboard_stats(batch),
        }
        if action in courses:
            return courses[action]()
        if action == "diagnose":
            return f"Connected PW tabs: {len(cdp_list_pw_tabs())}."
        if action == "repw_analytics":
            return repw_tracker.get_repw_analytics()
        if action == "sync_study_time":
            return str(repw_tracker.sync_live_pw_telemetry())
        if action == "repw_lightbox":
            return repw_tracker.open_repw_slide_lightbox()
        toggles = {"repw_overlay": repw_tracker.toggle_repw_truetime_overlay,
                   "repw_autohide": repw_tracker.toggle_repw_cursor_autohide,
                   "repw_dark": repw_tracker.toggle_repw_smart_dark_mode}
        if action in toggles:
            return toggles[action](params.get("enabled"))
        if action in {"screenshot", "quick_exit"}:
            return "Unsupported PW action."
        result = cdp_eval_js(build_pw_js(action, params), timeout=2)
        return str((result or {}).get("msg") or "No response from a connected PW player.")
    except Exception as exc:
        return f"PW control unavailable ({exc})."


def run(parameters: dict, player=None, session_memory=None) -> str:
    from plugins._desktop_jobs import execute
    action = str((parameters or {}).get("action", "")).lower()
    return execute(PLUGIN["name"], lambda: _execute(parameters or {}, player, session_memory),
                   player, background=action not in ("open_pw", "diagnose"))
