try:
    import streamlit as st
except Exception:
    # Streamlit not available: provide a minimal stub so the file can be parsed/run
    # in environments where Streamlit is not installed (e.g., linters or CI).
    class _DummySidebar:
        def header(self, *a, **k): pass
        def markdown(self, *a, **k): pass
        def button(self, *a, **k): return False

    class _DummySpinner:
        def __init__(self, *a, **k): pass
        def __enter__(self): return None
        def __exit__(self, *args): return False

    class _DummySt:
        def __init__(self):
            self.session_state = {}
            self.sidebar = _DummySidebar()

        def set_page_config(self, *a, **k): pass
        def title(self, *a, **k): pass
        def markdown(self, *a, **k): pass
        def header(self, *a, **k): pass
        def text_area(self, label, height=None, placeholder=None, key=None):
            if key:
                return self.session_state.get(key, "")
            return ""
        def error(self, *a, **k): print("ERROR:", *a)
        def debug(self, *a, **k): print("DEBUG:", *a)
        def selectbox(self, label, options, index=0, key=None):
            return options[index] if options else None
        def file_uploader(self, *a, **k): return None
        def button(self, *a, **k): return False
        def spinner(self, *a, **k): return _DummySpinner()
        def success(self, *a, **k): pass
        def audio(self, *a, **k): pass
        def download_button(self, *a, **k): pass

    st = _DummySt()
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
from dotenv import load_dotenv
# pydub is convenient but on some hosted platforms the `audioop` C-extension
# (used by pydub) isn't available. Import pydub optionally and fall back to
# using ffmpeg via subprocess if pydub cannot be imported.
try:
    from pydub import AudioSegment
    from pydub.utils import which as pydub_which
    PYDUB_AVAILABLE = True
except Exception:
    AudioSegment = None
    pydub_which = None
    PYDUB_AVAILABLE = False
import tempfile
import shutil
import subprocess

# Load environment variables
load_dotenv()

# ElevenLabs API details
ELEVEN_API_KEY = os.getenv("ELEVEN_API_KEY")
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech"

# --- DEBUG: show masked key and cwd in the running Streamlit app (remove when done) ---


# Predefined voices (ElevenLabs voice IDs)
VOICES = {
    "Rachel": "21m00Tcm4TlvDq8ikWAM",
    "Drew": "29vD33N1CtxCmqQRPOHJ",
    "Clyde": "2EiwWnXFnvU5JabPnv8n",
    "Paul": "5QodY9cu1k2xQHGtWzjv",
    "Domi": "AZnzlk1XvdvUeBnXmlld",
    "Dave": "CYw3kZ02Hs0563khs1Fj",
    "Fin": "D38z5RcWu1voky8WS1ja",
    "Sarah": "EXAVITQu4vr4xnSDxMaL",
    "Antoni": "ErXwobaYiN019PkySvjV",
    "Thomas": "GBv7mTt0atIp3Br8iCZE",
    "Charlie": "IKne3meq5aSn9XLyUdCD",
    "George": "JBFqnCBsd6RMkjVDRZzb",
    "Emily": "LcfcDJNUP1GQjkzn1xUU",
    "Elli": "MF3mGyEYCl7XYWbV9V6O",
    "Callum": "N2lVS1w4EtoT3dr4eOWO",
    "Patrick": "ODq5zmih8GrVes37Dizd",
    "Harry": "SOYHLrjzK2X1ezoPC6cr",
    "Liam": "TX3LPaxmHKxFdv7VOQHJ",
    "Dorothy": "ThT5KcBeYPX3keUQqHPh",
    "Josh": "TxGEqnHWrfWFTfGW9XjX",
    "Arnold": "VR6AewLTigWG4xSOukaG",
    "Charlotte": "XB0fDUnXU5powFXDhCwa",
    "Matilda": "XrExE9yKIg1WjnnlVkGX",
    "Matthew": "Yko7PKHZNXotIFUBG7I9",
    "James": "ZQe5CZNOzWyzPSCn5a3c",
    "Joseph": "Zlb1dXrM653N07WRdFW3",
    "Jeremy": "bVMeCyTHy58xNoL34h3p",
    "Michael": "flq6f7yk4E4fJM5XTYuZ",
    "Ethan": "g5CIjZEefAph4nQFvHAz",
    "Gigi": "jBpfuIE2acCO8z3wKNLl",
    "Freya": "jsCqWAovK2LkecY7zXl4",
    "Grace": "oWAxZDx7w5VEj9dCyTzz",
    "Daniel": "onwK4e9ZLuTAKqWW03F9",
    "Lily": "pFZP5JQG7iQjIQuC4Bku",
    "Serena": "pMsXgVXv3BLzUgSXRplE",
    "Adam": "pNInz6obpgDQGcFmaJgB",
    "Nicole": "piTKgcLEGmPE4e6mEKli",
    "Jessie": "t0jbNlBVZ17f02VDIeMI",
    "Ryan": "wViXBPUzp2ZZixB1xQuM",
    "Sam": "yoZ06aMxZJJ28mfd3POQ",
    "Glinda": "z9fAnlkpzviPz146aGWa",
    "Giovanni": "zcAOhNBS3c14rBihAFp1",
    "Mimi": "zrHiDhphv9ZnVXBqCLjz"
}

def generate_voice(text, voice_id):
    """Generate voice audio using ElevenLabs API."""
    # Prepare headers and payload
    headers = {
        "xi-api-key": ELEVEN_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg"
    }
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.8
        }
    }

    # Use a session with retries for transient network issues
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"]
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    try:
        # Set a connect timeout and a read timeout (connect, read)
        # Adjust values if you have a slow connection or large payloads
        timeout = (10, 120)
        resp = session.post(f"{ELEVEN_URL}/{voice_id}", headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
    except requests.exceptions.ConnectTimeout as e:
        st.error("Connection to ElevenLabs API timed out. Check your internet connection, firewall/proxy, or try again later.")
        st.debug(str(e))
        return None
    except requests.exceptions.HTTPError as e:
        # API returned an error response (4xx/5xx)
        try:
            err_text = resp.text
        except Exception:
            err_text = str(e)
        st.error(f"Error generating voice: {resp.status_code} - {err_text}")
        return None
    except requests.exceptions.RequestException as e:
        # Catch-all for other requests errors (DNS failure, refused connection, etc.)
        st.error(f"Network error while contacting ElevenLabs API: {e}")
        return None

    return resp.content

def mix_audio(voice_data, bg_music_data=None):
    """Mix voice with background music.

    Prefer pydub if available; otherwise use ffmpeg CLI to perform mixing so
    the app can run on hosts that don't provide the audioop C-extension.
    Returns path to the final mp3 file.
    """
    # Write voice to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as voice_file:
        voice_file.write(voice_data)
        voice_file_path = voice_file.name

    if bg_music_data:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as bg_file:
            bg_file.write(bg_music_data)
            bg_file_path = bg_file.name
    else:
        bg_file_path = None

    final_path = None

    if PYDUB_AVAILABLE and AudioSegment is not None:
        # Use pydub if it's available
        try:
            voice_audio = AudioSegment.from_mp3(voice_file_path)
            if bg_file_path:
                bg_music = AudioSegment.from_mp3(bg_file_path)
                bg_music = bg_music - 15
                final = bg_music.overlay(voice_audio)
            else:
                final = voice_audio

            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as final_file:
                final.export(final_file.name, format="mp3")
                final_path = final_file.name
        finally:
            if bg_file_path:
                try:
                    os.unlink(bg_file_path)
                except Exception:
                    pass
            try:
                os.unlink(voice_file_path)
            except Exception:
                pass
        return final_path

    # Otherwise, use ffmpeg CLI to mix the audio (amix).
    # Ensure ffmpeg is available
    # Use pydub_which if available, otherwise shutil.which
    if PYDUB_AVAILABLE and pydub_which:
        ffmpeg_cmd = pydub_which("ffmpeg")
    else:
        ffmpeg_cmd = shutil.which("ffmpeg")

    if not ffmpeg_cmd:
        # Clean up temporary files and raise an informative error
        if bg_file_path:
            try:
                os.unlink(bg_file_path)
            except Exception:
                pass
        try:
            os.unlink(voice_file_path)
        except Exception:
            pass
        raise RuntimeError("ffmpeg is required for audio mixing but was not found on PATH")

    # Build ffmpeg command. We reduce background volume and mix with voice.
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as out_file:
        out_path = out_file.name

    try:
        if bg_file_path:
            # Use filter_complex: reduce bg volume to -15dB (volume=0.18) then amix
            cmd = [
                ffmpeg_cmd,
                '-y',
                '-i', bg_file_path,
                '-i', voice_file_path,
                '-filter_complex', "[0:a]volume=0.18[a0];[a0][1:a]amix=inputs=2:duration=first:dropout_transition=2,volume=1",
                '-c:a', 'libmp3lame',
                '-q:a', '4',
                out_path,
            ]
        else:
            # No bg music, just re-encode voice to ensure consistent mp3
            cmd = [
                ffmpeg_cmd,
                '-y',
                '-i', voice_file_path,
                '-c:a', 'libmp3lame',
                '-q:a', '4',
                out_path,
            ]

        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        final_path = out_path
    finally:
        # remove inputs
        if bg_file_path:
            try:
                os.unlink(bg_file_path)
            except Exception:
                pass
        try:
            os.unlink(voice_file_path)
        except Exception:
            pass

    return final_path

# Streamlit UI
st.set_page_config(page_title="🎙️ AI Brand Storytelling & Podcast Generator", page_icon="🎙️")

st.title("🎙️ AI Brand Storytelling & Podcast Generator")

st.markdown("---")

# Input Script
st.header("📝 Input Script")

# Initialize the session state key before creating the widget to avoid
# "Cannot assign to st.session_state[...] after widget with the same key is created" errors.
if "script" not in st.session_state:
    st.session_state["script"] = ""

script = st.text_area("Enter your brand message or script:", height=150, placeholder="Welcome to our brand...", key="script")


# Check that ffmpeg/ffprobe are available for pydub. pydub relies on ffmpeg
# being installed and available on PATH; otherwise calls such as
# AudioSegment.from_mp3(...) will attempt to spawn ffmpeg/ffprobe and fail
# with a subprocess/CreateProcess error (the stack you saw).
def _ensure_ffmpeg_available():
    # Try using pydub's which() if available, otherwise fall back to shutil.which.
    if PYDUB_AVAILABLE and pydub_which:
        ffmpeg_path = pydub_which("ffmpeg")
        ffprobe_path = pydub_which("ffprobe")
    else:
        ffmpeg_path = shutil.which("ffmpeg")
        ffprobe_path = shutil.which("ffprobe")

    if not ffmpeg_path:
        return False, ffmpeg_path, ffprobe_path

    # Configure pydub if it's available
    if PYDUB_AVAILABLE and AudioSegment is not None:
        try:
            AudioSegment.converter = ffmpeg_path
            if ffprobe_path:
                AudioSegment.ffprobe = ffprobe_path
        except Exception:
            pass

    return True, ffmpeg_path, ffprobe_path

# Run the check and show a friendly error + instructions if missing.
_ffmpeg_ok, _ffmpeg_path, _ffprobe_path = _ensure_ffmpeg_available()
if not _ffmpeg_ok:
    st.error(
        "ffmpeg/ffprobe not found. This app requires ffmpeg to be installed and available on your PATH.\n"
        "On Windows, install ffmpeg and add its `bin` folder to your PATH (for example: C:\\ffmpeg\\bin\\ffmpeg.exe).\n"
        "You can download ffmpeg from https://ffmpeg.org/download.html or use a package manager like choco/scoop."
    )
    st.markdown("**Quick install (Windows)**:\n1. Download the static build from ffmpeg.org or install via Chocolatey: `choco install ffmpeg`\n2. Add the ffmpeg `bin` folder to your PATH and restart PowerShell/VS Code.\n3. Re-run the app.")
    # Stop further execution so user doesn't hit the subprocess error again.
    st.stop()

# Choose Voice
st.header("🗣️ Choose Voice")
voice_name = st.selectbox("Select a voice:", list(VOICES.keys()))

# Add Background Music
st.header("🎶 Add Background Music (Optional)")
bg_music = st.file_uploader("Upload background music (MP3):", type=["mp3"])

# Generate Podcast
st.header("⚙️ Generate & Download Podcast")

if st.button("🎧 Generate Podcast"):
    if not script.strip():
        st.error("Please enter a script.")
    elif not ELEVEN_API_KEY:
        st.error("ElevenLabs API key not found. Please set ELEVEN_API_KEY in .env file.")
    else:
        with st.spinner("Generating voice-over..."):
            voice_data = generate_voice(script, VOICES[voice_name])
            if voice_data:
                with st.spinner("Mixing audio..."):
                    bg_data = bg_music.read() if bg_music else None
                    final_path = mix_audio(voice_data, bg_data)

                st.success("Voice-over generated successfully!")

                # Play audio
                with open(final_path, "rb") as f:
                    audio_bytes = f.read()
                st.audio(audio_bytes, format="audio/mp3")

                # Download button
                st.download_button(
                    label="⬇️ Download Podcast",
                    data=audio_bytes,
                    file_name="final_podcast.mp3",
                    mime="audio/mpeg"
                )

                # Clean up
                os.unlink(final_path)
            else:
                st.error("Failed to generate voice-over.")

# Sidebar
st.sidebar.header("About this App")
st.sidebar.markdown("""
This app uses ElevenLabs AI to generate voice-overs for your brand stories and podcasts.
- Enter your script
- Choose a voice
- Optionally add background music
- Generate and download your podcast!
""")

# Example script button
example_script = "Welcome to ElevenLabs, where AI meets creativity. Discover the power of voice synthesis and bring your ideas to life with stunning audio quality."

def _load_example_script():
    """Callback to safely set the example script into session state.

    Using on_click prevents modifying session_state after the widget with the
    same key has been created during the same run.
    """
    st.session_state["script"] = example_script

# Use the on_click callback so Streamlit updates session state safely.
st.sidebar.button("Load Example Script", on_click=_load_example_script)