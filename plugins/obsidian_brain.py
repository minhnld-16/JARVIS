PLUGIN = {
    "level": "basic", "label": "3D Brain", "name": "obsidian_brain",
    "description": "Opens the interactive 3D Brain constellation for Obsidian notes and memory. action=open (optional query highlights matches), action=close.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "enum": ["open", "close"]},
        "query": {"type": "STRING", "description": "Optional search text to highlight matching notes"}}, "required": ["action"]},
}
PLUGIN_SETTINGS = {"namespace": "obsidian_brain", "title": "3D BRAIN", "fields": [
    {"key": "vault", "label": "Obsidian Vault Folder", "type": "text", "placeholder": r"C:\Users\tu\Documents\Vault"}]}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from gui import obsidian_brain
        return obsidian_brain.run(parameters or {}, player)
    except Exception as exc:
        return f"{PLUGIN['name']} unavailable ({exc})."
