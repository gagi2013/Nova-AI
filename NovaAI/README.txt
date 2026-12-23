Nova AI for Windows
===================

Nova is a voice-first Windows assistant. Say "Hey Nova" to open the popup,
then speak your request. Click Chat to type instead.

Features
--------
- Local wake-word detection and English speech transcription
- Spoken replies with a choice of voices
- Open installed apps, websites, and supported documents
- Create PowerPoint presentations, Word documents, and Excel workbooks
- Ask general questions through Ollama
- Optional automatic startup when you sign in to Windows

Requirements
------------
- Windows and Python 3.12
- Ollama with the llama3.2 model for general AI questions
- Microsoft Office desktop apps for Office actions
- Internet access for initial setup and model downloads
- A working microphone and speakers

Setup
-----
1. Install Python 3.12 and Ollama.
2. Extract the Nova folder to a location you can write to.
3. Run setup.exe and follow the messages.
4. In PowerShell, run: ollama pull llama3.2
5. Open nova.exe. Wait for the speech models to load, then say "Hey Nova".

Examples
--------
- Open PowerPoint and make a new presentation.
- Open YouTube.
- Open Notepad.
- Open file.
- What time is it?

Controls
--------
Use the popup's three-dot menu to change the voice, manage Windows startup,
or exit Nova. The popup hides after a voice reply and listens for the wake
phrase again. Use chat.exe to open the typed chat directly.

Updating
--------
Exit Nova from the three-dot menu before replacing project files. Then run
update.exe. The .bat files provide alternate setup and update entry points.

Notes
-----
Speech recognition and voice output run locally after setup. Nova searches
accessible local drives for matching .exe apps and skips archive folders.
Windows may restrict access to some folders. If several apps match, Nova
asks you to choose. Logs and the executable index are stored beside the app.
