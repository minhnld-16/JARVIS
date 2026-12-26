PLUGIN = {"level": "basic", "label": "Network Radar", "name": "netradar",
          "description": "Opens the live Network Radar showing cached local network neighbours. action=open or close.",
          "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING", "enum": ["open", "close"]}}, "required": ["action"]}}

def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from gui import netradar
        return netradar.run(parameters or {}, player)
    except Exception as exc:
        return f"{PLUGIN['name']} unavailable ({exc})."
