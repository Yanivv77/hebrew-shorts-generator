# Gallery

A public list of finished videos, with a page per video for search engines.

## Sub-features

- `gallery-spa` is the in-app grid with a player dialog.
- `gallery-page` is the server-rendered `/gallery` and `/gallery/<id>`.
- `gallery-sitemap` is `/sitemap.xml`.

## How to get to it (user POV)

Choose `גלריה` in the navigation for the in-app grid. Open or reload `/gallery` for the server-rendered page.

## Driving it with control

Preconditions: baseline state.

- **In-app grid.** `control goto`, `control click link "גלריה"`, `control snapshot`. The heading is `גלריה` with the text `אין סרטונים בגלריה עדיין`.
- **Server-rendered page.** `control goto gallery`, `control snapshot`. The heading is `גלריית סרטונים` with the text `אין סרטונים עדיין`.

## Gotchas

- The gallery lists videos from S3 only. The verification stack has no S3, so only the empty state is reachable. Report populated-gallery checks as not driven; `backend/tests/test_app.py` covers escaping.
- The same URL shows two different pages depending on whether the user navigated or reloaded.
