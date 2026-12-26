from __future__ import annotations
from core.user_paths import get_user_data_dir

import json
from pathlib import Path
from typing import Any

from actions.dev_agent import dev_agent


BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_PATH = get_user_data_dir() / "config" / "app_settings.json"


def _load_settings() -> dict[str, Any]:
    try:
        if SETTINGS_PATH.exists():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _selected_workspace(parameters: dict[str, Any]) -> str:
    settings = _load_settings()
    configured = str(settings.get("developer_mode_workspace", "") or "").strip()
    if configured:
        return configured
    return str(
        parameters.get("workspace_path")
        or parameters.get("project_dir")
        or parameters.get("output_dir")
        or ""
    ).strip()


def run_developer_mode_request(parameters: dict[str, Any], speak=None, player=None) -> str:
    params = dict(parameters or {})
    description = str(params.get("description") or params.get("brief") or "").strip()
    workspace = params.get("folder") or params.get("workspace_path") or params.get("project_dir")
    uploaded = getattr(player, "current_file", None)
    if not workspace and uploaded and Path(uploaded).is_dir():
        workspace = uploaded
    params.update(description=description, folder=workspace or _selected_workspace(params), tool="claude")
    return dev_agent(params, player=player, speak=speak)



TOOL = {
    "name": "claude_code_bridge",
    "description": "Legacy Claude Code entry point. Use dev_agent instead for all coding requests.",
    "parameters": {"type": "OBJECT", "properties": {}},
    "handler": run_developer_mode_request,
}

TOOL["parameters"] = {'type': 'OBJECT', 'properties': {'description': {'type': 'STRING'}, 'workspace_path': {'type': 'STRING'}, 'project_dir': {'type': 'STRING'}, 'language': {'type': 'STRING'}}}

# Extra inputs accepted by the upstream implementation.
for _field, _schema in {'workspace_path': {'type': 'STRING'}, 'project_dir': {'type': 'STRING'}, 'output_dir': {'type': 'STRING'}, 'description': {'type': 'STRING'}, 'brief': {'type': 'STRING'}, 'language': {'type': 'STRING'}, 'project_name': {'type': 'STRING'}}.items():
    TOOL["parameters"].setdefault("properties", {}).setdefault(_field, _schema)
