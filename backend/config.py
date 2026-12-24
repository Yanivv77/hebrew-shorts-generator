import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent

MAX_CONCURRENT_JOBS = int(os.environ.get("MAX_CONCURRENT_JOBS", "3"))
JOB_RETENTION_SECONDS = int(os.environ.get("JOB_RETENTION_SECONDS", "3600"))
ALLOWED_ORIGINS = [origin.strip() for origin in os.environ.get("ALLOWED_ORIGINS", "*").split(",")]

OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", BACKEND_DIR / "output"))
UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", BACKEND_DIR / "uploads"))
STATIC_DIR = Path(os.environ.get("STATIC_DIR", BACKEND_DIR / "static"))

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
ELEVENLABS_MODEL = os.environ.get("ELEVENLABS_MODEL", "eleven_v3")

ELEVENLABS_API_BASE = os.environ.get("ELEVENLABS_API_BASE", "https://api.elevenlabs.io/v1")
FAL_QUEUE_BASE = os.environ.get("FAL_QUEUE_BASE", "https://queue.fal.run")
FAL_STORAGE_BASE = os.environ.get("FAL_STORAGE_BASE", "https://rest.alpha.fal.ai")
UPLOAD_POST_API_BASE = os.environ.get("UPLOAD_POST_API_BASE", "https://api.upload-post.com/api")
