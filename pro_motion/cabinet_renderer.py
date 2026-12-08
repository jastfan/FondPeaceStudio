"""
Shadowbox Illuminated Architectural Tower Studio Renderer (`cabinet_3d` engine).
Monolithic 3D architectural glass-and-walnut tower anchored on a reflective studio plaza:
  - True street-level low-angle 3D camera (`perspective: 1120px`, `perspective-origin: 50% 72%`,
    upward pitch tilt + column yaw parallax + extruded 3D side piers + reflective granite floor)
  - 2026 Glassmorphic / Linear / Vercel UI Craft micro-animations inside all 18 vitrine bays
  - Smooth balanced ~2.1s–2.3s dwell per bay (`~44–46s` total Shorts showcase) with live wireframe -> light-beam trace -> ignition!
"""

import html as html_lib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import async_playwright

from config import FFMPEG_PATH, get_silent_subprocess_kwargs
from pro_motion.motion_renderer import _build_local_font_faces_css
from pro_motion.visual_craft import (
    UIUX_CRAFT_18_STACK,
    is_uiux_craft_stack_target,
    resolve_aspect_dimensions,
)


def _build_cabinet_data(
    timed_scenes: List[Dict[str, Any]],
    target_info: Dict[str, Any],
    media_items: List[Dict[str, Any]],
    brand_text: str,
    cta_keyword: str,
) -> Dict[str, Any]:
    name = str(target_info.get("name") or "Project").strip()
    is_pack_18 = bool(target_info.get("craft_pack") == "uiux-18") or is_uiux_craft_stack_target(name)
    short_title = str(target_info.get("title") or name.split("/")[-1]).strip()[:26]
    lang = str(target_info.get("language") or "TypeScript").strip()
    stars = str(target_info.get("total_stars") or "Featured").strip()

    ordered_media = sorted(
        [m for m in (media_items or []) if isinstance(m, dict) and (m.get("data_uri") or m.get("focal_uri"))],
        key=lambda m: (
            0 if m.get("role") in ("moving_demo", "page_capture", "screenshot", "focal_zoom") else 1,
            -int(m.get("score") or 0),
        ),
    )
    media_uris: List[str] = []
    for m in ordered_media[:4]:
        u = str(m.get("data_uri") or m.get("focal_uri") or "")
        if u and u not in media_uris:
            media_uris.append(u)

    t_scenes = list(timed_scenes or [])[:6]
    fin_start = float(t_scenes[-1].get("finale_start") or 0.0) if t_scenes else 0.0

    if is_pack_18:
        cells = []
        beats = []
        intro_reserve = min(1.85, max(1.35, float(t_scenes[0].get("end") or 5.2) * 0.28)) if t_scenes else 1.65
        for idx, item in enumerate(UIUX_CRAFT_18_STACK):
            col = idx % 3
            row = 5 - (idx // 3)
            grp = min(5, idx // 3)
            sub_k = idx % 3
            sc = t_scenes[grp] if grp < len(t_scenes) else {}
            g_start = intro_reserve if grp == 0 else float(sc.get("start") if sc.get("start") is not None else grp * 6.5)
            g_end = float(sc.get("end") if sc.get("end") is not None else (grp + 1) * 6.5)
            if grp == len(t_scenes) - 1 and fin_start > g_start:
                g_end = fin_start
            span = max(3.0, g_end - g_start)
            b_start = g_start + (sub_k / 3.0) * span
            b_end = g_start + ((sub_k + 1) / 3.0) * span

            cell = {
                "cellIndex": idx,
                "idxLabel": item["idx"],
                "title": item["name"],
                "repo": item["repo"],
                "tag": item["tag"],
                "sub": item["sub"],
                "widget": item["widget"],
                "tint": item["tint"],
                "col": col,
                "row": row,
                "mediaUri": media_uris[idx % len(media_uris)] if media_uris else "",
            }
            cells.append(cell)
            beats.append({
                "beat": idx,
                "cellIndex": idx,
                "idxLabel": item["idx"],
                "tag": item["tag"],
                "headline": item["name"],
                "sub": item["sub"],
                "repo": item["repo"],
                "start": round(b_start, 3),
                "end": round(b_end, 3),
            })

        return {
            "mode": "pack18",
            "cols": 3,
            "rows": 6,
            "introEnd": round(intro_reserve, 3),
            "cabHeadline": "18 GitHub repos",
            "cabSub": f"modern design tower · ✻ {brand_text}",
            "ctaText": f"Comment {cta_keyword} · {brand_text}",
            "finaleStart": fin_start,
            "cells": cells,
            "beats": beats,
        }

    single_widgets = [
        ("style_sheet", "violet", "DESIGN SYSTEM"),
        ("tailwind_grid", "emerald", "ARCHITECTURE"),
        ("recharts_bars", "ruby", "ADOPTION"),
        ("live_media" if media_uris else "shimmer_cta", "cobalt", "LIVE SHOWCASE"),
        ("cmdk_palette", "amber", "QUICK START"),
        ("sonner_toasts", "violet", "PRODUCTION"),
    ]
    intro_reserve = min(1.55, float(t_scenes[0].get("end") or 4.5) * 0.28) if t_scenes else 1.45
    cells = []
    beats = []
    for i in range(6):
        sc = t_scenes[i] if i < len(t_scenes) else {}
        w_kind, tint, tag_lbl = single_widgets[i]
        title = str(sc.get("headline") or short_title)[:24]
        sub = str(sc.get("sub_text") or target_info.get("description") or f"{lang} · {stars}")[:54]
        b_start = intro_reserve if i == 0 else float(sc.get("start") if sc.get("start") is not None else i * 4.5)
        b_end = float(sc.get("end") if sc.get("end") is not None else (i + 1) * 4.5)
        if i == 5 and fin_start > b_start:
            b_end = fin_start
        cell = {
            "cellIndex": i,
            "idxLabel": f"0{i + 1}",
            "title": title,
            "repo": name[:34],
            "tag": tag_lbl,
            "sub": sub,
            "widget": w_kind,
            "tint": tint,
            "col": i % 3,
            "row": 1 - (i // 3),
            "mediaUri": media_uris[i % len(media_uris)] if media_uris else "",
        }
        cells.append(cell)
        beats.append({
            "beat": i,
            "cellIndex": i,
            "idxLabel": cell["idxLabel"],
            "tag": tag_lbl,
            "headline": title,
            "sub": sub,
            "repo": name[:34],
            "start": round(b_start, 3),
            "end": round(b_end, 3),
        })

    return {
        "mode": "single6",
        "cols": 3,
        "rows": 2,
        "introEnd": round(intro_reserve, 3),
        "cabHeadline": short_title,
        "cabSub": f"{lang} · {stars} · ✻ {brand_text}",
        "ctaText": f"Comment {cta_keyword} · {brand_text}",
        "finaleStart": fin_start,
        "cells": cells,
        "beats": beats,
    }


_CABINET_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FondPeace Architectural Design Tower</title>
<style>
  __FONT_FACES_CSS__

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: __STAGE_W__px; height: __STAGE_H__px; overflow: hidden;
    background: #08090F;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: #F8FAFC;
  }

  /* Street-level low vanishing point (62% Y) so the building rises heroically skyward! */
  .stage {
    position: relative;
    width: __STAGE_W__px; height: __STAGE_H__px;
    overflow: hidden;
    background:
      radial-gradient(ellipse 90% 45% at 50% 8%, rgba(251, 191, 36, 0.14), transparent 65%),
      radial-gradient(ellipse 80% 45% at 50% 94%, rgba(217, 119, 6, 0.22), transparent 60%),
      linear-gradient(180deg, #070910 0%, #0D111C 52%, #141216 82%, #070609 100%);
    perspective: 1180px;
    perspective-origin: 50% 62%;
  }

  /* Camera pivot centered at target screen anchor so active bay always sits at Z=0 */
  .cam-pivot {
    position: absolute;
    left: 50%; top: 43%;
    width: 0; height: 0;
    transform-style: preserve-3d;
    will-change: transform;
  }

  .cab-world {
    position: absolute;
    left: 0; top: 0;
    transform-origin: 0 0;
    transform-style: preserve-3d;
    will-change: transform;
  }

  /* Monumental Architectural Title Crown */
  .cab-hero-top {
    text-align: center;
    margin-bottom: 24px;
    transform: translateZ(26px);
  }
  .cab-hero-title {
    font-size: 64px; font-weight: 900; letter-spacing: -0.035em;
    background: linear-gradient(180deg, #FFFFFF 0%, #E2E8F0 65%, #FDE68A 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    filter: drop-shadow(0 12px 30px rgba(0, 0, 0, 0.75));
  }
  .cab-hero-sub {
    margin-top: 6px;
    font-size: 22px; font-weight: 600; color: #CBD5E1;
    letter-spacing: 0.02em;
  }

  /* 3D Extruded Modern Glass & Smoked-Walnut Tower Monolith */
  .tower-monolith {
    position: relative;
    padding: 24px 24px 30px;
    border-radius: 16px;
    transform-style: preserve-3d;
    background: linear-gradient(165deg, #272220 0%, #151419 48%, #0C0D12 100%);
    border: 2px solid rgba(253, 230, 138, 0.32);
    box-shadow:
      0 42px 96px rgba(0, 0, 0, 0.88),
      inset 0 1px 0 rgba(255, 255, 255, 0.24),
      inset 0 -10px 28px rgba(0, 0, 0, 0.78);
  }

  /* Architectural Cornice Crown Cap */
  .tower-cornice {
    position: absolute; top: -18px; left: 16px; right: 16px; height: 18px;
    border-radius: 8px 8px 0 0;
    background: linear-gradient(180deg, #473A32 0%, #241E1C 100%);
    border: 1.5px solid rgba(253, 230, 138, 0.35);
    border-bottom: none;
    box-shadow: 0 -8px 24px rgba(251, 191, 36, 0.12);
  }

  /* True 3D Extruded Side Facade Walls (visible on camera yaw!) */
  .tower-side-wall {
    position: absolute; top: 10px; bottom: 10px; width: 72px;
    background: linear-gradient(180deg, #1E1918 0%, #0E0E13 100%);
    border: 1.5px solid rgba(253, 230, 138, 0.22);
    pointer-events: none;
  }
  .tower-side-wall.left { left: -72px; transform-origin: right center; transform: rotateY(-78deg); }
  .tower-side-wall.right { right: -72px; transform-origin: left center; transform: rotateY(78deg); }

  /* Reflective Granite Ground Plaza anchored beneath Building Base (max pitch 20 + 60 = 80deg < 90deg) */
  .tower-podium {
    position: absolute; left: -18px; right: -18px; bottom: -26px; height: 26px;
    border-radius: 0 0 10px 10px;
    background: linear-gradient(180deg, #2D2622 0%, #171418 100%);
    border: 1.5px solid rgba(253, 230, 138, 0.42);
    border-top: 2px solid rgba(253, 230, 138, 0.65);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.85), 0 0 32px rgba(251, 191, 36, 0.22);
  }
  .tower-plaza-floor {
    position: absolute; left: -32px; right: -32px; top: calc(100% + 26px); height: 200px;
    transform-origin: top center;
    transform: rotateX(56deg);
    background:
      radial-gradient(ellipse 75% 65% at 50% 8%, rgba(251, 191, 36, 0.30), rgba(59, 130, 246, 0.14) 50%, transparent 82%),
      linear-gradient(to right, rgba(255,255,255,0.06) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(255,255,255,0.06) 1px, transparent 1px),
      linear-gradient(180deg, #16151C 0%, #090A0F 78%);
    background-size: 100% 100%, 72px 72px, 72px 72px, 100% 100%;
    border-top: 2px solid rgba(253, 230, 138, 0.48);
    -webkit-mask-image: linear-gradient(180deg, #000 0%, rgba(0,0,0,0.85) 50%, transparent 100%);
    mask-image: linear-gradient(180deg, #000 0%, rgba(0,0,0,0.85) 50%, transparent 100%);
    pointer-events: none;
  }

  .side-tabs {
    position: absolute; bottom: 32px; width: 34px; height: 210px; z-index: -1;
    display: flex; flex-direction: column; gap: 5px;
  }
  .side-tabs.left { left: -32px; transform: rotate(-6deg) translateZ(-10px); }
  .side-tabs.right { right: -32px; transform: rotate(6deg) translateZ(-10px); }
  .side-tab { flex: 1; border-radius: 5px; opacity: 0.92; box-shadow: 0 4px 14px rgba(0,0,0,0.6); }

  .cell-grid {
    display: grid;
    grid-template-columns: repeat(3, 360px);
    gap: 20px;
    background: #0B0C11;
    padding: 16px;
    border-radius: 12px;
    box-shadow: inset 0 8px 28px rgba(0,0,0,0.92);
  }

  /* Recessed Architectural Showcase Vitrine Bay */
  .cab-cell {
    position: relative;
    display: flex; flex-direction: column;
    background: linear-gradient(180deg, #1C1B22 0%, #101116 100%);
    border: 1.5px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 14px 30px rgba(0,0,0,0.65), inset 0 1px 0 rgba(255,255,255,0.08);
  }
  .cab-cell.dimmed {
    opacity: 0.46;
    filter: brightness(0.76) blur(0.6px);
  }
  .cab-cell.lit {
    border-color: rgba(253, 230, 138, 0.85);
    box-shadow: 0 0 0 1.5px rgba(253, 230, 138, 0.48), 0 24px 52px rgba(245, 158, 11, 0.28);
  }

  .cell-glass {
    position: relative;
    height: 174px;
    padding: 12px;
    overflow: hidden;
    border-bottom: 1.5px solid rgba(255, 255, 255, 0.10);
    background: #0C0E14;
  }

  /* Modern Sleek Architectural CAD Blueprint Overlay (when unbuilt) */
  .cell-blueprint {
    position: absolute; inset: 10px;
    border-radius: 9px;
    border: 1px solid rgba(148, 163, 184, 0.25);
    background:
      radial-gradient(circle, rgba(148, 163, 184, 0.16) 1px, transparent 1px),
      linear-gradient(155deg, #111622 0%, #0A0D14 100%);
    background-size: 14px 14px, 100% 100%;
    padding: 12px;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .bp-diag {
    position: absolute; inset: 0; pointer-events: none; opacity: 0.18;
    background: linear-gradient(164deg, transparent 49.4%, #64748B 49.8%, #64748B 50.2%, transparent 50.6%);
  }
  .bp-skel-row { display: flex; gap: 8px; align-items: center; }
  .bp-box {
    border: 1px solid rgba(148, 163, 184, 0.34);
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.03);
  }
  .bp-circ {
    width: 16px; height: 16px; border-radius: 50%;
    border: 1px solid rgba(148, 163, 184, 0.34);
  }

  /* 2026 Illuminated Aurora Glass Color Layer */
  .cell-color-wrap {
    position: absolute; inset: 0;
    padding: 11px;
    display: flex; align-items: center; justify-content: center;
  }
  .cell-color-wrap::after {
    content: '';
    position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(130deg, rgba(255,255,255,0.14) 0%, transparent 38%, rgba(0,0,0,0.28) 100%);
  }
  .tint-violet { background: radial-gradient(circle at 28% 18%, rgba(168,85,247,0.48), transparent 62%), linear-gradient(155deg, #1E1633 0%, #0D0B18 100%); }
  .tint-emerald { background: radial-gradient(circle at 28% 18%, rgba(16,185,129,0.44), transparent 62%), linear-gradient(155deg, #0D2922 0%, #071412 100%); }
  .tint-ruby { background: radial-gradient(circle at 28% 18%, rgba(244,63,94,0.46), transparent 62%), linear-gradient(155deg, #2D111C 0%, #13080D 100%); }
  .tint-cobalt { background: radial-gradient(circle at 28% 18%, rgba(59,130,246,0.46), transparent 62%), linear-gradient(155deg, #111F3D 0%, #080E1D 100%); }
  .tint-amber { background: radial-gradient(circle at 28% 18%, rgba(245,158,11,0.45), transparent 62%), linear-gradient(155deg, #2B1A0D 0%, #130B06 100%); }

  .solder-box {
    position: relative;
    width: 100%; height: 100%;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 9px;
    padding: 9px;
    background: rgba(7, 10, 18, 0.35);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.12);
    display: flex; flex-direction: column; justify-content: center; gap: 6px;
    overflow: hidden;
  }

  /* 2026 Glassmorphic Studio Card Surface (Replaces Old Cartoon Clay Card!) */
  .glass-ui {
    background: linear-gradient(180deg, rgba(28, 33, 48, 0.88) 0%, rgba(15, 18, 28, 0.94) 100%);
    color: #F8FAFC;
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 9px;
    padding: 8px 10px;
    box-shadow: 0 12px 24px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.18);
  }
  .glass-light {
    background: linear-gradient(180deg, #FFFFFF 0%, #F1F5F9 100%);
    color: #0F172A;
    border: 1px solid rgba(255, 255, 255, 0.75);
    border-radius: 9px;
    padding: 8px 10px;
    box-shadow: 0 12px 26px rgba(0, 0, 0, 0.42), inset 0 1px 0 #FFFFFF;
  }
  .swatch-dot { width: 17px; height: 17px; border-radius: 50%; border: 1.5px solid rgba(255,255,255,0.35); display: inline-block; box-shadow: 0 2px 6px rgba(0,0,0,0.45); }

  /* Golden Light-Beam Trace SVG + Brushed Champagne Precision Stylus */
  .spark-svg {
    position: absolute; inset: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 12;
  }
  .cab-stylus {
    position: absolute; z-index: 18; pointer-events: none;
    width: 132px; height: 10px; border-radius: 99px;
    background: linear-gradient(90deg, #FFFFFF 0%, #FDE047 12%, #D4A34A 28%, #27272A 68%, #09090B 100%);
    box-shadow: 0 0 20px rgba(253, 224, 71, 0.85), 0 8px 16px rgba(0, 0, 0, 0.75);
    transform-origin: 4px 5px;
    opacity: 0;
  }
  .cab-stylus::before {
    content: ''; position: absolute; left: -6px; top: -6px; width: 22px; height: 22px; border-radius: 50%;
    background: radial-gradient(circle, #FFFFFF 0%, #FDE047 45%, transparent 72%);
  }

  /* Illuminated Architectural Bay Placard */
  .cell-label {
    height: 46px;
    background: linear-gradient(180deg, #1E1C22 0%, #121217 100%);
    display: flex; align-items: center; justify-content: center;
    padding: 0 10px;
    border-top: 1px solid rgba(255,255,255,0.06);
  }
  .cell-label span {
    font-size: 22px; font-weight: 800; letter-spacing: -0.02em;
    color: #F8FAFC;
    text-shadow: 0 0 16px rgba(253, 230, 138, 0.42);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .cell-label.unlit span {
    color: rgba(148, 163, 184, 0.35);
    text-shadow: none;
  }

  .live-pointer {
    position: absolute; z-index: 14; pointer-events: none;
    width: 22px; height: 22px;
    filter: drop-shadow(0 4px 8px rgba(0,0,0,0.75));
  }

  /* Bottom Metadata Floating Pill */
  .meta-hud-wrap {
    position: absolute; bottom: 168px; left: 48px; right: 48px; z-index: 54;
    display: flex; justify-content: center; pointer-events: none;
  }
  .meta-hud-pill {
    background: rgba(11, 14, 23, 0.90);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 16px;
    padding: 13px 26px 14px;
    text-align: center;
    box-shadow: 0 22px 48px rgba(0, 0, 0, 0.65);
    max-width: 720px;
  }
  .meta-top-tag {
    display: inline-block;
    background: linear-gradient(135deg, #FB7185, #F59E0B); color: #090A0F;
    font-size: 12px; font-weight: 900; letter-spacing: 1px;
    padding: 3px 12px; border-radius: 99px;
    margin-bottom: 6px;
  }
  .meta-sub-txt {
    font-size: 23px; font-weight: 800; color: #F8FAFC; line-height: 1.2;
  }
  .meta-repo-slug {
    margin-top: 4px; font-family: Consolas, monospace;
    font-size: 13.5px; color: #94A3B8;
  }

  /* Live Whisper Synchronized Captions Bar */
  .shorts-cap-wrap {
    position: absolute; bottom: 52px; left: 40px; right: 40px; z-index: 60;
    display: flex; justify-content: center; pointer-events: none;
  }
  .shorts-cap-pill {
    background: rgba(9, 11, 18, 0.90); color: #F8FAFC;
    border: 1.5px solid rgba(255, 255, 255, 0.18);
    border-radius: 16px; padding: 13px 24px;
    font-size: 29px; font-weight: 900; line-height: 1.2; text-align: center;
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.58);
  }
  .shorts-cap-pill .hl-yellow { color: #FDE047; font-style: italic; }

  /* Finale Mantra + CTA Pill over Plaza Foreground */
  .finale-cta-wrap {
    position: absolute; bottom: 164px; left: 40px; right: 40px; z-index: 56;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
    pointer-events: none; opacity: 0;
  }
  .finale-mantra {
    background: rgba(15, 19, 30, 0.90);
    border: 1px solid rgba(253, 230, 138, 0.42);
    color: #FDE68A; border-radius: 99px;
    padding: 8px 22px; font-size: 17.5px; font-weight: 800; letter-spacing: 0.4px;
  }
  .finale-cta-pill {
    background: #0B0E17; color: #FFFFFF;
    border: 2px solid #FDE047; border-radius: 999px;
    padding: 13px 28px; font-size: 22px; font-weight: 900;
    display: inline-flex; align-items: center; gap: 10px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.65);
  }
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="cam-pivot" id="cam-pivot">
    <div class="cab-world" id="cab-world">
      <div class="cab-hero-top" id="cab-hero-top">
        <div class="cab-hero-title">__CAB_HEADLINE__</div>
        <div class="cab-hero-sub">__CAB_SUB__</div>
      </div>
      <div class="tower-monolith" id="tower-mono">
        <div class="tower-cornice"></div>
        <div class="tower-side-wall left"></div>
        <div class="tower-side-wall right"></div>
        <div class="side-tabs left">
          <div class="side-tab" style="background:#F43F5E;"></div>
          <div class="side-tab" style="background:#F59E0B;"></div>
          <div class="side-tab" style="background:#10B981;"></div>
          <div class="side-tab" style="background:#3B82F6;"></div>
          <div class="side-tab" style="background:#8B5CF6;"></div>
        </div>
        <div class="side-tabs right">
          <div class="side-tab" style="background:#10B981;"></div>
          <div class="side-tab" style="background:#3B82F6;"></div>
          <div class="side-tab" style="background:#8B5CF6;"></div>
          <div class="side-tab" style="background:#EC4899;"></div>
          <div class="side-tab" style="background:#F59E0B;"></div>
        </div>
        <div class="cell-grid" id="cell-grid"></div>
        <div class="tower-podium"></div>
        <div class="tower-plaza-floor"></div>
      </div>
    </div>
  </div>

  <div class="meta-hud-wrap" id="meta-hud">
    <div class="meta-hud-pill">
      <div class="meta-top-tag" id="meta-tag">01 · TASTE</div>
      <div class="meta-sub-txt" id="meta-sub">design systems your agent can use</div>
      <div class="meta-repo-slug" id="meta-slug">nextlevelbuilder/ui-ux-pro-max-skill</div>
    </div>
  </div>

  <div class="finale-cta-wrap" id="finale-cta">
    <div class="finale-mantra">Idea → sketch → build → polish → ship</div>
    <div class="finale-cta-pill">
      <span style="color:#4ADE80;">✔</span>
      <span>__CTA_TEXT__</span>
    </div>
  </div>

  <div class="shorts-cap-wrap" id="shorts-cap-wrap">
    <div class="shorts-cap-pill" id="shorts-cap-pill"></div>
  </div>
</div>

<script>
const CAB_DATA = __CAB_DATA_JSON__;
const CHUNKS = __CHUNKS_JSON__;
const STAGE_W = __STAGE_W__;
const STAGE_H = __STAGE_H__;
const TOTAL_DUR = __DURATION_JSON__;
const VOICE_ENV = __VOICE_ENV_JSON__;

const POINTER_SVG = `<svg viewBox="0 0 24 24" width="21" height="21"><path d="M4 2 L19 13 L12 14 L15 21 L12 22 L9 15 L4 18 Z" fill="#FFFFFF" stroke="#090A0F" stroke-width="2" stroke-linejoin="round"/></svg>`;

function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function lerp(a, b, t) { return a + (b - a) * t; }
function easeInOutCubic(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }
function easeOutBack(x) {
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
}

function buildBlueprintHtml(ci) {
  return `<div class="cell-blueprint">
    <div class="bp-diag"></div>
    <div class="bp-skel-row">
      <span class="bp-circ"></span><span class="bp-circ"></span>
      <span class="bp-box" style="flex:1;height:18px;"></span>
    </div>
    <div class="bp-skel-row" style="height:44px;">
      <div class="bp-box" style="flex:1;height:100%;"></div>
      <div class="bp-box" style="flex:1;height:100%;"></div>
    </div>
    <div class="bp-skel-row">
      <div class="bp-box" style="flex:2;height:16px;"></div>
      <div class="bp-box" style="flex:1;height:16px;"></div>
    </div>
  </div>`;
}

function buildCellInnerHtml(cell) {
  const ci = cell.cellIndex;
  const w = cell.widget;
  if (w === 'live_media' && cell.mediaUri) {
    return `<div class="solder-box" style="padding:3px;">
      <img src="${cell.mediaUri}" id="cimg-${ci}" style="width:100%;height:100%;object-fit:cover;border-radius:6px;transform:scale(1.04);"/>
    </div>`;
  }
  if (w === 'style_sheet') {
    const swCols = ['#F43F5E','#F59E0B','#10B981','#3B82F6','#A855F7'];
    const dots = swCols.map((c, k) => `<span id="sw-${ci}-${k}" class="swatch-dot" style="background:${c};"></span>`).join('');
    return `<div class="solder-box">
      <div class="glass-ui" style="padding:8px 10px;">
        <div style="display:flex;justify-content:space-between;font-size:8.5px;font-weight:800;letter-spacing:0.6px;color:#C4B5FD;margin-bottom:6px;">
          <span>DESIGN TOKENS</span><span style="color:#94A3B8;font-family:monospace;">v4.2</span>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
          <div style="display:flex;gap:4px;">${dots}</div>
          <div style="background:linear-gradient(135deg,#8B5CF6,#6366F1);color:#fff;font-family:Georgia,serif;font-size:16px;font-weight:900;padding:2px 9px;border-radius:6px;">Aa</div>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;margin-top:7px;">
          <span id="gs-${ci}" style="background:linear-gradient(90deg,#FDE68A,#F59E0B);color:#090A0F;padding:3px 10px;border-radius:99px;font-size:8.5px;font-weight:900;">Apply system</span>
          <span style="background:#334155;width:30px;height:15px;border-radius:99px;display:inline-flex;align-items:center;padding:2px;" id="togwrap-${ci}">
            <span id="tog-${ci}" style="width:11px;height:11px;border-radius:50%;background:#fff;"></span>
          </span>
        </div>
      </div>
    </div>`;
  }
  if (w === 'wireframe_stylist') {
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;gap:7px;height:100%;">
        <div style="width:90px;height:96%;background:rgba(15,23,42,0.72);border:1px dashed rgba(148,163,184,0.4);border-radius:7px;padding:7px;display:flex;flex-direction:column;gap:5px;">
          <div style="height:10px;width:65%;background:rgba(148,163,184,0.35);border-radius:3px;"></div>
          <div style="height:28px;background:rgba(148,163,184,0.22);border-radius:4px;"></div>
          <div style="height:12px;width:80%;background:rgba(148,163,184,0.3);border-radius:99px;"></div>
        </div>
        <div style="color:#34D399;font-size:15px;font-weight:900;">⟶</div>
        <div class="glass-ui" id="ts-card-${ci}" style="flex:1;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
          <div style="height:48px;border-radius:6px;background:radial-gradient(circle at 75% 25%,#FDE047,transparent 40%),linear-gradient(135deg,#059669,#0F172A);border:1px solid rgba(255,255,255,0.2);"></div>
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="background:#10B981;color:#022C22;font-size:8px;font-weight:900;padding:2px 8px;border-radius:99px;">Refined UI</span>
            <span style="font-size:10px;color:#34D399;font-weight:900;">✓ taste</span>
          </div>
        </div>
      </div>
    </div>`;
  }
  if (w === 'studio_prompt') {
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;gap:7px;height:100%;">
        <div class="glass-ui" style="flex:1;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
          <div style="display:flex;justify-content:space-between;font-size:8px;color:#93C5FD;font-weight:800;"><span>CANVAS</span><span>60fps</span></div>
          <div style="height:40px;border-radius:6px;background:linear-gradient(125deg,#2563EB,#7C3AED);border:1px solid rgba(255,255,255,0.22);"></div>
          <div style="display:flex;justify-content:flex-end;">
            <span id="od-btn-${ci}" style="background:#3B82F6;color:#fff;font-size:8.5px;font-weight:900;padding:3px 9px;border-radius:5px;">Generate</span>
          </div>
        </div>
        <div style="width:94px;background:rgba(10,14,26,0.92);border:1px solid rgba(96,165,250,0.4);border-radius:8px;padding:7px;font-size:8.5px;color:#93C5FD;">
          <div style="font-weight:800;opacity:0.7;">PROMPT</div>
          <div id="od-txt-${ci}" style="font-weight:700;margin-top:4px;color:#F8FAFC;min-height:24px;">studio hero SaaS</div>
        </div>
      </div>
      <div class="live-pointer" id="ptr-${ci}" style="left:170px;top:92px;">${POINTER_SVG}</div>
    </div>`;
  }
  if (w === 'fanned_cards') {
    const labels = ['Grid', 'Type', 'SKILL.md', 'Color', 'Motion'];
    const cols = ['#1E293B', '#312E81', '#0F172A', '#134E4A', '#3B0764'];
    const fanHtml = labels.map((lb, k) => `
      <div id="fan-${ci}-${k}" style="position:absolute;left:${34 + k * 48}px;top:${20 - Math.abs(k - 2) * 3}px;width:72px;height:96px;background:${cols[k]};color:#F8FAFC;border:1px solid ${k === 2 ? '#FDE047' : 'rgba(255,255,255,0.24)'};border-radius:8px;padding:7px;z-index:${k === 2 ? 5 : 4 - Math.abs(k - 2)};box-shadow:0 10px 20px rgba(0,0,0,0.55);">
        <div style="height:4px;width:28px;background:${k === 2 ? '#FDE047' : 'rgba(255,255,255,0.28)'};border-radius:2px;margin-bottom:6px;"></div>
        <div style="font-size:${k === 2 ? 9.5 : 9}px;font-weight:800;">${lb}</div>
      </div>`).join('');
    return `<div class="solder-box">${fanHtml}</div>`;
  }
  if (w === 'unslop_compare') {
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;gap:7px;height:100%;">
        <div style="flex:1;height:100%;background:rgba(30,41,59,0.65);border:1px solid rgba(244,63,94,0.55);border-radius:8px;padding:7px;display:flex;flex-direction:column;justify-content:space-between;">
          <span style="align-self:flex-start;background:rgba(244,63,94,0.25);color:#FDA4AF;font-size:8px;font-weight:800;padding:2px 6px;border-radius:4px;">✕ Generic</span>
          <div style="height:10px;width:80%;background:rgba(255,255,255,0.12);border-radius:3px;"></div>
          <div style="height:16px;background:rgba(139,92,246,0.45);border-radius:99px;"></div>
        </div>
        <div style="color:#FDE047;font-size:15px;font-weight:900;">⟶</div>
        <div id="us-human-${ci}" class="glass-light" style="flex:1;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
          <span style="font-size:8px;font-weight:900;color:#059669;">✓ HANDCRAFTED</span>
          <div style="font-family:Georgia,serif;font-size:12px;font-weight:900;line-height:1.1;">Crisp Editorial</div>
          <div style="background:#0F172A;color:#fff;font-size:8px;font-weight:800;padding:3px 7px;border-radius:5px;text-align:center;">Ship live</div>
        </div>
      </div>
    </div>`;
  }
  if (w === 'flow_nodes') {
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;height:100%;position:relative;">
        <div class="glass-ui" style="width:116px;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
          <div style="height:26px;background:linear-gradient(90deg,#10B981,#06B6D4);border-radius:5px;"></div>
          <div style="height:12px;background:rgba(255,255,255,0.14);border-radius:3px;"></div>
          <div style="height:18px;background:#10B981;border-radius:5px;color:#022C22;font-size:8.5px;font-weight:900;display:flex;align-items:center;justify-content:center;">Trigger →</div>
        </div>
        <div style="background:#0F172A;color:#34D399;font-size:8px;font-weight:800;padding:2px 7px;border-radius:99px;border:1px solid #10B981;z-index:2;">Flow</div>
        <div class="glass-ui" style="width:116px;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
          <div style="width:22px;height:22px;border-radius:50%;background:#FDE047;align-self:center;"></div>
          <div style="height:14px;background:rgba(255,255,255,0.14);border-radius:3px;"></div>
          <div style="height:14px;background:rgba(16,185,129,0.28);border-radius:3px;"></div>
        </div>
        <svg viewBox="0 0 300 120" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;">
          <path id="pp-wire-${ci}" d="M 96 96 C 145 96, 155 28, 198 28" fill="none" stroke="#34D399" stroke-width="2.5" stroke-dasharray="180" stroke-dashoffset="0"/>
        </svg>
      </div>
    </div>`;
  }
  if (w === 'sketch_flow') {
    return `<div class="solder-box">
      <div class="glass-ui" style="height:100%;background:radial-gradient(circle,#1E1B4B 0%,#0B0D18 100%);display:flex;align-items:center;justify-content:center;padding:4px 8px;">
        <svg viewBox="0 0 280 86" width="100%" height="84">
          <rect id="ex-b0-${ci}" x="8" y="16" width="72" height="52" rx="9" fill="rgba(139,92,246,0.25)" stroke="#C4B5FD" stroke-width="2" stroke-dasharray="260" stroke-dashoffset="0"/>
          <text x="44" y="47" text-anchor="middle" font-size="12" font-weight="800" fill="#F8FAFC">Idea</text>
          <path id="ex-a1-${ci}" d="M 84 42 L 102 42" stroke="#FDE047" stroke-width="2.5" stroke-dasharray="30" stroke-dashoffset="0"/>
          <ellipse id="ex-b1-${ci}" cx="142" cy="42" rx="38" ry="26" fill="rgba(16,185,129,0.22)" stroke="#6EE7B7" stroke-width="2" stroke-dasharray="220" stroke-dashoffset="0"/>
          <text x="142" y="47" text-anchor="middle" font-size="12" font-weight="800" fill="#ECFDF5">Sketch</text>
          <path id="ex-a2-${ci}" d="M 184 42 L 202 42" stroke="#FDE047" stroke-width="2.5" stroke-dasharray="30" stroke-dashoffset="0"/>
          <rect id="ex-b2-${ci}" x="204" y="16" width="68" height="52" rx="9" fill="rgba(251,191,36,0.24)" stroke="#FDE68A" stroke-width="2" stroke-dasharray="260" stroke-dashoffset="0"/>
          <text x="238" y="47" text-anchor="middle" font-size="12" font-weight="800" fill="#FEF3C7">Ship</text>
        </svg>
      </div>
    </div>`;
  }
  if (w === 'auth_form') {
    return `<div class="solder-box">
      <div class="glass-ui" style="padding:8px 10px;">
        <div style="font-size:10px;font-weight:800;margin-bottom:5px;color:#F8FAFC;">Sign in · shadcn/ui</div>
        <div style="border:1px solid rgba(255,255,255,0.2);background:rgba(0,0,0,0.35);border-radius:6px;padding:4px 7px;font-size:9px;color:#94A3B8;margin-bottom:5px;">you@studio.dev</div>
        <div id="sh-btn-${ci}" style="background:#F8FAFC;color:#090A0F;text-align:center;font-size:9.5px;font-weight:900;padding:5px;border-radius:6px;margin-bottom:5px;">Continue with Email</div>
        <div style="display:flex;gap:6px;font-size:8.5px;text-align:center;color:#CBD5E1;">
          <span style="flex:1;border:1px solid rgba(255,255,255,0.16);border-radius:5px;padding:3px;">Passkey</span>
          <span style="flex:1;border:1px solid rgba(255,255,255,0.16);border-radius:5px;padding:3px;">GitHub</span>
        </div>
      </div>
      <div class="live-pointer" id="ptr-${ci}" style="left:165px;top:66px;">${POINTER_SVG}</div>
    </div>`;
  }
  if (w === 'menu_popover') {
    return `<div class="solder-box">
      <div style="display:flex;gap:6px;align-items:flex-start;height:100%;">
        <div class="glass-ui" style="flex:1;padding:6px;font-size:8.5px;">
          <div style="font-weight:800;margin-bottom:4px;color:#6EE7B7;">Actions ▾</div>
          <div style="padding:2px 5px;color:#CBD5E1;">New workspace</div>
          <div style="padding:3px 5px;background:rgba(16,185,129,0.25);border:1px solid #34D399;border-radius:4px;font-weight:800;">Share link ›</div>
          <div style="padding:2px 5px;color:#94A3B8;">Settings</div>
        </div>
        <div id="rx-sub-${ci}" class="glass-ui" style="width:116px;padding:6px;font-size:8.5px;margin-top:20px;border-color:rgba(52,211,153,0.45);">
          <div style="padding:2px 5px;color:#CBD5E1;">Invite team</div>
          <div style="padding:3px 6px;background:#10B981;color:#022C22;font-weight:900;border-radius:4px;">Copy URL ✓</div>
        </div>
      </div>
    </div>`;
  }
  if (w === 'tailwind_grid') {
    return `<div class="solder-box">
      <div class="glass-ui" style="height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px;">
        <div style="display:flex;justify-content:space-between;font-family:monospace;font-size:8.5px;color:#6EE7B7;">
          <span>grid-cols-3 gap-2</span><span>@tailwind v4</span>
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:5px;">
          <div style="height:30px;background:linear-gradient(135deg,#38BDF8,#3B82F6);border-radius:5px;"></div>
          <div style="height:30px;background:linear-gradient(135deg,#34D399,#059669);border-radius:5px;"></div>
          <div style="height:30px;background:linear-gradient(135deg,#A78BFA,#7C3AED);border-radius:5px;"></div>
          <div style="height:30px;background:linear-gradient(135deg,#F472B6,#DB2777);border-radius:5px;"></div>
          <div style="height:30px;background:linear-gradient(135deg,#FBBF24,#D97706);border-radius:5px;"></div>
          <div style="height:30px;background:rgba(255,255,255,0.16);border:1px dashed rgba(255,255,255,0.35);border-radius:5px;"></div>
        </div>
      </div>
    </div>`;
  }
  if (w === 'lucide_grid') {
    const svgs = [
      `<path d="M3 10L12 3l9 7v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/>`,
      `<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>`,
      `<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>`,
      `<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>`,
      `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2"/>`,
      `<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>`,
    ];
    const items = svgs.map((p, k) => `
      <div class="glass-ui" style="padding:6px;display:flex;align-items:center;justify-content:center;">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#E9D5FF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" id="luc-${ci}-${k}" stroke-dasharray="80" stroke-dashoffset="0">${p}</svg>
      </div>`).join('');
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;gap:6px;height:100%;">
        <div style="background:rgba(139,92,246,0.28);border:1px solid rgba(196,181,253,0.45);color:#EDE9FE;font-size:8px;font-family:monospace;padding:4px 5px;border-radius:5px;text-align:center;">24px<br/>2px</div>
        <div style="flex:1;display:grid;grid-template-columns:repeat(3,1fr);gap:5px;">${items}</div>
      </div>
    </div>`;
  }
  if (w === 'shimmer_cta') {
    return `<div class="solder-box" style="align-items:center;">
      <div id="shim-${ci}" style="position:relative;overflow:hidden;padding:12px 26px;border-radius:99px;background:linear-gradient(135deg,rgba(139,92,246,0.35),rgba(59,130,246,0.35));border:1.5px solid rgba(253,230,138,0.75);font-size:14px;font-weight:900;color:#fff;box-shadow:0 0 28px rgba(139,92,246,0.5);">
        ✦ Deploy Shimmer
        <span id="shim-beam-${ci}" style="position:absolute;top:0;bottom:0;width:36px;background:linear-gradient(90deg,transparent,rgba(255,255,255,0.85),transparent);transform:skewX(-20deg);"></span>
      </div>
      <div style="margin-top:8px;font-family:monospace;font-size:9.5px;color:#C4B5FD;background:rgba(0,0,0,0.48);padding:3px 12px;border-radius:99px;">npx magicui add shimmer-button</div>
    </div>`;
  }
  if (w === 'tooltip_anchor') {
    return `<div class="solder-box" style="align-items:center;justify-content:center;position:relative;">
      <div style="display:flex;align-items:center;gap:12px;">
        <div style="border:1px dashed rgba(148,163,184,0.4);padding:4px 8px;border-radius:5px;font-size:8.5px;color:#94A3B8;">autoFlip</div>
        <div style="display:flex;flex-direction:column;align-items:center;">
          <div id="flt-tip-${ci}" class="glass-light" style="padding:5px 12px;font-size:10px;font-weight:900;margin-bottom:8px;position:relative;">
            Anchored inside view
            <span style="position:absolute;left:50%;bottom:-5px;transform:translateX(-50%) rotate(45deg);width:9px;height:9px;background:#F1F5F9;"></span>
          </div>
          <div id="flt-btn-${ci}" style="background:#3B82F6;color:#fff;border-radius:7px;padding:4px 14px;font-size:9.5px;font-weight:800;">Hover target</div>
        </div>
      </div>
      <div class="live-pointer" id="ptr-${ci}" style="left:162px;top:92px;">${POINTER_SVG}</div>
    </div>`;
  }
  if (w === 'sonner_toasts') {
    return `<div class="solder-box">
      <div id="t1-${ci}" class="glass-ui" style="display:flex;align-items:center;justify-content:space-between;padding:7px 10px;">
        <div style="display:flex;align-items:center;gap:7px;">
          <span style="width:16px;height:16px;border-radius:50%;background:#10B981;color:#022C22;display:inline-flex;align-items:center;justify-content:center;font-size:10px;font-weight:900;">✓</span>
          <div><div style="font-size:10px;font-weight:800;">Deployment ready</div><div style="font-size:8px;color:#94A3B8;">Just now · prod</div></div>
        </div>
        <span style="background:rgba(255,255,255,0.12);color:#fff;font-size:8px;font-weight:800;padding:3px 8px;border-radius:5px;">View</span>
      </div>
      <div id="t2-${ci}" class="glass-ui" style="border-color:rgba(251,191,36,0.45);display:flex;align-items:center;gap:7px;padding:6px 10px;">
        <span style="color:#FDE047;font-size:10px;font-weight:900;">✦</span>
        <span style="font-size:9.5px;font-weight:800;">Copied component snippet</span>
      </div>
    </div>`;
  }
  if (w === 'cmdk_palette') {
    return `<div class="solder-box">
      <div style="display:flex;align-items:center;gap:8px;height:100%;">
        <div id="cmd-key-${ci}" class="glass-ui" style="width:50px;height:50px;display:flex;align-items:center;justify-content:center;font-size:15px;font-weight:900;color:#FDE047;border-color:rgba(253,224,71,0.5);">⌘K</div>
        <div class="glass-ui" style="flex:1;padding:7px;">
          <div style="font-size:9px;color:#94A3B8;border-bottom:1px solid rgba(255,255,255,0.12);padding-bottom:3px;margin-bottom:4px;">Search commands...</div>
          <div style="font-size:8.5px;padding:2px 5px;color:#CBD5E1;">Jump to theme</div>
          <div style="font-size:8.5px;padding:3px 6px;border-radius:4px;background:rgba(139,92,246,0.35);color:#EDE9FE;font-weight:800;">▸ Export design tokens ↵</div>
        </div>
      </div>
    </div>`;
  }
  if (w === 'dnd_board') {
    return `<div class="solder-box" style="position:relative;">
      <div style="display:flex;align-items:center;gap:8px;height:100%;">
        <div class="glass-ui" style="flex:1;padding:6px;display:flex;flex-direction:column;gap:4px;">
          <div style="font-size:7.5px;font-weight:800;color:#34D399;letter-spacing:0.6px;">KANBAN</div>
          <div style="background:rgba(255,255,255,0.10);border-radius:4px;padding:3px 6px;font-size:8px;">Hero header</div>
          <div style="border:1px dashed #34D399;border-radius:4px;height:18px;"></div>
          <div style="background:rgba(255,255,255,0.10);border-radius:4px;padding:3px 6px;font-size:8px;">Deploy prod</div>
        </div>
        <div id="dnd-${ci}" style="background:linear-gradient(90deg,#FDE047,#F59E0B);color:#090A0F;border-radius:6px;padding:5px 10px;font-size:9.5px;font-weight:900;box-shadow:0 10px 20px rgba(0,0,0,0.55);z-index:8;">:: Drag card</div>
      </div>
      <div class="live-pointer" id="ptr-${ci}" style="left:255px;top:74px;">${POINTER_SVG}</div>
    </div>`;
  }
  if (w === 'recharts_bars') {
    return `<div class="solder-box" style="position:relative;">
      <div id="rc-tip-${ci}" class="glass-light" style="position:absolute;right:18px;top:10px;padding:3px 8px;font-size:8.5px;font-weight:900;z-index:6;">+42.8% MRR</div>
      <svg viewBox="0 0 280 110" width="100%" height="108">
        <defs>
          <linearGradient id="rcg-${ci}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#A78BFA"/><stop offset="100%" stop-color="#6366F1" stop-opacity="0.35"/>
          </linearGradient>
        </defs>
        <g stroke="rgba(255,255,255,0.1)" stroke-width="1">
          <line x1="16" y1="25" x2="264" y2="25"/><line x1="16" y1="55" x2="264" y2="55"/><line x1="16" y1="85" x2="264" y2="85"/>
        </g>
        <rect id="bar0-${ci}" x="24" y="64" width="22" height="32" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar1-${ci}" x="60" y="54" width="22" height="42" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar2-${ci}" x="96" y="42" width="22" height="54" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar3-${ci}" x="132" y="50" width="22" height="46" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar4-${ci}" x="168" y="34" width="22" height="62" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar5-${ci}" x="204" y="24" width="22" height="72" rx="4" fill="url(#rcg-${ci})"/>
        <rect id="bar6-${ci}" x="240" y="16" width="22" height="80" rx="4" fill="#FDE047"/>
        <path id="rc-line-${ci}" d="M 35 60 L 71 50 L 107 38 L 143 46 L 179 30 L 215 20 L 251 12" fill="none" stroke="#F8FAFC" stroke-width="2" stroke-dasharray="260" stroke-dashoffset="0"/>
      </svg>
    </div>`;
  }
  // storybook_states
  return `<div class="solder-box" style="position:relative;">
    <div class="glass-ui" style="height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:7px 10px;">
      <div style="font-size:8.5px;font-weight:800;color:#FDA4AF;display:flex;justify-content:space-between;"><span>STORYBOOK</span><span>3 states</span></div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;">
        <div style="text-align:center;"><div style="font-size:7px;color:#94A3B8;margin-bottom:2px;">Idle</div><div style="background:rgba(255,255,255,0.1);font-size:8.5px;font-weight:800;padding:6px;border-radius:5px;">Save</div></div>
        <div style="text-align:center;"><div style="font-size:7px;color:#F472B6;font-weight:800;margin-bottom:2px;">Hover</div><div id="sb-hov-${ci}" style="background:#EC4899;color:#fff;font-size:8.5px;font-weight:900;padding:6px;border-radius:5px;">Save</div></div>
        <div style="text-align:center;"><div style="font-size:7px;color:#64748B;margin-bottom:2px;">Muted</div><div style="background:rgba(255,255,255,0.04);color:#64748B;font-size:8.5px;font-weight:800;padding:6px;border-radius:5px;">Save</div></div>
      </div>
      <div style="font-family:monospace;font-size:7.5px;color:#94A3B8;">Button.stories.tsx · ✓ passed</div>
    </div>
    <div class="live-pointer" id="ptr-${ci}" style="left:166px;top:62px;">${POINTER_SVG}</div>
  </div>`;
}

const cellGrid = document.getElementById('cell-grid');
const camPivotEl = document.getElementById('cam-pivot');
const worldEl = document.getElementById('cab-world');
const cabHeroTop = document.getElementById('cab-hero-top');
const metaHud = document.getElementById('meta-hud');
const metaTag = document.getElementById('meta-tag');
const metaSub = document.getElementById('meta-sub');
const metaSlug = document.getElementById('meta-slug');
const finaleCta = document.getElementById('finale-cta');
const capWrap = document.getElementById('shorts-cap-wrap');
const capPill = document.getElementById('shorts-cap-pill');

const cellEls = [];
const colorWraps = [];
const labelEls = [];
const sparkRects = [];
const stylusEls = [];

CAB_DATA.cells.forEach((cell) => {
  const ci = cell.cellIndex;
  const d = document.createElement('div');
  d.className = 'cab-cell';
  d.style.gridColumn = String(cell.col + 1);
  d.style.gridRow = String(cell.row + 1);
  d.innerHTML = `
    <div class="cell-glass">
      ${buildBlueprintHtml(ci)}
      <div class="cell-color-wrap tint-${esc(cell.tint)}" id="cw-${ci}">${buildCellInnerHtml(cell)}</div>
      <svg class="spark-svg" viewBox="0 0 360 174">
        <rect id="spr-${ci}" x="10" y="10" width="340" height="154" rx="10" fill="none" stroke="#FDE68A" stroke-width="3" stroke-dasharray="990" stroke-dashoffset="990"/>
      </svg>
      <div class="cab-stylus" id="sty-${ci}"></div>
    </div>
    <div class="cell-label" id="clbl-${ci}"><span>${esc(cell.title)}</span></div>
  `;
  cellGrid.appendChild(d);
  cellEls.push(d);
  colorWraps.push(document.getElementById(`cw-${ci}`));
  labelEls.push(document.getElementById(`clbl-${ci}`));
  sparkRects.push(document.getElementById(`spr-${ci}`));
  stylusEls.push(document.getElementById(`sty-${ci}`));
});

const WORLD_W = 1220;
const WORLD_H = 140 + (CAB_DATA.rows * 222) + Math.max(0, CAB_DATA.rows - 1) * 20 + 90;
worldEl.style.width = WORLD_W + 'px';

function getCellCenter(ci) {
  const c = CAB_DATA.cells[ci] || CAB_DATA.cells[0];
  const x = 44 + c.col * (360 + 20) + 180;
  const y = 136 + c.row * (222 + 20) + 111;
  return { x, y };
}

function animateLiveWidget(cell, actP, tSec) {
  const ci = cell.cellIndex;
  const w = cell.widget;
  const p = clamp01(actP);

  if (w === 'style_sheet') {
    for (let k = 0; k < 5; k++) {
      const sw = document.getElementById(`sw-${ci}-${k}`);
      if (sw) sw.style.transform = `scale(${easeOutBack(clamp01((p - k * 0.08) / 0.28)).toFixed(2)})`;
    }
    const tog = document.getElementById(`tog-${ci}`);
    const tw = document.getElementById(`togwrap-${ci}`);
    if (tog && tw) {
      const on = p > 0.42;
      tog.style.transform = `translateX(${on ? 14 : 0}px)`;
      tw.style.background = on ? '#10B981' : '#334155';
    }
    const gs = document.getElementById(`gs-${ci}`);
    if (gs) gs.style.transform = `scale(${p > 0.58 && p < 0.80 ? 1.07 : 1.0})`;
  } else if (w === 'studio_prompt') {
    const ptr = document.getElementById(`ptr-${ci}`);
    const btn = document.getElementById(`od-btn-${ci}`);
    const txt = document.getElementById(`od-txt-${ci}`);
    const str = 'studio hero SaaS';
    if (txt) txt.textContent = str.slice(0, Math.max(4, Math.floor(str.length * clamp01(p / 0.55))));
    if (ptr) {
      const mv = clamp01((p - 0.30) / 0.45);
      ptr.style.left = `${lerp(220, 152, mv).toFixed(1)}px`;
      ptr.style.top = `${lerp(96, 108, mv).toFixed(1)}px`;
    }
    if (btn) {
      const clicked = p > 0.72;
      btn.style.background = clicked ? '#FDE047' : '#3B82F6';
      btn.style.color = clicked ? '#090A0F' : '#FFF';
    }
  } else if (w === 'fanned_cards') {
    for (let k = 0; k < 5; k++) {
      const f = document.getElementById(`fan-${ci}-${k}`);
      if (f) {
        const sp = easeOutBack(clamp01(p / 0.65));
        f.style.transform = `rotate(${((k - 2) * 10.5 * sp).toFixed(1)}deg) translateY(${(Math.abs(k - 2) * 4 * sp).toFixed(1)}px)`;
      }
    }
  } else if (w === 'unslop_compare') {
    const h = document.getElementById(`us-human-${ci}`);
    if (h) h.style.transform = `scale(${easeOutBack(clamp01((p - 0.25) / 0.45)).toFixed(2)})`;
  } else if (w === 'flow_nodes') {
    const wr = document.getElementById(`pp-wire-${ci}`);
    if (wr) wr.setAttribute('stroke-dashoffset', (180 * (1 - clamp01(p / 0.75))).toFixed(1));
  } else if (w === 'sketch_flow') {
    ['ex-b0', 'ex-a1', 'ex-b1', 'ex-a2', 'ex-b2'].forEach((idPfx, k) => {
      const el = document.getElementById(`${idPfx}-${ci}`);
      if (el) {
        const maxD = Number(el.getAttribute('stroke-dasharray') || 220);
        const seg = clamp01((p - k * 0.14) / 0.34);
        el.setAttribute('stroke-dashoffset', (maxD * (1 - seg)).toFixed(1));
      }
    });
  } else if (w === 'auth_form') {
    const ptr = document.getElementById(`ptr-${ci}`);
    const btn = document.getElementById(`sh-btn-${ci}`);
    if (ptr) {
      const mv = clamp01(p / 0.60);
      ptr.style.left = `${lerp(240, 165, mv).toFixed(1)}px`;
      ptr.style.top = `${lerp(116, 72, mv).toFixed(1)}px`;
    }
    if (btn) btn.style.background = p > 0.62 ? '#FDE047' : '#F8FAFC';
  } else if (w === 'menu_popover') {
    const sub = document.getElementById(`rx-sub-${ci}`);
    if (sub) sub.style.transform = `scale(${easeOutBack(clamp01((p - 0.25) / 0.45)).toFixed(2)})`;
  } else if (w === 'lucide_grid') {
    for (let k = 0; k < 6; k++) {
      const ls = document.getElementById(`luc-${ci}-${k}`);
      if (ls) ls.setAttribute('stroke-dashoffset', (80 * (1 - clamp01((p - k * 0.08) / 0.42))).toFixed(1));
    }
  } else if (w === 'shimmer_cta') {
    const sb = document.getElementById(`shim-beam-${ci}`);
    if (sb) sb.style.left = `${(lerp(-40, 220, p)).toFixed(1)}px`;
  } else if (w === 'tooltip_anchor') {
    const ptr = document.getElementById(`ptr-${ci}`);
    const tip = document.getElementById(`flt-tip-${ci}`);
    const mv = clamp01(p / 0.48);
    if (ptr) {
      ptr.style.left = `${lerp(235, 165, mv).toFixed(1)}px`;
      ptr.style.top = `${lerp(116, 94, mv).toFixed(1)}px`;
    }
    if (tip) {
      const pop = easeOutBack(clamp01((p - 0.35) / 0.45));
      tip.style.transform = `scale(${(0.75 + 0.25 * pop).toFixed(2)}) translateY(${((1 - pop) * 10).toFixed(1)}px)`;
      tip.style.opacity = clamp01((p - 0.3) / 0.25).toFixed(2);
    }
  } else if (w === 'sonner_toasts') {
    const t1 = document.getElementById(`t1-${ci}`);
    const t2 = document.getElementById(`t2-${ci}`);
    if (t1) t1.style.transform = `translateY(${((1 - easeOutBack(clamp01(p / 0.45))) * 16).toFixed(1)}px)`;
    if (t2) t2.style.transform = `translateY(${((1 - easeOutBack(clamp01((p - 0.2) / 0.45))) * 18).toFixed(1)}px)`;
  } else if (w === 'cmdk_palette') {
    const ck = document.getElementById(`cmd-key-${ci}`);
    if (ck) ck.style.transform = `scale(${p > 0.25 && p < 0.55 ? 0.90 : 1.0})`;
  } else if (w === 'dnd_board') {
    const dnd = document.getElementById(`dnd-${ci}`);
    const ptr = document.getElementById(`ptr-${ci}`);
    const mv = easeInOutCubic(clamp01((p - 0.18) / 0.68));
    if (dnd) {
      const liftY = Math.sin(mv * Math.PI) * -18;
      dnd.style.transform = `translate(${(-mv * 124).toFixed(1)}px, ${(liftY + mv * 10).toFixed(1)}px) rotate(${(-4 * (1 - mv)).toFixed(1)}deg)`;
    }
    if (ptr) {
      ptr.style.left = `${lerp(256, 134, mv).toFixed(1)}px`;
      ptr.style.top = `${lerp(76, 84, mv).toFixed(1)}px`;
    }
  } else if (w === 'recharts_bars') {
    const gr = clamp01(p / 0.68);
    for (let b = 0; b < 7; b++) {
      const br = document.getElementById(`bar${b}-${ci}`);
      if (br) {
        const targetH = 30 + b * 8.2;
        const nh = Math.max(4, targetH * easeOutBack(clamp01((gr - b * 0.06) / 0.48)));
        br.setAttribute('height', nh.toFixed(1));
        br.setAttribute('y', (98 - nh).toFixed(1));
      }
    }
    const ln = document.getElementById(`rc-line-${ci}`);
    if (ln) ln.setAttribute('stroke-dashoffset', (260 * (1 - gr)).toFixed(1));
    const tip = document.getElementById(`rc-tip-${ci}`);
    if (tip) tip.style.opacity = clamp01((p - 0.62) / 0.25).toFixed(2);
  } else if (w === 'storybook_states') {
    const ptr = document.getElementById(`ptr-${ci}`);
    const hov = document.getElementById(`sb-hov-${ci}`);
    const mv = clamp01(p / 0.55);
    if (ptr) {
      ptr.style.left = `${lerp(245, 166, mv).toFixed(1)}px`;
      ptr.style.top = `${lerp(116, 72, mv).toFixed(1)}px`;
    }
    if (hov) hov.style.transform = `scale(${p > 0.55 ? 0.94 : 1.0})`;
  } else if (w === 'live_media') {
    const img = document.getElementById(`cimg-${ci}`);
    if (img) img.style.transform = `scale(${(1.02 + 0.08 * p).toFixed(3)})`;
  }
}

window.__seekTo = function(tSec) {
  const beats = CAB_DATA.beats || [];
  const fullScale = Math.min((STAGE_W * 0.84) / WORLD_W, (STAGE_H * 0.65) / WORLD_H);
  const cellScale = STAGE_W / 445;
  const fullCenterX = WORLD_W / 2;
  const fullCenterY = WORLD_H * 0.50;

  const introEnd = Number(CAB_DATA.introEnd || 1.65);
  const lastBeat = beats[beats.length - 1] || { start: 36, end: 40, cellIndex: 17 };
  const finStart = Number(CAB_DATA.finaleStart || 0) > 1.0 ? Number(CAB_DATA.finaleStart) : Number(lastBeat.end || TOTAL_DUR * 0.86);

  let camX = fullCenterX, camY = fullCenterY, zoom = fullScale;
  // Ground-up architectural low-angle pitch (positive rotateX leans top away while looking UP!)
  let pitchDeg = 16.0, yawDeg = -3.0, rollDeg = 0.0;
  let activeBeat = beats[0];
  let litCell = -1;
  let activeBeatIdx = -1;
  let activeLocalP = 1;
  let heroAlpha = 1;
  let metaAlpha = 0;
  let finAlpha = 0;
  let phase = 'overview';

  if (tSec < introEnd) {
    phase = 'intro';
    // Stand on plaza ground looking up at the tower, sweep smoothly up into Ground Floor Bay 01!
    const riseP = clamp01(tSec / Math.max(0.3, introEnd * 0.48));
    const zoomU = clamp01((tSec - introEnd * 0.44) / Math.max(0.25, introEnd * 0.56));
    const u = easeInOutCubic(zoomU);
    const c0 = getCellCenter(beats[0].cellIndex);

    const startY = WORLD_H * 0.56;
    const baseCamY = lerp(startY, fullCenterY, easeInOutCubic(riseP));
    const basePitch = lerp(18.0, 14.0, easeInOutCubic(riseP));
    const baseYaw = lerp(-5.0, 4.5, easeInOutCubic(riseP));

    camX = lerp(fullCenterX, c0.x, u);
    camY = lerp(baseCamY, c0.y, u);
    zoom = lerp(fullScale * 1.06, cellScale, u);
    pitchDeg = lerp(basePitch, 11.0, u);
    yawDeg = lerp(baseYaw, 7.5, u);
    rollDeg = lerp(0, -1.0, u);
    heroAlpha = 1 - clamp01(u * 2.2);
    metaAlpha = u > 0.62 ? (u - 0.62) * 2.65 : 0;
  } else if (tSec < finStart) {
    phase = 'tour';
    heroAlpha = 0;
    let bIdx = beats.length - 1;
    let bStart = introEnd, bEnd = finStart;
    for (let k = 0; k < beats.length; k++) {
      const s0 = k === 0 ? introEnd : Number(beats[k].start);
      const s1 = k === beats.length - 1 ? finStart : Number(beats[k].end);
      if (tSec <= s1 || k === beats.length - 1) {
        bIdx = k; bStart = s0; bEnd = s1;
        break;
      }
    }
    const bA = beats[bIdx];
    const bB = beats[Math.min(beats.length - 1, bIdx + 1)];
    const segDur = Math.max(0.55, bEnd - bStart);
    const localP = clamp01((tSec - bStart) / segDur);
    // Smooth, unhurried architectural glide (0.38s glide + clean ~1.8s UI showcase dwell!)
    const transFrac = clamp01(Math.min(0.40, segDur * 0.22) / segDur);
    const holdFrac = 1.0 - transFrac;
    const cA = getCellCenter(bA.cellIndex);
    const cB = getCellCenter(bB.cellIndex);
    const colA = CAB_DATA.cells[bA.cellIndex]?.col ?? 1;
    const colB = CAB_DATA.cells[bB.cellIndex]?.col ?? 1;
    const yawA = colA === 0 ? 8.0 : (colA === 2 ? -8.0 : 0.0);
    const yawB = colB === 0 ? 8.0 : (colB === 2 ? -8.0 : 0.0);

    activeBeatIdx = bIdx;
    activeLocalP = clamp01(localP / Math.max(0.4, holdFrac));

    if (localP < holdFrac || bIdx === beats.length - 1) {
      const d = localP / Math.max(0.05, holdFrac);
      camX = cA.x + Math.sin(d * Math.PI) * 6;
      camY = cA.y - 6 + d * 4;
      zoom = cellScale * (0.98 + d * 0.04);
      pitchDeg = 11.5 - d * 2.5;
      yawDeg = yawA;
      rollDeg = (bIdx % 2 === 0 ? -0.9 : 0.9);
      litCell = bA.cellIndex;
      activeBeat = bA;
      metaAlpha = 1;
    } else {
      const tp = clamp01((localP - holdFrac) / Math.max(0.05, transFrac));
      const u = easeInOutCubic(tp);
      const bell = Math.sin(tp * Math.PI);
      camX = lerp(cA.x, cB.x, u);
      camY = lerp(cA.y - 4, cB.y - 8, u);
      zoom = cellScale * (1.0 - bell * 0.18);
      pitchDeg = 12.0 + bell * 4.5;
      yawDeg = lerp(yawA, yawB, u);
      rollDeg = bell * (cB.x >= cA.x ? -2.0 : 2.0);
      litCell = tp > 0.5 ? bB.cellIndex : bA.cellIndex;
      activeBeat = tp > 0.5 ? bB : bA;
      metaAlpha = 1;
    }
  } else {
    phase = 'finale';
    const fDur = Math.max(0.5, TOTAL_DUR - finStart);
    const fp = clamp01((tSec - finStart) / fDur);
    const moveU = easeInOutCubic(clamp01(fp / 0.38));
    const cLast = getCellCenter(lastBeat.cellIndex);
    camX = lerp(cLast.x, fullCenterX, moveU);
    camY = lerp(cLast.y, fullCenterY, moveU);
    zoom = lerp(cellScale, fullScale, moveU);
    // Stand on plaza ground looking up heroically at all 18 glowing stories + reflective base floor!
    pitchDeg = lerp(10.0, 15.5, moveU);
    yawDeg = lerp(-6.0, 3.5 * Math.sin(fp * Math.PI), moveU);
    rollDeg = lerp(1.0, 0.0, moveU);
    litCell = moveU < 0.22 ? lastBeat.cellIndex : -1;
    activeBeat = lastBeat;
    heroAlpha = easeInOutCubic(clamp01((fp - 0.14) / 0.28));
    metaAlpha = clamp01(1 - moveU * 2.5);
    finAlpha = easeInOutCubic(clamp01((fp - 0.18) / 0.30));
  }

  CAB_DATA.cells.forEach((cell, idx) => {
    const el = cellEls[idx];
    const cw = colorWraps[idx];
    const lbl = labelEls[idx];
    const spr = sparkRects[idx];
    const sty = stylusEls[idx];

    el.classList.toggle('lit', litCell === idx);
    el.classList.toggle('dimmed', phase === 'tour' && litCell !== -1 && litCell !== idx);

    if (phase === 'intro' || phase === 'finale') {
      cw.style.opacity = '1';
      lbl.classList.remove('unlit');
      spr.setAttribute('stroke-dashoffset', '990');
      sty.style.opacity = '0';
      animateLiveWidget(cell, 1.0, tSec);
    } else if (idx < activeBeatIdx) {
      cw.style.opacity = '1';
      lbl.classList.remove('unlit');
      spr.setAttribute('stroke-dashoffset', '990');
      sty.style.opacity = '0';
      animateLiveWidget(cell, 1.0, tSec);
    } else if (idx === activeBeatIdx) {
      const spP = clamp01(activeLocalP / 0.34);
      const ignP = clamp01((activeLocalP - 0.26) / 0.14);
      const actP = clamp01((activeLocalP - 0.32) / 0.68);

      cw.style.opacity = ignP.toFixed(2);
      lbl.classList.toggle('unlit', ignP < 0.35);

      if (spP > 0.01 && spP < 0.99) {
        spr.setAttribute('stroke-dashoffset', (990 * (1 - spP)).toFixed(1));
        sty.style.opacity = '1';
        sty.style.left = `${lerp(36, 312, spP).toFixed(1)}px`;
        sty.style.top = `${(30 + Math.sin(spP * Math.PI * 2) * 24).toFixed(1)}px`;
        sty.style.transform = `rotate(${(-26 + Math.sin(spP * Math.PI) * 10).toFixed(1)}deg)`;
      } else {
        spr.setAttribute('stroke-dashoffset', '990');
        sty.style.opacity = '0';
      }
      animateLiveWidget(cell, actP, tSec);
    } else {
      cw.style.opacity = '0';
      lbl.classList.add('unlit');
      spr.setAttribute('stroke-dashoffset', '990');
      sty.style.opacity = '0';
    }
  });

  if (camPivotEl) {
    camPivotEl.style.transform = `rotateX(${pitchDeg.toFixed(2)}deg) rotateY(${yawDeg.toFixed(2)}deg) rotateZ(${rollDeg.toFixed(2)}deg) scale(${zoom.toFixed(4)})`;
  }
  worldEl.style.transform = `translate3d(${(-camX).toFixed(2)}px, ${(-camY).toFixed(2)}px, 0px)`;
  if (cabHeroTop) cabHeroTop.style.opacity = heroAlpha.toFixed(2);

  if (activeBeat) {
    metaTag.textContent = `${activeBeat.idxLabel} · ${activeBeat.tag}`;
    metaSub.textContent = activeBeat.sub || activeBeat.headline;
    metaSlug.textContent = activeBeat.repo || '';
  }
  metaHud.style.opacity = metaAlpha.toFixed(2);
  metaHud.style.visibility = metaAlpha < 0.02 ? 'hidden' : 'visible';
  finaleCta.style.opacity = finAlpha.toFixed(2);
  finaleCta.style.visibility = finAlpha < 0.02 ? 'hidden' : 'visible';

  if (capWrap && capPill) {
    let actC = null;
    for (let i = 0; i < CHUNKS.length; i++) {
      if (tSec >= CHUNKS[i].start && tSec <= CHUNKS[i].end) { actC = CHUNKS[i]; break; }
    }
    const capTxt = actC ? (actC.html || actC.plain || actC.text || '') : '';
    capPill.innerHTML = capTxt;
    capWrap.style.opacity = (actC && capTxt) ? '1' : '0';
  }
};

window.__seekTo(0);
</script>
</body>
</html>"""


def _build_cabinet_html(
    timed_scenes: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    target_info: Dict[str, Any],
    brand_text: str,
    total_duration: float,
    cta_keyword: str = "DESIGN",
    aspect_ratio: str = "9:16",
    voice_envelope: Optional[List[float]] = None,
    chunks: Optional[List[Dict[str, Any]]] = None,
) -> str:
    stage_w, stage_h, _ = resolve_aspect_dimensions(aspect_ratio)
    clean_brand = (brand_text or "falconspido.com").strip() or "falconspido.com"
    cab_data = _build_cabinet_data(
        timed_scenes=timed_scenes,
        target_info=target_info,
        media_items=media_items,
        brand_text=clean_brand,
        cta_keyword=cta_keyword,
    )
    replacements = {
        "__FONT_FACES_CSS__": _build_local_font_faces_css(),
        "__STAGE_W__": str(stage_w),
        "__STAGE_H__": str(stage_h),
        "__CAB_HEADLINE__": html_lib.escape(cab_data["cabHeadline"]),
        "__CAB_SUB__": f"modern design tower · <em style='color:#FDE047;font-style:normal;'>✻</em> {html_lib.escape(clean_brand)}"
        if cab_data["mode"] == "pack18"
        else html_lib.escape(cab_data["cabSub"]),
        "__CTA_TEXT__": html_lib.escape(cab_data["ctaText"]),
        "__CAB_DATA_JSON__": json.dumps(cab_data, ensure_ascii=False),
        "__CHUNKS_JSON__": json.dumps(chunks or [], ensure_ascii=False),
        "__VOICE_ENV_JSON__": json.dumps(voice_envelope or [], ensure_ascii=False),
        "__DURATION_JSON__": json.dumps(float(total_duration)),
    }
    out = _CABINET_HTML_TEMPLATE
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out


async def render_cabinet_3d_video(
    timed_scenes: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    mastered_audio_mp3: str,
    total_duration: float,
    output_mp4: str,
    target_info: Dict[str, Any],
    brand_text: str = "falconspido.com",
    work_dir: Path = Path("."),
    update_progress=None,
    cta_keyword: str = "DESIGN",
    aspect_ratio: str = "9:16",
    render_workers: int = 3,
    voice_envelope: Optional[List[float]] = None,
    chunks: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Renders the Illuminated 3D Architectural Tower MP4 via Playwright CDP -> FFmpeg."""
    import asyncio
    import base64 as _b64

    target_w, target_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    fps = 30
    total_frames = max(30, int(round(total_duration * fps)))
    n_workers = max(1, min(4, int(render_workers or 3)))

    html_str = _build_cabinet_html(
        timed_scenes=timed_scenes,
        media_items=media_items,
        target_info=target_info,
        brand_text=brand_text,
        total_duration=total_duration,
        cta_keyword=cta_keyword,
        aspect_ratio=clean_ar,
        voice_envelope=voice_envelope or [],
        chunks=chunks or [],
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    comp_html = work_dir / "cabinet_3d_composition.html"
    comp_html.write_text(html_str, encoding="utf-8")

    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(fps),
        "-i", "pipe:0",
        "-i", mastered_audio_mp3,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-x264-params", "aq-mode=3",
        "-threads", "0",
        "-crf", "13",
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-colorspace", "bt709",
        "-color_range", "tv",
        "-c:a", "aac",
        "-b:a", "320k",
        "-ar", "48000",
        "-t", f"{total_duration:.3f}",
        "-movflags", "+faststart",
        output_mp4,
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        **get_silent_subprocess_kwargs(),
    )

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                ],
            )
            workers = []
            for _ in range(n_workers):
                ctx = await browser.new_context(
                    viewport={"width": target_w, "height": target_h},
                    device_scale_factor=1,
                )
                pg = await ctx.new_page()
                await pg.goto(comp_html.resolve().as_uri(), wait_until="domcontentloaded")
                await pg.wait_for_timeout(120)
                cdp = await ctx.new_cdp_session(pg)
                workers.append((ctx, pg, cdp))

            async def _capture_one(worker, f_idx: int) -> bytes:
                _, pg, cdp = worker
                t_sec = f_idx / float(fps)
                await pg.evaluate(f"window.__seekTo({t_sec:.4f})")
                shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
                return _b64.b64decode(shot["data"])

            for base_idx in range(0, total_frames, n_workers):
                batch_indices = [base_idx + k for k in range(n_workers) if (base_idx + k) < total_frames]
                batch_bytes = await asyncio.gather(
                    *[_capture_one(workers[k], f_idx) for k, f_idx in enumerate(batch_indices)]
                )
                for jb in batch_bytes:
                    proc.stdin.write(jb)
                done = batch_indices[-1] + 1
                if update_progress and (done == 3 or done % 45 == 0):
                    pct = 74 + int((done / total_frames) * 20)
                    update_progress(min(94, pct), f"Architectural Tower ({done}/{total_frames} frames)...")

            for ctx, _, _ in workers:
                await ctx.close()
            await browser.close()

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed ({rc}): {stderr_out[-400:]}")
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        raise

    return output_mp4
