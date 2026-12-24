# Feature map

What a user can do in Hebrew Shorts, how to reach it, and how to prove it. Read this before driving the app.

## Baseline

- `control` below means `node .claude/skills/verify-shorts/control.mjs`.
- `control up` returned `ok: true`.
- Jobs live in memory. `control down` then `control up` gives an empty state.
- The stub website is `http://providers:9000/site`.

## Conventions

- Target accessible names, which are in Hebrew. Quote them.
- Routes have no leading slash: `control goto gallery`.
- Capture the action and the resulting state.
- Report a path you could not reach, with the command you tried.

## Features

- [Create a video](create-video.md): the four-step wizard, from product to rendered video.
- [Publish](publish.md): download or post the result.
- [Gallery](gallery.md): the public list, video pages and sitemap.
- [API keys](api-keys.md): the settings dialog that holds the user's own keys.
