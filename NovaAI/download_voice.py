"""Install the local neural voice during setup."""
import json
from pathlib import Path
import shutil
from urllib.request import urlopen

VOICE_DIR = Path(__file__).with_name("voices")
NAME = "en_US-amy-medium"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/"


def main():
    VOICE_DIR.mkdir(exist_ok=True)
    for suffix in (".onnx", ".onnx.json"):
        name = NAME + suffix
        destination = VOICE_DIR / name
        if destination.is_file() and destination.stat().st_size > (1000000 if suffix == ".onnx" else 10):
            continue
        partial = VOICE_DIR / (name + ".part")
        print(f"Downloading {name} for Nova's local female voice…", flush=True)
        try:
            with urlopen(BASE + name, timeout=180) as response, partial.open("wb") as output:
                shutil.copyfileobj(response, output)
            if suffix == ".onnx.json":
                json.loads(partial.read_text(encoding="utf-8"))
            elif partial.stat().st_size < 1000000:
                raise RuntimeError("The voice model download is incomplete.")
            partial.replace(destination)
        finally:
            partial.unlink(missing_ok=True)
    print("Natural voice installed.")


if __name__ == "__main__":
    main()
