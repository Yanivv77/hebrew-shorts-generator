---
name: verify-shorts
description: Drive the real Hebrew Shorts app (web UI, API, Whisper, FFmpeg) in Docker with stubbed paid providers, and capture evidence. Use to prove any change to the creator wizard, rendering, subtitles, gallery, publishing, dependencies or the Dockerfile.
---

# Verify Hebrew Shorts

`control.mjs` runs the production image next to a stub of the paid providers (Gemini, ElevenLabs, fal.ai, Upload-Post) and drives it through a headless browser. Scraping, Whisper, FFmpeg, fonts and storage are real. No API keys are needed and nothing is billed.

Run from the repo root. Every command prints JSON and exits non-zero on failure.

## Launch

```bash
npm --prefix frontend ci                                     # once, for Playwright
node .claude/skills/verify-shorts/control.mjs up
```

Needs a running Docker engine and any Chromium or Chrome (`SHORTS_VERIFY_BROWSER` overrides the path). `up` builds the image, waits for health checks, opens the browser and runs `doctor`.

The app listens on `127.0.0.1:8017`. The Compose project name is fixed, so run one instance per machine.

## Doctor

```bash
node .claude/skills/verify-shorts/control.mjs doctor
```

`ok: true` means both containers are healthy, the built JavaScript is served as JavaScript, and the browser is attached. Run it first when anything looks wrong, then `logs`.

## Drive

```bash
node .claude/skills/verify-shorts/control.mjs journey create-video
```

This is the main proof: save keys, analyze a site, pick an actor, render, publish. For anything else, compose the small commands (`goto`, `click`, `fill`, `upload`, `wait`), which target ARIA roles and accessible names. Recipes are in [the feature map](features/README.md).

Code changes need `down` then `up`, because the image contains the code.

## Evidence

Files go to `.verify/` (ignored by git) and survive `down`.

- UI: `screenshot <name>` plus `snapshot` for the ARIA tree.
- Rendering: `frame <video_url> <seconds> <name>`. Open the image. A completed job does not prove the Hebrew is readable or in the right order.
- Motion and sound: `save <video_url> <name>` copies the finished MP4. The journey saves `create-video.mp4`.
- Provider calls: `requests` shows what the app sent, including model IDs and Hebrew text.

The stub proves our side of each provider contract. It does not prove that a real provider accepts the request or that a voice sounds native. Say so when a change touches a model ID or a request body.

## Cleanup

```bash
node .claude/skills/verify-shorts/control.mjs down
```

Stops only the containers and browser that `up` started. `down --dry-run` lists them first. The downloaded Whisper models stay in the `shorts-verify_whisper-models` volume.
