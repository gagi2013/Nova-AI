"""Cache the English transcription model during setup or update."""
from faster_whisper import WhisperModel

if __name__ == "__main__":
    print("Preparing the English transcription model…", flush=True)
    WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=4)
    print("English transcription model is ready.")
