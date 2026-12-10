
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
from starlette.background import BackgroundTask

from utils.Audio_Processor import process_input
from core.transcriber import transcribe_all
from core.summarize import summarize, generate_title
from core.extractor import (
    extract_action_items,
    extract_key_decisions,
    extract_questions,
)
from core.rag import build_rag_chain, ask_question


# --------------------------------------------------
# Configuration
# --------------------------------------------------

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DOWNLOADS = BASE_DIR / "audio_downloads"
AUDIO_DOWNLOADS.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="MEET MIND AI",
    description="AI video and meeting assistant API",
    version="1.0.0",
)

# Allows a future local HTML/JS frontend to connect.
# Restrict this list to your frontend origin when deploying.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Request models
# --------------------------------------------------

class URLRequest(BaseModel):
    url: HttpUrl


class ProcessRequest(BaseModel):
    source: str
    language: str = "english"


class QuestionRequest(BaseModel):
    question: str


# --------------------------------------------------
# Existing AI pipeline
# --------------------------------------------------

def run_pipeline(source: str, language: str = "english") -> dict:
    print("Starting MEET MIND AI")

    chunks = process_input(source)

    transcript = transcribe_all(chunks, language)
    print(f"Raw transcription (first 2000 characters): {transcript[:2000]}")

    title = generate_title(transcript)
    summary = summarize(transcript)
    action_items = extract_action_items(transcript)
    decisions = extract_key_decisions(transcript)
    questions = extract_questions(transcript)

    rag_chain = build_rag_chain(transcript)

    return {
        "title": title,
        "transcript": transcript,
        "summary": summary,
        "action_items": action_items,
        "key_decisions": decisions,
        "open_questions": questions,
        "rag_chain": rag_chain,
    }


# --------------------------------------------------
# Health check
# --------------------------------------------------

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "application": "MEET MIND AI",
    }


# --------------------------------------------------
# Download YouTube audio as MP3
# --------------------------------------------------

@app.post("/api/download-audio")
def download_audio(payload: URLRequest):
    url = str(payload.url)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()

    allowed_hosts = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtube-nocookie.com",
    }

    if parsed.scheme != "https" or host not in allowed_hosts:
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid YouTube HTTPS URL.",
        )

    job_dir = AUDIO_DOWNLOADS / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=True)

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(job_dir / "audio.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }

    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.extract_info(url, download=True)

        audio_path = job_dir / "audio.mp3"

        if not audio_path.is_file():
            raise RuntimeError("The MP3 file was not generated.")

        # Remove the temporary directory after the response is sent.
        return FileResponse(
            path=str(audio_path),
            media_type="audio/mpeg",
            filename="meet-mind-audio.mp3",
            background=BackgroundTask(
                shutil.rmtree,
                job_dir,
                ignore_errors=True,
            ),
        )

    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise

    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        print(f"Audio download error: {exc}")

        raise HTTPException(
            status_code=500,
            detail=(
                "Audio download failed. Check the URL, internet connection, "
                "yt-dlp version, and FFmpeg installation."
            ),
        ) from exc


# --------------------------------------------------
# Run the AI pipeline through the API
# --------------------------------------------------

@app.post("/api/process")
def process_video(payload: ProcessRequest):
    source = payload.source.strip()
    language = payload.language.strip().lower()

    if not source:
        raise HTTPException(
            status_code=400,
            detail="A YouTube URL or local file path is required.",
        )

    if language not in {"english", "telugu", "hindi"}:
        raise HTTPException(
            status_code=400,
            detail="Language must be English, Telugu, or Hindi.",
        )

    try:
        result = run_pipeline(source, language)

        # Do not return the Python RAG chain in JSON.
        return {
            "title": result["title"],
            "transcript": result["transcript"],
            "summary": result["summary"],
            "action_items": result["action_items"],
            "key_decisions": result["key_decisions"],
            "open_questions": result["open_questions"],
        }

    except Exception as exc:
        print(f"Pipeline error: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Video processing failed. Check the backend terminal.",
        ) from exc


# --------------------------------------------------
# Simple in-memory RAG session for API questions
# --------------------------------------------------

RAG_SESSIONS = {}


@app.post("/api/process-with-chat")
def process_video_with_chat(payload: ProcessRequest):
    source = payload.source.strip()
    language = payload.language.strip().lower()

    if not source:
        raise HTTPException(
            status_code=400,
            detail="A YouTube URL or local file path is required.",
        )

    if language not in {"english", "telugu", "hindi"}:
        raise HTTPException(
            status_code=400,
            detail="Language must be English, Telugu, or Hindi.",
        )

    try:
        result = run_pipeline(source, language)
        session_id = uuid.uuid4().hex
        RAG_SESSIONS[session_id] = result["rag_chain"]

        return {
            "session_id": session_id,
            "title": result["title"],
            "transcript": result["transcript"],
            "summary": result["summary"],
            "action_items": result["action_items"],
            "key_decisions": result["key_decisions"],
            "open_questions": result["open_questions"],
        }

    except Exception as exc:
        print(f"Pipeline error: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Video processing failed. Check the backend terminal.",
        ) from exc


@app.post("/api/upload-process")
def upload_and_process_video(
    file: UploadFile = File(...),
    language: str = Form("english"),
):
    """Process an uploaded local audio or video file and start a chat session."""
    language = language.strip().lower()
    if language not in {"english", "telugu", "hindi"}:
        raise HTTPException(
            status_code=400,
            detail="Language must be English, Telugu, or Hindi.",
        )
    if not file.filename:
        raise HTTPException(status_code=400, detail="Choose an audio or video file.")

    try:
        suffix = Path(file.filename).suffix
        with tempfile.TemporaryDirectory(prefix="meet-mind-upload-") as temp_dir:
            input_path = Path(temp_dir) / f"upload{suffix}"
            with input_path.open("wb") as destination:
                shutil.copyfileobj(file.file, destination)
            result = run_pipeline(str(input_path), language)

        session_id = uuid.uuid4().hex
        RAG_SESSIONS[session_id] = result["rag_chain"]
        return {
            "session_id": session_id,
            "title": result["title"],
            "transcript": result["transcript"],
            "summary": result["summary"],
            "action_items": result["action_items"],
            "key_decisions": result["key_decisions"],
            "open_questions": result["open_questions"],
        }
    except Exception as exc:
        print(f"Upload pipeline error: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Uploaded file processing failed. Check the backend terminal.",
        ) from exc
    finally:
        file.file.close()


@app.post("/api/ask/{session_id}")
def ask_about_video(session_id: str, payload: QuestionRequest):
    rag_chain = RAG_SESSIONS.get(session_id)

    if rag_chain is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found. Process the video again first.",
        )

    question = payload.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a question.",
        )

    try:
        answer = ask_question(rag_chain, question)
        return {"answer": answer}

    except Exception as exc:
        print(f"Question-answering error: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Could not answer the question.",
        ) from exc


# --------------------------------------------------
# Command-line entry point
# --------------------------------------------------

if __name__ == "__main__":
    source = input("Enter YouTube URL or local file path: ").strip()
    language = input("Language (english/hindi/telugu): ").strip() or "english"

    result = run_pipeline(source, language)

    print("\n" + "=" * 60)
    print(f"Title: {result['title']}")
    print(f"\nSummary:\n{result['summary']}")
    print(f"\nAction Items:\n{result['action_items']}")
    print(f"\nKey Decisions:\n{result['key_decisions']}")
    print(f"\nOpen Questions:\n{result['open_questions']}")
    print("=" * 60)

    print("\nChat with your video (type 'exit' to quit)\n")
    rag_chain = result["rag_chain"]

    while True:
        question = input("You: ").strip()

        if question.lower() in {"exit", "quit", "q"}:
            print("Goodbye!")
            break

        if not question:
            continue

        answer = ask_question(rag_chain, question)
        print(f"\nAssistant: {answer}\n")
