"""Bounded desktop jobs for optional plugins with slow local or network calls."""
from core.tool_runtime import start_background


def execute(name, job, player, *, background):
    def result():
        try:
            return str(job())
        except Exception as exc:
            return f"{name} failed ({exc})."

    def finish():
        text = result()
        if len(text) > 250 and callable(getattr(player, "show_content", None)):
            player.show_content(name, text)
        else:
            player.write_log(text)

    if not background or not callable(getattr(player, "write_log", None)):
        return result()
    try:
        if start_background("desktop:" + name, finish):
            return f"{name} started."
        return f"{name} is busy. Try again shortly."
    except Exception as exc:
        return f"{name} could not start ({exc})."
