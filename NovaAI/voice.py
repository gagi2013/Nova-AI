"""Streaming local wake recognition and dictation."""
import json
import faulthandler
import multiprocessing
from collections import deque
import os
from pathlib import Path
import queue
import re
import threading
import time

RATE = 16000
BLOCK = 1600
MODEL = Path(__file__).with_name("models") / "vosk-model-small-en-us-0.15"
WAKE = re.compile(r"\b(?:hey|hi|hay)[,\s]+(?:nova|no va)\b", re.I)


class _AudioListener:
    def __init__(self, events, paused, enabled, stopping, listen_now, cancel, level):
        self.events = events
        self.paused = paused
        self.enabled = enabled
        self.stopping = stopping
        self.listen_now = listen_now
        self.cancel = cancel
        self.level = level
        self.frames = queue.Queue(maxsize=60)

    def drain(self):
        while True:
            try:
                self.frames.get_nowait()
            except queue.Empty:
                return

    def wake(self):
        self.events.put(("wake", "Listening…"))

    def run(self):
        try:
            import numpy as np
            import sounddevice as sd
            from vosk import KaldiRecognizer, Model, SetLogLevel

            if not MODEL.is_dir():
                raise RuntimeError("Speech model missing. Exit Nova and run update.bat.")
            SetLogLevel(-1)
            self.events.put(("loading", "Loading streaming speech model…"))
            model = Model(str(MODEL))
            whisper = None
            try:
                from faster_whisper import WhisperModel
                whisper = WhisperModel("base", device="cpu", compute_type="int8",
                                       cpu_threads=min(4, os.cpu_count() or 2),
                                       local_files_only=True)
            except Exception:
                self.events.put(("recognition_fallback", "Whisper is unavailable. "
                                 "Run update.exe to install the English model."))

            def recognizer():
                return KaldiRecognizer(model, RATE)

            processing = threading.Event()

            def callback(indata, frames, timing, status):
                if self.paused.is_set() or processing.is_set() or not self.enabled.is_set():
                    return
                try:
                    self.frames.put_nowait(bytes(indata))
                except queue.Full:
                    pass

            rec = recognizer()
            mode = "wake"
            pieces = []
            speech_started = False
            wake_prefix = False
            pre_roll = deque(maxlen=20)
            command_audio = []
            activated_by_wake = False
            wake_time = 0.0
            last_voice = 0.0
            mode_started = time.monotonic()
            reset = False
            with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16",
                                   blocksize=BLOCK, callback=callback):
                self.events.put(("ready", "Waiting for “Hey Nova”"))
                while not self.stopping.is_set():
                    if self.paused.is_set() or not self.enabled.is_set():
                        self.drain()
                        reset = True
                        time.sleep(0.05)
                        continue
                    if reset or self.cancel.is_set():
                        self.cancel.clear()
                        self.drain()
                        rec = recognizer()
                        mode, pieces, speech_started = "wake", [], False
                        wake_prefix = False
                        pre_roll.clear()
                        command_audio = []
                        activated_by_wake = False
                        reset = False
                    if self.listen_now.is_set():
                        self.listen_now.clear()
                        self.drain()
                        rec = recognizer()
                        mode, pieces, speech_started = "command", [], False
                        wake_prefix = False
                        activated_by_wake = False
                        command_audio = []
                        mode_started = time.monotonic()
                        self.wake()
                    try:
                        frame = self.frames.get(timeout=0.15)
                    except queue.Empty:
                        continue
                    now = time.monotonic()
                    samples = np.frombuffer(frame, dtype=np.int16).astype("float32")
                    self.level.value = float(np.sqrt(np.mean(samples * samples)) / 32768)
                    voiced = self.level.value > 0.006
                    if mode == "wake":
                        pre_roll.append(frame)
                    else:
                        command_audio.append(frame)
                    final = rec.AcceptWaveform(frame)
                    result = json.loads(rec.Result() if final else rec.PartialResult())
                    text = result.get("text" if final else "partial", "").strip()
                    if mode == "wake":
                        match = WAKE.search(text)
                        if match:
                            remainder = text[match.end():].strip()
                            mode, pieces, speech_started = "command", [], False
                            wake_prefix = not final
                            activated_by_wake = True
                            wake_time = now
                            command_audio = list(pre_roll)
                            pre_roll.clear()
                            mode_started = now
                            self.wake()
                            if remainder and final:
                                pieces.append(remainder)
                                speech_started = True
                                last_voice = now
                        continue
                    if wake_prefix:
                        match = WAKE.search(text)
                        text = text[match.end():].strip() if match else ""
                        if final:
                            wake_prefix = False
                    if voiced and (not wake_prefix or text or
                                   (activated_by_wake and now - wake_time > 0.35)):
                        speech_started = True
                        last_voice = now
                    if final and text:
                        pieces.append(text)
                    finished = speech_started and (now - last_voice > 0.55 or
                                                     now - mode_started > 15)
                    if finished:
                        if not final:
                            tail = json.loads(rec.FinalResult()).get("text", "").strip()
                            if wake_prefix:
                                match = WAKE.search(tail)
                                tail = tail[match.end():].strip() if match else ""
                            if tail:
                                pieces.append(tail)
                        answer = " ".join(pieces).strip()
                        if whisper is not None and command_audio:
                            processing.set()
                            self.events.put(("transcribing", "Transcribing request…"))
                            try:
                                audio = np.frombuffer(b"".join(command_audio), dtype=np.int16)
                                audio = audio.astype("float32") / 32768.0
                                segments, _ = whisper.transcribe(
                                    audio, language="en", beam_size=1, vad_filter=True,
                                    condition_on_previous_text=False)
                                improved = " ".join(s.text.strip() for s in segments).strip()
                                if activated_by_wake:
                                    match = WAKE.search(improved)
                                    if match:
                                        improved = improved[match.end():].lstrip(" ,.!?")
                                if improved and not WAKE.fullmatch(improved.strip(" ,.!?")):
                                    answer = improved
                            except Exception:
                                pass
                            finally:
                                self.drain()
                                processing.clear()
                        if self.paused.is_set() or not self.enabled.is_set():
                            mode, pieces, speech_started = "wake", [], False
                            continue
                        rec = recognizer()
                        mode, pieces, speech_started = "wake", [], False
                        command_audio = []
                        pre_roll.clear()
                        if answer:
                            self.paused.set()
                            self.events.put(("request", answer))
                        else:
                            self.events.put(("idle", "No speech detected."))
                    elif not speech_started and now - mode_started > 8:
                        rec = recognizer()
                        mode, pieces = "wake", []
                        self.events.put(("idle", "No speech heard. Say “Hey Nova” to retry."))
        except Exception as exc:
            self.events.put(("voice_error", f"Voice unavailable: {exc}"))


def _audio_process(events, paused, enabled, stopping, listen_now, cancel, level):
    # Native audio libraries run separately from the desktop window.
    try:
        with Path(__file__).with_name("voice-crash.log").open("a", buffering=1) as log:
            faulthandler.enable(file=log, all_threads=True)
            try:
                _AudioListener(events, paused, enabled, stopping, listen_now, cancel, level).run()
            finally:
                faulthandler.disable()
    except Exception as exc:
        events.put(("voice_error", f"Voice could not start: {exc}"))


class Listener:
    def __init__(self, events):
        self.events = events
        self.context = multiprocessing.get_context("spawn")
        self.paused = self.context.Event()
        self.enabled = self.context.Event()
        self.enabled.set()
        self.stopping = self.context.Event()
        self.listen_now = self.context.Event()
        self.cancel = self.context.Event()
        # The UI must never wait on a lock held by an audio process that exited.
        self._level = self.context.Value("d", 0.0, lock=False)

    @property
    def level(self):
        return self._level.value

    def start(self):
        threading.Thread(target=self._supervise, daemon=True).start()

    def _supervise(self):
        for attempt in range(2):
            messages = self.context.Queue()
            process = self.context.Process(
                target=_audio_process,
                args=(messages, self.paused, self.enabled, self.stopping,
                      self.listen_now, self.cancel, self._level),
                daemon=True)
            try:
                process.start()
                while process.is_alive() and not self.stopping.is_set():
                    try:
                        self.events.put(messages.get(timeout=0.15))
                    except queue.Empty:
                        pass
                if self.stopping.is_set():
                    process.join(timeout=2)
                    if process.is_alive():
                        process.terminate()
                    return
                process.join()
                while True:
                    try:
                        self.events.put(messages.get_nowait())
                    except queue.Empty:
                        break
                if process.exitcode == 0:
                    return
                if attempt == 0:
                    self.events.put(("listener_restart", f"Voice listener exited ({process.exitcode}); restarting…"))
                else:
                    self.events.put(("voice_error", "The voice listener stopped unexpectedly. "
                                     "See voice-crash.log and restart Nova."))
            except Exception as exc:
                self.events.put(("voice_error", f"Voice could not start: {exc}"))
                return
            finally:
                messages.close()
