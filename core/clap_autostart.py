"""Windows sign-in registration shared by the launcher and the JARVIS HUD."""
import sys

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_ENTRY = "JARVIS_ClapLauncher"


def enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, _ENTRY)
            return True
    except FileNotFoundError:
        return False


def set_command(command: str | None) -> None:
    """Register the launcher command, or remove its entry when passed None."""
    if sys.platform != "win32":
        return
    import winreg
    if command is not None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, _ENTRY, 0, winreg.REG_SZ, command)
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, _ENTRY)
    except FileNotFoundError:
        pass
