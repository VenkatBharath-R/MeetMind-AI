import os
import shutil
from pathlib import Path

import yt_dlp
from pydub import AudioSegment

# Allow an explicit FFmpeg location, otherwise use the executable on PATH.
_ffmpeg = os.getenv("FFMPEG_BINARY") or shutil.which("ffmpeg")
if _ffmpeg:
    AudioSegment.converter = _ffmpeg

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def download_youtube_audio(url :str) -> str:
    """
    Downloads audio from a YouTube video and returns the path to the downloaded file.
    """
    output_path = os.path.join(DOWNLOAD_DIR, '%(title)s.%(ext)s')
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192"
            }
        ],
        "quiet": True, #it will not show the download progress if we want to see the download progress, we can set this to False
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info).replace('.webm', '.wav').replace('.m4a', '.wav')
    return filename

#print(download_youtube_audio("https://www.youtube.com/watch?v=xlYJhtL0qbQ"))  # Example usage


def convert_to_wav(input_path: str) -> str:
    """Convert any audio/video file to WAV format using pydub."""
    if not _ffmpeg:
        raise RuntimeError(
            "FFmpeg was not found. Install FFmpeg and add it to PATH, "
            "or set FFMPEG_BINARY to the full path of ffmpeg.exe."
        )
    if not Path(input_path).is_file():
        raise FileNotFoundError(f"Input file does not exist: {input_path}")
    #not only youtube but if we have any audio files having different format we can use this to convert in wav format
    # but why wav beacuse wav is the most compatible format for audio processing and speech recognition tasks.
    # and here set the frequency to 16khz and channels to mono because sometimes when we downlaod if we use earphones or any other device 
    # it will be in stereo and we need to convert it to mono 
    # because some of the models are trained on mono audio and if we use stereo audio it will not work properly. 
    output_path = os.path.splitext(input_path)[0] + "_converted.wav"
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_channels(1).set_frame_rate(16000) #16khz
    audio.export(output_path, format="wav")
    return output_path


#here we are chunking the audio beacuse for larger when we send to whishper model it will take more time 
# and also it will be difficult to process the audio in one go so we are chunking the audio into smaller parts
#here we are chunking the audio into 10 minutes chunks but we can change it to any value we want
#we are making the chunks into a list and returning the list of chunks so that we can process each chunk one by one
def chunk_audio(wav_path : str , chunk_minutes : int = 10) -> list:
    audio = AudioSegment.from_wav(wav_path)
    chunk_ms = chunk_minutes * 60 * 1000 #convert minutes to milliseconds

    chunks = []

    for i, start in enumerate(range(0,len(audio),chunk_ms)):
        chunk = audio[start : start + chunk_ms]
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path , format = "wav")

        chunks.append(chunk_path)
    
    return chunks

def process_input(source: str) -> list:
    if source.startswith("http://") or source.startswith("https://"):
        print("Detected YouTube URL. Downloading audio...")
        wav_path = download_youtube_audio(source)
    else:
        print("Detected local file. Converting to WAV...")
        wav_path = convert_to_wav(source)

    print("Chunking audio...")
    chunks = chunk_audio(wav_path)
    print(f"Audio ready — {len(chunks)} chunk(s) created.")
    return chunks
