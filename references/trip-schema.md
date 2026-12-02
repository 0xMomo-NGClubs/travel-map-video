# `trip.json` Schema Reference

## Top-Level Fields

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `title` | `string` | required | Main city/destination title on the opening ticket card (e.g. `"杭州西湖"`). |
| `subtitle` | `string` | `"3 日慢游"` | Secondary title on the ticket card. |
| `budget` | `string` | `"不赶路 · 慢旅行"` | Tomato-orange badge below the ticket card (e.g. `"人均 ¥1600 · 不赶路"`). |
| `cta` | `string` | `"收藏这份行程"` | Closing call-to-action pill button (kept strictly above the bottom 15% safe zone). |
| `outroSummary` | `string` | auto | Summary line shown above the CTA button on the ending overview. |
| `ticketCode` | `string` | `"TRIP · GUIDE"` | Top-left monospace/accent header on the opening ticket card. |
| `ticketRoute` | `string` | `"慢游车票 · N DAYS"` | Top-right label on the opening ticket card. |
| `ticketStamp` | `string` | `"手绘攻略"` | Small stamp badge next to the subtitle. |
| `mapImage` | `string` | `"assets/map.png"` | Root-relative path to the hand-drawn map image. |
| `transport` | `"train" \| "plane" \| "car" \| "ferry"` | `"train"` | Animated icon gliding along the opening dashed arc. |
| `theme` | `"cream-terracotta" \| "lake-azure" \| "matcha-ink"` | `"cream-terracotta"` | Built-in color palette preset. |
| `colors` | `object` | optional | Override any theme color (`bg`, `cardBg`, `cardBorder`, `ink`, `muted`, `accent`, `accentSoft`, `secondary`, `windowBlue`). |
| `width` / `height` | `number` | `1080` / `1920` | Canvas resolution in pixels (9:16 vertical default). |
| `duration` | `number` | auto (`15` for 3 stops) | Total video duration in seconds. |
| `openingDuration` | `number` | `2.8` | Opening ticket beat length in seconds. |
| `outroDuration` | `number` | `2.4` | Ending full-map overview length in seconds. |
| `audio` | `object` | optional | `{ "src": "assets/bgm.mp3", "volume": 0.45, "fadeIn": 0.8, "fadeOut": 1.2 }`. |
| `stops` | `Stop[]` | required (2–8 items) | Ordered list of itinerary stops (multi-day `D1..D8` or multi-spot `01..08`). |

## `Stop` Object Fields

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `day` | `string` | `"D1"`, `"D2"`, ... | Short code shown in the top capsule bar and map pin tag. |
| `pin` | `[x, y]` | required | Landmark coordinates in `1080×1920` map pixel space. Use `scripts/pick_coords.html` to click and copy exact coordinates. |
| `pinLabel` | `string` | auto | Short label shown beside the map pin (e.g. `"断桥白堤"`). |
| `tagOffset` | `[dx, dy]` | auto | Optional manual pixel offset for the floating pin label relative to `pin`. |
| `image` | `string` | required | Root-relative path to the stop's real photo or AI illustration (e.g. `"assets/day-1.jpg"`). |
| `mode` | `"photo" \| "illustration"` | `"illustration"` | Use `"photo"` for real user travel photos (applies crisp white Polaroid postcard framing). |
| `objectPosition` | `string` | `"50% 45%"` | CSS `object-position` focal point (use `"50% 25%"` for vertical portraits so faces stay centered). |
| `photoBadge` | `string` | optional | Optional dark translucent pill badge on top-left of the photo (e.g. `"📍 实拍 · 17:40"`). |
| `title` | `string` | required | Postcard headline (keep ≤ 11 Chinese chars or ≤ 5 English words). |
| `subtitle` | `string` | `""` | Postcard subline (keep ≤ 14 Chinese chars). |
| `cardPosition` | `"auto" \| "above" \| "below"` | `"auto"` | Where the postcard appears relative to the pin (`auto` places cards below upper pins and above lower pins). |
| `zoom` | `number` | `1.55`–`1.65` | Camera zoom scale for this stop (automatically clamped to map bounds). |
| `routePath` | `string` | auto | Optional custom SVG path `d` string from the previous stop to this stop. |
