# Publish

After rendering, the user downloads the video or sends it to TikTok, Instagram and YouTube through Upload-Post.

## Sub-features

- `download` saves the MP4.
- `post-now` sends the video with a caption.
- `post-scheduled` adds a date in the user's own time zone.

## How to get to it (user POV)

Finish a render, choose `המשך לשיתוף`, then `שתף ברשתות`.

## Driving it with control

Preconditions: baseline state, and `control journey create-video` has passed, which leaves the browser on this step.

- **Post now.** The journey covers it. `control requests` ends with `/upload-post/upload` and a body of more than 100 KB.
- **Schedule.** `control goto`, repeat the wizard to this step, then `control fill "תזמון" "2030-01-01T10:00"` and `control click button "פרסם"`. The dialog shows `הסרטון נשלח בהצלחה!`.

## Gotchas

- Upload-Post needs both a key and a user ID.
- With S3 configured, video links expire after two hours. Posting later than that fails.
