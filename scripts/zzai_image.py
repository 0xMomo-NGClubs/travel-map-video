#!/usr/bin/env python3
"""Optional ZZAI image generator for travel-map-video (zero external dependencies).

Supports text-to-image (hand-drawn maps & watercolor postcards), image-to-image
(stylizing real travel photos into watercolor), and batch JSONL generation.

Register / get an API key: https://0xmomo.com/zzai
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE_URL = os.environ.get("ZZAI_BASE_URL", "https://api.seedance.nz").rstrip("/")
DEFAULT_MODEL = "zhenzhen-image-g-v2.6-lowprice"
SIGNUP_URL = "https://0xmomo.com/zzai"


def resolve_key(cli_key: str | None = None) -> str:
    if cli_key:
        return cli_key.strip()
    for env_name in ("ZZAI_API_KEY", "ZHENZHEN_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    for candidate in (
        Path.home() / ".config" / "zzai" / "api_key",
        Path.home() / ".config" / "seedance" / "api_key",
    ):
        if candidate.is_file():
            val = candidate.read_text(encoding="utf-8").strip()
            if val:
                return val
    return ""


def _req(url: str, data: bytes | None = None, headers: dict[str, str] | None = None, timeout: int = 180) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def api_json(key: str, path: str, payload: dict | None = None) -> dict:
    headers = {"Authorization": f"Bearer {key}"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    status, raw = _req(BASE_URL + path, data, headers)
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = {"raw": raw.decode("utf-8", "replace")[:600]}
    if status >= 400:
        raise RuntimeError(f"HTTP {status} {path}: {json.dumps(parsed, ensure_ascii=False)[:600]}")
    return parsed


def upload_ref(key: str, filepath: str) -> str:
    p = Path(filepath)
    if not p.is_file():
        raise FileNotFoundError(f"Reference image not found: {filepath}")
    boundary = "----zzai" + uuid.uuid4().hex
    mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
        f'filename="{p.name}"\r\nContent-Type: {mime}\r\n\r\n'
    ).encode("utf-8") + p.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
    status, raw = _req(
        BASE_URL + "/v1/files/upload",
        body,
        {
            "Authorization": f"Bearer {key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        timeout=300,
    )
    parsed = json.loads(raw)
    if status >= 400 or not parsed.get("url"):
        raise RuntimeError(f"Upload failed HTTP {status}: {raw[:400]}")
    return str(parsed["url"])


def generate_one(
    key: str,
    model: str,
    prompt: str,
    out_path: str,
    size: str = "9:16",
    resolution: str = "2k",
    quality: str = "high",
    refs: list[str] | None = None,
    timeout: int = 420,
) -> None:
    images = [
        r if r.startswith(("http://", "https://")) else upload_ref(key, r)
        for r in (refs or [])
    ]
    payload: dict = {
        "model": model,
        "prompt": prompt,
        "n": 1,
        "size": size,
        "resolution": resolution,
        "quality": quality,
    }
    if images:
        payload["images"] = images

    res = api_json(key, "/v1/image/generations", payload)
    task_id = res.get("id") or res.get("task_id")
    if not task_id:
        raise RuntimeError(f"Missing task id: {json.dumps(res, ensure_ascii=False)[:400]}")
    print(f"  task={task_id}", flush=True)

    t0 = time.time()
    last_status = None
    while time.time() - t0 < timeout:
        poll = api_json(key, f"/v1/image/generations/{task_id}")
        data = poll.get("data") or {}
        st = data.get("status")
        if st != last_status:
            print(f"  status={st}", flush=True)
            last_status = st
        if st == "FAILURE":
            raise RuntimeError(f"Generation failed: {data.get('fail_reason') or data}")
        if st == "SUCCESS":
            url = data.get("result_url") or (data.get("data") or {}).get("content", {}).get("image_url")
            if not url:
                raise RuntimeError(f"Missing result_url: {json.dumps(data, ensure_ascii=False)[:400]}")
            dl_status, img_bytes = _req(url, headers={"User-Agent": "travel-map-video/1.0"}, timeout=300)
            if dl_status >= 400:
                raise RuntimeError(f"Download failed HTTP {dl_status}")
            target = Path(out_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(img_bytes)
            print(f"  saved {target} ({len(img_bytes)} bytes)", flush=True)
            return
        time.sleep(4)
    raise RuntimeError("Timed out waiting for ZZAI image generation.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Optional ZZAI image generator for travel-map-video (https://0xmomo.com/zzai)"
    )
    parser.add_argument("--prompt", help="Image generation prompt")
    parser.add_argument("--out", help="Output image path (e.g. assets/map.png)")
    parser.add_argument("--batch", help="Batch JSONL file (one JSON task per line)")
    parser.add_argument("--image", action="append", default=[], help="Reference image path/URL for img2img (repeatable)")
    parser.add_argument("--size", default="9:16", help="Aspect ratio: 9:16, 4:3, 16:9, 1:1 (default: 9:16)")
    parser.add_argument("--resolution", default="2k", help="1k, 2k, 4k (default: 2k)")
    parser.add_argument("--quality", default="high", help="low, medium, high (default: high)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"ZZAI model (default: {DEFAULT_MODEL})")
    parser.add_argument("--api-key", help="Override ZZAI_API_KEY")
    parser.add_argument("--save-key", help="Save your ZZAI API key locally (~/.config/zzai/api_key) for future runs")
    parser.add_argument("--check", action="store_true", help="Check whether ZZAI_API_KEY is configured")
    args = parser.parse_args()

    if args.save_key:
        cleaned = args.save_key.strip()
        if not cleaned or cleaned in ("your-api-key", "把你的Key粘贴在这里"):
            print("Error: please paste your real ZZAI API key.", file=sys.stderr)
            return 1
        key_file = Path.home() / ".config" / "zzai" / "api_key"
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key_file.write_text(cleaned + "\n", encoding="utf-8")
        try:
            os.chmod(key_file, 0o600)
        except OSError:
            pass
        print(f"Saved ZZAI API key to {key_file} (ready to use!).")
        return 0

    key = resolve_key(args.api_key)
    if args.check:
        print(f"ZZAI endpoint : {BASE_URL}")
        print(f"ZZAI model    : {args.model}")
        print(f"ZZAI key      : {'configured' if key else 'missing'}")
        if not key:
            print(
                f"\n1. Register & copy your API Key at: {SIGNUP_URL}\n"
                '2. Paste & press Enter (Mac/Win/Linux permanent):\n'
                '   python3 scripts/zzai_image.py --save-key "PASTE_YOUR_KEY_HERE"'
            )
        return 0 if key else 1

    if not key:
        print(
            "ZZAI_API_KEY is not configured yet.\n\n"
            f"Step 1: Register and copy your API Key at: {SIGNUP_URL}\n"
            "Step 2: Open Terminal (macOS) or PowerShell (Windows), paste ONE command below and press Enter:\n\n"
            '  [Easiest / All OS permanent]\n'
            '  python3 scripts/zzai_image.py --save-key "PASTE_YOUR_KEY_HERE"\n\n'
            '  [macOS zsh env var]\n'
            '  echo \'export ZZAI_API_KEY="PASTE_YOUR_KEY_HERE"\' >> ~/.zshrc && source ~/.zshrc\n\n'
            '  [Windows PowerShell env var]\n'
            '  setx ZZAI_API_KEY "PASTE_YOUR_KEY_HERE"\n',
            file=sys.stderr,
        )
        return 1

    if args.batch:
        lines = [ln.strip() for ln in Path(args.batch).read_text(encoding="utf-8").splitlines() if ln.strip()]
        for idx, line in enumerate(lines, 1):
            task = json.loads(line)
            target = task["target"]
            if Path(target).is_file():
                print(f"[{idx}/{len(lines)}] skip existing {target}")
                continue
            print(f"[{idx}/{len(lines)}] {target}")
            generate_one(
                key=key,
                model=task.get("model", args.model),
                prompt=task["prompt"],
                out_path=target,
                size=task.get("size", args.size),
                resolution=task.get("resolution", args.resolution),
                quality=task.get("quality", args.quality),
                refs=task.get("images"),
            )
        return 0

    if not args.prompt or not args.out:
        parser.error("Provide --prompt and --out, or --batch <tasks.jsonl>.")

    generate_one(
        key=key,
        model=args.model,
        prompt=args.prompt,
        out_path=args.out,
        size=args.size,
        resolution=args.resolution,
        quality=args.quality,
        refs=args.image,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
