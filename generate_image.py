#!/usr/bin/env python3
"""Generate or edit an image with Google's Nano Banana 2 (gemini-3.1-flash-image).

Zero dependencies: uses only the Python standard library, so it runs with the
system `python3` in any project without installing anything.

Examples
--------
Text -> image:
    python3 generate_image.py --prompt "a calico cat astronaut, cinematic" \
        --aspect 16:9 --resolution 2K --out ./cat.png

Edit / compose from an existing image (repeat --image for several):
    python3 generate_image.py --prompt "put this on a marble countertop" \
        --image ./product.png --out ./scene.png

Save the API key (read from stdin, stored chmod 600, gitignored):
    echo "YOUR_KEY" | python3 generate_image.py --save-key

Exit codes
----------
    0  success
    2  bad arguments
    3  no API key found
    4  API/HTTP error (status + Google's message printed)
    5  no image returned (prompt likely safety-filtered)
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-3.1-flash-image"  # "Nano Banana 2"
KEY_FILE = Path(__file__).resolve().parent / ".api_key"

_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".heic": "image/heic",
}
_EXT_BY_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def resolve_key(explicit: str | None) -> str | None:
    """Key resolution order: --api-key -> env -> gitignored key file."""
    if explicit:
        return explicit.strip()
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(var)
        if val and val.strip():
            return val.strip()
    if KEY_FILE.exists():
        val = KEY_FILE.read_text().strip()
        if val:
            return val
    return None


def slugify(text: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", text.lower())[:6]
    slug = "-".join(words)[:40].strip("-")
    return slug or "image"


def guess_mime(path: Path) -> str:
    return _MIME_BY_EXT.get(path.suffix.lower(), "image/png")


def build_parts(prompt: str, image_paths: list[str]) -> list[dict]:
    parts: list[dict] = [{"text": prompt}]
    for raw in image_paths:
        p = Path(raw).expanduser()
        if not p.is_file():
            log(f"ERROR: --image file not found: {p}")
            sys.exit(2)
        data = base64.b64encode(p.read_bytes()).decode()
        parts.append({"inline_data": {"mime_type": guess_mime(p), "data": data}})
    return parts


def config_variants(aspect: str, resolution: str) -> list[dict]:
    """generationConfig fallbacks, most-specific first.

    The image-config surface has drifted across model versions, so if the API
    rejects an unknown field we degrade gracefully instead of failing the call.
    """
    return [
        {"responseModalities": ["IMAGE"],
         "imageConfig": {"aspectRatio": aspect, "imageSize": resolution}},
        {"responseModalities": ["TEXT", "IMAGE"],
         "imageConfig": {"aspectRatio": aspect}},
        {"responseModalities": ["TEXT", "IMAGE"]},
    ]


_CONFIG_ERR_HINTS = (
    "imageconfig", "imagesize", "image_size", "responsemodalities",
    "response_modalities", "aspectratio", "aspect_ratio", "unknown name",
    "invalid json payload",
)


def post(model: str, key: str, parts: list[dict], gen_config: dict) -> tuple[int, dict | str]:
    url = f"{API_ROOT}/models/{model}:generateContent"
    body = {"contents": [{"parts": parts}], "generationConfig": gen_config}
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, raw
    except urllib.error.URLError as e:
        return 0, f"network error: {e.reason}"


def extract_image(data: dict) -> tuple[bytes, str, str] | None:
    """Return (image_bytes, mime, joined_text) or None if no image part."""
    candidates = data.get("candidates") or []
    if not candidates:
        return None
    parts = (candidates[0].get("content") or {}).get("parts") or []
    img_b64 = mime = None
    texts: list[str] = []
    for part in parts:
        blob = part.get("inlineData") or part.get("inline_data")
        if blob and blob.get("data") and img_b64 is None:
            img_b64 = blob["data"]
            mime = blob.get("mimeType") or blob.get("mime_type") or "image/png"
        elif part.get("text"):
            texts.append(part["text"])
    if not img_b64:
        return None
    return base64.b64decode(img_b64), mime, "\n".join(texts).strip()


def block_reason(data: dict) -> str:
    fb = data.get("promptFeedback") or {}
    if fb.get("blockReason"):
        return str(fb["blockReason"])
    candidates = data.get("candidates") or []
    if candidates and candidates[0].get("finishReason"):
        return str(candidates[0]["finishReason"])
    return "unknown"


def save_key_from_stdin() -> int:
    key = sys.stdin.read().strip()
    if not key:
        log("ERROR: no key on stdin. Usage: echo KEY | generate_image.py --save-key")
        return 2
    KEY_FILE.write_text(key + "\n")
    os.chmod(KEY_FILE, 0o600)
    log(f"Saved key to {KEY_FILE} (chmod 600).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate/edit an image via Nano Banana 2 (gemini-3.1-flash-image).")
    ap.add_argument("--prompt", help="Text description of the image (or the edit instruction).")
    ap.add_argument("--out", help="Output path. Default: ./gemini-image-<slug>.<ext>")
    ap.add_argument("--aspect", default="16:9",
                    help="Aspect ratio, e.g. 16:9 (default), 1:1, 4:3, 3:2, 9:16, 21:9.")
    ap.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"],
                    help="Image resolution (default 2K).")
    ap.add_argument("--image", action="append", default=[],
                    help="Input image file to edit/compose from. Repeatable.")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Model id (default {DEFAULT_MODEL}).")
    ap.add_argument("--api-key", help="API key (else GEMINI_API_KEY/GOOGLE_API_KEY env or saved key file).")
    ap.add_argument("--save-key", action="store_true", help="Read a key from stdin and store it, then exit.")
    args = ap.parse_args()

    if args.save_key:
        return save_key_from_stdin()

    if not args.prompt:
        log("ERROR: --prompt is required.")
        return 2

    key = resolve_key(args.api_key)
    if not key:
        log("ERROR: no API key. Set GEMINI_API_KEY, or save one:\n"
            "  echo YOUR_KEY | python3 "
            f"{Path(__file__).resolve()} --save-key")
        return 3

    parts = build_parts(args.prompt, args.image)

    last_err = ""
    for i, gen_config in enumerate(config_variants(args.aspect, args.resolution)):
        status, payload = post(args.model, key, parts, gen_config)

        if status == 200 and isinstance(payload, dict):
            result = extract_image(payload)
            if result:
                img, mime, text = result
                out = Path(args.out).expanduser() if args.out else Path(
                    f"./gemini-image-{slugify(args.prompt)}{_EXT_BY_MIME.get(mime, '.png')}")
                if not out.suffix:
                    out = out.with_suffix(_EXT_BY_MIME.get(mime, ".png"))
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(img)
                if i > 0:
                    log(f"(used generationConfig fallback #{i})")
                if text:
                    log(f"model note: {text}")
                print(f"SAVED {out.resolve()}")
                print(f"mime={mime} bytes={len(img)} model={args.model}")
                return 0
            # 200 but no image -> safety filter / empty
            log(f"ERROR: no image returned (reason: {block_reason(payload)}). "
                "Try rephrasing the prompt.")
            return 5

        # Non-200: decide whether to try the next config variant.
        msg = json.dumps(payload) if isinstance(payload, dict) else str(payload)
        last_err = f"HTTP {status}: {msg[:500]}"
        if status == 400 and any(h in msg.lower() for h in _CONFIG_ERR_HINTS):
            continue  # config field rejected -> degrade and retry
        break  # auth/quota/server/network error -> stop

    log(f"ERROR: image generation failed. {last_err}")
    if "403" in last_err or "PERMISSION_DENIED" in last_err:
        log("Hint: a 403 usually means the key lacks image access, isn't on a "
            "paid tier, or the Generative Language API isn't enabled for it.")
    return 4


if __name__ == "__main__":
    sys.exit(main())
