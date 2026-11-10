# speech.py
# Job of this file: turn a voice note (audio) into text.
#   1. Sarvam AI first. It is built for Indian languages and mixed Hinglish speech.
#   2. Gemini as the fallback, when there is no Sarvam key or Sarvam fails.
# The audio is only ever held in memory. It is never saved to disk or to the database.
# The speech provider must never break the app: every Sarvam problem is logged
# and Gemini takes over.

import base64
import logging
from dataclasses import dataclass

import requests
from langchain_core.messages import HumanMessage

from app.config import SARVAM_API_KEY
from app.llm import get_llm, is_rate_limit_error, message_text
from app.tracing import traced

logger = logging.getLogger(__name__)

# ---------- Rules for the uploaded audio ----------
MAX_AUDIO_BYTES = 5 * 1024 * 1024  # about 5 MB
MIN_AUDIO_BYTES = 1024             # smaller than this is just a tap on the button
MAX_SECONDS = 30                   # Sarvam's real-time API limit (the website stops recording here)

# ---------- Sarvam settings (from https://docs.sarvam.ai, speech to text API) ----------
SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_MODEL = "saaras:v3"   # the model that has the "mode" option
SARVAM_MODE = "translit"     # writes Hindi words in Roman letters, which is Hinglish
SARVAM_TIMEOUT_SECONDS = 20

GEMINI_NO_SPEECH = "NO_SPEECH"
GEMINI_PROMPT = (
    "This is a voice note from the owner of a small kirana shop in India. "
    "Write down exactly what is said. The speech is Hindi, English or Hinglish: "
    "write Hindi words in Roman letters (for example 'chawal', 'udhaar'), keep numbers as digits, "
    "and do not translate, summarise or add anything. "
    f"If there is no speech at all, answer with exactly {GEMINI_NO_SPEECH}."
)


class AudioRejected(Exception):
    """The upload is not acceptable. `status` is the HTTP status and `code` says why."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


class SpeechError(Exception):
    """Transcription did not work. `code` is "no_speech", "busy" or "unavailable"."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class Transcript:
    """The words that were spoken, and which provider heard them ("sarvam" or "gemini")."""

    text: str
    provider: str


def base_mime(content_type: str | None) -> str:
    """'audio/webm;codecs=opus' becomes 'audio/webm' (providers want the plain type)."""
    return (content_type or "").split(";")[0].strip().lower()


def validate_audio(content_type: str | None, size: int) -> None:
    """
    Checks the upload before any provider sees it.
    Raises AudioRejected: 415 for a wrong type, 413 when too big, 400 when too short.
    Browsers sometimes label audio-only WebM or MP4 recordings as "video/...", so those are allowed too.
    """
    mime = base_mime(content_type)
    if not (mime.startswith("audio/") or mime in {"video/webm", "video/mp4"}):
        raise AudioRejected(415, "unsupported_type")
    if size > MAX_AUDIO_BYTES:
        raise AudioRejected(413, "too_large")
    if size < MIN_AUDIO_BYTES:
        raise AudioRejected(400, "too_short")


def _transcribe_sarvam(audio: bytes, mime: str) -> str:
    """
    Sends the audio to Sarvam AI and returns the text it heard (can be empty).
    Raises for network problems, timeouts and error answers, so the caller can fall back.
    """
    response = requests.post(
        SARVAM_URL,
        headers={"api-subscription-key": SARVAM_API_KEY or ""},
        files={"file": ("voice-note", audio, mime)},
        data={"model": SARVAM_MODEL, "mode": SARVAM_MODE, "language_code": "unknown"},
        timeout=SARVAM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return str(response.json().get("transcript") or "").strip()


def _transcribe_gemini(audio: bytes, mime: str) -> str:
    """Asks Gemini (same key and model as the chat) to write down the audio. Returns '' for silence."""
    message = HumanMessage(
        content=[
            {"type": "text", "text": GEMINI_PROMPT},
            {"type": "media", "data": base64.b64encode(audio).decode("ascii"), "mime_type": mime},
        ]
    )
    text = message_text(get_llm().invoke([message]))
    return "" if text.strip().strip(".").upper() == GEMINI_NO_SPEECH else text


@traced("speech-to-text")
def transcribe(audio: bytes, content_type: str | None) -> Transcript:
    """
    Turns a voice note into text: Sarvam first, Gemini if Sarvam is missing or fails.
    Raises SpeechError("no_speech") when nothing was said, SpeechError("busy") when Gemini
    is rate limited, or SpeechError("unavailable") when no provider could do it. The audio itself is never written anywhere.
    """
    mime = base_mime(content_type) or "audio/webm"

    if SARVAM_API_KEY:
        try:
            text = _transcribe_sarvam(audio, mime)
        except Exception as error:  # noqa: BLE001 - any Sarvam problem must lead to the fallback
            logger.warning("Sarvam speech to text failed (%s), using Gemini instead", type(error).__name__)
        else:
            if not text:
                raise SpeechError("no_speech")
            logger.info("Voice note transcribed by Sarvam (%d characters)", len(text))
            return Transcript(text, "sarvam")
    else:
        logger.info("No SARVAM_API_KEY, using Gemini for speech to text")

    try:
        text = _transcribe_gemini(audio, mime)
    except Exception as error:  # noqa: BLE001 - report one clear problem to the website
        logger.error("Gemini speech to text failed (%s)", type(error).__name__)
        raise SpeechError("busy" if is_rate_limit_error(error) else "unavailable") from error
    if not text:
        raise SpeechError("no_speech")
    logger.info("Voice note transcribed by Gemini (%d characters)", len(text))
    return Transcript(text, "gemini")
