#!/usr/bin/env python3
"""
Generate a HyperFrames-ready animated travel map HTML composition from trip.json.

Zero external dependencies (Python 3.9+ standard library only).
Supports:
  - 2 to 8 stops (multi-day trips D1..D8, 1-day city walks 01..08, or multi-city road trips)
  - Real travel photos ("photo"), AI watercolor postcards ("illustration"), or mixed
  - True dashed SVG route reveals via <mask>
  - Boundary-clamped camera pan/zoom math (never exposes blank edges)
  - Transport icons: train, plane, car, ferry
  - Theme presets & optional BGM audio track
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Any

THEMES: dict[str, dict[str, str]] = {
    "cream-terracotta": {
        "bg": "#f4ede0",
        "cardBg": "#fffcf6",
        "cardBorder": "#eadfcd",
        "ink": "#1f272b",
        "muted": "#536066",
        "accent": "#d94e32",
        "accentSoft": "#fdf0eb",
        "secondary": "#3f6f55",
        "windowBlue": "#6aaec7",
    },
    "lake-azure": {
        "bg": "#eef4f7",
        "cardBg": "#ffffff",
        "cardBorder": "#d5e4ec",
        "ink": "#1b2832",
        "muted": "#4f6473",
        "accent": "#e05a47",
        "accentSoft": "#fdeee9",
        "secondary": "#2c7da0",
        "windowBlue": "#89c2d9",
    },
    "matcha-ink": {
        "bg": "#f2f1e8",
        "cardBg": "#fdfdf8",
        "cardBorder": "#dce2d4",
        "ink": "#212a24",
        "muted": "#546358",
        "accent": "#c84b31",
        "accentSoft": "#faeee9",
        "secondary": "#4a7c59",
        "windowBlue": "#7aa899",
    },
}

TRANSPORT_SVGS: dict[str, str] = {
    "train": (
        '<rect x="-34" y="-15" width="68" height="30" rx="15" fill="{cardBg}" stroke="{accent}" stroke-width="4" />'
        '<path d="M 12 -15 L 26 -15 C 34 -15 36 -5 36 0 C 36 5 34 15 26 15 L 12 15 Z" fill="{accent}" />'
        '<rect x="-20" y="-6" width="24" height="12" rx="4" fill="{windowBlue}" />'
        '<circle cx="22" cy="0" r="3.5" fill="{cardBg}" />'
    ),
    "plane": (
        '<path d="M 32 0 L 8 -6 L -12 -26 L -20 -26 L -10 -5 L -26 -4 L -32 -12 L -37 -12 L -33 0 '
        'L -37 12 L -32 12 L -26 4 L -10 5 L -20 26 L -12 26 L 8 6 Z" '
        'fill="{accent}" stroke="{cardBg}" stroke-width="3.5" stroke-linejoin="round" />'
    ),
    "car": (
        '<rect x="-30" y="-15" width="60" height="30" rx="12" fill="{accent}" stroke="{cardBg}" stroke-width="4" />'
        '<rect x="-14" y="-10" width="26" height="20" rx="6" fill="{windowBlue}" />'
        '<circle cx="22" cy="-8" r="3" fill="{cardBg}" />'
        '<circle cx="22" cy="8" r="3" fill="{cardBg}" />'
    ),
    "ferry": (
        '<path d="M -30 -12 L 16 -12 L 34 0 L 16 12 L -30 12 Z" fill="{cardBg}" stroke="{accent}" stroke-width="4" stroke-linejoin="round" />'
        '<rect x="-18" y="-6" width="24" height="12" rx="4" fill="{accent}" />'
    ),
}


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def compute_curve_path(p1: tuple[float, float], p2: tuple[float, float], bend: float = 0.16) -> str:
    """Create a smooth organic cubic Bezier curve between two map points."""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    # Perpendicular offset for gentle natural curve
    nx, ny = -dy * bend, dx * bend
    c1x = x1 + dx * 0.33 + nx
    c1y = y1 + dy * 0.33 + ny
    c2x = x1 + dx * 0.67 + nx * 0.6
    c2y = y1 + dy * 0.67 + ny * 0.6
    return f"M {x1:.1f} {y1:.1f} C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {x2:.1f} {y2:.1f}"


def compute_opening_arc(target: tuple[float, float], width: int, height: int) -> str:
    """Create an entry arc from the nearer horizontal edge toward Day 1."""
    tx, ty = target
    start_x = width - 25 if tx >= width * 0.45 else 25
    start_y = clamp(ty + 340, 260, height - 420)
    ctrl_x = (start_x + tx) * 0.5 + (60 if start_x > tx else -60)
    ctrl_y = min(start_y, ty) + 80
    return f"M {start_x:.1f} {start_y:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f} {tx:.1f} {ty:.1f}"


def compute_camera_for_stop(
    pin_x: float,
    pin_y: float,
    card_pos: str,
    width: int,
    height: int,
    scale: float,
) -> tuple[float, float, float]:
    """Compute boundary-clamped camera transform (scale, x, y) for a stop."""
    target_screen_x = width * 0.50
    if card_pos == "above":
        # Card sits in upper band (~295..950); place pin in lower third (~1240)
        target_screen_y = height * 0.66
    else:
        # Card sits in lower band (~840..1500); place pin in upper third (~520)
        target_screen_y = height * 0.28

    raw_x = target_screen_x - pin_x * scale
    raw_y = target_screen_y - pin_y * scale
    min_x = -width * (scale - 1.0)
    min_y = -height * (scale - 1.0)
    return (
        scale,
        round(clamp(raw_x, min_x, 0.0), 1),
        round(clamp(raw_y, min_y, 0.0), 1),
    )


def find_local_gsap() -> Path | None:
    """Locate bundled gsap.min.js inside local npx/hyperframes cache if available."""
    npx_root = Path.home() / ".npm" / "_npx"
    if not npx_root.exists():
        return None
    matches = sorted(
        npx_root.glob("*/node_modules/hyperframes/dist/vendor/npm/gsap@*/dist/gsap.min.js"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return matches[0] if matches else None


def build_html(config: dict[str, Any], gsap_src: str) -> str:
    width = int(config.get("width", 1080))
    height = int(config.get("height", 1920))
    stops: list[dict[str, Any]] = config["stops"]
    if not (2 <= len(stops) <= 8):
        raise ValueError("trip.json must contain between 2 and 8 stops.")

    # Auto-fit top progress capsule for 2..8 stops so it never overflows 90% safe width
    num_stops = len(stops)
    if num_stops <= 4:
        pill_font, pill_pad, sep_w, cap_gap, dot_disp = 28, "10px 22px", 26, 12, "block"
    elif num_stops <= 6:
        pill_font, pill_pad, sep_w, cap_gap, dot_disp = 23, "8px 14px", 14, 8, "block"
    else:
        pill_font, pill_pad, sep_w, cap_gap, dot_disp = 20, "7px 11px", 8, 6, "none"

    # Resolve theme
    theme_name = config.get("theme", "cream-terracotta")
    theme = dict(THEMES.get(theme_name, THEMES["cream-terracotta"]))
    if isinstance(config.get("colors"), dict):
        theme.update(config["colors"])

    # Compute timing schedule
    opening_dur = float(config.get("openingDuration", 2.8))
    outro_dur = float(config.get("outroDuration", 2.4))
    default_total = round(opening_dur + len(stops) * 3.25 + outro_dur, 2)
    total_dur = float(config.get("duration", default_total))
    per_stop = (total_dur - opening_dur - outro_dur) / len(stops)
    if per_stop < 2.2:
        raise ValueError(
            f"Duration {total_dur}s is too short for {len(stops)} stops (need >= {opening_dur + outro_dur + len(stops) * 2.2:.1f}s)."
        )

    title = config.get("title", "旅行攻略")
    subtitle = config.get("subtitle", f"{len(stops)} 日慢游")
    budget = config.get("budget", "不赶路 · 慢旅行")
    cta = config.get("cta", "收藏这份行程")
    ticket_code = config.get("ticketCode", "TRIP · GUIDE")
    ticket_route = config.get("ticketRoute", f"慢游车票 · {len(stops)} DAYS")
    ticket_stamp = config.get("ticketStamp", "手绘攻略")
    outro_summary = config.get("outroSummary", f"{title} {subtitle} · {budget.split('·')[0].strip()}")
    map_src = config.get("mapImage", "assets/map.png")
    transport = config.get("transport", "train")
    transport_svg = TRANSPORT_SVGS.get(transport, TRANSPORT_SVGS["train"]).format(**theme)

    # Opening arc
    first_pin = (float(stops[0]["pin"][0]), float(stops[0]["pin"][1]))
    opening_arc_d = config.get("openingArcPath") or compute_opening_arc(first_pin, width, height)

    # Build SVG masks, routes, pins, and floating tags
    svg_masks: list[str] = [
        f'''              <mask id="mask-entry">
                <path id="entry-mask-path" d="{opening_arc_d}" fill="none" stroke="#ffffff" stroke-width="16" stroke-linecap="round" />
              </mask>'''
    ]
    svg_routes: list[str] = [
        f'''            <path id="entry-arc" d="{opening_arc_d}" fill="none" stroke="{theme['accent']}" stroke-width="6" stroke-linecap="round" stroke-dasharray="14 14" mask="url(#mask-entry)" opacity="0.88" />'''
    ]
    svg_pins: list[str] = []
    pin_tags_html: list[str] = []
    progress_pills_html: list[str] = []
    postcards_html: list[str] = []
    stop_meta: list[dict[str, Any]] = []

    for idx, stop in enumerate(stops):
        n = idx + 1
        day_code = stop.get("day", f"D{n}")
        day_num = f"{n:02d}"
        px, py = float(stop["pin"][0]), float(stop["pin"][1])
        card_pos = stop.get("cardPosition", "auto")
        if card_pos == "auto":
            card_pos = "above" if py >= height * 0.48 else "below"
        zoom_scale = float(stop.get("zoom", 1.55 if card_pos == "above" else 1.65))
        cam_scale, cam_x, cam_y = compute_camera_for_stop(px, py, card_pos, width, height, zoom_scale)

        # Route from previous stop
        if idx > 0:
            prev_px, prev_py = float(stops[idx - 1]["pin"][0]), float(stops[idx - 1]["pin"][1])
            bend = 0.16 if idx % 2 == 1 else -0.14
            route_d = stop.get("routePath") or compute_curve_path((prev_px, prev_py), (px, py), bend=bend)
            svg_masks.append(
                f'''              <mask id="mask-route-{n}">
                <path id="route-mask-{n}" d="{route_d}" fill="none" stroke="#ffffff" stroke-width="18" stroke-linecap="round" />
              </mask>'''
            )
            svg_routes.append(
                f'''            <path id="route-{n}" d="{route_d}" fill="none" stroke="{theme['accent']}" stroke-width="7.5" stroke-linecap="round" stroke-dasharray="16 14" mask="url(#mask-route-{n})" />'''
            )

        # Pin SVG
        svg_pins.append(
            f'''            <g id="pin-wrap-{n}">
              <circle id="ripple-{n}" cx="{px:.1f}" cy="{py:.1f}" r="24" fill="none" stroke="{theme['accent']}" stroke-width="5" />
              <g id="pin-{n}">
                <ellipse cx="{px:.1f}" cy="{py + 2:.1f}" rx="16" ry="6" fill="rgba(42,30,18,0.28)" />
                <path d="M {px:.1f} {py:.1f} C {px:.1f} {py:.1f} {px - 30:.1f} {py - 35:.1f} {px - 30:.1f} {py - 59:.1f} C {px - 30:.1f} {py - 75.6:.1f} {px - 16.6:.1f} {py - 89:.1f} {px:.1f} {py - 89:.1f} C {px + 16.6:.1f} {py - 89:.1f} {px + 30:.1f} {py - 75.6:.1f} {px + 30:.1f} {py - 59:.1f} C {px + 30:.1f} {py - 35:.1f} {px:.1f} {py:.1f} {px:.1f} {py:.1f} Z" fill="{theme['accent']}" stroke="{theme['cardBg']}" stroke-width="4.5" />
                <circle cx="{px:.1f}" cy="{py - 59:.1f}" r="11" fill="{theme['cardBg']}" />
              </g>
            </g>'''
        )

        # Smart tag position (left of pin if near right edge, else right of pin)
        tag_offset = stop.get("tagOffset")
        if isinstance(tag_offset, list) and len(tag_offset) == 2:
            tag_x = px + float(tag_offset[0])
            tag_y = py + float(tag_offset[1])
        else:
            tag_x = (px - 225) if px > width * 0.62 else (px + 42)
            tag_y = py - 98 if px > width * 0.62 else py - 38
            tag_x = clamp(tag_x, 36, width - 290)
            tag_y = clamp(tag_y, 260, height - 360)

        pin_label = stop.get("pinLabel", stop["title"].split("·")[0].strip())
        pin_tags_html.append(
            f'''          <div id="tag-{n}" class="pin-tag" style="left:{tag_x:.0f}px;top:{tag_y:.0f}px;" data-layout-allow-overlap>
            <span class="pin-tag-badge">{esc(day_code)}</span>
            <span>{esc(pin_label)}</span>
          </div>'''
        )

        # Top progress capsule item
        if idx > 0:
            progress_pills_html.append(f'            <div id="sep-{idx}-{n}" class="step-sep"></div>')
        progress_pills_html.append(
            f'''            <div id="pill-{n}" class="step-pill">
              <span id="dot-{n}" class="step-dot"></span>
              <span>{esc(day_code)}</span>
            </div>'''
        )

        # Postcard timing & mode (real photo vs AI illustration)
        t_start = round(opening_dur + idx * per_stop, 2)
        t_end = round(t_start + per_stop, 2)
        card_show_start = round(t_start + (0.65 if idx == 0 else 0.95), 2)
        card_show_dur = round(max(1.8, t_end - card_show_start + 0.05), 2)

        mode = stop.get("mode", "illustration")
        is_photo = mode == "photo"
        obj_pos = stop.get("objectPosition", "50% 45%")
        photo_badge = stop.get("photoBadge", "")
        photo_class = "postcard-photo is-real-photo" if is_photo else "postcard-photo"
        photo_badge_html = (
            f'<div class="photo-loc-badge">{esc(photo_badge)}</div>' if photo_badge else ""
        )
        anchor_top = 295 if card_pos == "above" else 840
        tilt = 1.2 if card_pos == "above" else -1.2

        postcards_html.append(
            f'''      <section id="day-{n}-clip" class="clip postcard-clip" data-start="{card_show_start}" data-duration="{card_show_dur}" data-track-index="3" data-track-kind="graphics">
        <div class="postcard-anchor" style="top:{anchor_top}px;">
          <div id="card-{n}" class="postcard {'postcard-real' if is_photo else ''}">
            <div class="postcard-photo-wrap" data-layout-allow-overflow>
              <img id="photo-{n}" class="{photo_class}" style="object-position:{esc(obj_pos)};" src="{esc(stop['image'])}" alt="{esc(stop['title'])}" />
              {photo_badge_html}
            </div>
            <div class="postcard-footer">
              <div class="postcard-text-col">
                <h2 class="postcard-title">{esc(stop['title'])}</h2>
                <p class="postcard-desc">{esc(stop.get('subtitle', ''))}</p>
              </div>
              <div class="postcard-stamp">
                <span class="stamp-day-label">DAY</span>
                <span class="stamp-day-num">{day_num}</span>
              </div>
            </div>
          </div>
        </div>
      </section>'''
        )

        stop_meta.append(
            {
                "n": n,
                "t_start": t_start,
                "t_end": t_end,
                "card_start": card_show_start,
                "card_pos": card_pos,
                "tilt": tilt,
                "cam": (cam_scale, cam_x, cam_y),
            }
        )

    # Optional BGM audio element
    audio_html = ""
    audio_cfg = config.get("audio")
    if isinstance(audio_cfg, dict) and audio_cfg.get("src"):
        vol = float(audio_cfg.get("volume", 0.45))
        fade_in = float(audio_cfg.get("fadeIn", 0.8))
        fade_out = float(audio_cfg.get("fadeOut", 1.2))
        audio_html = (
            f'      <audio id="bgm-track" class="clip" src="{esc(audio_cfg["src"])}" '
            f'data-start="0" data-duration="{total_dur}" data-volume="{vol}" '
            f'data-fade-in="{fade_in}" data-fade-out="{fade_out}" data-track-index="6"></audio>'
        )

    outro_start = round(total_dur - outro_dur, 2)
    outro_clip_start = round(outro_start + 0.1, 2)
    outro_clip_dur = round(total_dur - outro_clip_start, 2)
    vars_json = json.dumps(
        [
            {"id": "title", "type": "string", "label": "Title", "default": title},
            {"id": "subtitle", "type": "string", "label": "Subtitle", "default": subtitle},
            {"id": "budget", "type": "string", "label": "Budget Tag", "default": budget},
            {"id": "cta", "type": "string", "label": "CTA Button", "default": cta},
        ],
        ensure_ascii=False,
    )

    # Build GSAP timeline JS
    js_lines: list[str] = [
        '      const tl = gsap.timeline({ paused: true });',
        '      const entryMask = document.getElementById("entry-mask-path");',
        '      const entryLen = entryMask.getTotalLength();',
        '      function placeTransport(p) {',
        '        const pt = entryMask.getPointAtLength(p * entryLen);',
        '        const pt2 = entryMask.getPointAtLength(Math.min(entryLen, p * entryLen + 2));',
        '        const angle = (Math.atan2(pt2.y - pt.y, pt2.x - pt.x) * 180) / Math.PI;',
        '        gsap.set("#transport-group", { x: pt.x, y: pt.y, rotation: angle });',
        '      }',
        '      gsap.set("#map-stage", { scale: 1.06, x: -32, y: -48 });',
        '      gsap.set("#entry-mask-path", { strokeDasharray: entryLen, strokeDashoffset: entryLen });',
        '      gsap.set("#transport-group", { opacity: 0 });',
        '      placeTransport(0);',
    ]

    for m in stop_meta:
        n = m["n"]
        if n > 1:
            js_lines.append(f'      const rMask{n} = document.getElementById("route-mask-{n}");')
            js_lines.append(f'      const rLen{n} = rMask{n}.getTotalLength();')
            js_lines.append(f'      gsap.set("#route-mask-{n}", {{ strokeDasharray: rLen{n}, strokeDashoffset: rLen{n} }});')

    pin_sel = ", ".join(f'"#pin-{m["n"]}"' for m in stop_meta)
    rip_sel = ", ".join(f'"#ripple-{m["n"]}"' for m in stop_meta)
    tag_sel = ", ".join(f'"#tag-{m["n"]}"' for m in stop_meta)
    pill_sel = ", ".join(f'"#pill-{m["n"]}"' for m in stop_meta)
    dot_sel = ", ".join(f'"#dot-{m["n"]}"' for m in stop_meta)

    js_lines.extend(
        [
            f'      gsap.set([{pin_sel}], {{ opacity: 0, y: -48, scale: 0.4, transformOrigin: "50% 100%" }});',
            f'      gsap.set([{rip_sel}], {{ opacity: 0, scale: 0.4, transformOrigin: "50% 50%" }});',
            f'      gsap.set([{tag_sel}], {{ opacity: 0, y: 14, scale: 0.85 }});',
            '',
            '      // Opening: Ticket card + transport icon',
            '      tl.fromTo("#ticket-card", { opacity: 0.92, y: 18, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)" }, 0);',
            '      tl.fromTo("#budget-pill", { opacity: 0, y: 16, scale: 0.9 }, { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "back.out(1.7)" }, 0.25);',
            f'      tl.to("#map-stage", {{ scale: 1.02, x: -10, y: -16, duration: {max(1.5, opening_dur - 0.3):.2f}, ease: "sine.inOut" }}, 0);',
            f'      tl.to("#entry-mask-path", {{ strokeDashoffset: 0, duration: {min(1.5, opening_dur - 1.1):.2f}, ease: "power2.inOut" }}, 0.35);',
            '      tl.fromTo("#transport-group", { opacity: 0 }, { opacity: 1, duration: 0.2 }, 0.35);',
            '      const tProxy = { p: 0 };',
            f'      tl.to(tProxy, {{ p: 1, duration: {min(1.65, opening_dur - 0.95):.2f}, ease: "power2.inOut", onUpdate: () => placeTransport(tProxy.p) }}, 0.35);',
            f'      tl.to("#transport-group", {{ opacity: 0, duration: 0.28 }}, {max(0.8, opening_dur - 0.75):.2f});',
            f'      tl.to("#entry-arc", {{ opacity: 0.22, duration: 0.45 }}, {max(0.9, opening_dur - 0.6):.2f});',
            f'      tl.to(["#ticket-card", "#budget-pill"], {{ opacity: 0, y: -28, scale: 0.94, duration: 0.35, ease: "power2.in" }}, {max(0.8, opening_dur - 0.38):.2f});',
        ]
    )

    # Stop animations
    for idx, m in enumerate(stop_meta):
        n = m["n"]
        ts = m["t_start"]
        te = m["t_end"]
        cs = m["card_start"]
        cam_scale, cam_x, cam_y = m["cam"]
        y_enter = -64 if m["card_pos"] == "above" else 72
        y_exit = -44 if m["card_pos"] == "above" else 48
        tilt = m["tilt"]
        kb_dur = round(max(1.4, te - cs - 0.1), 2)
        card_exit = round(te - 0.34, 2)

        js_lines.append(f'\n      // Stop {n}')
        if idx > 0:
            prev = n - 1
            js_lines.extend(
                [
                    f'      tl.to("#pill-{prev}", {{ backgroundColor: "{theme["accentSoft"]}", color: "{theme["accent"]}", duration: 0.28 }}, {ts:.2f});',
                    f'      tl.to("#dot-{prev}", {{ backgroundColor: "{theme["accent"]}", duration: 0.28 }}, {ts:.2f});',
                    f'      tl.to("#sep-{prev}-{n}", {{ backgroundColor: "{theme["accent"]}", duration: 0.32 }}, {ts:.2f});',
                    f'      tl.to("#tag-{prev}", {{ opacity: 0, duration: 0.22 }}, {ts:.2f});',
                    f'      tl.to("#route-mask-{n}", {{ strokeDashoffset: 0, duration: 0.85, ease: "power2.inOut" }}, {ts + 0.05:.2f});',
                ]
            )

        js_lines.extend(
            [
                f'      tl.to("#pill-{n}", {{ backgroundColor: "{theme["accent"]}", color: "#ffffff", duration: 0.28 }}, {ts + 0.08:.2f});',
                f'      tl.to("#dot-{n}", {{ backgroundColor: "#ffffff", duration: 0.28 }}, {ts + 0.08:.2f});',
                f'      tl.to("#map-stage", {{ scale: {cam_scale}, x: {cam_x}, y: {cam_y}, duration: 0.88, ease: "power3.inOut" }}, {ts:.2f});',
                f'      tl.to("#pin-{n}", {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: "back.out(2.2)" }}, {cs - 0.22:.2f});',
                f'      tl.fromTo("#ripple-{n}", {{ opacity: 0.9, scale: 0.5 }}, {{ opacity: 0, scale: 2.4, duration: 0.82, ease: "power2.out" }}, {cs - 0.1:.2f});',
                f'      tl.to("#tag-{n}", {{ opacity: 1, y: 0, scale: 1, duration: 0.32, ease: "back.out(1.6)" }}, {cs - 0.1:.2f});',
                f'      tl.fromTo("#card-{n}", {{ opacity: 0, y: {y_enter}, scale: 0.9, rotation: {tilt * 2.5:.1f} }}, {{ opacity: 1, y: 0, scale: 1, rotation: {tilt:.1f}, duration: 0.48, ease: "back.out(1.4)" }}, {cs + 0.05:.2f});',
                f'      tl.fromTo("#photo-{n}", {{ scale: 1.0, x: 0 }}, {{ scale: 1.08, x: {-10 if n % 2 else 10}, duration: {kb_dur:.2f}, ease: "none" }}, {cs + 0.05:.2f});',
                f'      tl.to("#card-{n}", {{ opacity: 0, y: {y_exit}, scale: 0.94, duration: 0.3, ease: "power2.in" }}, {card_exit:.2f});',
            ]
        )

    # Outro
    prev_tags = ", ".join(f'"#tag-{m["n"]}"' for m in stop_meta[:-1])
    js_lines.extend(
        [
            '\n      // Ending: Full map overview + all pins + CTA (strictly above bottom 15%)',
            f'      tl.to("#map-stage", {{ scale: 1.0, x: 0, y: 0, duration: 0.9, ease: "power3.inOut" }}, {outro_start:.2f});',
            f'      tl.to([{prev_tags}], {{ opacity: 1, y: 0, scale: 1, duration: 0.34, stagger: 0.08, ease: "back.out(1.6)" }}, {outro_start + 0.42:.2f});',
            f'      tl.to([{pill_sel}], {{ backgroundColor: "{theme["accent"]}", color: "#ffffff", duration: 0.35 }}, {outro_start + 0.25:.2f});',
            f'      tl.to([{dot_sel}], {{ backgroundColor: "#ffffff", duration: 0.35 }}, {outro_start + 0.25:.2f});',
            f'      tl.fromTo([{rip_sel}], {{ opacity: 0.85, scale: 0.5 }}, {{ opacity: 0, scale: 2.3, duration: 0.88, stagger: 0.1, ease: "power2.out" }}, {outro_start + 0.6:.2f});',
            f'      tl.fromTo("#cta-card", {{ opacity: 0, y: 22, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.38, ease: "back.out(1.6)" }}, {outro_clip_start + 0.05:.2f});',
            f'      tl.fromTo("#cta-btn", {{ opacity: 0, y: 26, scale: 0.9 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: "back.out(1.8)" }}, {outro_clip_start + 0.15:.2f});',
            f'      tl.to("#cta-btn", {{ scale: 1.04, duration: 0.45, ease: "sine.inOut", yoyo: true, repeat: 1 }}, {min(total_dur - 1.0, outro_clip_start + 1.05):.2f});',
            '      window.__timelines["main"] = tl;',
        ]
    )

    cta_top = int(height * 0.72)

    return f'''<!doctype html>
<html lang="zh-CN" data-composition-variables='{esc(vars_json)}'>
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={width}, height={height}" />
    <title>{esc(title)} {esc(subtitle)}</title>
    <script src="{esc(gsap_src)}"></script>
    <style>
      @font-face {{
        font-family: "CN Sans";
        src:
          local("PingFang SC"),
          local("Hiragino Sans GB"),
          local("Microsoft YaHei"),
          local("Noto Sans CJK SC"),
          local("STHeiti");
        font-weight: 400 800;
        font-style: normal;
      }}

      * {{ box-sizing: border-box; }}

      html, body {{
        margin: 0;
        padding: 0;
        width: 100%;
        height: 100%;
        background: {theme['bg']};
        font-family: "CN Sans", "Inter", sans-serif;
        -webkit-font-smoothing: antialiased;
      }}

      #root {{
        position: relative;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: {theme['bg']};
      }}

      #map-clip {{
        position: absolute;
        inset: 0;
        overflow: hidden;
        z-index: 1;
      }}

      #map-stage {{
        position: absolute;
        left: 0;
        top: 0;
        width: {width}px;
        height: {height}px;
        transform-origin: 0 0;
        will-change: transform;
      }}

      #map-img, #map-svg {{
        position: absolute;
        left: 0;
        top: 0;
        width: {width}px;
        height: {height}px;
      }}

      #map-img {{
        object-fit: cover;
        display: block;
      }}

      #map-svg {{
        overflow: visible;
        pointer-events: none;
      }}

      .pin-tag {{
        position: absolute;
        background: rgba(255, 252, 246, 0.96);
        color: {theme['ink']};
        border: 2.5px solid {theme['accent']};
        border-radius: 999px;
        padding: 9px 20px;
        font-size: 26px;
        font-weight: 700;
        letter-spacing: 0.5px;
        white-space: nowrap;
        box-shadow: 0 8px 22px rgba(42, 34, 24, 0.18);
        display: flex;
        align-items: center;
        gap: 8px;
      }}

      .pin-tag-badge {{
        background: {theme['accent']};
        color: #ffffff;
        font-size: 20px;
        font-weight: 800;
        padding: 2px 10px;
        border-radius: 999px;
      }}

      #paper-vignette {{
        position: absolute;
        inset: 0;
        z-index: 2;
        pointer-events: none;
        background: radial-gradient(ellipse at 50% 48%, rgba(244, 237, 224, 0) 58%, rgba(128, 102, 72, 0.16) 100%);
      }}

      #hud-clip {{
        position: absolute;
        inset: 0;
        z-index: 10;
        pointer-events: none;
      }}

      #progress-wrap {{
        position: absolute;
        top: 168px;
        left: 0;
        width: {width}px;
        display: flex;
        justify-content: center;
      }}

      #progress-capsule {{
        background: rgba(255, 252, 247, 0.94);
        border: 2px solid rgba(217, 78, 50, 0.18);
        border-radius: 999px;
        padding: 12px 18px;
        display: flex;
        align-items: center;
        gap: {cap_gap}px;
        box-shadow: 0 12px 32px rgba(42, 34, 24, 0.14);
      }}

      .step-pill {{
        display: flex;
        align-items: center;
        gap: 7px;
        padding: {pill_pad};
        border-radius: 999px;
        font-size: {pill_font}px;
        font-weight: 800;
        letter-spacing: 0.8px;
        color: {theme['muted']};
      }}

      .step-dot {{
        display: {dot_disp};
        width: 11px;
        height: 11px;
        border-radius: 999px;
        background: #c8bfb0;
      }}

      .step-sep {{
        width: {sep_w}px;
        height: 3px;
        border-radius: 2px;
        background: #dfd5c5;
      }}

      #opening-clip {{
        position: absolute;
        inset: 0;
        z-index: 6;
        pointer-events: none;
      }}

      #ticket-anchor {{
        position: absolute;
        top: 390px;
        left: 0;
        width: {width}px;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 24px;
      }}

      #ticket-card {{
        width: 780px;
        background: {theme['cardBg']};
        border-radius: 32px;
        padding: 42px 48px 40px;
        border: 3px solid {theme['cardBorder']};
        box-shadow: 0 24px 56px rgba(45, 34, 22, 0.2), 0 4px 12px rgba(45, 34, 22, 0.08);
      }}

      .ticket-top-row {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 22px;
        border-bottom: 3px dashed #e2d5c1;
        margin-bottom: 26px;
      }}

      .ticket-code {{
        font-size: 24px;
        font-weight: 800;
        color: {theme['accent']};
        letter-spacing: 2px;
      }}

      .ticket-route {{
        font-size: 24px;
        font-weight: 700;
        color: {theme['muted']};
      }}

      .ticket-main-title {{
        margin: 0;
        font-size: 84px;
        font-weight: 800;
        color: {theme['ink']};
        letter-spacing: 4px;
        line-height: 1.12;
        text-align: center;
      }}

      .ticket-sub-row {{
        margin-top: 18px;
        display: flex;
        justify-content: center;
        align-items: center;
        gap: 16px;
      }}

      .ticket-subtitle {{
        font-size: 40px;
        font-weight: 700;
        color: {theme['secondary']};
        letter-spacing: 6px;
      }}

      .ticket-stamp {{
        padding: 6px 18px;
        border-radius: 10px;
        border: 2.5px solid {theme['accent']};
        color: {theme['accent']};
        font-size: 22px;
        font-weight: 800;
      }}

      #budget-pill {{
        background: {theme['accent']};
        color: #ffffff;
        padding: 16px 38px;
        border-radius: 999px;
        font-size: 32px;
        font-weight: 800;
        letter-spacing: 1.5px;
        box-shadow: 0 14px 32px rgba(217, 78, 50, 0.34);
      }}

      .postcard-clip {{
        position: absolute;
        inset: 0;
        z-index: 8;
        pointer-events: none;
      }}

      .postcard-anchor {{
        position: absolute;
        left: 0;
        width: {width}px;
        display: flex;
        justify-content: center;
      }}

      .postcard {{
        width: 820px;
        background: {theme['cardBg']};
        border-radius: 28px;
        padding: 22px 22px 28px;
        border: 3px solid {theme['cardBorder']};
        box-shadow: 0 28px 64px rgba(34, 26, 18, 0.24), 0 6px 16px rgba(34, 26, 18, 0.1);
      }}

      .postcard-real {{
        padding: 26px 26px 30px;
        background: #ffffff;
      }}

      .postcard-photo-wrap {{
        position: relative;
        width: 100%;
        height: 490px;
        border-radius: 18px;
        overflow: hidden;
        background: #e9e0d0;
      }}

      .postcard-photo {{
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
        transform-origin: 50% 50%;
      }}

      .photo-loc-badge {{
        position: absolute;
        left: 18px;
        top: 18px;
        background: rgba(28, 32, 34, 0.72);
        color: #ffffff;
        padding: 7px 16px;
        border-radius: 999px;
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.6px;
      }}

      .postcard-footer {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 22px 10px 4px;
        gap: 16px;
      }}

      .postcard-text-col {{
        display: flex;
        flex-direction: column;
        gap: 6px;
      }}

      .postcard-title {{
        margin: 0;
        font-size: 44px;
        font-weight: 800;
        color: {theme['ink']};
        letter-spacing: 1px;
        line-height: 1.2;
      }}

      .postcard-desc {{
        margin: 0;
        font-size: 28px;
        font-weight: 600;
        color: {theme['muted']};
      }}

      .postcard-stamp {{
        flex-shrink: 0;
        width: 104px;
        height: 104px;
        border-radius: 18px;
        border: 3px dashed {theme['accent']};
        background: {theme['accentSoft']};
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        color: {theme['accent']};
      }}

      .stamp-day-label {{
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 1.5px;
      }}

      .stamp-day-num {{
        font-size: 38px;
        font-weight: 900;
        line-height: 1.05;
      }}

      #outro-clip {{
        position: absolute;
        inset: 0;
        z-index: 9;
        pointer-events: none;
      }}

      #cta-anchor {{
        position: absolute;
        top: {cta_top}px;
        left: 0;
        width: {width}px;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 18px;
      }}

      #cta-card {{
        background: rgba(255, 252, 246, 0.95);
        border: 2.5px solid {theme['cardBorder']};
        border-radius: 999px;
        padding: 12px 34px;
        font-size: 28px;
        font-weight: 700;
        color: {theme['ink']};
        box-shadow: 0 10px 26px rgba(34, 26, 18, 0.14);
      }}

      #cta-btn {{
        background: {theme['accent']};
        color: #ffffff;
        border-radius: 999px;
        padding: 22px 54px;
        font-size: 38px;
        font-weight: 800;
        letter-spacing: 2px;
        display: flex;
        align-items: center;
        gap: 14px;
        box-shadow: 0 18px 40px rgba(217, 78, 50, 0.38);
      }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur}" data-width="{width}" data-height="{height}">
      <section id="map-clip" class="clip" data-start="0" data-duration="{total_dur}" data-track-index="1" data-track-kind="graphics" data-layout-allow-overflow>
        <div id="map-stage" data-layout-allow-overflow>
          <img id="map-img" src="{esc(map_src)}" alt="{esc(title)} 地图" />
          <svg id="map-svg" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
            <defs>
{chr(10).join(svg_masks)}
            </defs>
{chr(10).join(svg_routes)}
            <g id="transport-group">
              {transport_svg}
            </g>
{chr(10).join(svg_pins)}
          </svg>
{chr(10).join(pin_tags_html)}
        </div>
      </section>

      <div id="paper-vignette" data-layout-ignore></div>

      <section id="hud-clip" class="clip" data-start="0" data-duration="{total_dur}" data-track-index="5" data-track-kind="graphics">
        <div id="progress-wrap">
          <div id="progress-capsule">
{chr(10).join(progress_pills_html)}
          </div>
        </div>
      </section>

      <section id="opening-clip" class="clip" data-start="0" data-duration="{round(opening_dur + 0.1, 2)}" data-track-index="2" data-track-kind="graphics">
        <div id="ticket-anchor">
          <div id="ticket-card">
            <div class="ticket-top-row">
              <span class="ticket-code">{esc(ticket_code)}</span>
              <span class="ticket-route">{esc(ticket_route)}</span>
            </div>
            <h1 class="ticket-main-title" data-var-text="title">{esc(title)}</h1>
            <div class="ticket-sub-row">
              <span class="ticket-subtitle" data-var-text="subtitle">{esc(subtitle)}</span>
              <span class="ticket-stamp">{esc(ticket_stamp)}</span>
            </div>
          </div>
          <div id="budget-pill" data-var-text="budget">{esc(budget)}</div>
        </div>
      </section>

{chr(10).join(postcards_html)}

      <section id="outro-clip" class="clip" data-start="{outro_clip_start}" data-duration="{outro_clip_dur}" data-track-index="4" data-track-kind="graphics">
        <div id="cta-anchor">
          <div id="cta-card">{esc(outro_summary)}</div>
          <div id="cta-btn">
            <svg width="34" height="34" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M6 4C6 2.89543 6.89543 2 8 2H16C17.1046 2 18 2.89543 18 4V21L12 17.5L6 21V4Z" fill="#ffffff" />
            </svg>
            <span data-var-text="cta">{esc(cta)}</span>
          </div>
        </div>
      </section>
{audio_html}
    </div>

    <script>
{chr(10).join(js_lines)}
    </script>
  </body>
</html>
'''


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a HyperFrames HTML travel map video from trip.json."
    )
    parser.add_argument("config", help="Path to trip.json")
    parser.add_argument("-o", "--out", default=".", help="Output project directory (default: current directory)")
    parser.add_argument(
        "--cdn-gsap",
        action="store_true",
        help="Use jsDelivr CDN for GSAP instead of copying local HyperFrames GSAP",
    )
    args = parser.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.exists():
        print(f"Error: config file not found: {cfg_path}", file=sys.stderr)
        return 1

    config = json.loads(cfg_path.read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    gsap_src = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"
    if not args.cdn_gsap:
        local_gsap = find_local_gsap()
        if local_gsap is not None:
            shutil.copy2(local_gsap, assets_dir / "gsap.min.js")
            gsap_src = "assets/gsap.min.js"

    html_content = build_html(config, gsap_src)
    out_html = out_dir / "index.html"
    out_html.write_text(html_content, encoding="utf-8")

    print(f"Generated: {out_html}")
    print(f"GSAP source: {gsap_src}")
    print(f"Stops: {len(config['stops'])} | Duration: {config.get('duration', 'auto')}s")
    print("\nNext steps:")
    print(f"  cd {out_dir}")
    print("  npx hyperframes check --json")
    print("  npx hyperframes snapshot --at 1.0,4.6,8.3,11.4,14.2")
    print("  npx hyperframes render --quality delivery --output travel-map-video.mp4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
