# Design: `gemini-image` skill

A global Claude Code skill that lets the agent produce real image files on
demand via Google's Nano Banana 2 — the capability Claude lacks natively.

## Decisions
- Form: global skill at `~/.claude/skills/gemini-image/` (every project).
- Model: `gemini-3.1-flash-image` ("Nano Banana 2"), `:generateContent`.
- Runtime: zero-dependency `python3` (stdlib only) — no installs anywhere.
- Modes: text→image, and edit/compose from input image(s) via `--image`.
- Controls: `--aspect` (16:9 default), `--resolution` (2K default; 1K/2K/4K).
- Key: `GEMINI_API_KEY` → `GOOGLE_API_KEY` → `.api_key` (chmod 600, gitignored).
- Output: `SAVED <abs-path>` to stdout; PNG to `--out` or `./gemini-image-<slug>.png`.

## API shape
`POST {API_ROOT}/models/gemini-3.1-flash-image:generateContent`, auth header
`x-goog-api-key`. Body: `contents[].parts[]` (text + optional `inline_data`
images) plus `generationConfig.responseModalities` and `imageConfig`
(`aspectRatio`, `imageSize`). Because that config surface has drifted across
model versions, the script sends the richest config first and degrades
gracefully (drops `imageSize`, then `imageConfig`) on an unknown-field 400, so
the skill keeps working across versions. Image bytes come back at
`candidates[0].content.parts[].inlineData.data` (base64) with `mimeType`.

## Out of scope
- Imagen (`:predict`) — covered elsewhere for high-fidelity hero images.
- Provider abstraction — Google/Nano-Banana-specific by design.
