import os
import json
import subprocess
import tempfile
import wave
import datetime

import sounddevice as sd
import pyttsx3
from vosk import Model, KaldiRecognizer

# -----------------------------
# SETTINGS
# -----------------------------
WAKE_WORD = "legacy"
SAMPLE_RATE = 16000
CHANNELS = 1
RECORD_SECONDS = 4
QUESTION_SECONDS = 6
OLLAMA_MODEL = "gemma:2b"
VOSK_MODEL_PATH = r"C:\Users\lovem\legacy-ai\vosk-model-small-en-us-0.15"

# Optional: change these if needed
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
NOTEPAD_PATH = "notepad.exe"
CALCULATOR_CMD = "calc.exe"

# -----------------------------
# TEXT TO SPEECH
# -----------------------------
engine = pyttsx3.init()
engine.setProperty("rate", 170)

def speak(text):
    print(f"LEGACY: {text}")
    engine.say(text)
    engine.runAndWait()

# -----------------------------
# AUDIO RECORDING
# -----------------------------
def record_audio(seconds, samplerate=SAMPLE_RATE):
    print("Listening...")
    audio = sd.rec(
        int(seconds * samplerate),
        samplerate=samplerate,
        channels=CHANNELS,
        dtype="int16"
    )
    sd.wait()
    return audio

def save_wav(audio_data, samplerate=SAMPLE_RATE):
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    temp_filename = temp_file.name
    temp_file.close()

    with wave.open(temp_filename, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)  # int16 = 2 bytes
        wf.setframerate(samplerate)
        wf.writeframes(audio_data.tobytes())

    return temp_filename

# -----------------------------
# VOSK SPEECH MODEL
# -----------------------------
if not os.path.exists(VOSK_MODEL_PATH):
    raise FileNotFoundError(
        f"Vosk model not found at: {VOSK_MODEL_PATH}\n"
        "Download and extract the Vosk model into that folder."
    )

vosk_model = Model(VOSK_MODEL_PATH)

def transcribe_wav(wav_path):
    with wave.open(wav_path, "rb") as wf:
        rec = KaldiRecognizer(vosk_model, wf.getframerate())
        rec.SetWords(True)

        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            rec.AcceptWaveform(data)

        final_result = rec.FinalResult()
        result_json = json.loads(final_result)
        return result_json.get("text", "").strip()

# -----------------------------
# OLLAMA AI
# -----------------------------
def ask_ollama(prompt):
    try:
        result = subprocess.run(
            ["ollama", "run", OLLAMA_MODEL, prompt],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        if result.returncode != 0:
            return f"I hit an Ollama error: {result.stderr.strip()}"
        return result.stdout.strip()
    except Exception as e:
        return f"I could not reach Ollama: {e}"


from tavily_search import search_web

def handle_query(query):
    results = search_web(query, max_results=3)
    
    reply = []
    for r in results:
        reply.append(f"{r['title']}\n{r['url']}")
    
    return "\n\n".join(reply)

# -----------------------------
# SAFE COMMANDS
# -----------------------------
def open_chrome():
    if os.path.exists(CHROME_PATH):
        os.startfile(CHROME_PATH)
        return "Opening Chrome."
    return "I could not find Chrome in the default location."

def open_notepad():
    try:
        subprocess.Popen([NOTEPAD_PATH])
        return "Opening Notepad."
    except Exception as e:
        return f"I could not open Notepad: {e}"

def open_calculator():
    try:
        subprocess.Popen([CALCULATOR_CMD])
        return "Opening Calculator."
    except Exception as e:
        return f"I could not open Calculator: {e}"

def tell_time():
    now = datetime.datetime.now()
    return f"The time is {now.strftime('%I:%M %p')}."

def tell_date():
    today = datetime.datetime.now()
    return f"Today is {today.strftime('%A, %d %B %Y')}."

def handle_command(command_text):
    text = command_text.lower()

    if "open chrome" in text:
        return open_chrome()

    if "open notepad" in text:
        return open_notepad()

    if "open calculator" in text or "open calc" in text:
        return open_calculator()

    if "what time is it" in text or "tell me the time" in text:
        return tell_time()

    if "what date is it" in text or "tell me the date" in text or "today's date" in text:
        return tell_date()

    return None

# -----------------------------
# MAIN LOOP
# -----------------------------
def main():
    speak("Legacy is online.")

    while True:
        wake_audio = record_audio(RECORD_SECONDS)
        wake_wav = save_wav(wake_audio)

        try:
            heard = transcribe_wav(wake_wav)
        finally:
            if os.path.exists(wake_wav):
                os.remove(wake_wav)

        print(f"You said: {heard}")

        if WAKE_WORD in heard.lower():
            speak("Yes Lovemore, I am listening.")

            question_audio = record_audio(QUESTION_SECONDS)
            question_wav = save_wav(question_audio)

            try:
                question = transcribe_wav(question_wav)
            finally:
                if os.path.exists(question_wav):
                    os.remove(question_wav)

            print(f"Question: {question}")

            if not question.strip():
                speak("I did not catch that.")
                continue

            # First try command handling
            command_result = handle_command(question)
            if command_result is not None:
                speak(command_result)
                continue

            # Otherwise send to AI
            response = ask_ollama(question)
            speak(response)

if __name__ == "__main__":
    main()