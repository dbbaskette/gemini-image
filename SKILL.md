---
name: gemini-image
description: Use when asked to generate, create, make, render, draw, or design an image, picture, photo, logo, icon, banner, illustration, wallpaper, or concept art as an actual image file — or to edit, restyle, inpaint, or modify an existing image. Produces a real PNG via Google's Nano Banana 2 (gemini-3.1-flash-image), the image capability Claude lacks natively.
---

# Gemini Image (Nano Banana 2)

## Overview
Claude can't render images itself. This skill shells out to Google's
`gemini-3.1-flash-image` ("Nano Banana 2") to produce or edit a real image
file. Reach for it whenever the user wants an actual image — not a description
or an SVG.

## When to use
- "Generate / create / make / draw / render an image of …" — logos, icons,
  banners, hero images, illustrations, concept art, backgrounds, mockups.
- "Edit / restyle / change this image …" — pass the existing file(s) with
  `--image`; Nano Banana 2 edits and composes from input images.

**When NOT to use**
- The current project already has its own image pipeline (e.g. an in-app
  generator) and you're working inside that flow — prefer it.
- The user only wants a text description, an SVG, or a diagram you can write
  directly.

## Usage
Zero-dependency script — runs with the system `python3`, no installs:

```bash
python3 ~/.claude/skills/gemini-image/generate_image.py \
  --prompt "a calico cat astronaut, editorial, cinematic light, no text" \
  --aspect 16:9 --resolution 2K --out ./cat-astronaut.png
```

Edit / compose from existing image(s) — repeat `--image`:

```bash
python3 ~/.claude/skills/gemini-image/generate_image.py \
  --prompt "place this product on a marble countertop, soft daylight" \
  --image ./product.png --out ./product-scene.png
```

| Flag | Default | Notes |
|------|---------|-------|
| `--prompt` | (required) | What to draw, or the edit instruction. |
| `--out` | `./gemini-image-<slug>.png` | Output path. |
| `--aspect` | `16:9` | `1:1`, `4:3`, `3:2`, `9:16`, `21:9`, … |
| `--resolution` | `2K` | `1K`, `2K`, `4K`. |
| `--image` | — | Input image to edit/compose. Repeatable. |

Run with `--help` for the rest.

On success the script prints `SAVED <abs-path>`. Then **show the file to the
user** with the file-send tool and tell them where it landed.

## API key
Resolution order: `GEMINI_API_KEY` env → `GOOGLE_API_KEY` env →
`~/.claude/skills/gemini-image/.api_key` (gitignored, chmod 600).

If the script exits **code 3 / `no API key`**: ask the user once for their
Gemini API key, then save it (never print it back, never commit it):

```bash
echo "THE_KEY" | python3 ~/.claude/skills/gemini-image/generate_image.py --save-key
```

## Errors
- **exit 3** — no key (see above).
- **exit 4** — API error; the script prints the HTTP status + Google's
  message. A 403 usually means the key lacks image access, isn't on a paid
  tier, or the Generative Language API isn't enabled for it.
- **exit 5** — no image returned (prompt was safety-filtered); the script
  prints the block reason. Rephrase and retry.
