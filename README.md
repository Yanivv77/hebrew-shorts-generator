# Hebrew Shorts Generator

Turns a product URL or a short description into a vertical Hebrew video for TikTok, Reels and Shorts. It writes the script, generates an actor and a Hebrew voiceover, cuts in b-roll, and burns in a hook title and right-to-left subtitles.

## Run it

You need Docker and API keys for Gemini, ElevenLabs and fal.ai.

```bash
cp .env.example .env    # add your keys, or leave them empty and enter them in the app
docker compose up --build
```

Open http://localhost:8000. The first Hebrew render downloads a Whisper model of about 500 MB and keeps it in a Docker volume.

S3 is optional. Without it videos stay in `output/` and the gallery is empty.

## Develop

You need Node 26, [uv](https://docs.astral.sh/uv/) and FFmpeg on your `PATH`. uv installs Python 3.14.

```bash
cd backend && uv sync && uv run uvicorn app:app --reload
cd frontend && npm ci && npm run dev    # http://localhost:5173, proxies to :8000
```

Set `BACKEND_URL` if the backend runs elsewhere. Outside Docker, the hook title also needs the [Culmus](https://culmus.sourceforge.io/) fonts and a Pillow build with Raqm. Without them the video renders with no hook title and the job log says so.

## Check a change

```bash
cd backend && uv run ruff check . && uv run ty check && uv run pytest
cd frontend && npm run typecheck && npm run lint && npm test
```

To drive the whole app without spending credits:

```bash
node .claude/skills/verify-shorts/control.mjs up
node .claude/skills/verify-shorts/control.mjs journey create-video
node .claude/skills/verify-shorts/control.mjs down
```

It runs the production image against stand-ins for the paid providers and saves screenshots and video frames in `.verify/`.

## Working with Claude Code

The repo enables the [pstack](https://github.com/cursor/plugins/tree/main/pstack) plugin. Claude Code offers to install it when you trust the folder. Start a task with `/pstack:poteto-mode`, and run `/pstack:maintain-verification-skill` after changing a user-facing flow.
