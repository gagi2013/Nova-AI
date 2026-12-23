"""Manage Nova's optional current-user Windows sign-in shortcut."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LINK = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Nova AI.lnk"
PYTHON = ROOT / ".venv/Scripts/pythonw.exe"
NOVA = ROOT / "nova.exe"
ARGS = f'"{ROOT / "launcher.py"}"'


def shortcut():
    import win32com.client
    return win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(LINK))


def is_enabled():
    if not LINK.is_file():
        return False
    try:
        link = shortcut()
        target = os.path.normcase(link.TargetPath)
        return ((target == os.path.normcase(str(PYTHON)) and link.Arguments == ARGS)
                or (target == os.path.normcase(str(NOVA)) and not link.Arguments))
    except Exception:
        return False


def set_enabled(enabled):
    if LINK.exists() and not is_enabled():
        raise RuntimeError("A different Nova AI startup shortcut already exists.")
    if enabled:
        if not PYTHON.is_file():
            raise RuntimeError("Nova's Python environment was not found.")
        LINK.parent.mkdir(parents=True, exist_ok=True)
        link = shortcut()
        link.TargetPath = str(NOVA if NOVA.is_file() else PYTHON)
        link.Arguments = "" if NOVA.is_file() else ARGS
        link.WorkingDirectory = str(ROOT)
        link.Description = "Start Nova AI at sign-in"
        icon = ROOT / "nova.ico"
        if icon.is_file():
            link.IconLocation = str(icon)
        link.Save()
    elif LINK.is_file():
        LINK.unlink()


if __name__ == "__main__":
    import sys
    set_enabled(len(sys.argv) > 1 and sys.argv[1].lower() == "on")
