import time

import httpx
import pytest
from fastapi.testclient import TestClient

import app as backend

PNG = b"\x89PNG fake"


@pytest.fixture
def client():
    backend.limiter.reset()
    with TestClient(backend.app) as c:
        yield c


def test_built_assets_uploads_and_videos_are_not_swallowed_by_the_spa(client):
    upload = client.post("/api/ugc/actor-upload", files={"file": ("me.png", PNG)}).json()["url"]
    (backend.OUTPUT_DIR / "clip.mp4").write_bytes(b"mp4")
    assert client.get("/assets/main.js").text == "console.log(1)"
    assert client.get(upload).content == PNG
    assert client.get("/videos/clip.mp4").content == b"mp4"
    assert client.get("/some/client/route").text == "<html>spa</html>"
    assert client.get("/api/unknown").status_code == 404


def test_actor_upload_rejects_files_a_browser_would_execute(client):
    assert client.post("/api/ugc/actor-upload", files={"file": ("x.html", b"<script>")}).status_code == 400


def test_gallery_pages_escape_stored_metadata(client, monkeypatch):
    video = {"video_id": "v1", "title": "<script>alert(1)</script>", "description": "</script><b>"}
    monkeypatch.setattr(backend, "list_gallery", lambda **k: [video])
    for path in ("/gallery", "/gallery/v1"):
        html = client.get(path).text
        assert "&lt;script&gt;alert(1)" in html
        assert "<script>alert(1)" not in html
        assert "</script><b>" not in html
    assert client.get("/gallery/missing").status_code == 404


def test_analyze_accepts_a_description_without_a_website(client, monkeypatch):
    seen = {}

    def analyze(product, key, research):
        seen.update(product, research=research)
        return {"product_name": "P"}

    monkeypatch.setattr(backend, "analyze_saas", analyze)
    monkeypatch.setattr(backend, "generate_scripts", lambda *a: [{"title": "s"}])
    resp = client.post("/api/ugc/analyze", json={"description": "קפה"}, headers={"X-Gemini-Key": "k"})
    assert resp.json()["scripts"] == [{"title": "s"}]
    assert seen["main_content"] == "קפה"
    assert seen["research"] is None


def test_analyze_needs_a_source_and_a_key(client):
    assert client.post("/api/ugc/analyze", json={}, headers={"X-Gemini-Key": "k"}).status_code == 422
    assert client.post("/api/ugc/analyze", json={"description": "x"}).status_code == 400


def wait_for_job(client, job_id):
    for _ in range(100):
        job = client.get(f"/api/ugc/status/{job_id}").json()
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_generate_job_reports_the_finished_video(client, monkeypatch):
    actor = client.post("/api/ugc/actor-upload", files={"file": ("me.png", PNG)}).json()["url"]
    configs = []

    def render(script, config, output_dir, log):
        configs.append(config)
        log("rendering")
        return {"video_path": "x", "video_filename": "final.mp4", "cost_estimate": {"total": 1}}

    monkeypatch.setattr(backend, "generate_full_video", render)
    body = {"script_index": 0, "scripts": [{"title": "t"}], "actor_image_url": actor}
    job_id = client.post("/api/ugc/generate", json=body, headers={"X-Fal-Key": "fal"}).json()["job_id"]
    job = wait_for_job(client, job_id)
    assert job["status"] == "completed"
    assert job["result"] == {"video_url": f"/videos/{job_id}/final.mp4", "cost": {"total": 1}}
    assert [entry["msg"] for entry in job["logs"]] == ["rendering"]
    assert configs[0]["fal_key"] == "fal"
    assert configs[0]["selected_actor_path"].endswith(actor.removeprefix("/uploads/"))


def test_failed_job_surfaces_its_error(client, monkeypatch):
    def render(*a):
        raise RuntimeError("no credit")

    monkeypatch.setattr(backend, "generate_full_video", render)
    job_id = client.post("/api/ugc/generate", json={"script_index": 0, "scripts": [{}]}).json()["job_id"]
    job = wait_for_job(client, job_id)
    assert job["status"] == "failed"
    assert job["logs"][-1]["msg"] == "Error: no credit"


def test_locally_stored_video_can_be_posted(client, monkeypatch):
    (backend.OUTPUT_DIR / "j1").mkdir(exist_ok=True)
    (backend.OUTPUT_DIR / "j1" / "final.mp4").write_bytes(b"the video")
    sent = {}

    def post(url, **kwargs):
        sent.update(kwargs, url=url)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx, "post", post)
    headers = {"X-Upload-Post-Key": "k", "X-Upload-Post-User": "u"}
    body = {"video_url": "/videos/j1/final.mp4", "platforms": ["youtube"], "caption": "c"}
    assert client.post("/api/ugc/social/post", json=body, headers=headers).json() == {"ok": True}
    assert sent["files"]["video"][1] == b"the video"
    assert sent["data"]["youtube_description"] == "c"

    body["video_url"] = "/videos/../../secret"
    assert client.post("/api/ugc/social/post", json=body, headers=headers).status_code == 404
