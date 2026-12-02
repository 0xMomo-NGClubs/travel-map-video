# Image Prompt Templates (Model-Agnostic)

Works with any image generation model (GPT-Image, Gemini Imagen, Midjourney, Flux, ComfyUI, etc.).

> **Optional quick start**: Don't have an image generator set up yet? You can optionally use **[ZZAI](https://0xmomo.com/zzai)** (`scripts/zzai_image.py`) to generate the 9:16 hand-drawn map, 4:3 watercolor postcards, or photo-to-watercolor cards in one place (completely optional — any model or your own real photos work).

> **Golden rule**: Always forbid text, labels, pins, dashed lines, and borders inside generated images. All typography, routes, and pins are rendered crisply in HTML/SVG so there is zero garbled text.

---

## 1. Hand-Drawn Illustrated Map (9:16 Vertical)

Replace `{CITY}`, `{CENTER_FEATURE}`, `{WEST_FEATURE}`, `{EAST_FEATURE}`, `{LANDMARKS}`:

```text
Hand-drawn watercolor and gouache bird's-eye travel illustration map of {CITY}.
- Paper base: warm cream textured watercolor paper (#F4EDE0).
- Center: {CENTER_FEATURE} (e.g., soft pastel sky-blue lake with gentle painted ripples and small green islands).
- West (left side): {WEST_FEATURE} (e.g., layered lush sage-green tea hills and misty mountain ridges).
- East (right side): {EAST_FEATURE} (e.g., subtle warm-beige and soft gray traditional rooftops and quiet streets).
- Key landmarks subtly illustrated without text: {LANDMARKS}.
- Style: modern indie travel magazine hand-drawn cartography, airy gouache & watercolor wash, cohesive warm beige + pastel blue + fresh green palette, uncluttered composition with breathing room.
- STRICT NEGATIVE: absolutely NO text, NO letters, NO Chinese or English words, NO numbers, NO map pins, NO dashed lines, NO borders, NO UI elements. Full-bleed edge-to-edge artwork.
Aspect ratio: 9:16 vertical.
```

---

## 2. Watercolor Travel Postcard (4:3 Horizontal, AI Mode)

Use when generating matching illustrations instead of real photos:

```text
Hand-drawn watercolor and gouache travel postcard illustration of {SCENE_DESCRIPTION}.
- Palette: warm cream paper texture, soft lake blue, fresh tea green, and warm tomato-orange sunset accents.
- Style: charming editorial travel magazine illustration, luminous painterly brushwork, consistent with a hand-drawn watercolor travel map.
- STRICT NEGATIVE: NO text, NO borders, NO white frame, NO watermarks, NO typography. Full-bleed illustration.
Aspect ratio: 4:3 horizontal.
```

---

## 3. Optional: Real Photo → Watercolor Stylization (Img2Img Hybrid Mode)

If the user provides real travel photos and wants them harmonized with the hand-drawn map while preserving their actual memories:

```text
Transform this travel photograph into a luminous hand-drawn watercolor and gouache editorial travel postcard illustration.
Preserve the exact composition, people, poses, landmarks, and lighting of the original photo.
Render with soft watercolor paper grain, warm cream highlights, gentle ink line accents, and cohesive editorial travel-zine color grading.
No text, no borders, no frames.
```

> **Tip**: Keeping raw real photos (`"mode": "photo"` in `trip.json`) often looks even more authentic and emotionally resonant — the generator automatically frames them like crisp Polaroid/editorial travel postcards floating over the hand-drawn map!
