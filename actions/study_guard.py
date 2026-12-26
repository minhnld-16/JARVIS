"""
actions/study_guard.py
JARVIS by Maheshwar - StudyGuard & Focus Sentinel Action.
Wraps real-time webcam computer vision for study focus monitoring, drowsiness detection,
phone doomscroll prevention, and Pomodoro study flow tracking.
"""

from typing import Any, Dict, Optional
from core.study_guard import get_study_guard_manager

PLUGIN = {
    "name": "study_guard",
    "description": (
        "AI Study Sentinel & Focus Monitor: Uses the webcam to supervise study sessions. "
        "Alerts the user if they fall asleep (Eye Aspect Ratio drowsiness detection), pick up their phone "
        "(anti-doomscroll detection), or step away from their desk. Tracks Pomodoro focus time and "
        "generates an interactive performance report card on the Circuit HUD."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action to perform: 'start', 'stop', 'pause', 'resume', or 'status'."
            },
            "duration": {
                "type": "INTEGER",
                "description": "Session duration in minutes (e.g. 25, 45, 60). Defaults to 25."
            },
            "subject": {
                "type": "STRING",
                "description": "Subject or study topic (e.g. 'Math', 'Coding', 'Biology'). Defaults to 'Focus Sprint'."
            },
            "lofi": {
                "type": "BOOLEAN",
                "description": "Whether to auto-launch background Lo-Fi study music."
            },
            "timer_only": {
                "type": "BOOLEAN",
                "description": "If true, runs a Pomodoro focus timer without webcam vision or absence alerts."
            }
        },
        "required": ["action"]
    }
}


def run(parameters: Dict[str, Any], player: Any = None, session_memory: Any = None) -> str:
    """Executes StudyGuard actions."""
    manager = get_study_guard_manager()
    action = str(parameters.get("action", "start")).lower().strip()
    duration = int(parameters.get("duration") or 25)
    subject = str(parameters.get("subject") or "Focus Sprint").strip()
    lofi = bool(parameters.get("lofi", False))
    timer_only = bool(parameters.get("timer_only", True))

    speak_cb = getattr(player, "request_say", None) if player else None

    if action in ("start", "begin", "launch"):
        res = manager.start_session(
            duration_minutes=duration,
            subject=subject,
            play_lofi=lofi,
            timer_only=timer_only,
            speak_cb=speak_cb,
        )
        if res.get("success"):
            desc = "Pomodoro timer active (camera-free)" if timer_only else "Webcam sentinel is monitoring your focus"
            return f"StudyGuard activated for {duration} minutes ({subject}). {desc}."
        if res.get("no_camera"):
            return f"StudyGuard Error: {res.get('message')}"
        return f"StudyGuard error: {res.get('message')}"

    elif action in ("stop", "end", "finish"):
        res = manager.stop_session()
        if res.get("success"):
            stats = res.get("stats", {})
            return (
                f"Study session finished! Total time: {int(stats.get('total_seconds', 0) // 60)} minutes. "
                "Camera-free timer; no attention score was measured."
            )
        return f"StudyGuard error: {res.get('message')}"

    elif action in ("pause", "hold"):
        res = manager.pause_session()
        return res.get("message", "Study session paused.")

    elif action in ("resume", "continue"):
        res = manager.resume_session()
        return res.get("message", "Study session resumed.")

    elif action in ("status", "stats", "info"):
        st = manager.get_status()
        if not st.get("is_active"):
            return "No study session is currently running."
        stats = st.get("stats", {})
        return (
            f"Active Session: '{stats.get('subject')}' | "
            "Camera-free timer | "
            f"Elapsed: {int(stats.get('total_seconds', 0) // 60)}m | "
            f"Paused: {st.get('paused', False)}."
        )

    return f"Unknown StudyGuard action '{action}'."


TOOL = {
    "name": "study_guard",
    "description": "JARVIS feature study_guard",
    "parameters": {"type": "OBJECT", "properties": {}},
    "handler": run,
}

# Keep the complete upstream parameter schema for model routing.
TOOL.update(description=PLUGIN["description"], parameters=PLUGIN["parameters"])

TOOL["description"] = "Camera-free Pomodoro focus timer: start/stop/pause/resume/status. Default timer_only=true. No webcam attention, sleep or phone detection model is supplied by upstream; do not claim those measurements."

# Extra inputs accepted by the upstream implementation.
for _field, _schema in {'lofi': {'type': 'STRING'}, 'timer_only': {'type': 'STRING'}, 'duration': {'type': 'INTEGER'}, 'subject': {'type': 'STRING'}, 'action': {'type': 'STRING'}}.items():
    TOOL["parameters"].setdefault("properties", {}).setdefault(_field, _schema)
