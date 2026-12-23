"""Windows application, document and Office actions."""
import os
from pathlib import Path
import re
import subprocess
import webbrowser
from urllib.parse import quote_plus
from app_index import launch_exe, open_app

SITES = {"youtube": "youtube.com", "chatgpt": "chatgpt.com",
         "google": "google.com", "wikipedia": "wikipedia.org", "reddit": "reddit.com"}
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe",
        "paint": "mspaint.exe", "file explorer": "explorer.exe"}
OFFICE = {"powerpoint": "PowerPoint.Application", "word": "Word.Application",
          "excel": "Excel.Application"}


def normalized(text):
    value = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    value = value.removeprefix("the ").removeprefix("microsoft ")
    return value.replace("power point", "powerpoint")


def office_action(app_name, new=False, title=None):
    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise RuntimeError("Office support is missing. Run update.bat.") from exc
    pythoncom.CoInitialize()
    app = document = slide = None
    try:
        app = win32com.client.Dispatch(OFFICE[app_name])
        app.Visible = True
        if new and app_name == "powerpoint":
            document = app.Presentations.Add()
            slide = document.Slides.Add(1, 1)
            if title:
                slide.Shapes.Title.TextFrame.TextRange.Text = title
            return "Created a new PowerPoint presentation. It is open and ready to edit."
        if new and app_name == "word":
            document = app.Documents.Add()
            return "Created a new Word document."
        if new and app_name == "excel":
            document = app.Workbooks.Add()
            return "Created a new Excel workbook."
        return f"Opened {app_name.title()}."
    except Exception as exc:
        raise RuntimeError(f"Couldn't control {app_name.title()}. Check that the desktop Office app is installed. {exc}") from exc
    finally:
        slide = document = app = None
        pythoncom.CoUninitialize()


def add_slide(title):
    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise RuntimeError("Office support is missing. Run update.bat.") from exc
    pythoncom.CoInitialize()
    app = slide = None
    try:
        app = win32com.client.GetActiveObject("PowerPoint.Application")
        deck = app.ActivePresentation
        slide = deck.Slides.Add(deck.Slides.Count + 1, 2)
        slide.Shapes.Title.TextFrame.TextRange.Text = title
        return f"Added a slide titled {title}."
    except Exception as exc:
        raise RuntimeError("Open a PowerPoint presentation first, then try again.") from exc
    finally:
        slide = app = None
        pythoncom.CoUninitialize()


def save_presentation(name):
    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise RuntimeError("Office support is missing. Run update.bat.") from exc
    filename = re.sub(r'[<>:"/\\|?*]', "_", name).strip(" .")
    if not filename:
        return "Please provide a presentation name."
    if not filename.lower().endswith(".pptx"):
        filename += ".pptx"
    folder = Path.home() / "Documents"
    if not folder.is_dir():
        return "The Documents folder was not found. Please save it in PowerPoint."
    path = folder / filename
    if path.exists():
        return "A presentation with that name already exists in Documents. Choose another name."
    pythoncom.CoInitialize()
    app = deck = None
    try:
        app = win32com.client.GetActiveObject("PowerPoint.Application")
        deck = app.ActivePresentation
        deck.SaveAs(str(path), 24)
        return f"Saved {filename} in Documents."
    except Exception as exc:
        raise RuntimeError("Couldn't save the active PowerPoint presentation.") from exc
    finally:
        deck = app = None
        pythoncom.CoUninitialize()


def desktop_command(text, notify=None):
    command = text.strip().rstrip(".!?").strip()
    lower = normalized(command)
    if not re.match(r"^(?:open|launch|visit|start|make|create|new|add|save|search|google)\b", lower):
        return None
    if re.search(r"\b(?:make|create|start|new)\b.*\b(?:presentation|powerpoint)\b", lower):
        topic = re.search(r"\b(?:about|on)\s+(.+)$", command, re.I)
        return office_action("powerpoint", new=True, title=topic.group(1) if topic else None)
    if re.search(r"\b(?:make|create|start|new)\b.*\b(?:word document|document in word)\b", lower):
        return office_action("word", new=True)
    if re.search(r"\b(?:make|create|start|new)\b.*\b(?:excel workbook|spreadsheet)\b", lower):
        return office_action("excel", new=True)
    match = re.match(r"^(?:add|create|make) (?:a |a new |new )?slide (?:titled|called|named) (.+)$", command, re.I)
    if match:
        return add_slide(match.group(1))
    match = re.match(r"^save (?:the |this )?presentation as (.+)$", command, re.I)
    if match:
        return save_presentation(match.group(1))
    search = re.match(r"^(?:search (?:the web|web|google) for|google)\s+(.+)$", command, re.I)
    if search:
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(search.group(1)), new=2)
        return "Opened the web search."
    match = re.match(r"^(?:open|launch|visit|start)\s+(.+)$", command, re.I)
    if not match:
        return None
    target = re.split(r"\s+and\s+(?:then\s+)?(?:make|create|open|start)\b",
                      match.group(1), maxsplit=1, flags=re.I)[0].strip().strip('"').strip("'")
    name = normalized(target)
    if name in OFFICE:
        return office_action(name)
    if name in APPS:
        subprocess.Popen([APPS[name]])
        return f"Opened {target}."
    folders = {"downloads": "Downloads", "documents": "Documents", "desktop": "Desktop"}
    if name in folders:
        folder = Path.home() / folders[name]
        if folder.is_dir():
            os.startfile(str(folder))
            return f"Opened {target}."
        return f"I couldn't find your {target} folder."
    if name in {"browser", "default browser", "my browser", "the browser"}:
        webbrowser.open("https://www.google.com", new=2)
        return "Opened your default browser."
    if name in SITES:
        webbrowser.open("https://" + SITES[name], new=2)
        return f"Opened {target}."
    if re.fullmatch(r"(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#]\S*)?", target, re.I):
        url = target if re.match(r"^https?://", target, re.I) else "https://" + target
        webbrowser.open(url, new=2)
        return f"Opened {target} in your browser."
    if name.startswith("file ") or name.startswith("folder "):
        return None
    path = Path(os.path.expandvars(target)).expanduser()
    if path.is_absolute() and path.exists():
        if path.suffix.lower() == ".exe" and path.is_file():
            launch_exe(path)
            return f"Opened {path.name}."
        return None
    return open_app(target, notify)
