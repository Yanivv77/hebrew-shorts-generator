# Create a video

A four-step wizard turns a product URL or a description into a 1080x1920 video with Hebrew speech, a hook card over the opening seconds and burned-in subtitles.

## Sub-features

- `analyze-url` scrapes a site and proposes scripts.
- `analyze-text` proposes scripts from a description alone.
- `actor-generate` offers three generated actor images.
- `actor-upload` uses the user's own PNG, JPEG or WebP.
- `render` runs the job, streams its log and plays the result.

## How to get to it (user POV)

Open the home page, or choose `יוצר` in the navigation.

## Driving it with control

Preconditions: baseline state, keys saved (see [API keys](api-keys.md)).

- **Whole path.** `control journey create-video`. Returns the video URL, duration and size, and writes six images and `create-video.mp4`.
- **Analyze text.** `control click button "תיאור"`, `control fill "תיאור המוצר" "בית קפה שכונתי"`, `control click button "נתח מוצר"`. Buttons starting with `בחר סקריפט:` appear.
- **Upload actor.** On step 2, `control upload <image path>`. The image appears selected and `המשך` is enabled.
- **Subtitles.** Take `video.url` from the journey, then `control frame <url> 2 subtitles`. The first word is on the right, in a serif David face with a black outline.
- **Hook card.** `control frame <url> 2 hook`. A white card near the top reads `חוסכים 50% מהזמן עם CafeFlow!` from right to left, with no empty boxes. It is gone at second 5. The journey checks when it is visible, not what it says, so open the image.

## Gotchas

- Analyze allows one request every 10 seconds per client. A second one returns 429.
- The first render downloads the Whisper `small` model, which takes a few minutes. Later runs take about 30 seconds.
- The stub voice is synthetic, so Whisper mishears words. Judge order, font and timing, not wording.
- A hook card that cannot be drawn is skipped, so a paid render is never lost. The job log then says `Hook text failed`.
