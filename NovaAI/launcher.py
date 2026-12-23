"""Start Nova and report failures even when launched without a console."""
import importlib.util
import faulthandler
import multiprocessing
import os
from pathlib import Path
import runpy
import sys
import traceback

HERE = Path(__file__).resolve().parent
_instance_lock = None


def acquire_instance():
    global _instance_lock
    import msvcrt
    handle = (HERE / ".nova-instance.lock").open("a+b")
    handle.seek(0, 2)
    if handle.tell() == 0:
        handle.write(b"0")
        handle.flush()
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        return False
    _instance_lock = handle
    return True


def report(message):
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Nova could not start", message, parent=root)
        root.destroy()
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Nova could not start", 0x10)
        except Exception:
            pass


def main():
    os.chdir(HERE)
    if not acquire_instance():
        report("Nova is already running. Use ⋯ → Exit Nova in its popup first.")
        return 1
    log = (HERE / "startup.log").open("a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = log
    if sys.stderr is None:
        sys.stderr = log
    try:
        faulthandler.enable(file=log, all_threads=True)
        modules = ("numpy", "sounddevice", "vosk", "pyttsx3", "win32com", "piper_tts")
        missing = [name for name in modules if importlib.util.find_spec(name) is None]
        if missing:
            raise RuntimeError("Missing libraries: " + ", ".join(missing) +
                               ". Run update.bat in this folder, then start Nova again.")
        runpy.run_module("main", run_name="__main__")
    except Exception as exc:
        traceback.print_exc(file=log)
        if sys.stderr is not log:
            traceback.print_exc()
        report(f"{exc}\n\nDetails were saved to {HERE / 'startup.log'}")
        return 1
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
