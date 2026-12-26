"""Stream plugin; widgets and main-thread callbacks live in gui.media_stream.

Adapted from nived938/Jarvis-Plugins (MIT); see docs/licenses/Jarvis-Plugins.LICENSE.
"""
from gui import media_stream as _backend

PLUGIN = _backend.PLUGIN
PLUGIN_SETTINGS = _backend.PLUGIN_SETTINGS


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        return _backend.run(parameters, player, session_memory)
    except Exception as exc:
        return "Stream could not complete: " + str(exc)


def close_panel(restore_mic=True):
    return _backend.close_panel(restore_mic=restore_mic)
