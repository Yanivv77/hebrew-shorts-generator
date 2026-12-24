import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Self

import httpx
from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, model_validator
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from config import (
    ALLOWED_ORIGINS,
    BACKEND_DIR,
    JOB_RETENTION_SECONDS,
    MAX_CONCURRENT_JOBS,
    OUTPUT_DIR,
    STATIC_DIR,
    UPLOAD_POST_API_BASE,
    UPLOADS_DIR,
)
from s3_uploader import list_gallery, upload_actor, upload_clip, upload_to_gallery
from saasshorts import (
    analyze_saas,
    describe_product,
    generate_actor_images,
    generate_full_video,
    generate_scripts,
    research_saas_online,
    scrape_website,
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


# --- Models ---


class AnalyzeRequest(BaseModel):
    url: str | None = None
    description: str | None = None
    num_scripts: int = 3
    language: str = "he"
    actor_gender: str = "female"

    @model_validator(mode="after")
    def require_source(self) -> Self:
        if not self.url and not self.description:
            raise ValueError("Provide a url or a description")
        return self


class ActorOptionsRequest(BaseModel):
    actor_description: str
    num_options: int = 3


class GenerateRequest(BaseModel):
    script_index: int
    scripts: list[dict]
    actor_image_url: str | None = None
    voice_id: str | None = None
    video_mode: str = "lowcost"
    product_name: str | None = None


class SocialPostRequest(BaseModel):
    video_url: str
    platforms: list[str]
    title: str | None = None
    caption: str | None = None
    scheduled_date: str | None = None
    timezone: str | None = "UTC"


@dataclass
class Job:
    request: GenerateRequest
    fal_key: str | None
    elevenlabs_key: str | None
    status: Literal["queued", "processing", "completed", "failed"] = "queued"
    logs: list[dict] = field(default_factory=list)
    result: dict | None = None
    created_at: float = field(default_factory=time.time)

    def log(self, msg: str) -> None:
        self.logs.append({"time": time.time(), "msg": msg})


jobs: dict[str, Job] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.job_queue = queue = asyncio.Queue()
    workers = [asyncio.create_task(job_worker(queue)) for _ in range(MAX_CONCURRENT_JOBS)]
    background = [*workers, asyncio.create_task(cleanup_old_jobs())]
    yield
    for task in background:
        task.cancel()


limiter = Limiter(key_func=get_remote_address)
templates = Jinja2Templates(directory=BACKEND_DIR / "templates")

app = FastAPI(lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # ty: ignore[invalid-argument-type]
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


# --- Video creation ---


@app.post("/api/ugc/analyze")
@limiter.limit("1/10 seconds")
def analyze(request: Request, req: AnalyzeRequest, x_gemini_key: str | None = Header(None)):
    gemini_key = x_gemini_key or os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        raise HTTPException(400, "Gemini API key required (X-Gemini-Key header or GEMINI_API_KEY env)")

    if req.url:
        product = scrape_website(req.url)
        web_research = research_saas_online(req.url, gemini_key)
    else:
        product = describe_product(req.description or "")
        web_research = None
    analysis = analyze_saas(product, gemini_key, web_research)
    scripts = generate_scripts(analysis, gemini_key, req.num_scripts, "ugc", req.language, req.actor_gender)
    return {"analysis": analysis, "scripts": scripts}


@app.post("/api/ugc/actor-options")
def actor_options(req: ActorOptionsRequest, x_fal_key: str | None = Header(None)):
    fal_key = x_fal_key or os.environ.get("FAL_API_KEY")
    if not fal_key:
        raise HTTPException(400, "fal.ai API key required (X-Fal-Key header or FAL_API_KEY env)")

    title_slug = f"opt_{uuid.uuid4().hex[:8]}"
    paths = generate_actor_images(req.actor_description, fal_key, str(UPLOADS_DIR), title_slug, req.num_options)
    return {"images": [upload_actor(path) or f"/uploads/{Path(path).name}" for path in paths]}


@app.post("/api/ugc/actor-upload")
def actor_upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in IMAGE_EXTENSIONS:
        raise HTTPException(400, f"Unsupported image type; use one of {', '.join(sorted(IMAGE_EXTENSIONS))}")
    filename = f"actor_{uuid.uuid4().hex}{ext}"
    (UPLOADS_DIR / filename).write_bytes(file.file.read())
    return {"url": f"/uploads/{filename}"}


@app.post("/api/ugc/generate")
async def generate_video(
    request: Request,
    req: GenerateRequest,
    x_fal_key: str | None = Header(None),
    x_elevenlabs_key: str | None = Header(None),
):
    job_id = uuid.uuid4().hex
    jobs[job_id] = Job(
        request=req,
        fal_key=x_fal_key or os.environ.get("FAL_API_KEY"),
        elevenlabs_key=x_elevenlabs_key or os.environ.get("ELEVENLABS_API_KEY"),
    )
    await request.app.state.job_queue.put(job_id)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/ugc/status/{job_id}")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return {"status": job.status, "logs": job.logs, "result": job.result}


# --- Background work ---


async def job_worker(job_queue: asyncio.Queue[str]):
    while True:
        job_id = await job_queue.get()
        job = jobs[job_id]
        job.status = "processing"
        try:
            job.result = await asyncio.to_thread(render_job, job_id, job)
            job.status = "completed"
        except Exception as e:
            job.log(f"Error: {e}")
            job.status = "failed"


def fetch_actor_image(job_id: str, job: Job) -> str | None:
    url = job.request.actor_image_url
    if not url:
        return None
    if url.startswith("/uploads/"):
        return str(UPLOADS_DIR / Path(url).name)
    job.log(f"Downloading actor image from {url}")
    resp = httpx.get(url, timeout=30, follow_redirects=True)
    resp.raise_for_status()
    path = UPLOADS_DIR / f"actor_{job_id}.png"
    path.write_bytes(resp.content)
    return str(path)


def render_job(job_id: str, job: Job) -> dict:
    req = job.request
    script = req.scripts[req.script_index]
    config = {
        "fal_key": job.fal_key,
        "elevenlabs_key": job.elevenlabs_key,
        "voice_id": req.voice_id,
        "selected_actor_path": fetch_actor_image(job_id, job),
        "video_mode": req.video_mode,
    }
    video = generate_full_video(script, config, str(OUTPUT_DIR / job_id), job.log)
    result = {
        "video_url": upload_clip(job_id, video["video_path"]) or f"/videos/{job_id}/{video['video_filename']}",
        "cost": video["cost_estimate"],
    }
    gallery = upload_to_gallery(
        video_path=video["video_path"],
        meta={
            "title": script.get("title", ""),
            "product_name": req.product_name or script.get("title", ""),
            "description": script.get("caption", ""),
            "hashtags": script.get("hashtags", []),
            "actor_image_path": video.get("actor_image"),
        },
    )
    if gallery:
        result["gallery_id"] = gallery["video_id"]
        result["thumbnail_url"] = gallery.get("actor_url", "")
    return result


async def cleanup_old_jobs():
    while True:
        await asyncio.sleep(300)
        cutoff = time.time() - JOB_RETENTION_SECONDS
        for job_id, job in list(jobs.items()):
            if job.created_at < cutoff and job.status in ("completed", "failed"):
                del jobs[job_id]


# --- Gallery ---


def video_schema(video: dict) -> dict:
    return {
        "@type": "VideoObject",
        "name": video.get("title", ""),
        "description": video.get("description", ""),
        "thumbnailUrl": video.get("actor_url", ""),
        "contentUrl": video.get("video_url", ""),
        "uploadDate": video.get("created_at", ""),
    }


def find_video(video_id: str) -> dict | None:
    return next((v for v in list_gallery() if v.get("video_id") == video_id), None)


@app.get("/gallery", response_class=HTMLResponse)
def gallery_page(request: Request):
    videos = list_gallery()
    schema = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "item": video_schema(v)} for i, v in enumerate(videos, 1)
        ],
    }
    return templates.TemplateResponse(request, "gallery.html", {"videos": videos, "schema": schema})


@app.get("/gallery/{video_id}", response_class=HTMLResponse)
def gallery_video_page(request: Request, video_id: str):
    video = find_video(video_id)
    if not video:
        return HTMLResponse(content="<h1>404 — Video not found</h1>", status_code=404)
    schema = {"@context": "https://schema.org", **video_schema(video)}
    return templates.TemplateResponse(request, "video.html", {"video": video, "schema": schema})


@app.get("/sitemap.xml")
def sitemap():
    paths = ["/gallery", *(f"/gallery/{v['video_id']}" for v in list_gallery() if v.get("video_id"))]
    urls = "\n".join(f"<url><loc>{path}</loc></url>" for path in paths)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>'
    )
    return Response(content=xml, media_type="application/xml")


@app.get("/api/gallery")
def get_gallery(refresh: bool = False):
    return [
        {
            "id": v.get("video_id"),
            "title": v.get("title", ""),
            "video_url": v.get("video_url", ""),
            "thumbnail_url": v.get("actor_url", ""),
            "product_name": v.get("product_name", ""),
            "created_at": v.get("created_at", ""),
        }
        for v in list_gallery(force_refresh=refresh)
    ]


@app.get("/api/gallery/{video_id}")
def get_gallery_item(video_id: str):
    video = find_video(video_id)
    if not video:
        raise HTTPException(404, "Video not found")
    return video


# --- Social publishing ---


def load_video(video_url: str) -> bytes:
    if video_url.startswith("/videos/"):
        path = (OUTPUT_DIR / video_url.removeprefix("/videos/")).resolve()
        if not path.is_relative_to(OUTPUT_DIR.resolve()) or not path.is_file():
            raise HTTPException(404, "Video not found")
        return path.read_bytes()
    resp = httpx.get(video_url, timeout=60.0)
    if resp.status_code != 200:
        raise HTTPException(502, "Failed to fetch video")
    return resp.content


@app.post("/api/ugc/social/post")
def social_post(
    req: SocialPostRequest,
    x_upload_post_key: str | None = Header(None),
    x_upload_post_user: str | None = Header(None),
):
    api_key = x_upload_post_key or os.environ.get("UPLOAD_POST_API_KEY")
    user_id = x_upload_post_user or os.environ.get("UPLOAD_POST_USER_ID")
    if not api_key:
        raise HTTPException(400, "Missing Upload-Post API key")
    if not user_id:
        raise HTTPException(400, "Missing Upload-Post user ID")

    title = req.title or "Hebrew Short"
    description = req.caption or title
    data: dict = {
        "user": user_id,
        "title": title,
        "platform[]": req.platforms,
        "async_upload": "true",
    }
    if req.scheduled_date:
        data["scheduled_date"] = req.scheduled_date
        if req.timezone:
            data["timezone"] = req.timezone
    if "tiktok" in req.platforms:
        data["tiktok_title"] = description
    if "instagram" in req.platforms:
        data["instagram_title"] = description
        data["media_type"] = "REELS"
    if "youtube" in req.platforms:
        data["youtube_title"] = title
        data["youtube_description"] = description
        data["privacyStatus"] = "public"

    response = httpx.post(
        f"{UPLOAD_POST_API_BASE}/upload",
        headers={"Authorization": f"Apikey {api_key}"},
        data=data,
        files={"video": ("video.mp4", load_video(req.video_url), "video/mp4")},
        timeout=120.0,
    )
    if response.status_code not in (200, 201, 202):
        raise HTTPException(response.status_code, f"Upload-Post error: {response.text}")
    return response.json()


@app.get("/api/ugc/social/user")
def social_user(x_upload_post_key: str | None = Header(None)):
    api_key = x_upload_post_key or os.environ.get("UPLOAD_POST_API_KEY")
    if not api_key:
        raise HTTPException(400, "Missing Upload-Post API key")

    resp = httpx.get(
        f"{UPLOAD_POST_API_BASE}/uploadposts/users",
        headers={"Authorization": f"Apikey {api_key}"},
        timeout=30.0,
    )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, f"Failed to fetch user: {resp.text}")

    profiles = []
    for profile in resp.json().get("profiles", []):
        if not profile.get("username"):
            continue
        socials = profile.get("social_accounts", {})
        connected = [p for p in ("tiktok", "instagram", "youtube") if isinstance(socials.get(p), dict)]
        profiles.append({"username": profile["username"], "connected": connected})
    return {"profiles": profiles}


# --- Static files. The SPA fallback matches every path, so it must stay last. ---

app.mount("/videos", StaticFiles(directory=OUTPUT_DIR), name="videos")
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")
app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets", check_dir=False), name="assets")


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    index = STATIC_DIR / "index.html"
    if full_path.startswith("api/") or not index.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(index)
