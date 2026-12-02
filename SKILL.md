---
name: travel-map-video
description: Create polished vertical (9:16) or landscape (16:9) animated travel itinerary videos by combining a hand-drawn illustrated map, user-supplied real travel photos or AI watercolor postcards, GSAP camera choreography, SVG dashed routes, and HyperFrames MP4 rendering. Use whenever a user wants to turn a trip itinerary, travel guide, or set of travel photos into a shareable map-based animated travel video.
---

# Travel Map Video

Build crisp, deterministic, zero-gibberish animated travel guide videos from a structured itinerary (`trip.json`). Instead of gambling on end-to-end AI video models (which suffer from garbled text, drifting map geography, and uncontrollable timing), this workflow separates **visual craft** from **motion choreography**:

1. **Map artwork**: 1 clean, text-free hand-drawn illustrated map of the destination.
2. **Stop postcards**: Either the user's **real travel photos** (polaroid/editorial postcard framing), **AI-generated watercolor postcards**, or a **hybrid mix** of both.
3. **Deterministic HTML + SVG + GSAP choreography**: Generated from `trip.json` via `scripts/build_composition.py` — continuous camera pan/zoom, SVG `<mask>` dashed routes, animated transport icon (train / plane / car / ferry), progress capsule (`D1 · D2 · D3...`), bouncing pins, and safe-zone-compliant typography.
4. **HyperFrames render**: Automated layout/contrast checks + frame-by-frame MP4 export (`1080×1920` 30fps default).

## Prerequisites

- **Python 3.9+** (standard library only — zero pip dependencies)
- **Node.js 22+**, **FFmpeg**, and **HyperFrames** (`npx hyperframes`) for validation, snapshot inspection, and MP4 rendering
- Any image generation tool (built-in image generator, OpenAI/Codex, Gemini, Midjourney, Flux, ComfyUI, or built-in optional [ZZAI](https://0xmomo.com/zzai) script `scripts/zzai_image.py`) if generating the map or AI postcards — **not** required if the user supplies their own map and photos.

## Workflow

### Step 1: Research Itinerary (Web Search) & Gather Brief

When the user provides only a destination name or rough idea (e.g., "德清莫干山 3 日游" or "京都 5 站 Citywalk"), **use web search first** (when available) to ground every detail in reality:
- **Geographic layout**: Confirm real cardinal directions (north/south/east/west) of major landmarks so the hand-drawn map and dashed route flow naturally without backtracking.
- **Authentic spots & pacing**: Choose iconic, visually distinct stops (`2` to `8` stops supported — works for 2–7 day itineraries `D1..D7`, 1-day multi-spot city walks `01..06`, or multi-city road trips).
- **Realistic budget**: Estimate a grounded per-person budget for ordinary comfortable travelers (standard homestay/hotel split by 2 + tickets + local food + local transit — avoid inflated luxury resort pricing unless requested).
- **Transport icon**: Match real arrival mode: `train` (high-speed rail), `plane`, `car`, or `ferry`.

Also clarify (or infer):
- **Duration**: Default `15s` for 3 stops; auto-scales (~3.25s per stop + opening/outro, so 5 stops ≈ `21.5s`, 6 stops ≈ `24.7s`).
- **Postcard source mode**:
  - `photo` (**Recommended when user has real photos**): Use the user's real travel photos for postcards. Ask for local file paths (or folder) and which stop each photo belongs to. Supports focal-point framing (`objectPosition`, e.g. `"50% 35%"` for portraits) and subtle film/editorial postcard styling.
  - `ai`: Generate matching hand-drawn watercolor/gouache postcards with any available image generator (strictly **no text / no borders**).
  - `hybrid`: Mix real photos on some stops and AI illustrations on others, or optionally stylize real photos into watercolor via img2img.
- **Theme preset**: `cream-terracotta` (default warm beige + tomato orange), `lake-azure` (sky blue + coral), `matcha-ink` (sage tea green + vermilion), or custom hex colors.
- **Optional BGM**: Local MP3/WAV/M4A file path if the user wants background music.

### Step 2: Prepare Visual Assets (`assets/`)

Create a project directory (e.g. `./my-trip-video/assets/`) containing:
1. `assets/map.png` — Clean hand-drawn map of the destination (**strictly zero text, zero pins, zero dashed lines**). See `references/prompt-templates.md` for tested map prompts.
2. `assets/day-1.jpg` (or `.png`), `assets/day-2.jpg`, ... — One image per stop:
   - **Real photos**: Copy user photos directly into `assets/`. If images are HEIC or huge (>4K), convert/resize to JPEG/PNG (max 2000px wide) via `sips` (macOS) or `ffmpeg` for fast rendering.
   - **AI postcards**: Generate 4:3 horizontal illustrations matching the map's palette (see `references/prompt-templates.md`).
3. **Optional audio**: Copy BGM file to `assets/bgm.mp3`.

#### Fallback Image Generation via ZZAI (`scripts/zzai_image.py`)

If the current agent/model cannot generate images directly (or hits quota limits) and the user does not have another image tool configured, use the bundled optional ZZAI script (`zhenzhen-image-g-v2.6-lowprice`, supports 9:16 maps, 4:3 postcards, img2img photo-to-watercolor, and batch JSONL):

```bash
# Check key
python3 scripts/zzai_image.py --check

# Single image (9:16 map or 4:3 postcard)
python3 scripts/zzai_image.py --prompt "..." --out assets/map.png --size 9:16

# Photo -> watercolor stylization (img2img)
python3 scripts/zzai_image.py --prompt "..." --image my-photo.jpg --out assets/day-1.png --size 4:3
```

If `ZZAI_API_KEY` is not set, guide the user with foolproof copy-paste steps:
1. Register and copy an API Key at **https://0xmomo.com/zzai**.
2. Open **Terminal** (macOS) or **PowerShell** (Windows), paste one of the commands below (replacing `PASTE_YOUR_KEY_HERE`) and press Enter:
   - **All OS (easiest, permanent)**: `python3 scripts/zzai_image.py --save-key "PASTE_YOUR_KEY_HERE"`
   - **macOS (zsh env var)**: `echo 'export ZZAI_API_KEY="PASTE_YOUR_KEY_HERE"' >> ~/.zshrc && source ~/.zshrc`
   - **Windows (PowerShell env var)**: `setx ZZAI_API_KEY "PASTE_YOUR_KEY_HERE"` (then reopen terminal)
3. Or tell the user they can skip ZZAI and supply their own map/photos instead.

### Step 3: Locate Exact Pin Coordinates on the Map

Inspect `assets/map.png` visually (via `read_file` or image inspection) to identify the `(x, y)` coordinates of each landmark in `1080×1920` canvas coordinates (or open `scripts/pick_coords.html` in any browser to click landmarks and copy exact `[x, y]` coordinates).

Rules for clean pin placement:
- Keep pins inside `x ∈ [140, 940]` and `y ∈ [320, 1340]` so zoomed-in camera frames never clip map edges.
- Set each stop's `cardPosition` to `"below"` (if pin is in the upper half, `y < 880`) or `"above"` (if pin is in the lower half, `y >= 880`), or leave as `"auto"` to let the generator decide automatically.

### Step 4: Write `trip.json` & Generate `index.html`

Write `trip.json` following `references/trip-schema.md` (see `examples/hangzhou-westlake.trip.json` and `examples/real-photos.trip.json`).

Run the zero-dependency generator:

```bash
python3 scripts/build_composition.py trip.json --out ./my-trip-video
```

What `build_composition.py` handles automatically:
- **Boundary-clamped camera math**: Calculates exact GSAP `x, y, scale` for every stop so the map never reveals blank borders.
- **True dashed-line SVG `<mask>` reveals**: Animates every route segment as an authentic dashed line (never turning solid).
- **Zero-occlusion pin tags**: Automatically hides off-screen/previous pin labels during zoomed-in shots and reveals all pin labels together on the ending full-map overview.
- **Safe-zone compliance**: Keeps top progress bar below `168px` and all ending text/CTA buttons strictly above the bottom `15%` (`y <= 1632px` on `1080×1920`).
- **Real-photo editorial treatment**: Applies warm paper border, subtle vignette, optional date/location Polaroid stamp, and smooth Ken Burns drift for `mode: "photo"` cards.
- **Offline GSAP support**: Automatically bundles local GSAP if found in the local HyperFrames install, or falls back to jsDelivr CDN.

### Step 5: Validate, Visually Inspect & Render MP4

Run inside the generated project directory (`./my-trip-video`):

```bash
# 1. Automated lint, runtime, layout, motion & contrast checks
npx hyperframes check --json

# 2. Capture keyframe contact sheet (opening, each day midpoint, ending)
npx hyperframes snapshot --at 1.0,4.6,8.3,11.4,14.2

# 3. Inspect contact-sheet.jpg to verify pin alignment, photo crop & text legibility
#    Adjust trip.json (pin x/y, objectPosition, tagOffset) and re-run build_composition.py if needed.

# 4. Render final delivery MP4
npx hyperframes render --quality delivery --output travel-map-video.mp4

# 5. Verify duration and stream metadata
ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,r_frame_rate,duration,nb_frames,codec_name \
  -of default=noprint_wrappers=1 travel-map-video.mp4
```

## Tips for Best Results

- **Real photos look best when curated**: Pick 1 standout photo per day with strong horizontal/4:3 framing (or set `"objectPosition": "50% 25%"` for vertical portraits so faces are never cropped).
- **Keep copy concise**: On vertical 9:16 mobile screens, keep card titles ≤ 11 Chinese characters (or ≤ 5 English words) and subtitles ≤ 14 Chinese characters so viewers can read them effortlessly within 2–3 seconds.
- **Re-iterate fast**: Changing any copy, color, photo, timing, or pin position only requires editing `trip.json` and re-running `build_composition.py` (~0.05s) — no need to regenerate images!
