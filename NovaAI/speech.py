"""Local voice output with a natural female voice and a Windows fallback."""
import io
import json
import logging
from pathlib import Path
import wave
import winsound

ROOT = Path(__file__).resolve().parent
MODELS = {"natural": ROOT / "voices" / "en_US-amy-medium.onnx",
          "lessac": ROOT / "voices" / "en_US-lessac-medium.onnx"}
SETTINGS = ROOT / "voice-settings.json"
MODES = {"natural", "lessac", "windows"}


def get_mode():
    try:
        mode = json.loads(SETTINGS.read_text(encoding="utf-8")).get("voice")
        return mode if mode in MODES else "natural"
    except (OSError, ValueError, AttributeError):
        return "natural"


def save_mode(mode):
    if mode in MODES:
        SETTINGS.write_text(json.dumps({"voice": mode}), encoding="utf-8")


class Speaker:
    def __init__(self):
        self.piper = {}
        self.windows = None

    def speak(self, text, mode):
        if not text.strip():
            return
        if mode in MODELS:
            try:
                from piper_tts import PiperVoice, SynthesisConfig
                if mode not in self.piper:
                    self.piper[mode] = PiperVoice.load(MODELS[mode])
                buffer = io.BytesIO()
                with wave.open(buffer, "wb") as wav:
                    self.piper[mode].synthesize_wav(
                        text, wav, syn_config=SynthesisConfig(length_scale=1.0, volume=0.85,
                                                             sentence_silence=0.12))
                winsound.PlaySound(buffer.getvalue(), winsound.SND_MEMORY)
                return
            except Exception:
                logging.exception("Natural voice failed; using Windows voice")
        if self.windows is None:
            import pyttsx3
            self.windows = pyttsx3.init()
            voices = self.windows.getProperty("voices")
            female = next((v for v in voices if "zira" in (v.name + v.id).lower()), None)
            if female is None:
                female = next((v for v in voices if str(v.gender).lower() == "female"), None)
            if female:
                self.windows.setProperty("voice", female.id)
            self.windows.setProperty("rate", 165)
            self.windows.setProperty("volume", 0.9)
        self.windows.say(text)
        self.windows.runAndWait()
