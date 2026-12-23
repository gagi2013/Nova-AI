"""Find local Windows executables, including apps outside standard folders."""
import ctypes
from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "exe-index.json"
ARCHIVE_DIRS = (".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".cab", ".iso")


def key(name):
    name = name.lower().strip()
    if name.endswith(".exe"):
        name = name[:-4]
    return re.sub(r"[^a-z0-9]", "", name)


def local_drives():
    kernel = ctypes.windll.kernel32
    mask = kernel.GetLogicalDrives()
    return [f"{chr(65 + i)}:\\" for i in range(26)
            if mask & (1 << i) and kernel.GetDriveTypeW(f"{chr(65 + i)}:\\") in (2, 3, 5)]


@lru_cache(maxsize=1)
def shortcut_targets():
    """Resolve pinned and Start menu shortcuts to executable files."""
    import pythoncom
    import win32com.client
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Internet Explorer/Quick Launch/User Pinned/TaskBar",
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    result = {}
    pythoncom.CoInitialize()
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        for root in roots:
            if not root.is_dir():
                continue
            for folder, _, files in os.walk(root):
                for name in files:
                    if not name.lower().endswith(".lnk"):
                        continue
                    try:
                        target = Path(os.path.expandvars(shell.CreateShortcut(str(Path(folder) / name)).TargetPath))
                        if target.suffix.lower() == ".exe" and target.is_file():
                            result.setdefault(key(Path(name).stem), str(target))
                    except Exception:
                        continue
    except Exception:
        logging.exception("Could not read app shortcuts")
    finally:
        shell = None
        pythoncom.CoUninitialize()
    return result


class ExeIndex:
    def __init__(self):
        self.entries = {}
        self.lock = threading.Lock()
        self.finished = threading.Event()
        self.stopping = threading.Event()
        self.cached_only = False
        try:
            data = json.loads(CACHE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.entries = data
        except (OSError, ValueError):
            pass

    def start(self):
        try:
            fresh = time.time() - CACHE.stat().st_mtime < 24 * 60 * 60
        except OSError:
            fresh = False
        if self.entries and fresh:
            self.cached_only = True
            self.finished.set()
            return
        threading.Thread(target=self.scan, daemon=True).start()

    def scan(self):
        found = {}
        count = 0
        try:
            pending = list(local_drives())
            while pending and not self.stopping.is_set():
                folder = pending.pop()
                try:
                    with os.scandir(folder) as entries:
                        for entry in entries:
                            if self.stopping.is_set():
                                return
                            try:
                                if entry.is_dir(follow_symlinks=False):
                                    if (not entry.name.lower().endswith(ARCHIVE_DIRS)
                                            and not os.path.isjunction(entry.path)):
                                        pending.append(entry.path)
                                elif entry.name.lower().endswith(".exe") and entry.is_file(follow_symlinks=False):
                                    name = key(entry.name)
                                    found.setdefault(name, []).append(entry.path)
                                    with self.lock:
                                        paths = self.entries.setdefault(name, [])
                                        if entry.path not in paths:
                                            paths.append(entry.path)
                            except OSError:
                                continue
                except OSError:
                    continue
                count += 1
                if count % 1000 == 0:
                    time.sleep(0.02)
            if not self.stopping.is_set():
                with self.lock:
                    self.entries = found
                partial = CACHE.with_suffix(".json.part")
                partial.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
                partial.replace(CACHE)
        except Exception:
            logging.exception("Executable scan failed")
        finally:
            self.finished.set()

    def find(self, name, notify=None):
        lookup = key(name)
        with self.lock:
            paths = list(self.entries.get(lookup, []))
        paths = [p for p in paths if Path(p).is_file() and Path(p).suffix.lower() == ".exe"]
        if not paths and self.cached_only:
            with self.lock:
                if self.cached_only:
                    self.cached_only = False
                    self.finished.clear()
                    threading.Thread(target=self.scan, daemon=True).start()
        if not paths and not self.finished.is_set():
            if notify:
                notify("Searching local drives for the app…")
            while not self.finished.wait(0.3):
                with self.lock:
                    paths = list(self.entries.get(lookup, []))
                if paths or self.stopping.is_set():
                    break
            paths = [p for p in paths if Path(p).is_file() and Path(p).suffix.lower() == ".exe"]
        return list(dict.fromkeys(paths))

    def stop(self):
        self.stopping.set()


index = ExeIndex()


def launch_exe(path):
    path = Path(path)
    if path.suffix.lower() != ".exe" or not path.is_file():
        raise ValueError("Choose an existing .exe application.")
    subprocess.Popen([str(path)], cwd=str(path.parent))


def open_app(name, notify=None):
    target = shortcut_targets().get(key(name))
    if target:
        launch_exe(target)
        return f"Opened {name}."
    paths = index.find(name, notify)
    if len(paths) == 1:
        launch_exe(paths[0])
        return f"Opened {name}."
    if paths:
        return ("choose_exe", paths)
    return f"I couldn't find an accessible executable named {name}."
