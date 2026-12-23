"""Nova AI — a voice-first Windows popup assistant."""
import logging
import math
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from core import Chat, PICK_FILE, local_command, open_document
from voice import Listener
from speech import Speaker, get_mode, save_mode
from app_index import index, launch_exe
import startup

BG = "#20202d"
SURFACE = "#2c2c3d"
TEXT = "#f0eff9"
MUTED = "#b8b6cc"
ACCENT = "#a796ff"
COLORS = ("#9c7dff", "#738fff", "#59d6da", "#d48cff", "#ff90ba")


class AssistantWorker:
    def __init__(self, events):
        self.events = events
        self.jobs = queue.Queue()
        self.chat = Chat()
        self.voice = Speaker()
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            text, speak, mode = self.jobs.get()
            try:
                answer = local_command(text, lambda message: self.events.put(("progress", message)))
                if answer is None:
                    answer = self.chat.ask(text, lambda chunk: self.events.put(("answer_chunk", chunk)))
                if answer == PICK_FILE:
                    self.events.put(("pick_file", ""))
                    continue
                if isinstance(answer, tuple) and answer[0] == "choose_exe":
                    self.events.put(("choose_exe", answer[1]))
                    continue
                self.events.put(("answer", answer))
                if speak:
                    try:
                        self.voice.speak(answer, mode)
                    except Exception:
                        logging.exception("Speech output failed")
            except Exception as exc:
                logging.exception("Request failed")
                self.events.put(("answer", str(exc)))
            finally:
                self.events.put(("done", ""))


class Nova:
    def __init__(self, root):
        self.root = root
        root.withdraw()
        self.events = queue.Queue()
        self.listener = Listener(self.events)
        self.worker = AssistantWorker(self.events)
        self.expanded = False
        self.voice_session = False
        self.busy = False
        self.hide_timer = None
        self.speak = tk.BooleanVar(value=True)
        self.voice_mode = tk.StringVar(value=get_mode())
        self.autostart = tk.BooleanVar(value=startup.is_enabled())
        self.status = tk.StringVar(value="Loading speech model…")
        self.detail = tk.StringVar(value="What can I help you with?")
        self.panel = tk.Toplevel(root)
        self.panel.withdraw()
        self.panel.overrideredirect(True)
        self.panel.attributes("-topmost", True)
        self.panel.configure(bg=BG)
        self.logo = tk.PhotoImage(file=str(Path(__file__).with_name("nova-icon.png"))).subsample(4, 4)
        self.panel.bind("<Escape>", lambda e: self.hide())
        self.panel.protocol("WM_DELETE_WINDOW", self.hide)

        top = tk.Frame(self.panel, bg=BG)
        top.pack(fill="x", padx=14, pady=(10, 0))
        tk.Label(top, image=self.logo, bg=BG).pack(side="left", padx=(0, 8))
        self.button(top, "×", self.hide).pack(side="left")
        tk.Label(top, textvariable=self.status, bg=BG, fg=TEXT,
                 font=("Segoe UI", 11)).pack(side="left", expand=True)
        self.button(top, "Chat", self.toggle_chat).pack(side="right")
        self.button(top, "Listen", self.listen).pack(side="right", padx=(8, 0))
        self.button(top, "⋯", self.open_menu).pack(side="right", padx=8)

        self.wave = tk.Canvas(self.panel, height=55, bg=BG, bd=0, highlightthickness=0,
                              cursor="hand2")
        self.wave.pack(fill="x", padx=18)
        self.wave.bind("<Button-1>", lambda e: self.expand())
        tk.Label(self.panel, textvariable=self.detail, bg=BG, fg=MUTED,
                 font=("Segoe UI", 10), wraplength=390, justify="center").pack(
                     fill="x", padx=14, pady=(0, 10))

        self.chat_frame = tk.Frame(self.panel, bg=BG)
        self.log = tk.Text(self.chat_frame, bg=SURFACE, fg=TEXT, wrap="word",
                           font=("Segoe UI", 10), relief="flat", height=15,
                           padx=10, pady=10, state="disabled")
        self.log.pack(fill="both", expand=True)
        self.entry = tk.Entry(self.chat_frame, bg=SURFACE, fg=TEXT,
                              insertbackground=TEXT, font=("Segoe UI", 11), relief="flat")
        self.entry.pack(fill="x", ipady=8, pady=(8, 6))
        self.entry.bind("<Return>", lambda e: self.send())
        row = tk.Frame(self.chat_frame, bg=BG)
        row.pack(fill="x")
        self.button(row, "Listen", self.listen).pack(side="left")
        self.button(row, "Send", self.send).pack(side="left", padx=8)
        tk.Checkbutton(row, text="Speak replies", variable=self.speak, bg=BG, fg=TEXT,
                       activebackground=BG, selectcolor=SURFACE).pack(side="right")
        self.menu = tk.Menu(self.panel, tearoff=False)
        self.menu.add_command(label="Open chat", command=self.expand)
        self.menu.add_command(label="Pause / resume listening", command=self.toggle_listening)
        voice_menu = tk.Menu(self.menu, tearoff=False)
        voice_menu.add_radiobutton(label="Natural female", variable=self.voice_mode,
                                   value="natural", command=self.change_voice)
        if (Path(__file__).parent / "voices" / "en_US-lessac-medium.onnx").is_file():
            voice_menu.add_radiobutton(label="Previous female", variable=self.voice_mode,
                                       value="lessac", command=self.change_voice)
        voice_menu.add_radiobutton(label="Windows female", variable=self.voice_mode,
                                   value="windows", command=self.change_voice)
        self.menu.add_cascade(label="Voice", menu=voice_menu)
        self.menu.add_checkbutton(label="Start with Windows", variable=self.autostart,
                                  command=self.change_startup)
        self.menu.add_command(label="Hide", command=self.hide)
        self.menu.add_separator()
        self.menu.add_command(label="Exit Nova", command=self.quit)
        self.panel.bind("<Button-3>", self.context_menu)
        self.wave.bind("<Button-3>", self.context_menu)
        self.listener.start()
        index.start()
        self.status.set("Starting Nova…")
        self.detail.set("Loading the speech model. First launch may take a while.")
        if "--chat" in sys.argv:
            self.show(True)
        root.after(80, self.poll)
        root.after(30, self.animate)
        root.report_callback_exception = self.report_ui_error

    def trace(self, message):
        try:
            with Path(__file__).with_name("session-status.log").open("a", encoding="utf-8") as log:
                log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass

    def report_ui_error(self, kind, value, tb):
        import traceback
        self.trace("UI error: " + "".join(traceback.format_exception(kind, value, tb)))
        self.status.set("Nova encountered a window error")
        self.detail.set("See session-status.log for details.")
        self.panel.deiconify()
        self.panel.lift()

    def button(self, parent, label, command):
        return tk.Button(parent, text=label, command=command, bg=BG, fg=MUTED,
                         activebackground=SURFACE, activeforeground=TEXT,
                         relief="flat", bd=0, cursor="hand2", font=("Segoe UI", 10))

    def open_menu(self):
        x = self.panel.winfo_rootx() + self.panel.winfo_width() - 120
        y = self.panel.winfo_rooty() + 35
        try:
            self.menu.tk_popup(x, y)
        finally:
            self.menu.grab_release()

    def toggle_listening(self):
        if self.listener.enabled.is_set():
            self.listener.enabled.clear()
            self.status.set("Listening paused")
            self.detail.set("Use ⋯ to resume listening.")
            self.show(True)
        else:
            self.listener.enabled.set()
            self.status.set("Nova")
            self.detail.set("Say “Hey Nova” to begin.")
            self.schedule_hide(2500)

    def change_voice(self):
        try:
            save_mode(self.voice_mode.get())
        except OSError:
            logging.exception("Could not save voice preference")

    def change_startup(self):
        try:
            startup.set_enabled(self.autostart.get())
        except Exception as exc:
            self.autostart.set(startup.is_enabled())
            self.status.set("Startup setting failed")
            self.detail.set(str(exc))
            self.show(True)

    def show(self, expanded=False):
        self.expanded = expanded
        if expanded:
            self.chat_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        else:
            self.chat_frame.pack_forget()
        width = min(440 if expanded else 420, self.root.winfo_screenwidth() - 24)
        height = min(430, self.root.winfo_screenheight() - 60) if expanded else 135
        x = max(0, self.root.winfo_screenwidth() - width - 18)
        self.panel.geometry(f"{width}x{height}+{x}+18")
        self.panel.deiconify()
        self.panel.lift()
        if expanded:
            self.entry.focus_set()

    def cancel_timer(self):
        if self.hide_timer is not None:
            self.root.after_cancel(self.hide_timer)
            self.hide_timer = None

    def hide(self):
        self.cancel_timer()
        if not self.listener.enabled.is_set():
            self.show(True)
            return
        self.listener.cancel.set()
        self.voice_session = False
        self.panel.withdraw()
        self.expanded = False
        self.chat_frame.pack_forget()

    def expand(self):
        self.cancel_timer()
        self.show(True)

    def toggle_chat(self):
        if self.expanded:
            self.show(False)
        else:
            self.expand()

    def context_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def add(self, who, text):
        self.log.configure(state="normal")
        self.log.insert("end", f"{who}\n{text}\n\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def listen(self):
        if self.busy:
            return
        if not self.listener.enabled.is_set():
            self.listener.enabled.set()
        self.listener.listen_now.set()

    def send(self):
        text = self.entry.get().strip()
        if text and not self.busy:
            self.entry.delete(0, "end")
            self.submit(text)

    def submit(self, text):
        if self.busy:
            return
        self.cancel_timer()
        self.busy = True
        self.partial_answer = ""
        self.listener.paused.set()
        self.add("You", text)
        self.status.set("Thinking…")
        self.detail.set(text)
        self.show(self.expanded)
        self.worker.jobs.put((text, self.speak.get(), self.voice_mode.get()))

    def schedule_hide(self, ms):
        self.cancel_timer()
        if (not self.expanded or self.voice_session) and self.listener.enabled.is_set():
            self.hide_timer = self.root.after(ms, self.hide)

    def poll(self):
        try:
            self.process_events()
        except Exception:
            import traceback
            self.trace("Event handling error: " + traceback.format_exc())
            self.status.set("Nova encountered a window error")
            self.detail.set("See session-status.log for details.")
            self.panel.deiconify()
        finally:
            self.root.after(80, self.poll)

    def process_events(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind != "answer_chunk":
                self.trace("Event: " + kind)
            if kind == "wake":
                self.cancel_timer()
                self.voice_session = self.panel.state() == "withdrawn" or self.voice_session
                try:
                    self.root.bell()
                except tk.TclError:
                    pass
                self.status.set("Listening…")
                self.detail.set("What can I help you with?")
                self.show(self.expanded)
            elif kind == "ready":
                self.status.set("Nova is ready")
                self.detail.set("Say “Hey Nova” or click Listen. Click × to hide.")
            elif kind == "loading":
                self.status.set("Loading voice…")
                self.detail.set("Starting the microphone listener.")
            elif kind == "transcribing":
                self.status.set(value)
                self.detail.set("Understanding your request…")
            elif kind == "recognition_fallback":
                self.trace(value)
            elif kind == "listener_restart":
                self.trace(value)
                self.status.set("Restarting voice")
                self.detail.set(value)
                self.show(True)
            elif kind == "request":
                self.submit(value)
            elif kind == "answer_chunk":
                self.partial_answer += value
                self.status.set("Nova is replying…")
                self.detail.set(self.partial_answer[-150:].strip())
            elif kind == "answer":
                self.add("Nova", value)
                self.status.set("Nova")
                self.detail.set(value if len(value) <= 150 else value[:147] + "…")
            elif kind == "pick_file":
                self.expand()
                path = filedialog.askopenfilename(parent=self.panel, title="Choose a file",
                    filetypes=[("Documents and media", "*.txt *.pdf *.docx *.doc *.xlsx *.pptx *.csv *.png *.jpg *.jpeg *.gif *.webp *.mp3 *.mp4 *.wav")])
                try:
                    result = open_document(path) if path else "File selection canceled."
                except OSError as exc:
                    result = f"Could not open file: {exc}"
                self.add("Nova", result)
                self.detail.set(result)
            elif kind == "done":
                self.busy = False
                self.listener.paused.clear()
                self.schedule_hide(3000)
            elif kind == "idle":
                self.status.set("Nova")
                self.detail.set(value + " Click Listen to try again.")
                self.schedule_hide(2500)
            elif kind == "progress":
                self.status.set(value)
            elif kind == "choose_exe":
                self.expand()
                path = filedialog.askopenfilename(parent=self.panel, title="Choose the app executable",
                    initialdir=str(Path(value[0]).parent), filetypes=[("Applications", "*.exe")])
                if path:
                    try:
                        launch_exe(path)
                        self.add("Nova", "Opened the selected application.")
                    except (OSError, ValueError) as exc:
                        self.add("Nova", str(exc))
            elif kind == "voice_error":
                logging.error("%s", value)
                self.status.set("Voice unavailable")
                self.detail.set(value)
                self.show(True)

    def animate(self):
        if self.panel.state() != "withdrawn":
            self.wave.delete("all")
            width = max(self.wave.winfo_width(), 100)
            phase = time.monotonic() * 2.4
            level = min(self.listener.level * 160, 8) if self.status.get() == "Listening…" else 0
            for i, color in enumerate(COLORS):
                points = []
                for x in range(0, width + 4, 4):
                    envelope = math.sin(math.pi * min(x / width, 1)) ** 2
                    y = 27 + envelope * (12 + level) * math.sin(x / 23 + phase + i * 0.9)
                    points.extend((x, y))
                if len(points) >= 4:
                    self.wave.create_line(*points, fill=color, width=2, smooth=True)
        self.root.after(30, self.animate)

    def quit(self):
        self.listener.stopping.set()
        index.stop()
        self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(filename=Path(__file__).with_name("nova.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s")
    root = tk.Tk()
    Nova(root)
    root.mainloop()
