# AI Voice Assistant

## README – Offline Voice Assistant
You can share this document with anyone who wants to use the assistant. It explains what it does, how to set it up, and how to use it.

🎙️ Offline Voice Assistant for File Operations
A lightweight, fully offline voice assistant that runs in your Windows system tray. It listens for a wake word ("computer"), records your spoken command, transcribes it with Whisper, interprets it with a local LLM (phi3 via Ollama), and performs file operations like creating, reading, deleting, moving, or copying files.

No internet required after initial setup!

# Features
Wake word detection – say "computer" to activate (uses Porcupine, free access key required)

Voice Activity Detection (VAD) – records until you stop speaking (no fixed time limit)

Cancel command – say "cancel", "abort", "stop", etc. during your speech to abort the command

Offline transcription – uses Whisper (base.en model) locally

Command understanding – phi3 via Ollama interprets your request and outputs structured actions

File operations – create, read, delete, list folder, move, copy files

System tray icon – shows the assistant is running; right‑click for status or quit

Auto‑start – optional, runs when you log in to Windows

# Requirements
Operating System: Windows 10/11 (other OS may work but are not tested)

Python: 3.8 or newer

Hardware: Intel i7 7th gen, 16GB RAM (as tested; should run on similar or better)

Storage: ~5 GB for models (Whisper model ~150 MB, phi3 ~2‑3 GB)

Microphone: Working internal or external mic

## Installation
1. Install Python packages
Open a Command Prompt or PowerShell and run:

bash
pip install pystray pillow pyaudio pywhispercpp pvporcupine
2. Install Ollama and pull phi3
Download Ollama from ollama.ai and install it.

Open a terminal and run:

bash
ollama pull phi3
3. Download the Whisper model
Go to Hugging Face whisper.cpp models

Download ggml-base.en.bin

Place it in a folder you remember, e.g., C:\Users\YourName\Documents\whisper\models\

4. Get a free Porcupine access key
Sign up at Picovoice Console

Create an access key (it's free)

Copy the key – you'll paste it into the script

5. Download the script
Save the Python script (provided above) as voice_assistant.py

Open it in a text editor and update the configuration at the top:

WHISPER_MODEL_PATH – full path to your ggml-base.en.bin

PORCUPINE_ACCESS_KEY – paste your access key

Adjust WAKE_WORD if you want a different word (must match the keyword file if you use a custom one)

Optionally tweak ENERGY_THRESHOLD if the VAD is too sensitive or not sensitive enough

## Running the Assistant
Make sure Ollama is running in the background (it usually starts automatically after installation).

Open a terminal in the folder containing voice_assistant.py

Run:

bash
python voice_assistant.py
A blue icon with "AI" will appear in your system tray (near the clock).
The console will show Listening for wake word 'computer'...

Speak clearly: "computer" followed by your command, for example:

"create file called shopping.txt with content milk, eggs, bread"

"delete file old_notes.txt"

"list folder Documents"

"move file report.pdf to Archive"

"copy file image.png to Pictures"

If you change your mind while speaking, just say "cancel" (or any word from CANCEL_KEYWORDS) and the assistant will abort without executing anything.

To quit, right‑click the tray icon and select Quit.

# Auto‑start on Windows
After testing that everything works, uncomment the line # add_to_startup() near the bottom of the script (remove the #). Run the script once – it will create a batch file in your Windows Startup folder. From then on, the assistant will launch automatically when you log in.

# Customisation
Wake word: Change WAKE_WORD variable. If you use a custom Porcupine keyword file, set KEYWORD_PATH.

Cancel keywords: Edit the list CANCEL_KEYWORDS to add or remove trigger words.

VAD sensitivity: Adjust ENERGY_THRESHOLD (higher = less sensitive, lower = more sensitive). If the assistant cuts you off too early, lower the threshold; if it picks up background noise, raise it.

Recording length: SILENCE_DURATION controls how long of a pause ends recording. MAX_RECORD_SECONDS is a safety limit.

Whisper model: You can use a different model (tiny.en, small.en, etc.) by changing the model name in init_whisper() and downloading the corresponding .bin file.

# Troubleshooting
Problem	Possible Solution
ModuleNotFoundError	Run pip install for the missing package.
Porcupine access key error	Make sure you pasted your key in the script.
Wake word not detected	Check microphone; try a different wake word or download a custom .ppn from Picovoice.
Transcription is inaccurate	Use a larger Whisper model (e.g., small.en) or speak more clearly.
Ollama not found	Install Ollama and ensure it's in your PATH.
Assistant doesn't stop recording	Adjust ENERGY_THRESHOLD (lower if too sensitive, raise if not sensitive enough).
Cancel not working	Check that your spoken word exactly matches one in CANCEL_KEYWORDS (case‑insensitive).
## License
This script is provided as‑is under the MIT License. Feel free to modify and share.