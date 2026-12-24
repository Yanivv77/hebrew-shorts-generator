# API keys

Users bring their own provider keys. The browser stores them and sends them as request headers.

## Sub-features

- `keys-save` stores all five values.
- `keys-live` applies them at once, without a reload.
- `keys-persist` keeps them after a reload.

## How to get to it (user POV)

Choose the gear, `הגדרות API`, on any page.

## Driving it with control

Preconditions: baseline state.

- **Save.** `control click button "הגדרות API"`, `control fill "Gemini API Key" stub`, `control click button "שמור"`. The dialog closes.
- **Live.** Without reloading, analyze a product. It succeeds instead of returning `Gemini API key required`.
- **Persist.** `control goto`, reopen the dialog, `control snapshot`. The Gemini field is filled.

## Gotchas

- Never enter real keys in a verification run. The stub accepts any value.
- Keys are stored per browser profile, and each `up` starts a new profile.
