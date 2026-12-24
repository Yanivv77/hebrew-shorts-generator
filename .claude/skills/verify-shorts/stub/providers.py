"""Stand-ins for the paid providers (Gemini, ElevenLabs, fal.ai, Upload-Post).

Everything on our side of the HTTP boundary stays real: scraping, Whisper, FFmpeg, storage.
GET /requests returns every call received, so a run can prove what the app sent.
"""

import json
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = "http://providers:9000"
VOICE = Path(__file__).with_name("voice-he.mp3")
MEDIA = Path("/tmp/media")

SITE = """<html><head><title>CafeFlow</title><meta name="description" content="ניהול בתי קפה"></head>
<body><h1>CafeFlow</h1><p>מערכת לניהול הזמנות בבית קפה</p><a href="/site/pricing">pricing</a></body></html>"""

NARRATION = "שלום חברים. תפסיקו לבזבז שעות על עבודה ידנית. הקישור בביו."
SCRIPTS = [
    {
        "title": title,
        "style": "ugc",
        "duration_seconds": 13,
        "target_platform": "tiktok",
        "hook_text": hook,
        "segments": [
            {"type": "hook", "start": 0, "end": 4, "visual": "actor_talking", "broll_prompt": None},
            {"type": "problem", "start": 4, "end": 7, "visual": "broll", "broll_prompt": "messy cafe counter"},
            {"type": "cta", "start": 7, "end": 13, "visual": "actor_talking", "broll_prompt": None},
        ],
        "full_narration": NARRATION,
        "actor_description": "a 26 year old woman, brown hair, white tee",
        "hashtags": ["#קפה"],
        "caption": "הקישור בביו",
    }
    for title, hook in [("Hook A", "חוסכים 50% מהזמן עם CafeFlow! 🔥"), ("Hook B", "לא תאמינו")]
]

requests: list[dict] = []


def make_media() -> None:
    MEDIA.mkdir(exist_ok=True)
    ffmpeg = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run(
        [*ffmpeg, "-f", "lavfi", "-i", "color=c=0x335577:s=540x960:d=1", "-frames:v", "1", MEDIA / "image.png"],
        check=True,
    )
    subprocess.run(
        [*ffmpeg, "-f", "lavfi", "-i", "color=c=0x225522:s=540x960:r=30", "-i", VOICE, "-shortest"]
        + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", MEDIA / "head.mp4"],
        check=True,
    )


class Handler(BaseHTTPRequestHandler):
    def reply(self, body: bytes | dict | list, content_type: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/requests":
            self.reply(requests)
        elif self.path.startswith("/site"):
            self.reply(SITE.encode(), "text/html; charset=utf-8")
        elif self.path.startswith("/media/"):
            self.reply((MEDIA / Path(self.path).name).read_bytes(), "application/octet-stream")
        else:
            self.send_error(404)

    def do_PUT(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        self.reply({})

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        is_json = "json" in self.headers.get("Content-Type", "")
        requests.append({"path": self.path, "body": json.loads(raw) if is_json else f"<{len(raw)} bytes>"})
        if self.path.startswith("/gemini/"):
            prompt = raw.decode()
            answer = SCRIPTS if "video scriptwriter" in prompt else {"product_name": "CafeFlow", "pain_points": []}
            part = {"text": json.dumps(answer, ensure_ascii=False)}
            self.reply({"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]})
        elif self.path.startswith("/elevenlabs/text-to-speech/"):
            self.reply(VOICE.read_bytes(), "audio/mpeg")
        elif self.path.endswith("/upload/initiate"):
            self.reply({"upload_url": f"{BASE}/upload", "file_url": f"{BASE}/media/uploaded"})
        elif "flux" in self.path:
            self.reply({"images": [{"url": f"{BASE}/media/image.png"}]})
        elif self.path.startswith("/fal/"):
            self.reply({"video": {"url": f"{BASE}/media/head.mp4"}})
        elif self.path.startswith("/upload-post/"):
            self.reply({"success": True})
        else:
            self.send_error(404)

    def log_message(self, format: str, *args: object) -> None:
        pass


make_media()
ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
