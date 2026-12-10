
import os
import whisper
import requests
from pydub import AudioSegment

# Sarvam synchronous API accepts audio pieces up to 30 seconds.
SARVAM_PIECE_SECONDS = 25

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")
SARVAM_API_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v2.5")

_model = None


def load_model():
    global _model

    if _model is None:
        print(f"Loading Whisper model: {WHISPER_MODEL} ...")
        _model = whisper.load_model(WHISPER_MODEL)
        print("Whisper model loaded.")

    return _model


def transcribe_chunk_whisper(
    chunk_path: str,
    language_code: str = "en",
    task: str = "transcribe",
) -> str:
    """Transcribe English or translate Telugu speech into English."""
    model = load_model()

    result = model.transcribe(
        chunk_path,
        language=language_code,
        task=task,
        fp16=False,
        verbose=False,
        condition_on_previous_text=False,
    )

    return result["text"].strip()


def _send_to_sarvam(piece_path: str) -> str:
    """Translate Hindi speech into English using Sarvam."""
    if not SARVAM_API_KEY:
        raise RuntimeError(
            "SARVAM_API_KEY is not set in your environment or .env file."
        )

    headers = {
        "api-subscription-key": SARVAM_API_KEY,
    }

    with open(piece_path, "rb") as audio_file:
        files = {
            "file": (
                os.path.basename(piece_path),
                audio_file,
                "audio/wav",
            )
        }

        data = {
            "model": "saaras:v2.5",
        }

        response = requests.post(
            "https://api.sarvam.ai/speech-to-text-translate",
            headers=headers,
            files=files,
            data=data,
            timeout=120,
        )

    if not response.ok:
        print(f"Sarvam error {response.status_code}: {response.text}")
        response.raise_for_status()

    return response.json().get("transcript", "").strip()


def transcribe_chunk_sarvam(chunk_path: str) -> str:
    """Split Hindi audio into pieces and translate the speech into English."""
    if not SARVAM_API_KEY:
        raise RuntimeError(
            "SARVAM_API_KEY is not set in your environment or .env file."
        )

    audio = AudioSegment.from_wav(chunk_path)
    piece_ms = SARVAM_PIECE_SECONDS * 1000
    total_pieces = (len(audio) + piece_ms - 1) // piece_ms
    transcripts = []

    for i, start in enumerate(range(0, len(audio), piece_ms)):
        piece = audio[start:start + piece_ms]
        piece_path = f"{chunk_path}_sv_{i}.wav"
        piece.export(piece_path, format="wav")

        try:
            print(f"  Sarvam piece {i + 1}/{total_pieces} ...")
            text = _send_to_sarvam(piece_path)

            if text:
                transcripts.append(text)
        finally:
            if os.path.exists(piece_path):
                os.remove(piece_path)

    return " ".join(transcripts).strip()



def transcribe_chunk(
    chunk_path: str,
    language: str = "english",
) -> str:
    """
    English -> Whisper transcription
    Telugu  -> Sarvam translation into English
    Hindi   -> Sarvam translation into English
    """
    language = language.lower().strip()

    if language in ("english", "en"):
        print("Using Whisper for English transcription.")
        return transcribe_chunk_whisper(
            chunk_path,
            language_code="en",
            task="transcribe",
        )

    if language in ("telugu", "te"):
        print("Using Sarvam for Telugu-to-English translation.")
        return transcribe_chunk_sarvam(chunk_path)

    if language in ("hindi", "hi"):
        print("Using Sarvam for Hindi-to-English translation.")
        return transcribe_chunk_sarvam(chunk_path)

    raise ValueError(
        "Unsupported language. Choose English, Telugu, or Hindi."
    )


def transcribe_all(
    chunks: list,
    language: str = "english",
) -> str:
    """Transcribe all chunks and return an English transcript."""
    transcripts = []

    engine = (
        "Whisper"
        if language.lower().strip() in ("english", "en")
        else "Sarvam AI"
    )

    print(f"Using {engine} for {language}.")

    for i, chunk in enumerate(chunks):
        print(f"Transcribing chunk {i + 1}/{len(chunks)}...")

        text = transcribe_chunk(chunk, language=language)

        if text:
            transcripts.append(text)

    print("Transcription complete.")
    return " ".join(transcripts).strip()

