# gemini-image

A [Claude Code](https://docs.claude.com/en/docs/claude-code) **skill** that lets Claude generate and edit real image files on demand — the one thing the Claude models can't do natively — by calling Google's **Nano Banana 2** (`gemini-3.1-flash-image`).

Once installed, you just ask Claude *"make me an image of …"* or *"edit this image to …"* in any project, and it produces a PNG/JPEG and shows it to you. No app, no copy-pasting prompts into another tool.

- **Zero dependencies** — one Python file using only the standard library, so it runs with the system `python3` in any project without installing anything.
- **Generate and edit** — text→image, or restyle/compose from one or more existing images.
- **Bring your own key** — your Gemini API key, read from an env var or a local `chmod 600` file. Never committed.

---

## Requirements

- **Claude Code** (CLI, desktop, or IDE extension) — skills are auto-discovered from `~/.claude/skills/`.
- **Python 3.9+** (`python3` on your PATH). No pip installs needed.
- A **Google Gemini API key** with image access. Nano Banana 2 image generation generally requires a **paid-tier** key — a free key may return `403`. Get one at <https://aistudio.google.com/app/apikey>.

---

## Install

### 1. Put the skill where Claude looks for it

Clone straight into your personal skills directory:

```bash
git clone https://github.com/dbbaskette/gemini-image.git ~/.claude/skills/gemini-image
```

> Already have the folder? `cd ~/.claude/skills/gemini-image && git pull` to update.
>
> Prefer to keep the repo elsewhere? Clone anywhere and symlink it:
> `ln -s /path/to/gemini-image ~/.claude/skills/gemini-image`

Claude Code discovers any directory under `~/.claude/skills/` that contains a `SKILL.md`. That's the whole registration step — there's nothing to edit in your settings.

### 2. Give it your API key

Pick one (resolution order is env → env → file):

```bash
# Option A — environment variable (add to ~/.zshrc or ~/.bashrc to persist)
export GEMINI_API_KEY="your-key-here"     # GOOGLE_API_KEY also works

# Option B — saved key file (stored chmod 600, gitignored, no shell setup)
echo "your-key-here" | python3 ~/.claude/skills/gemini-image/generate_image.py --save-key
```

### 3. Restart Claude Code

So it picks up the new skill. Confirm it's loaded — the skill name `gemini-image` should appear in your available skills.

---

## Usage

### Through Claude (the point)

Just ask, in any project:

- *"Generate a 16:9 banner image of a neon city skyline at dusk, no text."*
- *"Make a simple flat-style app icon of a paper plane."*
- *"Edit `logo.png` to put it on a dark textured background."*

Claude runs the script, saves the file, and shows it to you.

### Directly from the shell

```bash
# Text → image
python3 ~/.claude/skills/gemini-image/generate_image.py \
  --prompt "a calico cat astronaut, editorial, cinematic light, no text" \
  --aspect 16:9 --resolution 2K --out ./cat-astronaut.png

# Edit / compose from existing image(s) — repeat --image
python3 ~/.claude/skills/gemini-image/generate_image.py \
  --prompt "place this product on a marble countertop, soft daylight" \
  --image ./product.png --out ./product-scene.png
```

| Flag | Default | Notes |
|------|---------|-------|
| `--prompt` | *(required)* | What to draw, or the edit instruction. |
| `--out` | `./gemini-image-<slug>.<ext>` | Output path. Omit it and the extension is chosen from the returned image type. |
| `--aspect` | `16:9` | `1:1`, `4:3`, `3:2`, `9:16`, `21:9`, … |
| `--resolution` | `2K` | `1K`, `2K`, `4K`. |
| `--image` | — | Input image to edit/compose from. Repeatable. |
| `--model` | `gemini-3.1-flash-image` | Override the model id. |

Run `python3 generate_image.py --help` for everything. Exit codes: `0` ok · `2` bad args · `3` no key · `4` API error · `5` no image (prompt filtered).

---

## How it works

`POST https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-image:generateContent` with the `x-goog-api-key` header. The prompt (and any input images, as inline base64 parts) go in `contents`; aspect ratio and resolution go in `generationConfig.imageConfig`. The returned image bytes come back base64-encoded in the response and are written to disk.

The image-config request surface has drifted across model versions, so the script sends the richest config first and **degrades gracefully** (drops `imageSize`, then `imageConfig`) if the API rejects an unknown field — it keeps working across model updates. See [`DESIGN.md`](DESIGN.md) for the full rationale.

---

## Notes & caveats

- **Output format** is whatever Google returns (often JPEG, sometimes PNG). With no `--out`, the file is named with the correct extension; if you pass an explicit `--out`, your exact filename is honored even if the bytes are a different format.
- **"No text" isn't guaranteed** — like most image models, Nano Banana 2 sometimes renders stray lettering even when asked not to. Repeating "no text, no letters, no words" helps.
- **Your key never leaves your machine** — `.api_key` is `chmod 600` and gitignored; it is never sent anywhere except Google's API.

---

## License

MIT — do whatever you like. (No `LICENSE` file yet; add one if you publish widely.)
