#!/usr/bin/env python3
"""
Offline Voice Assistant with Wake Word (Porcupine), Energy‑based VAD,
Whisper (offline), and Ollama (phi3). Includes cancel command.
"""

import os
import sys
import json
import subprocess
import threading
import time
import struct
import wave
import audioop
import re
from pathlib import Path

import pyaudio
import pvporcupine
import pystray
from PIL import Image, ImageDraw
from pywhispercpp.model import Model

# ======================= CONFIGURATION =======================
# CHANGE THESE TO MATCH YOUR SYSTEM

# Whisper model path (download from https://huggingface.co/ggerganov/whisper.cpp/tree/main)
WHISPER_MODEL_PATH = r"C:\Users\Virus\Documents\github\whisper.cpp\models\ggml-base.en.bin"

# Ollama model (must be pulled with 'ollama pull phi3')
OLLAMA_MODEL = "phi3"

# Wake word settings
WAKE_WORD = "computer"

# Porcupine Access Key – get a free one from https://console.picovoice.ai/
PORCUPINE_ACCESS_KEY = "YOUR_PROCPINE_ACCESS_KEY"

# Optional: Path to a custom keyword file (.ppn). If None, the built-in keyword will be used.
KEYWORD_PATH = None  # e.g., r"C:\path\to\computer_windows.ppn"

# VAD (Voice Activity Detection) settings – simple energy‑based
SILENCE_DURATION = 1.0       # Seconds of silence before stopping recording
MAX_RECORD_SECONDS = 60       # Safety limit
ENERGY_THRESHOLD = 300        # Adjust if too sensitive (lower = more sensitive) or not sensitive enough (raise)
FRAME_DURATION_MS = 50        # Duration of each audio chunk in milliseconds (20‑50 ms works well)

# Cancel keywords – if any of these words appear in the transcribed text, the command is aborted.
CANCEL_KEYWORDS = ["cancel", "abort", "stop", "never mind", "forget it"]

# ======================= GLOBALS =======================
assistant_running = True

# ======================= WAKE WORD DETECTION =======================
def wake_word_listener(callback):
    """
    Runs Porcupine in a separate thread, calling callback() when wake word detected.
    """
    if PORCUPINE_ACCESS_KEY == "your_access_key_here":
        print("ERROR: You must set your Porcupine access key in the script.")
        print("Get a free key from https://console.picovoice.ai/")
        return

    porcupine = None
    pa = None
    audio_stream = None

    try:
        # Determine keyword path
        keyword_file = None
        if KEYWORD_PATH and os.path.exists(KEYWORD_PATH):
            keyword_file = KEYWORD_PATH
        else:
            # Use built-in keyword by name
            print(f"Using built-in keyword '{WAKE_WORD}' (requires access key).")
            # No keyword path needed when using keywords list

        if keyword_file:
            porcupine = pvporcupine.create(
                access_key=PORCUPINE_ACCESS_KEY,
                keyword_paths=[keyword_file]
            )
        else:
            porcupine = pvporcupine.create(
                access_key=PORCUPINE_ACCESS_KEY,
                keywords=[WAKE_WORD]
            )

        pa = pyaudio.PyAudio()
        audio_stream = pa.open(
            rate=porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=porcupine.frame_length
        )

        print(f"Listening for wake word '{WAKE_WORD}'...")
        while assistant_running:
            pcm = audio_stream.read(porcupine.frame_length)
            pcm = struct.unpack_from("h" * porcupine.frame_length, pcm)
            keyword_index = porcupine.process(pcm)
            if keyword_index >= 0:
                print("Wake word detected!")
                callback()  # Trigger recording/processing

    except Exception as e:
        print(f"Porcupine error: {e}")
    finally:
        if audio_stream:
            audio_stream.close()
        if pa:
            pa.terminate()
        if porcupine:
            porcupine.delete()

# ======================= ENERGY‑BASED VAD (RECORDING) =======================
def record_audio_with_vad(silence_duration=SILENCE_DURATION,
                          fs=16000, filename="command.wav",
                          max_record_seconds=MAX_RECORD_SECONDS,
                          energy_threshold=ENERGY_THRESHOLD,
                          frame_duration_ms=FRAME_DURATION_MS):
    """
    Records audio until the speaker stops talking.
    Uses simple RMS energy to detect speech.
    """
    p = pyaudio.PyAudio()
    # Frame size in samples (must be multiple of 2 for 16-bit audio)
    frame_samples = int(fs * frame_duration_ms / 1000)
    stream = p.open(format=pyaudio.paInt16,
                    channels=1,
                    rate=fs,
                    input=True,
                    frames_per_buffer=frame_samples)

    print("Recording... (speak now)")
    frames = []
    silent_frames = 0
    speaking = False
    silence_frames_needed = int(silence_duration * 1000 / frame_duration_ms)
    max_frames = int(max_record_seconds * 1000 / frame_duration_ms)

    for _ in range(max_frames):
        chunk = stream.read(frame_samples)
        # Compute RMS energy
        rms = audioop.rms(chunk, 2)  # 2 bytes per sample (16-bit)

        if rms > energy_threshold:
            # Speech detected
            frames.append(chunk)
            silent_frames = 0
            if not speaking:
                speaking = True
                print("Speech detected...")
        else:
            if speaking:
                # Still in speaking state – include this silence to keep natural pauses
                frames.append(chunk)
                silent_frames += 1
                if silent_frames > silence_frames_needed:
                    print("Silence threshold reached, stopping.")
                    break
            # else: not speaking yet, ignore leading silence
    else:
        print("Max recording time reached.")

    stream.stop_stream()
    stream.close()
    p.terminate()

    # Save to WAV
    if frames:
        wf = wave.open(filename, 'wb')
        wf.setnchannels(1)
        wf.setsampwidth(p.get_sample_size(pyaudio.paInt16))
        wf.setframerate(fs)
        wf.writeframes(b''.join(frames))
        wf.close()
        return filename
    else:
        print("No speech detected.")
        return None

# ======================= TRANSCRIPTION (WHISPER) =======================
whisper_model = None

def init_whisper():
    global whisper_model
    if whisper_model is None:
        print("Loading Whisper model...")
        model_dir = os.path.dirname(WHISPER_MODEL_PATH) if WHISPER_MODEL_PATH else None
        whisper_model = Model('base.en', models_dir=model_dir, n_threads=4)
    return whisper_model

def transcribe_audio(file_path):
    model = init_whisper()
    segments = model.transcribe(file_path)
    return " ".join([seg.text for seg in segments])

# ======================= COMMAND INTERPRETATION (OLLAMA) =======================
def interpret_with_ollama(text):
    prompt = f"""Based on this user command, output a JSON object with 'action' and 'parameters'.
Command: '{text}'
Possible actions: create_file, read_file, delete_file, list_folder, move_file, copy_file, etc.
Example: {{"action": "create_file", "parameters": {{"filename": "ideas.txt", "content": "buy milk"}}}}
Output only the JSON:"""

    try:
        result = subprocess.run(
            ["ollama", "run", OLLAMA_MODEL, prompt],
            capture_output=True, text=True, encoding='utf-8', timeout=30
        )
        output = result.stdout.strip()
        # Extract JSON from the output (in case the model adds extra text)
        start = output.find('{')
        end = output.rfind('}') + 1
        if start != -1 and end > start:
            json_str = output[start:end]
            return json.loads(json_str)
        else:
            print("No JSON found in Ollama output:", output)
            return None
    except Exception as e:
        print(f"Ollama error: {e}")
        return None

# ======================= FILE OPERATIONS =======================
def execute_command(cmd):
    if not cmd:
        return
    action = cmd.get("action")
    params = cmd.get("parameters", {})

    try:
        if action == "create_file":
            filename = params.get("filename", "new_file.txt")
            content = params.get("content", "")
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"File created: {filename}")

        elif action == "read_file":
            filename = params.get("filename")
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    print(f.read())
            else:
                print(f"File not found: {filename}")

        elif action == "delete_file":
            filename = params.get("filename")
            if os.path.exists(filename):
                os.remove(filename)
                print(f"Deleted: {filename}")
            else:
                print(f"File not found: {filename}")

        elif action == "list_folder":
            folder = params.get("folder", ".")
            if os.path.exists(folder):
                files = os.listdir(folder)
                print("\n".join(files))
            else:
                print(f"Folder not found: {folder}")

        elif action == "move_file":
            src = params.get("source")
            dst = params.get("destination")
            if os.path.exists(src):
                os.rename(src, dst)
                print(f"Moved {src} to {dst}")
            else:
                print(f"Source not found: {src}")

        elif action == "copy_file":
            src = params.get("source")
            dst = params.get("destination")
            if os.path.exists(src):
                import shutil
                shutil.copy2(src, dst)
                print(f"Copied {src} to {dst}")
            else:
                print(f"Source not found: {src}")

        else:
            print(f"Unknown action: {action}")

    except Exception as e:
        print(f"File operation error: {e}")

# ======================= MAIN COMMAND PROCESSING =======================
def process_command_audio():
    """Record, transcribe, interpret, and execute a command."""
    audio_file = record_audio_with_vad(filename="temp_cmd.wav")
    if not audio_file:
        return

    print("Transcribing...")
    text = transcribe_audio(audio_file)
    print(f"You said: {text}")

    # Check for cancel keywords
    text_lower = text.lower()
    for keyword in CANCEL_KEYWORDS:
        # Use regex to match whole words (avoid partial matches like "stop" in "stopping")
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text_lower):
            print("Cancel keyword detected. Command aborted.")
            # Cleanup and return
            if os.path.exists(audio_file):
                os.remove(audio_file)
            return

    print("Interpreting with Ollama...")
    cmd = interpret_with_ollama(text)
    print(f"Command: {cmd}")

    if cmd:
        execute_command(cmd)

    # Cleanup
    if os.path.exists(audio_file):
        os.remove(audio_file)

def assistant_worker():
    """Run wake word listener; when triggered, process command."""
    wake_word_listener(process_command_audio)

# ======================= SYSTEM TRAY ICON =======================
def create_tray_image():
    width, height = 64, 64
    color1 = (0, 120, 215)  # Windows blue
    color2 = (255, 255, 255)
    image = Image.new('RGB', (width, height), color1)
    dc = ImageDraw.Draw(image)
    dc.rectangle([width//4, height//4, width*3//4, height*3//4], fill=color2)
    dc.text((width//2-10, height//2-10), "AI", fill=color1)
    return image

def on_quit(icon, item):
    global assistant_running
    assistant_running = False
    icon.stop()
    # Force exit after a short delay
    threading.Timer(1.0, os._exit, args=[0]).start()

def on_status(icon, item):
    print("Assistant is running (wake word: '{}')".format(WAKE_WORD))

def setup_tray():
    menu = (
        pystray.MenuItem("Status", on_status),
        pystray.MenuItem("Quit", on_quit),
    )
    icon = pystray.Icon("voice_assistant", create_tray_image(), "Voice Assistant", menu)
    icon.run()

# ======================= AUTO-START ON WINDOWS =======================
def add_to_startup():
    """Create a batch file in Windows Startup folder."""
    startup_folder = os.path.join(os.getenv('APPDATA'),
                                  r'Microsoft\Windows\Start Menu\Programs\Startup')
    bat_path = os.path.join(startup_folder, "voice_assistant.bat")
    script_path = os.path.abspath(sys.argv[0])
    with open(bat_path, 'w') as f:
        f.write(f'@echo off\npython "{script_path}"\n')
    print(f"Added to startup: {bat_path}")

# ======================= MAIN =======================
if __name__ == "__main__":
    # Check for access key
    if PORCUPINE_ACCESS_KEY == "your_access_key_here":
        print("\n*** ERROR: You must set your Porcupine access key ***")
        print("1. Go to https://console.picovoice.ai/ and sign up.")
        print("2. Create an access key (it's free).")
        print("3. Copy the key and paste it into the script where it says 'your_access_key_here'.\n")
        sys.exit(1)

    # Uncomment the next line after testing to enable auto-start
    # add_to_startup()

    # Start the assistant in a background thread
    assistant_thread = threading.Thread(target=assistant_worker, daemon=True)
    assistant_thread.start()

    # Run system tray (blocks main thread)
    setup_tray()