"""Local chat and desktop actions for Nova."""
import json
import os
import re
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

MODEL = "llama3.2"
SYSTEM = "You are Nova, a helpful Windows voice assistant. Answer clearly and concisely."
PICK_FILE = "__NOVA_PICK_FILE__"


class Chat:
    def __init__(self):
        self.messages = [{"role": "system", "content": SYSTEM}]

    def ask(self, text, on_token=None):
        messages = self.messages + [{"role": "user", "content": text}]
        data = json.dumps({"model": MODEL, "messages": messages,
                           "stream": bool(on_token), "keep_alive": "15m"}).encode()
        request = Request("http://127.0.0.1:11434/api/chat", data=data,
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=180) as response:
                if on_token:
                    chunks = []
                    for line in response:
                        if not line.strip():
                            continue
                        item = json.loads(line)
                        if item.get("error"):
                            raise ValueError(item["error"])
                        chunk = item.get("message", {}).get("content", "")
                        if chunk:
                            chunks.append(chunk)
                            on_token(chunk)
                    answer = "".join(chunks).strip()
                else:
                    answer = json.load(response)["message"]["content"].strip()
                if not answer:
                    raise ValueError("Empty response")
        except (URLError, OSError, ValueError, KeyError) as exc:
            raise RuntimeError("Ollama is unavailable. Start Ollama and check that llama3.2 is downloaded.") from exc
        self.messages = [messages[0]] + messages[1:][-19:] + [
            {"role": "assistant", "content": answer}]
        return answer


SITES = {"youtube": "youtube.com", "chatgpt": "chatgpt.com",
         "google": "google.com", "wikipedia": "wikipedia.org", "reddit": "reddit.com"}
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe"}
DOCUMENTS = {".txt", ".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".csv",
             ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".mp4", ".wav"}


def open_document(value):
    """Open an explicitly named document, or report that it could not be found."""
    value = value.strip().strip('"').strip("'")
    path = Path(os.path.expandvars(value)).expanduser()
    candidates = [path] if path.is_absolute() else []
    home = Path.home()
    for folder in (home / "Desktop", home / "Documents", home / "Downloads",
                   home / "OneDrive" / "Desktop", home / "OneDrive" / "Documents"):
        candidates.append(folder / value)
    for candidate in candidates:
        if candidate.is_file() and candidate.suffix.lower() in DOCUMENTS:
            os.startfile(str(candidate))
            return f"Opened {candidate.name}."
    return "I couldn't find that document. Say 'open file' to choose it."


def local_command(text, notify=None):
    from desktop import desktop_command

    command = text.strip().rstrip(".!?").strip()
    command = re.sub(r"^(?:(?:can|could|would|will) you\s+)?(?:please\s+)?", "", command, flags=re.I)
    command = re.sub(r"\s+please$", "", command, flags=re.I).strip()
    lower = command.lower()
    if lower in {"time", "what time is it", "tell me the time"}:
        return datetime.now().strftime("The time is %I:%M %p.")
    if lower in {"date", "what is the date", "what's the date", "what day is it"}:
        return datetime.now().strftime("Today is %A, %B %d, %Y.")
    if lower == "help":
        return "Try 'open YouTube', 'open file', 'open Notepad', or ask me a question."
    if lower in {"open file", "open a file", "choose a file"}:
        return PICK_FILE
    file_match = re.match(r"^(?:open|launch)\s+(?:file\s+)?(.+)$", command, re.I)
    if file_match:
        candidate = file_match.group(1).strip().strip('"').strip("'")
        if not re.match(r"^https?://", candidate, re.I) and Path(candidate).suffix.lower() in DOCUMENTS:
            return open_document(candidate)
    result = desktop_command(command, notify)
    if result is not None:
        return result
    match = re.match(r"^(?:open|launch|visit)\s+(.+)$", command, re.I)
    if not match:
        return None
    target = match.group(1).strip().strip('"').strip("'")
    name = target.lower()
    if name.startswith("file "):
        return open_document(target[5:])
    if name.startswith("folder "):
        folder = Path(os.path.expandvars(target[7:].strip().strip('"'))).expanduser()
        if folder.is_absolute() and folder.is_dir():
            os.startfile(str(folder))
            return f"Opened {folder.name}."
        return "I couldn't find that folder. Please give its full path."
    if not re.match(r"^https?://", target, re.I) and Path(target).suffix.lower() in DOCUMENTS:
        return open_document(target)
    return f"I couldn't find an installed app called {target}. Say 'search the web for {target}' to search online."
