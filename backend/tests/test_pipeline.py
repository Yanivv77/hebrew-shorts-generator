import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import saasshorts

RealClient = httpx.Client


@pytest.fixture
def words(monkeypatch):
    def set_words(*texts):
        spoken = [{"word": t, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, t in enumerate(texts)]
        monkeypatch.setattr(saasshorts, "transcribe_audio_for_subs", lambda *a, **k: spoken)

    return set_words


@pytest.fixture
def ffmpeg(monkeypatch):
    commands = []

    def run(cmd, **kwargs):
        commands.append(cmd)
        if cmd[0] == "ffprobe":
            return SimpleNamespace(stdout="20.0\n", returncode=0)
        with open(cmd[-1], "wb") as f:
            f.write(b"video")
        return SimpleNamespace(stdout="", stderr="", returncode=0)

    monkeypatch.setattr(subprocess, "run", run)
    return commands


@pytest.fixture
def providers(monkeypatch):
    """Every outbound HTTP call lands here instead of a paid provider."""
    requests = []

    def handle(request):
        requests.append(request)
        path = request.url.path
        if path.endswith("/initiate"):
            return httpx.Response(200, json={"upload_url": "https://cdn/put", "file_url": "https://cdn/in"})
        if "text-to-speech" in path or request.url.host == "cdn":
            return httpx.Response(200, content=b"media")
        if "flux" in path:
            return httpx.Response(200, json={"images": [{"url": "https://cdn/i.png"}]})
        return httpx.Response(200, json={"video": {"url": "https://cdn/v.mp4"}})

    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(httpx, "Client", lambda **kw: RealClient(transport=transport, **kw))
    return requests


def dialogue(path):
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue")]


def test_subtitles_group_words_with_their_spoken_times(words, tmp_path):
    words("stop", "wasting", "time")
    out = tmp_path / "s.ass"
    saasshorts.generate_tiktok_subs("a.mp3", str(out), max_words=2)
    assert dialogue(out) == [
        "Dialogue: 0,0:00:00.00,0:00:00.90,TikTok,,0,0,0,,STOP WASTING",
        "Dialogue: 0,0:00:01.00,0:00:01.39,TikTok,,0,0,0,,TIME",
    ]


def test_hebrew_subtitles_keep_logical_order_and_use_hebrew_font(words, tmp_path):
    words("הקישור", "בביו")
    out = tmp_path / "s.ass"
    saasshorts.generate_tiktok_subs("a.mp3", str(out), max_words=2)
    assert dialogue(out)[0].endswith("הקישור בביו")
    assert "Style: TikTok,David CLM," in out.read_text(encoding="utf-8")


def filter_graph(commands):
    command = next(c for c in commands if c[0] == "ffmpeg")
    return command[command.index("-filter_complex") + 1]


def render_with_hook(tmp_path, log=lambda m: None):
    script = {
        "title": "Demo",
        "hook_text": "חסכו זמן",
        "full_narration": "hi",
        "segments": [{"type": "hook", "visual": "actor_talking", "start": 0, "end": 4}],
    }
    config = {"fal_key": "f", "elevenlabs_key": "e", "video_mode": "lowcost"}
    return saasshorts.generate_full_video(script, config, str(tmp_path), log=log)


def test_hook_card_is_shown_until_the_hook_segment_ends(providers, ffmpeg, words, monkeypatch, tmp_path):
    words("hi")
    drawn = []
    monkeypatch.setattr(saasshorts, "draw_hook_card", lambda text, *a: drawn.append(text) or "card.png")
    render_with_hook(tmp_path)
    assert drawn == ["חסכו זמן"]
    assert next(c for c in ffmpeg if c[0] == "ffmpeg").count("card.png") == 1
    assert "[1:v]overlay=(W-w)/2:H*0.15:enable='lt(t,4.000)'" in filter_graph(ffmpeg)


@pytest.mark.parametrize("error", [OSError("cannot open resource"), KeyError("raqm")])
def test_video_survives_a_hook_card_that_cannot_be_drawn(error, providers, ffmpeg, words, monkeypatch, tmp_path):
    words("hi")
    logs = []

    def fail(*args):
        raise error

    monkeypatch.setattr(saasshorts, "draw_hook_card", fail)
    render_with_hook(tmp_path, logs.append)
    assert (tmp_path / "demo_final.mp4").exists()
    assert "overlay" not in filter_graph(ffmpeg)
    assert any("Hook text failed" in line for line in logs)


def test_broll_replaces_picture_but_keeps_actor_audio(ffmpeg, tmp_path):
    saasshorts.composite_video("head.mp4", [{"path": "b.mp4", "start": 5, "end": 9}], "s.ass", str(tmp_path / "o.mp4"))
    graph = filter_graph(ffmpeg)
    cuts = re.findall(r"\[(\d):v\]trim=start=([\d.]+):end=([\d.]+)", graph)
    assert [(int(i), float(a), float(b)) for i, a, b in cuts] == [(0, 0, 5), (1, 0, 4), (0, 9, 20)]
    assert set(re.findall(r"\[(\d):a\]atrim", graph)) == {"0"}


@pytest.mark.parametrize(("mode", "total"), [("lowcost", 0.49), ("premium", 1.52)])
def test_full_video_runs_every_stage(mode, total, providers, ffmpeg, words, tmp_path):
    words("hi")
    script = {
        "title": "Demo",
        "full_narration": "hi there",
        "segments": [{"visual": "broll", "broll_prompt": "desk", "start": 5, "end": 9}],
    }
    config = {"fal_key": "f", "elevenlabs_key": "e", "voice_id": "v1", "video_mode": mode}
    result = saasshorts.generate_full_video(script, config, str(tmp_path), log=lambda m: None)
    assert (tmp_path / "demo_final.mp4").exists()
    assert result["cost_estimate"]["total"] == total
    speech = next(r for r in providers if "text-to-speech" in r.url.path)
    assert speech.url.path.endswith("/v1")
    assert speech.headers["xi-api-key"] == "e"
    assert json.loads(speech.content)["text"] == "hi there"


@pytest.fixture
def gemini_replies(monkeypatch):
    """The real Gemini SDK, talking to a local server that answers with `replies[0]`."""
    replies = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps(
                {"candidates": [{"content": {"role": "model", "parts": [{"text": replies[0]}]}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    yield replies
    server.shutdown()


@pytest.mark.parametrize(
    "reply", ['[{"title": "a"}]', '```json\n[{"title": "a"}]\n```', 'Sure:\n[{"title": "a"}] done']
)
def test_scripts_are_parsed_out_of_model_replies(reply, gemini_replies):
    gemini_replies.append(reply)
    assert saasshorts.generate_scripts({}, "key", language="he") == [{"title": "a"}]


def test_unparseable_script_reply_is_reported(gemini_replies):
    gemini_replies.append("sorry, no")
    with pytest.raises(RuntimeError, match="sorry, no"):
        saasshorts.generate_scripts({}, "key")


@pytest.mark.parametrize(("narration", "language"), [("הקישור בביו", "he"), ("link in bio", None)])
def test_hebrew_narration_is_transcribed_as_hebrew(narration, language, providers, ffmpeg, monkeypatch, tmp_path):
    heard = []
    monkeypatch.setattr(saasshorts, "transcribe_audio_for_subs", lambda path, lang: heard.append(lang) or [])
    config = {"fal_key": "f", "elevenlabs_key": "e", "voice_id": None, "video_mode": "lowcost"}
    saasshorts.generate_full_video({"full_narration": narration}, config, str(tmp_path), log=lambda m: None)
    assert heard == [language]
    speech = next(r for r in providers if "text-to-speech" in r.url.path)
    assert speech.url.path.endswith(saasshorts.DEFAULT_VOICE_ID)


def test_whisper_can_decode_a_voiceover():
    from faster_whisper import decode_audio

    voice = Path(__file__).parents[2] / ".claude/skills/verify-shorts/stub/voice-he.mp3"
    assert len(decode_audio(str(voice))) / 16000 == pytest.approx(13.6, abs=0.2)
