# MEET MIND AI

Meeting and video assistant that transcribes audio, creates summaries and action items, and answers questions about the transcript.

## Requirements

- Python 3.10 or newer
- FFmpeg available on `PATH` (or set `FFMPEG_BINARY` in `.env`)
- Google AI API key for summaries and chat
- Sarvam API key for Hindi and Telugu transcription

## Setup on Windows

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and add your API keys. Install FFmpeg and make sure `ffmpeg.exe` is on `PATH`.

## Run

Open two PowerShell terminals in this folder. Start the API in the first:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Start the frontend in the second:

```powershell
.\.venv\Scripts\python.exe -m http.server 5500 --directory frontend
```

Open <http://127.0.0.1:5500>. The API documentation is at <http://127.0.0.1:8000/docs>.

## Supported inputs

The app accepts YouTube URLs and uploaded local audio/video files. Transcription supports English, Hindi, and Telugu. English uses local Whisper; Hindi and Telugu use Sarvam.
