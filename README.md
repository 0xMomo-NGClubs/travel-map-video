# Travel Map Video Skill (`travel-map-video`)

> Turn any travel itinerary + **real travel photos** (or AI watercolor postcards) into a crisp, zero-gibberish **9:16 vertical animated map video** using **HTML + SVG + GSAP + HyperFrames**.

将任意城市旅行攻略 + **你的真实旅行照片**（或 AI 水彩明信片）一键生成 **9:16 竖屏手绘地图运镜短视频**，彻底告别端到端 AI 视频的文字乱码、地图漂移与抽卡失控。

---

## Why This Workflow Works / 为什么这套流程更稳

| Challenge in AI Video | This Skill's Approach |
| --- | --- |
| Garbled Chinese/English text | All typography, ticket cards, day pills, and CTAs are crisp HTML/CSS |
| Drifting geography & broken routes | 1 clean illustrated map + deterministic SVG `<mask>` dashed routes & GSAP camera math |
| Unusable AI faces / generic scenes | Drop in your **own real travel photos** (`mode: "photo"`) or mix real photos + AI watercolor |
| Endless regeneration to change a word | Edit `trip.json` and rebuild `index.html` in `0.05s`, then render via HyperFrames |

---

## Install as an Agent Skill / 安装为 Agent Skill

Works with **Antigravity**, **Claude Code**, **Codex**, **Cursor**, and any agent supporting `SKILL.md`:

```bash
# Project-level (recommended for teams)
git clone https://github.com/0xMomo-NGClubs/travel-map-video.git .agents/skills/travel-map-video

# Or global install
git clone https://github.com/0xMomo-NGClubs/travel-map-video.git ~/.agents/skills/travel-map-video
```

---

## Quick Start / 快速上手

### 1. Prepare Assets (`assets/`)
- `assets/map.png` — A clean 9:16 hand-drawn map (**zero text, zero pins**). See [`references/prompt-templates.md`](./references/prompt-templates.md).
- `assets/day-1.jpg`, `assets/day-2.jpg`, `assets/day-3.jpg` — Your **real travel photos** (or AI watercolor postcards).
- *(Optional)* `assets/bgm.mp3` — Background music track.

> **Optional — Fast Hand-Drawn Asset Generation ([ZZAI](https://www.zzai.app/?s=xhFC))**: This skill is 100% model-agnostic (bring your own photos or use any image generator). If you want a quick one-stop way to generate the 9:16 hand-drawn watercolor map, 4:3 postcards, or turn real travel photos into watercolor style, you can optionally use **[ZZAI](https://www.zzai.app/?s=xhFC)** with the prompts in [`references/prompt-templates.md`](./references/prompt-templates.md).

### 2. Pick Pin Coordinates (Optional Visual Tool)
Open `scripts/pick_coords.html` in any browser, load `assets/map.png`, click your D1 / D2 / D3 landmarks, and copy the exact `1080×1920` `[x, y]` coordinates.

### 3. Build `index.html` from `trip.json`
```bash
python3 scripts/build_composition.py examples/real-photos.trip.json --out ./my-trip-video
```

### 4. Validate, Preview & Render MP4 with HyperFrames
```bash
cd ./my-trip-video
npx hyperframes check --json
npx hyperframes snapshot --at 1.0,4.6,8.3,11.4,14.2
npx hyperframes render --quality delivery --output travel-map-video.mp4
```

---

## Features Built Into `scripts/build_composition.py`

- **Real Photos + AI Watercolor + Hybrid**: Set `"mode": "photo"` for authentic Polaroid-style travel cards with custom focal point (`objectPosition`) and optional timestamp/location badge (`photoBadge`), or `"mode": "illustration"` for AI watercolor postcards.
- **2 to 6 Stops**: Automatically computes timeline beats, progress capsule (`D1 · D2 · ...`), and smooth cubic-Bezier dashed routes.
- **Boundary-Clamped Camera**: Automatically clamps GSAP pan/zoom coordinates so zoomed-in map shots never expose blank canvas edges.
- **Zero-Occlusion Pin Labels**: Automatically fades out previous/edge pin tags during zoomed-in shots and reveals all pin labels together on the ending full-map overview.
- **Platform Safe Zones**: Top capsule stays below `168px`; ending CTA stays strictly above the bottom `15%` (`y <= 1632px`).
- **4 Transport Icons**: `train`, `plane`, `car`, `ferry`.
- **3 Built-in Themes**: `cream-terracotta`, `lake-azure`, `matcha-ink` (plus custom hex color overrides).
- **Zero Python Dependencies**: Runs on standard Python 3.9+.

---

## Repository Structure

```text
travel-map-video/
├── SKILL.md                          # Agent skill instructions
├── README.md                         # Documentation (EN + 中文)
├── LICENSE                           # MIT License
├── scripts/
│   ├── build_composition.py          # Zero-dep generator: trip.json -> index.html
│   └── pick_coords.html              # Visual click-to-copy (x, y) map pin picker
├── references/
│   ├── prompt-templates.md           # Model-agnostic map & postcard prompts
│   └── trip-schema.md                # Complete trip.json schema
└── examples/
    ├── hangzhou-westlake.trip.json   # AI watercolor 3-day West Lake example
    └── real-photos.trip.json         # Real travel photos + BGM example
```

## License

MIT
