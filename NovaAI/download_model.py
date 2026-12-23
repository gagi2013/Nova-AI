"""Download the small English streaming model during setup."""
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent / "models"
NAME = "vosk-model-small-en-us-0.15"
URL = f"https://alphacephei.com/vosk/models/{NAME}.zip"


def main():
    ROOT.mkdir(exist_ok=True)
    if (ROOT / NAME / "am" / "final.mdl").is_file():
        print("Streaming speech model already installed.")
        return
    print("Downloading the English streaming speech model (about 40 MB)...", flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        archive = Path(temp) / "model.zip"
        with urlopen(URL, timeout=120) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
        with ZipFile(archive) as zipped:
            zipped.extractall(temp)
        model = Path(temp) / NAME
        if not (model / "am" / "final.mdl").is_file():
            raise RuntimeError("The downloaded model is incomplete.")
        if (ROOT / NAME).exists():
            raise RuntimeError("An incomplete model folder exists. Remove it and retry setup.")
        shutil.move(str(model), str(ROOT / NAME))
    print("Streaming speech model installed.")


if __name__ == "__main__":
    main()
