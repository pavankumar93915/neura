"""NEURA voice: record from the microphone, transcribe with Gemini, speak in a female voice.

Listening needs (optional):  python -m pip install sounddevice numpy
Natural voice (optional):    python -m pip install edge-tts      (needs internet)
Without edge-tts, NEURA speaks with a female voice built into Windows.

Settings (PowerShell, then restart NEURA):
  $env:NEURA_EDGE_VOICE = "en-US-AriaNeural"      natural voice name
  $env:NEURA_EDGE_RATE  = "+15%"                  natural voice speed ("-10%" slower, "+20%" faster)
  $env:NEURA_VOICE      = "Microsoft Zira Desktop"  Windows voice name (see /voices)
  $env:NEURA_RATE       = "2"                     Windows voice speed, -10 to 10
  $env:NEURA_VOICE_ENGINE = "windows"             force the built-in Windows voice
"""
import io
import os
import re
import subprocess
import tempfile
import threading
import wave

from google.genai import types

SAMPLE_RATE = 16000
BUSY = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "overloaded")
EDGE_VOICE = os.environ.get("NEURA_EDGE_VOICE", "en-US-AriaNeural")
EDGE_RATE = os.environ.get("NEURA_EDGE_RATE", "+0%")
_speaking = None                  # the running player process
_token = {"cancel": False}        # lets stop_speaking() cancel a reply that is still being prepared


# ------------------------------------------------------------------ listening
def available() -> bool:
    try:
        import numpy  # noqa: F401
        import sounddevice  # noqa: F401
        return True
    except Exception:
        return False


def to_wav(pcm: bytes) -> bytes:
    """Wrap raw 16-bit mono audio in a WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def record_until_enter() -> bytes:
    """Record from the default microphone until the user presses Enter. Returns WAV bytes."""
    import numpy as np
    import sounddevice as sd

    frames = []

    def callback(indata, n_frames, time_info, status):
        frames.append(indata.copy())

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=callback):
        input()
    if not frames:
        return b""
    return to_wav(np.concatenate(frames).tobytes())


def transcribe(client, models, wav: bytes) -> str:
    """Turn speech into text using Gemini. Tries each model if one is busy."""
    if len(wav) < 4000:  # under about a tenth of a second of audio
        return ""
    prompt = ("Transcribe this speech exactly as spoken, in the language spoken. "
              "Reply with only the transcript and nothing else. "
              "If there is no clear speech, reply with exactly: NO_SPEECH")
    for model in models:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=wav, mime_type="audio/wav"), prompt],
            )
            text = (resp.text or "").strip()
            return "" if text == "NO_SPEECH" else text
        except Exception as e:
            if any(k in str(e) for k in BUSY):
                continue
            raise
    return ""


# ------------------------------------------------------------------ speaking
def clean_for_speech(text: str, limit: int = 600) -> str:
    """Remove markdown, citations, code and links so the voice reads naturally."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"\[S\d+\]", "", text)
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"[*#`_|>]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        cut = text[:limit]
        end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        text = cut[: end + 1] if end > 100 else cut
    return text


def edge_available() -> bool:
    try:
        import edge_tts  # noqa: F401
        return True
    except Exception:
        return False


def engine_name() -> str:
    if os.environ.get("NEURA_VOICE_ENGINE", "auto").lower() != "windows" and edge_available():
        return f"natural voice ({EDGE_VOICE})"
    return "built-in Windows voice"


def stop_speaking() -> None:
    global _speaking
    _token["cancel"] = True
    if _speaking and _speaking.poll() is None:
        _speaking.terminate()
    _speaking = None


WINDOWS_SCRIPT = (
    "Add-Type -AssemblyName System.Speech; "
    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$picked = $false; "
    "if ($env:NEURA_VOICE) { try { $s.SelectVoice($env:NEURA_VOICE); $picked = $true } catch {} }; "
    "if (-not $picked) { try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) } catch {} }; "
    "if ($env:NEURA_RATE) { try { $s.Rate = [int]$env:NEURA_RATE } catch {} }; "
    "$s.Speak($env:NEURA_SAY)"
)
PLAY_SCRIPT = (
    "Add-Type -AssemblyName presentationCore; "
    "$p = New-Object System.Windows.Media.MediaPlayer; "
    "$p.Open([uri]$env:NEURA_MP3); $p.Play(); $t = 0; "
    "while (-not $p.NaturalDuration.HasTimeSpan -and $t -lt 60) { Start-Sleep -Milliseconds 100; $t++ }; "
    "if ($p.NaturalDuration.HasTimeSpan) { "
    "Start-Sleep -Milliseconds ([int]$p.NaturalDuration.TimeSpan.TotalMilliseconds + 400) }"
)


def list_voices() -> str:
    """Names of the voices installed in Windows."""
    if os.name != "nt":
        return "Voice listing works on Windows only."
    script = ("Add-Type -AssemblyName System.Speech; "
              "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
              "ForEach-Object { $_.VoiceInfo.Name + ' (' + $_.VoiceInfo.Gender + ', ' + $_.VoiceInfo.Culture + ')' }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                         capture_output=True, text=True, timeout=20, creationflags=0x08000000)
    return out.stdout.strip() or "No voices found."


def _run(script: str, **env) -> None:
    global _speaking
    _speaking = subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", script],
        env={**os.environ, **env},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=0x08000000,  # no console window
    )


def _speak_windows(text: str) -> None:
    _run(WINDOWS_SCRIPT, NEURA_SAY=text)


def _speak_natural(text: str, token: dict) -> bool:
    """Make an mp3 with a natural neural voice and play it. Returns False if it failed."""
    try:
        import asyncio
        import edge_tts
        path = os.path.join(tempfile.gettempdir(), "neura_say.mp3")
        asyncio.run(edge_tts.Communicate(text, EDGE_VOICE, rate=EDGE_RATE).save(path))
    except Exception:
        return False
    if token["cancel"]:
        return True
    _run(PLAY_SCRIPT, NEURA_MP3=path)
    return True


def speak(text: str) -> None:
    """Read text aloud in a female voice without blocking. Falls back to the Windows voice."""
    global _token
    stop_speaking()
    text = clean_for_speech(text)
    if not text or os.name != "nt":
        return
    token = _token = {"cancel": False}
    use_natural = (os.environ.get("NEURA_VOICE_ENGINE", "auto").lower() != "windows"
                   and edge_available())

    def work():
        if use_natural and _speak_natural(text, token):
            return
        if not token["cancel"]:
            _speak_windows(text)

    threading.Thread(target=work, daemon=True).start()