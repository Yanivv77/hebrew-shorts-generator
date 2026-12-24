# Hebrew Shorts Generator

FastAPI backend (`backend/`) and React SPA (`frontend/`) that turn a URL or description into a 9:16 Hebrew video. Correct Hebrew speech and right-to-left subtitles matter more than anything else here.

## Workflow

pstack is enabled for this repo in `.claude/settings.json`. Start non-trivial work with `/pstack:poteto-mode`.

Prove a change in the running app with the `verify-shorts` skill before calling it done. Unit tests mock the paid providers and FFmpeg, so they miss dependency and rendering breakage. When a user-facing flow changes, update its file in `.claude/skills/verify-shorts/features/` in the same change.

## Checks

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pytest
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
node .claude/skills/verify-shorts/control.mjs --help
```

## Constraints

- `backend/config.py` is the only place that reads model IDs and provider base URLs.
- `eleven_multilingual_v2` does not support Hebrew. Check the ElevenLabs language list before changing `ELEVENLABS_MODEL`.
- `.planning/codebase/` is a May 2026 snapshot that describes files this repo does not contain. Trust the code.
