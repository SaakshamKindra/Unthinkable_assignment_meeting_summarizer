import json
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openai import APIConnectionError, APIError, AuthenticationError, OpenAI, RateLimitError

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
MAX_FILE_SIZE = 24 * 1024 * 1024  # 24 MB; keep below provider upload limits
ALLOWED_EXTENSIONS = {".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".ogg", ".wav", ".webm", ".flac"}
ALLOWED_TYPES = {"audio/mpeg", "audio/mp4", "audio/x-m4a", "audio/m4a", "audio/wav", "audio/x-wav", "audio/ogg", "audio/webm", "audio/flac", "video/mp4", "application/octet-stream"}

app = FastAPI(title="Meeting Summarizer", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "overview": {"type": "string"},
        "key_decisions": {"type": "array", "items": {"type": "string"}},
        "action_items": {
            "type": "array",
            "items": {"type": "object", "properties": {
                "task": {"type": "string"}, "owner": {"type": "string"}, "due_date": {"type": "string"}
            }, "required": ["task", "owner", "due_date"], "additionalProperties": False}
        },
        "risks_or_open_questions": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["title", "overview", "key_decisions", "action_items", "risks_or_open_questions"],
    "additionalProperties": False,
}

@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/health")
def health():
    return {"status": "ok"}

def validate_upload(audio: UploadFile, data: bytes) -> None:
    suffix = Path(audio.filename or "").suffix.lower()
    if not audio.filename or suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Use MP3, WAV, M4A, MP4, WebM, OGG, FLAC, or MPEG audio.")
    if audio.content_type and audio.content_type not in ALLOWED_TYPES:
        raise HTTPException(415, "The uploaded content type is not supported.")
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(413, "File is too large. Maximum supported size is 24 MB.")

@app.post("/api/summarize")
async def summarize_meeting(audio: UploadFile = File(...)):
    if not os.getenv("OPENAI_API_KEY") or not os.getenv("SUMMARY_MODEL"):
        raise HTTPException(500, "Server is missing required AI configuration. Check OPENAI_API_KEY and SUMMARY_MODEL in .env.")
    data = await audio.read()
    validate_upload(audio, data)
    suffix = Path(audio.filename).suffix.lower()
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp:
            temp.write(data)
            temp_path = temp.name
        client = OpenAI()
        with open(temp_path, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                # whisper-1 is a dependable default. Change only the .env value if needed.
                model=os.getenv("TRANSCRIPTION_MODEL", "whisper-1"), file=audio_file,
                language="en",
            )
        transcript = transcription.text.strip()
        if not transcript:
            raise HTTPException(422, "No speech was detected in this audio file.")
        response = client.responses.create(
            model=os.environ["SUMMARY_MODEL"],
            instructions=("You are an accurate meeting analyst. Use ONLY the transcript. Do not invent names, dates, "
                "commitments, or decisions. Use 'Unassigned' and 'Not specified' whenever the transcript does not say. "
                "Write a concise, useful title and overview. Return the required structured output."),
            input=f"Analyze this meeting transcript:\n\n{transcript}",
            text={"format": {"type": "json_schema", "name": "meeting_summary", "strict": True, "schema": SUMMARY_SCHEMA}},
        )
        return {"filename": audio.filename, "transcript": transcript, "summary": json.loads(response.output_text)}
    except HTTPException:
        raise
    except AuthenticationError as exc:
        raise HTTPException(401, "Your API key was rejected. Check OPENAI_API_KEY in .env, save it, then restart the server.") from exc
    except RateLimitError as exc:
        raise HTTPException(429, "Your API account has reached a limit or has no available credit. Check your OpenAI billing and usage settings.") from exc
    except APIConnectionError as exc:
        raise HTTPException(503, "Could not reach the AI service. Check your internet connection and try again.") from exc
    except APIError as exc:
        raise HTTPException(502, f"AI service error: {exc.message or 'Please try again.'}") from exc
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(502, "The AI service returned an unexpected result. Try again with a shorter, clearer audio file.") from exc
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)
