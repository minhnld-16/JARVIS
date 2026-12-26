"""Shared data root for upstream modules and the existing Jarvis installation."""
from pathlib import Path


def get_user_data_dir() -> Path:
    from memory.config_manager import get_base_dir
    return get_base_dir()
