# Hebrew Shorts Generator

FastAPI backend (`backend/`) and React SPA (`frontend/`) that turn a URL or description into a 9:16 Hebrew video. Correct Hebrew speech and right-to-left subtitles matter more than anything else here.

## Workflow

pstack is enabled for this repo in `.claude/settings.json`. Start non-trivial work with `/pstack:poteto-mode`.

- **Bugs:** reproduce in the running app before editing. If it does not reproduce, say so and stop.
- **Open design questions:** answer them with a throwaway prototype and its frames, not an abstract plan.
- **Large changes:** split them into PRs that can each be verified alone.
- **Done means shown:** give the command that ran, the screenshots, frames or video from `.verify/`, and what stayed unverified.

Prove a change in the running app with the `verify-shorts` skill before calling it done. Unit tests mock the paid providers and FFmpeg, so they miss dependency and rendering breakage. When a user-facing flow changes, update its file in `.claude/skills/verify-shorts/features/` in the same change. Run `/pstack:maintain-verification-skill` now and then to catch drift.

## Checks

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pytest
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
node .claude/skills/verify-shorts/control.mjs --help
```

## Constraints

- `backend/config.py` is the only place that reads model IDs and provider base URLs.
- `eleven_multilingual_v2` does not support Hebrew. Check the ElevenLabs language list before changing `ELEVENLABS_MODEL`.
- On-video text uses David CLM. Check digits, Latin and punctuation before changing the font: Noto Sans Hebrew has none of them.
