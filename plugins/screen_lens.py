_NS = "screen_lens"
PLUGIN_SETTINGS = {
    "namespace": _NS,
    "title": "SCREEN LENS ENGINE",
    "fields": [
        {"key": "draw_key", "label": "Hold key to circle / draw on screen", "type": "text",
         "placeholder": "rshift (also: ralt, caps, f8, menu, mouse4, ctrl+shift; comma-separated)"},
        {"key": "toggle_key", "label": "Pause / Resume Lens hotkey", "type": "text", "placeholder": "f9"},
        {"key": "accent", "label": "Cursor trail colour (hex)", "type": "text", "placeholder": "#36c8ff"},
        {"key": "trail", "label": "Show glowing trail behind cursor", "type": "toggle", "default": True},
        {"key": "auto_bar", "label": "Show quick-ask bar after circling", "type": "toggle", "default": True},
    ],
}

PLUGIN = {
    "level": "basic",
    "label": "Screen Lens",
    "name": "screen_lens",
    "description": (
        "YOU CAN draw, underline, circle, highlight, build 3D models, and point directly on the user's screen: ALWAYS use "
        "this tool for screen drawing or visual guidance. For draw/underline/highlight/circle/diagram requests use action=visual "
        "with the full request in topic. Screen overlay runs continuously on desktop (Right Shift + drag to circle). "
        "action=show/hide toggles the floating orb; action=start/stop toggles the lens engine; action=ask analyzes what the user "
        "circled or the full screen and displays an answer card; action=quiz opens an interactive quiz on screen; "
        "action=guide gives live step-by-step on-screen click guidance; action=next/stop_guide/clear/status manage the overlay."
    ),
    "brief": "Floating screen lens overlay: circle-to-ask, live desktop drawing, 3D diagrams, interactive quizzes, and step-by-step screen guide.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "enum": ["start", "stop", "ocr", "ask", "quiz", "visual", "guide", "next", "stop_guide", "clear", "status", "hide", "show"]},
            "question": {"type": "STRING", "description": "For ask: the user's question verbatim"},
            "topic": {"type": "STRING", "description": "For quiz or visual: topic or drawing prompt (optional)"},
            "count": {"type": "INTEGER", "description": "For quiz: number of questions 3-8 (default 4)"},
            "goal": {"type": "STRING", "description": "For guide: what the user wants to accomplish"},
        },
        "required": ["action"],
    },
}


def _execute(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from gui import screen_lens
        return screen_lens.run(parameters or {}, player)
    except Exception as exc:
        return f"{PLUGIN['name']} unavailable ({exc})."


def run(parameters: dict, player=None, session_memory=None) -> str:
    from plugins._desktop_jobs import execute
    action = str((parameters or {}).get("action", "")).lower()
    return execute(PLUGIN["name"], lambda: _execute(parameters or {}, player, session_memory),
                   player, background=action in ("ask", "quiz", "visual", "ocr"))
