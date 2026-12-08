"""
OneTake Continuous Spatial Transit-Map Renderer (Continuous Camera Studio Engine)
Inspired directly by the 18-repo AI animation stack:
  - OneTake + GSAP: single continuous camera fly-through across a 3200x3200 illustrated city transit map
    with real cubic-bezier easing & velocity-driven directional motion blur during camera sweeps!
  - OpenScreen + Huashu-Motion + EffectCraft + Lemo-Opuscar: paired Station Plaquards & Hanging Metal Signs
    next to live interactive Mini-Widget screens (Code+Preview Editor, Format Pipeline Funnel, Film-Style Switcher,
    Architecture Orbital Diagram, Workflow Score Waveform, Live UI Zoom Window).
  - Taste Skill + Hallmark + Impeccable: crisp editorial typography, generous margins, warm cartographic palette
    (#F5F2EB street blocks, sage parks, river, colored subway rails, compass rose), top-left dot-matrix `next:` HUD,
    full-map zoom-out overview, and serif "6 modules. One map." finale card!
"""

import asyncio
import base64 as _b64
import html as html_lib
import json
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.async_api import async_playwright

from config import FFMPEG_PATH, get_silent_subprocess_kwargs
from pro_motion.motion_renderer import _build_local_font_faces_css
from pro_motion.visual_craft import LOTTIE_JS_PATH, build_lottie_procedural_vectors_json, resolve_aspect_dimensions


def _fit_phrase(text: str, limit: int = 68) -> str:
    """Trim cleanly on word boundaries without mid-word slices or dangling prepositions."""
    clean = " ".join(str(text or "").strip().split())
    if not clean:
        return ""
    was_cut = len(clean) > limit
    if was_cut:
        cut = clean[:limit].rsplit(" ", 1)[0].strip()
        clean = cut if len(cut) >= 12 else clean[:limit].strip()
    dangling = {"your", "my", "our", "their", "the", "a", "an", "to", "for", "of", "in", "on", "at", "by", "with", "from", "into", "and", "or", "&"}
    words = clean.split()
    while len(words) > 2 and words[-1].lower().strip(",.;:-") in dangling:
        words.pop()
    return " ".join(words).rstrip(" ,;-—:")


def _infer_repo_profile(
    target_info: Dict[str, Any],
    media_items: List[Dict[str, Any]],
    brand_text: str,
) -> Dict[str, Any]:
    """Derives domain-matched code lines, pipeline pills, live canvas modes, and labels from the target repo/site."""
    name = str(target_info.get("name") or "Project").strip()
    short_title = _fit_phrase(target_info.get("title") or name.split("/")[-1], 24) or "Project"
    desc = str(target_info.get("description") or "").lower()
    lang = str(target_info.get("language") or "TypeScript").strip() or "TypeScript"
    blob = f"{name.lower()} {short_title.lower()} {desc} {lang.lower()}"
    pkg = short_title.lower().replace(".js", "").replace(" ", "-")

    if any(k in blob for k in ("three", "webgl", "webgpu", "3d", "blender", "shader", "gltf", "babylon", "mesh", "graphics", "canvas")):
        return {
            "kind": "3d_engine",
            "codeHeader": f"{short_title} · WebGL scene",
            "codeBadge": "60 FPS",
            "codeLines": [
                f"import * as THREE from '{pkg or 'three'}';",
                "const renderer = new THREE.WebGLRenderer({ antialias: true });",
                "mesh.rotation.y += 0.02; renderer.render(scene, camera);",
            ],
            "codeMode": "webgl_cube",
            "tracksHeader": f"{short_title} · scene graph",
            "trackBadge": "WEBGL2",
            "tracks": [
                ("Geometry", "#F8FAFC"),
                ("PBR Lights", "#38BDF8"),
                ("WebGPU", "#4ADE80"),
            ],
            "funnelHeader": f"npm install {pkg or 'three'}",
            "funnelBadge": "LIVE 3D",
            "funnelPills": [
                ("MESH", "#3B82F6", "#FFFFFF"),
                ("SHADER", "#16A34A", "#FFFFFF"),
                ("LIGHT", "#F59E0B", "#111111"),
                ("CAMERA", "#EC4899", "#FFFFFF"),
            ],
            "funnelOutTop": "60 FPS",
            "funnelOutSub": "WebGL / GPU",
            "funnelLog": f"✔ Rendering {short_title} scene @ 60 fps",
            "viewportHeader": "Scene · Mesh · WebGPU",
            "viewportBadge": "WebGL2",
            "viewportKind": "webgl_torus",
            "viewportCmd": f"npm install {pkg or 'three'}",
            "galleryBadge": f"{lang.upper()} 3D",
            "galleryPresets": [
                ("✦ Showcase", "none"),
                ("wireframe", "contrast(1.35) grayscale(0.85) hue-rotate(155deg)"),
                ("PBR gold", "saturate(1.45) sepia(0.28) brightness(1.06)"),
                ("WebGPU", "saturate(1.35) hue-rotate(190deg) contrast(1.12)"),
            ],
            "zoneLabels": ("CORE API", "SCENE GRAPH", "CENTRAL HUB", "WEBGL DEMOS"),
            "legend": ("Core Engine", "Scene & Shaders", "3D Geometry", "Live Examples"),
        }

    if any(k in blob for k in ("cli", "terminal", "agent", "claude", "shell", "command", "git", "code", "mcp")):
        return {
            "kind": "cli_agent",
            "codeHeader": f"{short_title} · CLI runner",
            "codeBadge": "LIVE",
            "codeLines": [
                f"$ npx {pkg or 'claude'} \"fix auth & tests\"",
                "✓ Indexed repo AST · 42 files",
                "✓ Applied patch & committed diff",
            ],
            "codeMode": "terminal",
            "tracksHeader": f"{short_title} · agent loop",
            "trackBadge": "AGENT",
            "tracks": [
                ("Repo AST", "#F8FAFC"),
                ("Tool Calls", "#38BDF8"),
                ("Git Diff", "#4ADE80"),
            ],
            "funnelHeader": f"npx {pkg or 'agent'}",
            "funnelBadge": "AUTO GIT",
            "funnelPills": [
                ("PROMPT", "#3B82F6", "#FFFFFF"),
                ("CODEBASE", "#16A34A", "#FFFFFF"),
                ("TOOLS", "#F59E0B", "#111111"),
                ("TESTS", "#EC4899", "#FFFFFF"),
            ],
            "funnelOutTop": "PR",
            "funnelOutSub": "Diff Ready",
            "funnelLog": f"✔ {short_title} committed clean verified patch",
            "viewportHeader": "Repo · AST · Execution",
            "viewportBadge": lang.upper()[:10],
            "viewportKind": "orbital_grid",
            "viewportCmd": f"npx {pkg or 'claude'} --run",
            "galleryBadge": short_title.upper()[:12],
            "galleryPresets": [
                ("✦ Live UI", "none"),
                ("focus", "contrast(1.12) brightness(1.04)"),
                ("warm", "sepia(0.22) saturate(1.25)"),
                ("sharp", "contrast(1.22) saturate(1.15)"),
            ],
            "zoneLabels": ("CORE CLI", "AGENT LOOP", "CENTRAL HUB", "WORKFLOW"),
            "legend": ("CLI Entry", "Agent Flow", "AST & Tools", "Live Output"),
        }

    return {
        "kind": "web_app",
        "codeHeader": f"{short_title} · live build",
        "codeBadge": lang.upper()[:8],
        "codeLines": [
            f"import {{ Core }} from '{pkg or 'app'}';",
            "const app = Core.mount({ fast: true });",
            "await app.sync(); // Ready in <50ms",
        ],
        "codeMode": "terminal",
        "tracksHeader": f"{short_title} · stack",
        "trackBadge": "RUNTIME",
        "tracks": [
            ("Frontend", "#F8FAFC"),
            ("Pipeline", "#38BDF8"),
            ("Deploy", "#4ADE80"),
        ],
        "funnelHeader": f"{short_title} · flow",
        "funnelBadge": "PRODUCTION",
        "funnelPills": [
            ("SOURCE", "#3B82F6", "#FFFFFF"),
            ("BUILD", "#16A34A", "#FFFFFF"),
            ("CACHE", "#F59E0B", "#111111"),
            ("EDGE", "#EC4899", "#FFFFFF"),
        ],
        "funnelOutTop": "LIVE",
        "funnelOutSub": brand_text[:14],
        "funnelLog": f"✔ {short_title} verified live & synced",
        "viewportHeader": "Stack · Nodes · Live",
        "viewportBadge": "RUNNING",
        "viewportKind": "orbital_grid",
        "viewportCmd": f"npm run {pkg or 'start'}",
        "galleryBadge": "SHOWCASE",
        "galleryPresets": [
            ("✦ Live UI", "none"),
            ("contrast", "contrast(1.18) saturate(1.15)"),
            ("warm", "sepia(0.24) saturate(1.25)"),
            ("vivid", "saturate(1.45) contrast(1.08)"),
        ],
        "zoneLabels": ("CORE STACK", "ARCHITECTURE", "CENTRAL HUB", "PRODUCTION"),
        "legend": ("Hook & Setup", "Core Pipeline", "Live View", "Showcase"),
    }


def _build_map_stations(
    timed_scenes: List[Dict[str, Any]],
    target_info: Dict[str, Any],
    media_items: List[Dict[str, Any]],
    brand_text: str,
    cta_keyword: str,
    profile: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Maps any GitHub repo, website, or topic into 6 rich spatial map stations laid cleanly
    around the central park transit loop (matching the 4 colored subway lines: V-Red, M-Green, 3D-Blue, D-Gold).
    """
    profile = profile or _infer_repo_profile(target_info=target_info, media_items=media_items, brand_text=brand_text)
    name = str(target_info.get("name") or "Project").strip()
    short_title = _fit_phrase(target_info.get("title") or name.split("/")[-1], 26)
    desc = _fit_phrase(target_info.get("description") or "Built for speed and clean workflow.", 64)
    stars = str(target_info.get("total_stars") or target_info.get("stars") or "10k+ stars").strip()
    lang = str(target_info.get("language") or ("Web" if target_info.get("source_type") == "website" else "AI Core")).strip()
    handle = name if "/" in name else str(target_info.get("domain") or name)

    # Spatial coordinates on the 3200x3200 map around the central triangular park loop!
    # Stations sit well spaced (~750-950px apart) so mid-sweep travel creates dramatic camera pans + motion blur!
    coords = [
        {"x": 720,  "y": 640,  "line": "red",   "code": "V",  "sign": False, "widget": "code_preview"},
        {"x": 1560, "y": 540,  "line": "red",   "code": "V",  "sign": True,  "widget": "timeline_tracks"},
        {"x": 2160, "y": 1020, "line": "green", "code": "M",  "sign": False, "widget": "score_wave"},
        {"x": 2120, "y": 1920, "line": "green", "code": "M",  "sign": True,  "widget": "funnel_export"},
        {"x": 1240, "y": 2360, "line": "blue",  "code": "3D", "sign": False, "widget": "orbital_radar"},
        {"x": 700,  "y": 1560, "line": "gold",  "code": "D",  "sign": False, "widget": "style_switcher"},
    ]

    ordered_media = sorted(
        [m for m in (media_items or []) if isinstance(m, dict) and (m.get("data_uri") or m.get("focal_uri"))],
        key=lambda m: (
            0 if m.get("role") in ("moving_demo", "page_capture", "screenshot", "focal_zoom") else 1,
            -int(m.get("score") or 0),
        ),
    )
    clean_media_uris: List[str] = []
    seen_uris = set()
    for m in ordered_media[:6]:
        uri = str(m.get("data_uri") or m.get("focal_uri") or "")
        if uri and uri not in seen_uris:
            seen_uris.add(uri)
            clean_media_uris.append(uri)

    if profile["kind"] == "3d_engine":
        default_subs = [
            desc or "Lightweight 3D engine for the web",
            f"{lang} scene graph & PBR lighting",
            f"{stars} stars · smooth 60fps scenes",
            "Meshes, glTF models & custom shaders",
            "One install — zero manual boilerplate",
            f"Full guide live on {brand_text}",
        ]
    elif profile["kind"] == "cli_agent":
        default_subs = [
            desc or "Agentic terminal workflow engine",
            f"{lang} CLI with fast repo context",
            f"{stars} stars · instant terminal speed",
            "Reads codebase & commits clean diffs",
            "Live preview inside your command line",
            f"Full setup live on {brand_text}",
        ]
    else:
        default_subs = [
            desc or "Modern high-speed product workflow",
            f"{lang} architecture built for scale",
            f"{stars} traction · verified benchmarks",
            "Modular pipeline straight to live output",
            "Sharp interface with clean hierarchy",
            f"Full breakdown live on {brand_text}",
        ]

    defaults = [
        {"title": _fit_phrase(short_title, 22), "sub": default_subs[0], "next": _fit_phrase(short_title, 18)},
        {"title": "Core Engine", "sub": default_subs[1], "next": "Architecture"},
        {"title": _fit_phrase(stars, 20) if stars else "Live Traction", "sub": default_subs[2], "next": "Live Score"},
        {"title": "Live Examples", "sub": default_subs[3], "next": "Showcase"},
        {"title": "Quick Start", "sub": default_subs[4], "next": "Install"},
        {"title": f"Try {cta_keyword}", "sub": default_subs[5], "next": "Overview"},
    ]

    stations: List[Dict[str, Any]] = []
    scenes = list(timed_scenes or [])[:6]
    for i in range(6):
        c = coords[i]
        sc = scenes[i] if i < len(scenes) else {}
        df = defaults[i]
        title = _fit_phrase(sc.get("headline") or df["title"], 24)
        raw_sub = sc.get("sub_text") or df["sub"]
        sub = _fit_phrase(raw_sub, 68) or _fit_phrase(df["sub"], 68)
        widget_kind = c["widget"]
        sc_start = float(sc.get("start") if sc.get("start") is not None else round((i / 6.0) * 24.0, 3))
        sc_end = float(sc.get("end") if sc.get("end") is not None else round(((i + 1) / 6.0) * 24.0, 3))
        if sc_end <= sc_start:
            sc_end = sc_start + 3.0
        stations.append({
            "index": i,
            "x": c["x"],
            "y": c["y"],
            "line": c["line"],
            "code": c["code"],
            "sign": c["sign"],
            "repoLabel": handle[:30],
            "title": title,
            "sub": sub,
            "nextLabel": title,
            "widget": widget_kind,
            "start": round(sc_start, 3),
            "end": round(sc_end, 3),
            "mediaUri": clean_media_uris[i % len(clean_media_uris)] if clean_media_uris else "",
            "stat": str(sc.get("hero_stat") or stars or "10x").strip()[:16],
            "cmd": str(sc.get("input_text") or f"npx {short_title.lower().replace(' ', '-')[:18]}").strip()[:32],
        })
    return stations


_ONETAKE_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FalconSpido OneTake Transit Studio</title>
__LOTTIE_JS_TAG__
<style>
  __FONT_FACES_CSS__

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: __STAGE_W__px; height: __STAGE_H__px; overflow: hidden;
    background: #F4F1EA;
    font-family: 'StudioBody', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    -webkit-font-smoothing: antialiased;
  }

  .viewport {
    position: relative;
    width: __STAGE_W__px;
    height: __STAGE_H__px;
    overflow: hidden;
    background: #F4F1EA;
  }

  /* Continuous 3200x3200 Cartographic World Canvas */
  .world-canvas {
    position: absolute;
    left: 0; top: 0;
    width: 3200px;
    height: 3200px;
    transform-origin: 0 0;
    will-change: transform, filter;
  }

  .map-svg {
    position: absolute;
    left: -700px; top: -700px;
    width: 4600px;
    height: 4600px;
    display: block;
    overflow: visible;
  }

  /* Station Cluster Anchor (Vertical Portrait-First for 9:16 Shorts!) */
  .station-cluster {
    position: absolute;
    transform: translate(-50%, -50%);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 24px;
    z-index: 10;
    transition: opacity 0.2s ease;
  }
  .station-cluster.col {
    flex-direction: column;
    gap: 22px;
  }
  .track-beacon {
    position: absolute;
    width: 34px; height: 34px;
    margin: -17px 0 0 -17px;
    border-radius: 50%;
    background: #F59E0B;
    border: 5px solid #141312;
    box-shadow: 0 0 0 10px rgba(245, 158, 11, 0.28), 0 8px 20px rgba(0, 0, 0, 0.35);
    z-index: 9;
  }

  /* Plaquard Station Card (Clean off-white or dark obsidian, colored top edge trim) */
  .st-card {
    width: 470px;
    background: #FCFBF8;
    border: 2.5px solid #1C1B19;
    border-radius: 20px;
    padding: 22px 26px 24px;
    box-shadow: 0 20px 44px rgba(25, 23, 21, 0.18), 0 4px 0 rgba(28, 27, 25, 0.92);
    position: relative;
    overflow: hidden;
  }
  .st-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0; height: 7px;
    background: var(--line-col, #D62828);
  }
  /* Hanging Metro Metal Sign Variant (like f_01 / f_04 / f_06) */
  .st-sign-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .st-hang-bar {
    width: 380px; height: 8px; border-radius: 99px; background: #18181B; position: relative;
  }
  .st-hang-rods {
    width: 300px; height: 26px; display: flex; justify-content: space-between;
  }
  .st-hang-rods span { width: 7px; height: 100%; background: #18181B; }
  .st-card.sign-dark {
    background: linear-gradient(165deg, #1E1F24 0%, #101114 100%);
    color: #FFFFFF;
    border-color: #27272A;
    box-shadow: 0 22px 44px rgba(0, 0, 0, 0.34);
  }
  .st-card.sign-dark::before {
    top: auto; bottom: 0; height: 8px;
  }
  .st-repo-row {
    display: flex; align-items: center; gap: 11px; margin-bottom: 10px;
  }
  .st-badge {
    width: 32px; height: 32px; border-radius: 50%;
    background: var(--line-col, #D62828); color: #FFFFFF;
    font-size: 13px; font-weight: 900; display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
  }
  .st-repo-txt {
    font-family: Consolas, 'StudioBody', monospace;
    font-size: 16px; font-weight: 700; color: #57534E;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .sign-dark .st-repo-txt { color: #CBD5E1; }
  .st-title {
    font-family: 'StudioDisplay', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 40px; font-weight: 900; line-height: 1.06; letter-spacing: -0.02em;
    margin-bottom: 8px;
  }
  .st-sub {
    font-size: 21px; font-weight: 600; line-height: 1.28; color: #44403C;
  }
  .sign-dark .st-sub { color: #E2E8F0; }

  /* Dotted Leader Pin from Station Card to Transit Rail Hub */
  .st-leader-dot {
    width: 14px; height: 14px; border-radius: 50%; background: #18181B;
    position: absolute; right: -8px; top: 18px;
  }

  /* Interactive Mini-Widget Displays (macOS windows & 3D Studio Canvas) */
  .mini-win {
    width: 470px;
    background: #14161A;
    color: #F8FAFC;
    border: 2.5px solid #1C1B19;
    border-radius: 22px;
    box-shadow: 0 24px 48px rgba(15, 23, 42, 0.28);
    overflow: hidden;
  }
  .mini-win.light {
    background: #FFFFFF;
    color: #18181B;
  }
  .mini-win-hdr {
    height: 30px; padding: 0 12px; display: flex; align-items: center; justify-content: space-between;
    background: rgba(255,255,255,0.06); border-bottom: 1px solid rgba(255,255,255,0.09);
  }
  .mini-win.light .mini-win-hdr {
    background: #F5F2EB; border-bottom-color: rgba(28,27,25,0.12);
  }
  .dots { display: flex; gap: 6px; }
  .dots span { width: 9px; height: 9px; border-radius: 50%; }
  .mini-win-body {
    padding: 14px;
    min-height: 205px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 10px;
  }

  /* Split Code + Preview Widget */
  .code-split {
    display: grid; grid-template-columns: 1.05fr 1fr; gap: 10px; height: 188px;
  }
  .code-pane {
    background: #FAF8F3; border: 1px solid #E5E0D5; border-radius: 10px; padding: 9px;
    font-family: Consolas, monospace; font-size: 11px; line-height: 1.55; color: #334155;
  }
  .code-pane .kw { color: #C82333; font-weight: 800; }
  .preview-pane {
    background: #18181B; border-radius: 10px; padding: 10px; color: #FFF;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .rec-dot { width: 14px; height: 14px; border-radius: 50%; background: #DC2626; box-shadow: 0 0 10px #EF4444; }

  /* Timeline Tracks Widget */
  .tl-track {
    height: 26px; border-radius: 7px; background: #262930; display: flex; align-items: center;
    padding: 0 8px; gap: 8px; font-size: 10px; color: #94A3B8; font-family: monospace;
  }
  .tl-bar { height: 14px; border-radius: 4px; background: #F8FAFC; }

  /* Musical Score Waveform Widget */
  .score-staff {
    background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(52, 211, 153, 0.35);
    border-radius: 10px; padding: 10px; position: relative;
  }

  /* Funnel Converter Widget */
  .funnel-row {
    display: flex; align-items: center; justify-content: space-between; height: 175px;
  }
  .pill-col { display: flex; flex-direction: column; gap: 6px; }
  .fmt-pill {
    padding: 4px 10px; border-radius: 999px; font-size: 10px; font-weight: 900; color: #fff;
    text-align: center; box-shadow: 0 4px 10px rgba(0,0,0,0.28);
  }
  .mp4-out-box {
    width: 78px; height: 92px; border-radius: 12px; background: #DC2626; color: #FFF;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    font-weight: 900; font-size: 16px; box-shadow: 0 10px 24px rgba(220,38,38,0.45);
  }

  /* Film Look Switcher Widget (Lemo-Opuscar style) */
  .filter-pills-row {
    display: flex; gap: 6px; margin-top: 6px;
  }
  .filt-pill {
    flex: 1; text-align: center; padding: 5px 4px; border-radius: 999px; font-size: 10px; font-weight: 800;
    background: #27272A; color: #E4E4E7; border: 1px solid rgba(255,255,255,0.12);
  }
  .filt-pill.lit {
    background: #EAB308; color: #18181B; border-color: #FEF08A; box-shadow: 0 0 14px rgba(234, 179, 8, 0.65);
  }

  /* Compass Rose + Scale Legend on Map Corner */
  .map-legend {
    position: absolute; right: 110px; bottom: 110px; width: 310px;
    background: #FAF8F2; border: 3px solid #1C1B19; border-radius: 16px; padding: 14px 18px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.12); z-index: 8;
  }
  .leg-row { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 800; margin: 5px 0; color: #1C1B19; }
  .leg-line { width: 42px; height: 6px; border-radius: 99px; }

  /* Fixed Top-Left Dot-Matrix Terminal Pill HUD (matches f_00..f_09!) */
  .hud-terminal {
    position: absolute; top: 28px; left: 28px; z-index: 40;
    min-width: 390px; max-width: 520px;
    background: #141312;
    border: 1.5px solid #2C2A27;
    border-radius: 14px;
    padding: 12px 18px;
    box-shadow: 0 14px 30px rgba(0, 0, 0, 0.28);
    transition: opacity 0.25s ease;
  }
  .hud-term-top {
    display: flex; align-items: center; gap: 8px; font-family: Consolas, monospace;
    font-size: 13px; color: #D6D3CD; margin-bottom: 4px;
  }
  .hud-term-dot { width: 9px; height: 9px; border-radius: 50%; background: #F59E0B; box-shadow: 0 0 8px #F59E0B; }
  .hud-term-next {
    font-family: Consolas, monospace; font-size: 23px; font-weight: 900; letter-spacing: 0.4px;
    color: #FBBF24; text-shadow: 0 0 12px rgba(251, 191, 36, 0.35);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }

  .hud-lottie-badge {
    position: absolute; top: 38px; right: 28px; width: 72px; height: 72px; z-index: 40; pointer-events: none;
  }
  .shorts-cap-wrap {
    position: absolute; bottom: 72px; left: 40px; right: 40px; z-index: 60;
    display: flex; justify-content: center; pointer-events: none;
  }
  .shorts-cap-pill {
    background: rgba(20, 19, 18, 0.90); color: #FAF6EE;
    border: 2px solid rgba(255, 255, 255, 0.16);
    border-radius: 18px; padding: 14px 24px;
    font-size: 31px; font-weight: 900; line-height: 1.22; text-align: center;
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.34);
  }
  .shorts-cap-pill .hl-yellow { color: #FBBF24; font-style: italic; }

  /* Finale Editorial Summary Card Overlay (sits above bottom captions during CTA speech!) */
  .finale-overlay {
    position: absolute; inset: 0; z-index: 50;
    background: rgba(244, 241, 234, 0.46);
    backdrop-filter: blur(5px);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 36px 44px 160px;
    opacity: 0; pointer-events: none;
  }
  .finale-card {
    width: 100%; max-width: 960px;
    background: #FFFFFF;
    border: 3px solid #1C1B19;
    border-radius: 26px;
    box-shadow: 0 28px 64px rgba(25, 23, 21, 0.24);
    overflow: hidden;
  }
  .finale-color-bar {
    height: 11px; display: grid; grid-template-columns: repeat(4, 1fr);
  }
  .finale-body {
    padding: 40px 44px 36px;
  }
  .finale-title {
    text-align: center;
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 62px; font-weight: 700; color: #18181B; letter-spacing: -0.025em;
    padding-bottom: 22px; margin-bottom: 26px;
    border-bottom: 2px solid rgba(28, 27, 25, 0.16);
  }
  .finale-title em { font-style: italic; font-weight: 400; color: #3F3A34; }
  .finale-cols {
    display: grid; grid-template-columns: 1fr 1fr; gap: 22px 38px;
  }
  .fin-item {
    display: flex; align-items: flex-start; gap: 12px;
  }
  .fin-dot {
    width: 14px; height: 14px; border-radius: 50%; margin-top: 6px; flex-shrink: 0;
  }
  .fin-name { font-size: 22px; font-weight: 900; color: #18181B; line-height: 1.15; }
  .fin-sub { font-size: 16px; font-weight: 600; color: #57534E; margin-top: 3px; }
  .finale-cta-pill {
    margin-top: 24px;
    display: inline-flex; align-items: center; gap: 10px;
    background: #141312; color: #FFFFFF;
    border: 2px solid #2C2A27; border-radius: 999px;
    padding: 13px 26px; font-size: 20px; font-weight: 900;
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.28);
  }
</style>
</head>
<body>
<div class="viewport" id="vp">
  <div class="world-canvas" id="world">
    <!-- High-DPI Cartographic City & 4-Line Transit SVG Map (Full Overbleed -700..3900) -->
    <svg class="map-svg" viewBox="-700 -700 4600 4600" xmlns="http://www.w3.org/2000/svg">
      <rect x="-700" y="-700" width="4600" height="4600" fill="#F4F1EA"/>
      <!-- Street Grid Blocks -->
      <defs>
        <pattern id="cityBlocks" width="160" height="160" patternUnits="userSpaceOnUse">
          <rect x="8" y="8" width="144" height="144" rx="10" fill="#EDE9DF" stroke="#E2DDD1" stroke-width="2"/>
        </pattern>
      </defs>
      <rect x="-700" y="-700" width="4600" height="4600" fill="url(#cityBlocks)"/>

      <!-- Sage Green Parks (West Park, Central Triangle Park, East Riverside Park) -->
      <path d="M 1050 820 L 2180 1480 L 1050 2260 Z" fill="#BCE3B9" stroke="#F4F1EA" stroke-width="18"/>
      <ellipse cx="480" cy="680" rx="340" ry="420" fill="#C4E6C1" opacity="0.88"/>
      <ellipse cx="2680" cy="1400" rx="280" ry="520" fill="#C4E6C1" opacity="0.85"/>
      <!-- Subtle Tree Canopy Circles -->
      <g fill="#7BBF77" opacity="0.38">
        <circle cx="1320" cy="1340" r="24"/><circle cx="1460" cy="1480" r="32"/><circle cx="1640" cy="1580" r="26"/>
        <circle cx="1280" cy="1760" r="30"/><circle cx="1490" cy="1890" r="22"/><circle cx="1820" cy="1540" r="28"/>
        <circle cx="440" cy="620" r="26"/><circle cx="540" cy="760" r="22"/><circle cx="2640" cy="1280" r="28"/>
      </g>

      <!-- Winding Blue River along East & South Margin -->
      <path d="M 2720 -40 C 2660 560, 2940 1120, 2860 1760 C 2790 2320, 2380 2780, 1780 3260"
            fill="none" stroke="#B6D3EC" stroke-width="170" stroke-linecap="round"/>

      <!-- Map Sector Typography Watermarks -->
      <text x="580" y="960" font-size="38" font-weight="800" letter-spacing="14" fill="#9A958A" opacity="0.65">__ZONE_0__</text>
      <text x="1960" y="640" font-size="36" font-weight="800" letter-spacing="12" fill="#9A958A" opacity="0.65">__ZONE_1__</text>
      <text x="1350" y="1590" font-size="34" font-weight="800" letter-spacing="12" fill="#5E875B" opacity="0.60">__ZONE_2__</text>
      <text x="2060" y="2320" font-size="36" font-weight="800" letter-spacing="12" fill="#9A958A" opacity="0.65">__ZONE_3__</text>

      <!-- 4 Colored Transit Lines Forming the Loop -->
      <!-- Blue Line (Vertical West Spine) -->
      <path d="M 960 220 L 960 2860" fill="none" stroke="#1D5FD6" stroke-width="26" stroke-linecap="round"/>
      <!-- Gold Line (Parallel Left Companion) -->
      <path d="M 918 220 L 918 2860" fill="none" stroke="#E0A100" stroke-width="24" stroke-linecap="round"/>
      <!-- Red Line (North-East Diagonal Loop matched to stations) -->
      <path d="M 720 640 L 1560 540 L 2160 1020 Q 2260 1480 2120 1920 L 1240 2360 L 700 1560 Z"
            fill="none" stroke="#D62828" stroke-width="24" stroke-linejoin="round"/>
      <!-- Green Line (Inner Accent Companion) -->
      <path d="M 990 790 L 2040 1480 L 990 2280"
            fill="none" stroke="#15803D" stroke-width="22" stroke-linejoin="round"/>

      <!-- Dashed Station Leader Pins + Hub Circles -->
      <g stroke="#1C1B19" stroke-width="5" stroke-dasharray="10 8" opacity="0.72">
        <line x1="720" y1="640" x2="918" y2="640"/>
        <line x1="1560" y1="540" x2="1560" y2="540"/>
        <line x1="2160" y1="1020" x2="2160" y2="1020"/>
        <line x1="2120" y1="1920" x2="2120" y2="1920"/>
        <line x1="1240" y1="2360" x2="1240" y2="2360"/>
        <line x1="700" y1="1560" x2="918" y2="1560"/>
      </g>
      <g stroke="#1C1B19" stroke-width="6" fill="#FFFFFF">
        <circle cx="918" cy="640" r="24"/>
        <circle cx="1560" cy="540" r="24"/>
        <circle cx="2160" cy="1020" r="24"/>
        <circle cx="2120" cy="1920" r="24"/>
        <circle cx="1240" cy="2360" r="24"/>
        <circle cx="918" cy="1560" r="24"/>
      </g>

      <!-- Compass Rose Top-Right (inside full-map 9:16 overview bounds) -->
      <g transform="translate(2340, 350)">
        <circle cx="0" cy="0" r="90" fill="#FAF8F2" stroke="#1C1B19" stroke-width="5"/>
        <polygon points="0,-68 18,-18 68,0 18,18 0,68 -18,18 -68,0 -18,-18" fill="#1C1B19"/>
        <polygon points="0,-52 10,-10 52,0 10,10 0,52 -10,10 -52,0 -10,-10" fill="#F4F1EA"/>
        <text x="-10" y="-106" font-size="30" font-weight="900" fill="#1C1B19">N</text>
      </g>
    </svg>

    <!-- Map Legend Corner -->
    <div class="map-legend">
      <div class="leg-row"><span class="leg-line" style="background:#D62828;"></span><span>__LEG_0__</span></div>
      <div class="leg-row"><span class="leg-line" style="background:#15803D;"></span><span>__LEG_1__</span></div>
      <div class="leg-row"><span class="leg-line" style="background:#1D5FD6;"></span><span>__LEG_2__</span></div>
      <div class="leg-row"><span class="leg-line" style="background:#E0A100;"></span><span>__LEG_3__</span></div>
    </div>

    <!-- Station Clusters + Moving Track Beacon Injected Dynamically -->
    <div id="stations-root"></div>
    <div id="track-beacon" class="track-beacon"></div>
  </div>

  <!-- Fixed Top-Left Dot-Matrix Terminal Pill (matches reference video) -->
  <div class="hud-terminal" id="hud-term">
    <div class="hud-term-top"><span class="hud-term-dot"></span><span>__CLEAN_BRAND__ · onetake studio</span></div>
    <div class="hud-term-next" id="hud-next">next: Launching▌</div>
  </div>
  <div class="hud-lottie-badge" id="lottie-badge"></div>
  <div class="shorts-cap-wrap" id="shorts-cap-wrap"><div class="shorts-cap-pill" id="shorts-cap-pill"></div></div>

  <!-- Finale Full-Map Summary Index Modal -->
  <div class="finale-overlay" id="finale-ov">
    <div class="finale-card">
      <div class="finale-color-bar">
        <div style="background:#D62828;"></div>
        <div style="background:#15803D;"></div>
        <div style="background:#1D5FD6;"></div>
        <div style="background:#E0A100;"></div>
      </div>
      <div class="finale-body">
        <div class="finale-title">__NUM_STATIONS__ modules. <em>One map.</em></div>
        <div class="finale-cols" id="finale-cols"></div>
      </div>
    </div>
    <div class="finale-cta-pill">
      <span style="color:#4ADE80;">✔</span>
      <span>__CTA_TEXT__</span>
    </div>
  </div>
</div>

<script>
const STATIONS = __STATIONS_JSON__;
const FINALE_START = __FINALE_START_JSON__;
const PROFILE = __PROFILE_JSON__;
const MEDIA_URIS = __MEDIA_URIS_JSON__;
const CHUNKS = __CHUNKS_JSON__;
const STAGE_W = __STAGE_W__;
const STAGE_H = __STAGE_H__;
const TOTAL_DUR = __DURATION_JSON__;
const VOICE_ENV = __VOICE_ENV_JSON__;
const LOTTIE_VECTORS = __LOTTIE_VECTORS_JSON__;

const LINE_HEX = {
  red: '#D62828',
  green: '#15803D',
  blue: '#1D5FD6',
  gold: '#D99B00',
};

function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function buildMiniWidgetHtml(st) {
  if (st.widget === 'code_preview') {
    const cl = PROFILE.codeLines || [];
    const rightInner = PROFILE.codeMode === 'webgl_cube'
      ? `<canvas id="w0-cube" width="180" height="82" style="width:100%;height:78px;border-radius:6px;background:#090D16;"></canvas>
         <div id="w0-time" style="font-family:monospace;font-size:11px;color:#38BDF8;">WebGL2 ▶ 60 fps</div>`
      : `<div id="w0-time" style="font-family:monospace;font-size:12px;color:#FACC15;">00:01:06 ▶ live</div>
         <div id="w0-frames" style="height:34px;border-radius:6px;background:#27272A;display:flex;align-items:center;gap:5px;padding:0 7px;">
           <span style="flex:1;height:20px;border-radius:3px;background:#D62828;"></span>
           <span style="flex:1;height:20px;border-radius:3px;background:#3F3F46;"></span>
           <span style="flex:1;height:20px;border-radius:3px;background:#3F3F46;"></span>
         </div>`;
    return `
      <div class="mini-win light">
        <div class="mini-win-hdr">
          <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
          <span style="font-size:11px;font-family:monospace;color:#57534E;">${esc(PROFILE.codeHeader)}</span>
          <span style="font-size:10px;font-weight:900;color:#D62828;">${esc(PROFILE.codeBadge)}</span>
        </div>
        <div class="mini-win-body">
          <div class="code-split">
            <div class="code-pane">
              <div style="color:#64748B;">// ${esc(st.repoLabel)}</div>
              <div id="w0-typed" data-full="${esc(cl[0] || st.cmd)}">${esc(cl[0] || st.cmd)}▌</div>
              <div style="margin-top:4px;font-size:10px;color:#334155;">${esc(cl[1] || '')}</div>
              <div style="font-size:10px;color:#0F766E;font-weight:700;">${esc(cl[2] || '')}</div>
            </div>
            <div class="preview-pane">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <span style="font-size:13.5px;font-weight:900;line-height:1.15;">${esc(st.title)}</span>
                <span class="rec-dot" id="w0-orb"></span>
              </div>
              ${rightInner}
            </div>
          </div>
        </div>
      </div>`;
  }
  if (st.widget === 'timeline_tracks') {
    const tr = PROFILE.tracks || [['Core','#F8FAFC'],['Pipeline','#38BDF8'],['Render','#4ADE80']];
    return `
      <div class="mini-win">
        <div class="mini-win-hdr">
          <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
          <span style="font-size:11px;font-family:monospace;color:#94A3B8;" id="w1-tc">${esc(PROFILE.tracksHeader)}</span>
          <span style="font-size:10px;color:#FACC15;font-weight:900;">${esc(PROFILE.trackBadge)}</span>
        </div>
        <div class="mini-win-body" style="position:relative;">
          <div id="w1-card" style="height:72px;border-radius:12px;background:linear-gradient(135deg,#D96236,#1E293B);padding:12px;display:flex;align-items:flex-end;justify-content:space-between;box-shadow:0 16px 28px rgba(0,0,0,0.5);">
            <span style="font-weight:900;font-size:15px;">✦ ${esc(st.title)}</span>
            <span style="font-size:11px;background:rgba(0,0,0,0.6);padding:3px 9px;border-radius:99px;">▶ active</span>
          </div>
          <div style="position:relative;display:flex;flex-direction:column;gap:8px;">
            <div id="w1-scrubber" style="position:absolute;top:-4px;bottom:-4px;left:40%;width:2.5px;background:#FACC15;z-index:5;"></div>
            <div class="tl-track"><span>${esc(tr[0][0])}</span><div id="w1-b1" class="tl-bar" style="width:65%;background:${tr[0][1]};"></div></div>
            <div class="tl-track"><span>${esc(tr[1][0])}</span><div id="w1-b2" class="tl-bar" style="width:78%;background:${tr[1][1]};"></div></div>
            <div class="tl-track"><span>${esc(tr[2][0])}</span><div id="w1-b3" class="tl-bar" style="width:52%;background:${tr[2][1]};"></div></div>
          </div>
        </div>
      </div>`;
  }
  if (st.widget === 'score_wave') {
    return `
      <div class="mini-win">
        <div class="mini-win-hdr">
          <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
          <span style="font-size:11px;font-family:monospace;color:#86EFAC;">${esc(st.repoLabel)} · stats</span>
          <span style="font-size:10px;color:#4ADE80;font-weight:900;">LIVE</span>
        </div>
        <div class="mini-win-body" style="gap:8px;">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:4px 6px;">
            <svg viewBox="0 0 80 80" width="76" height="76">
              <circle cx="40" cy="40" r="32" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="8"/>
              <circle id="w2-ring" cx="40" cy="40" r="32" fill="none" stroke="#4ADE80" stroke-width="8" stroke-linecap="round" stroke-dasharray="201" stroke-dashoffset="30" transform="rotate(-90 40 40)"/>
              <text id="w2-pct" x="40" y="45" text-anchor="middle" fill="#FFFFFF" font-size="16" font-weight="900">94%</text>
            </svg>
            <div style="text-align:right;">
              <div style="font-size:10px;color:#86EFAC;font-weight:800;letter-spacing:1px;">GITHUB STARS / REACH</div>
              <div id="w2-stat" data-target="${esc(st.stat)}" style="font-size:28px;font-weight:900;color:#FACC15;">${esc(st.stat)}</div>
            </div>
          </div>
          <div class="score-staff">
            <svg viewBox="0 0 320 62" width="100%" height="58">
              <line x1="8" y1="14" x2="312" y2="14" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
              <line x1="8" y1="31" x2="312" y2="31" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
              <line x1="8" y1="48" x2="312" y2="48" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
              <path d="M 16 36 Q 65 10, 118 34 T 220 28 T 306 24" fill="none" stroke="#4ADE80" stroke-width="4" stroke-linecap="round"/>
              <circle id="w2-n1" cx="90" cy="34" r="7" fill="#FACC15"/>
              <circle id="w2-n2" cx="180" cy="28" r="7" fill="#38BDF8"/>
              <circle id="w2-n3" cx="270" cy="24" r="8" fill="#FFFFFF"/>
            </svg>
          </div>
        </div>
      </div>`;
  }
  if (st.widget === 'funnel_export') {
    const pills = (PROFILE.funnelPills || []).map(p => `<div class="fmt-pill" style="background:${p[1]};color:${p[2]};">${esc(p[0])}</div>`).join('');
    const previewShot = MEDIA_URIS[0] || st.mediaUri || '';
    const outBlock = previewShot
      ? `<div id="w3-out" style="width:162px;height:112px;border-radius:12px;overflow:hidden;border:2px solid #38BDF8;box-shadow:0 12px 24px rgba(0,0,0,0.45);position:relative;flex-shrink:0;">
           <img src="${previewShot}" style="width:100%;height:100%;object-fit:cover;transform-origin:center;transform:scale(1.06);"/>
           <span style="position:absolute;bottom:6px;right:6px;background:rgba(15,23,42,0.88);color:#4ADE80;font-size:9px;font-weight:900;padding:2px 6px;border-radius:6px;">${esc(PROFILE.funnelOutTop)}</span>
         </div>`
      : `<div class="mp4-out-box" id="w3-out"><span>${esc(PROFILE.funnelOutTop)}</span><span style="font-size:10px;opacity:0.9;">${esc(PROFILE.funnelOutSub)}</span></div>`;
    return `
      <div class="mini-win">
        <div class="mini-win-hdr">
          <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
          <span style="font-size:11px;font-family:monospace;color:#CBD5E1;">${esc(PROFILE.funnelHeader)}</span>
          <span style="font-size:10px;color:#4ADE80;font-weight:900;">${esc(PROFILE.funnelBadge)}</span>
        </div>
        <div class="mini-win-body">
          <div class="funnel-row" style="height:126px;">
            <div class="pill-col" id="w3-pills">${pills}</div>
            <div style="font-size:26px;color:#94A3B8;font-weight:900;">➔</div>
            ${outBlock}
          </div>
          <div id="w3-log" style="font-family:monospace;font-size:11px;color:#4ADE80;background:rgba(255,255,255,0.05);border-radius:8px;padding:7px 10px;">
            ${esc(PROFILE.funnelLog)}
          </div>
        </div>
      </div>`;
  }
  if (st.widget === 'orbital_radar') {
    const innerStage = PROFILE.viewportKind === 'webgl_torus'
      ? `<canvas id="w4-3d" width="340" height="138" style="width:100%;height:136px;display:block;border-radius:8px;background:radial-gradient(circle at 50% 42%,#1E293B,#090D16);"></canvas>`
      : `<svg viewBox="0 0 320 138" width="100%" height="136">
            <g stroke="rgba(148,163,184,0.22)" stroke-width="1">
              <line x1="20" y1="120" x2="300" y2="120"/><line x1="45" y1="102" x2="275" y2="102"/><line x1="72" y1="84" x2="248" y2="84"/>
              <line x1="60" y1="124" x2="128" y2="66"/><line x1="160" y1="124" x2="160" y2="66"/><line x1="260" y1="124" x2="192" y2="66"/>
            </g>
            <line x1="16" y1="102" x2="304" y2="102" stroke="#EF4444" stroke-width="1.5" opacity="0.65"/>
            <ellipse id="w4-r1" cx="160" cy="64" rx="88" ry="26" fill="none" stroke="#FACC15" stroke-width="2" opacity="0.72"/>
            <path d="M 142 104 L 148 36 L 172 36 L 178 104 Z" fill="#D96236" stroke="#FAF6EE" stroke-width="2"/>
            <rect x="145" y="54" width="30" height="12" fill="#FAF6EE"/>
            <rect x="143" y="78" width="34" height="12" fill="#FAF6EE"/>
            <circle id="w4-sat1" cx="235" cy="54" r="7" fill="#38BDF8"/>
            <circle id="w4-sat2" cx="95" cy="70" r="6" fill="#4ADE80"/>
            <g id="w4-eq"></g>
          </svg>`;
    return `
      <div class="mini-win">
        <div class="mini-win-hdr">
          <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
          <span style="font-size:11px;font-family:monospace;color:#93C5FD;">${esc(PROFILE.viewportHeader)}</span>
          <span id="w4-step-pill" style="font-size:10px;color:#38BDF8;font-weight:900;">${esc(PROFILE.viewportBadge)}</span>
        </div>
        <div class="mini-win-body" style="background:#1A1C20;padding:12px;">
          ${innerStage}
          <div style="background:#FAF8F3;color:#18181B;border-radius:99px;padding:6px 12px;display:flex;align-items:center;justify-content:space-between;font-size:11.5px;font-weight:800;">
            <span id="w4-prompt">${esc(PROFILE.viewportCmd || st.cmd)}</span>
            <span style="width:20px;height:20px;border-radius:50%;background:#DC2626;color:#fff;display:flex;align-items:center;justify-content:center;font-size:10px;">▶</span>
          </div>
        </div>
      </div>`;
  }
  const gp = PROFILE.galleryPresets || [['✦ Live','none'],['Mode 2','none'],['Mode 3','none'],['Mode 4','none']];
  const slidesHtml = MEDIA_URIS.length > 0
    ? MEDIA_URIS.slice(0, 4).map((u, idx) => `<img id="w5-img-${idx}" src="${u}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:${idx === 0 ? 1 : 0};transition:opacity .2s;"/>`).join('')
    : `<canvas id="w5-canvas" width="360" height="126" style="width:100%;height:100%;display:block;"></canvas>`;
  const pillsHtml = gp.map((g, idx) => `<div class="filt-pill${idx === 0 ? ' lit' : ''}">${esc(g[0])}</div>`).join('');
  return `
    <div class="mini-win">
      <div class="mini-win-hdr">
        <div class="dots"><span style="background:#EF4444;"></span><span style="background:#F59E0B;"></span><span style="background:#22C55E;"></span></div>
        <span style="font-size:11px;font-family:monospace;color:#E2E8F0;" id="w5-lbl">mode 01 / 04</span>
        <span style="font-size:10px;color:#FACC15;font-weight:900;">${esc(PROFILE.galleryBadge)}</span>
      </div>
      <div class="mini-win-body" style="position:relative;">
        <div id="w5-prev" style="height:126px;border-radius:10px;background:#0F172A;position:relative;overflow:hidden;border:1px solid rgba(255,255,255,0.12);">
          ${slidesHtml}
        </div>
        <div class="filter-pills-row" id="w5-pills" style="position:relative;">${pillsHtml}</div>
        <div id="w5-star" style="position:absolute;bottom:14px;left:36px;width:44px;height:44px;pointer-events:none;border:2.5px solid #FACC15;border-radius:50%;box-shadow:0 0 16px #FACC15;opacity:0.9;"></div>
        <div id="w5-cur" style="position:absolute;bottom:10px;left:48px;pointer-events:none;font-size:22px;filter:drop-shadow(0 0 8px #FACC15);">➤</div>
      </div>
    </div>`;
}

function draw3DW0Cube(canvas, tSec) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  const verts = [
    [-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
    [-1,-1, 1],[1,-1, 1],[1,1, 1],[-1,1, 1]
  ];
  const edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
  const ay = tSec * 1.45, ax = 0.45 + Math.sin(tSec * 0.9) * 0.25;
  const cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax);
  const pts = verts.map(([x, y, z]) => {
    const x1 = x * cy - z * sy;
    const z1 = x * sy + z * cy;
    const y2 = y * cx - z1 * sx;
    const z2 = y * sx + z1 * cx;
    const sc = 92 / (3.1 + z2);
    return [w / 2 + x1 * sc, h / 2 + y2 * sc];
  });
  ctx.lineWidth = 2.4;
  ctx.strokeStyle = '#38BDF8';
  ctx.shadowColor = '#38BDF8';
  ctx.shadowBlur = 10;
  ctx.beginPath();
  for (const [a, b] of edges) {
    ctx.moveTo(pts[a][0], pts[a][1]);
    ctx.lineTo(pts[b][0], pts[b][1]);
  }
  ctx.stroke();
  ctx.shadowBlur = 0;
  for (const p of pts) {
    ctx.fillStyle = '#FACC15';
    ctx.beginPath(); ctx.arc(p[0], p[1], 3, 0, Math.PI * 2); ctx.fill();
  }
}

function draw3DTorusViewport(canvas, tSec, voiceVal) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = 'rgba(148,163,184,0.22)';
  ctx.lineWidth = 1;
  for (let i = -4; i <= 4; i++) {
    ctx.beginPath();
    ctx.moveTo(w / 2 + i * 20, 74);
    ctx.lineTo(w / 2 + i * 44, 134);
    ctx.stroke();
  }
  for (let r = 0; r < 4; r++) {
    const y = 84 + r * 14;
    ctx.beginPath(); ctx.moveTo(24 + r * 8, y); ctx.lineTo(w - 24 - r * 8, y); ctx.stroke();
  }
  const ay = tSec * 1.25, ax = 0.55 + Math.sin(tSec * 0.8) * 0.22;
  const R = 1.35, rTube = 0.52;
  const uSteps = 18, vSteps = 10;
  const ringPts = [];
  const cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax);
  for (let iu = 0; iu < uSteps; iu++) {
    const u = (iu / uSteps) * Math.PI * 2;
    const row = [];
    for (let iv = 0; iv < vSteps; iv++) {
      const v = (iv / vSteps) * Math.PI * 2;
      const px = (R + rTube * Math.cos(v)) * Math.cos(u);
      const py = (R + rTube * Math.cos(v)) * Math.sin(u);
      const pz = rTube * Math.sin(v);
      const x1 = px * cy - pz * sy;
      const z1 = px * sy + pz * cy;
      const y2 = py * cx - z1 * sx;
      const z2 = py * sx + z1 * cx;
      const fov = 148 / (4.1 + z2);
      row.push([w / 2 + x1 * fov, 66 + y2 * fov, z2]);
    }
    ringPts.push(row);
  }
  for (let iu = 0; iu < uSteps; iu++) {
    for (let iv = 0; iv < vSteps; iv++) {
      const p0 = ringPts[iu][iv];
      const p1 = ringPts[(iu + 1) % uSteps][iv];
      const p2 = ringPts[iu][(iv + 1) % vSteps];
      ctx.strokeStyle = p0[2] < 0 ? '#38BDF8' : 'rgba(250,204,21,0.55)';
      ctx.lineWidth = p0[2] < 0 ? 1.8 : 1.0;
      ctx.beginPath(); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
    }
  }
  const lx1 = w / 2 + Math.cos(tSec * 2.2) * 112, ly1 = 62 + Math.sin(tSec * 2.2) * 26;
  const lx2 = w / 2 + Math.cos(-tSec * 1.8 + 1) * 95, ly2 = 62 + Math.sin(-tSec * 1.8 + 1) * 22;
  ctx.fillStyle = '#4ADE80'; ctx.beginPath(); ctx.arc(lx1, ly1, 4.5 + voiceVal * 2.5, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#F97316'; ctx.beginPath(); ctx.arc(lx2, ly2, 4.5 + voiceVal * 2.5, 0, Math.PI * 2); ctx.fill();
}

function updateLiveWidgets(tSec, pGlobal, voiceVal) {
  const w0typ = document.getElementById('w0-typed');
  const w0t = document.getElementById('w0-time');
  const w0o = document.getElementById('w0-orb');
  const w0f = document.getElementById('w0-frames');
  const w0cube = document.getElementById('w0-cube');
  if (w0typ) {
    const full = w0typ.getAttribute('data-full') || 'npx run';
    const nChars = Math.max(2, Math.round(full.length * Math.min(1, (tSec % 4.5) / 2.2)));
    const prefix = PROFILE.kind === '3d_engine' || PROFILE.kind === 'web_app' ? '' : '<span class="kw">$</span> ';
    w0typ.innerHTML = `${prefix}${esc(full.slice(0, nChars))}<span style="color:#D62828;">▌</span>`;
  }
  if (w0cube) draw3DW0Cube(w0cube, tSec);
  if (w0t) {
    const s = Math.floor(tSec) % 60;
    const f = Math.floor((tSec % 1) * 60);
    w0t.textContent = PROFILE.codeMode === 'webgl_cube'
      ? `WebGL2 ▶ 60 fps`
      : `00:${String(s).padStart(2,'0')}:${String(f).padStart(2,'0')} ▶ live`;
  }
  if (w0o) w0o.style.transform = `scale(${(0.88 + Math.abs(Math.sin(tSec * 5)) * 0.46).toFixed(2)})`;
  if (w0f && w0f.children.length === 3) {
    const act = Math.floor(tSec * 2.5) % 3;
    Array.from(w0f.children).forEach((ch, idx) => { ch.style.background = idx === act ? '#D62828' : '#3F3F46'; });
  }
  const w1c = document.getElementById('w1-card');
  const w1s = document.getElementById('w1-scrubber');
  const w1b1 = document.getElementById('w1-b1');
  const w1b2 = document.getElementById('w1-b2');
  if (w1c) w1c.style.transform = `translateY(${(Math.sin(tSec * 2.4) * -7).toFixed(1)}px) rotate(${(Math.cos(tSec * 1.8) * 2.5).toFixed(2)}deg)`;
  if (w1s) w1s.style.left = `${(22 + ((tSec * 18) % 68)).toFixed(1)}%`;
  if (w1b1) w1b1.style.width = `${(48 + 32 * (0.5 + 0.5 * Math.sin(tSec * 2.1))).toFixed(1)}%`;
  if (w1b2) w1b2.style.width = `${(55 + 35 * (0.5 + 0.5 * Math.cos(tSec * 1.7))).toFixed(1)}%`;
  const w2ring = document.getElementById('w2-ring');
  const w2pct = document.getElementById('w2-pct');
  const w2n1 = document.getElementById('w2-n1');
  const w2n2 = document.getElementById('w2-n2');
  const w2n3 = document.getElementById('w2-n3');
  const ringP = 0.78 + 0.20 * Math.abs(Math.sin(tSec * 0.9));
  if (w2ring) w2ring.setAttribute('stroke-dashoffset', (201 * (1 - ringP)).toFixed(1));
  if (w2pct) w2pct.textContent = `${Math.round(ringP * 100)}%`;
  if (w2n1) w2n1.setAttribute('cy', (30 + Math.sin(tSec * 6) * (7 + voiceVal * 12)).toFixed(1));
  if (w2n2) w2n2.setAttribute('cy', (28 + Math.cos(tSec * 6 + 1) * (7 + voiceVal * 12)).toFixed(1));
  if (w2n3) w2n3.setAttribute('cy', (24 + Math.sin(tSec * 6 + 2) * (7 + voiceVal * 12)).toFixed(1));
  const w3p = document.getElementById('w3-pills');
  const w3out = document.getElementById('w3-out');
  if (w3p) {
    Array.from(w3p.children).forEach((pill, i) => {
      const wave = Math.max(0, Math.sin(tSec * 3.0 - i * 0.6));
      pill.style.transform = `translateX(${(wave * 24).toFixed(1)}px) scale(${(1 - wave * 0.12).toFixed(2)})`;
    });
  }
  if (w3out) w3out.style.transform = `scale(${(0.97 + voiceVal * 0.08).toFixed(3)})`;
  const w4c = document.getElementById('w4-3d');
  if (w4c) draw3DTorusViewport(w4c, tSec, voiceVal);
  const s1 = document.getElementById('w4-sat1');
  const s2 = document.getElementById('w4-sat2');
  const eq = document.getElementById('w4-eq');
  if (s1) {
    s1.setAttribute('cx', (160 + Math.cos(tSec * 2.1) * 88).toFixed(1));
    s1.setAttribute('cy', (64 + Math.sin(tSec * 2.1) * 26).toFixed(1));
  }
  if (s2) {
    s2.setAttribute('cx', (160 + Math.cos(-tSec * 2.6 + 1) * 58).toFixed(1));
    s2.setAttribute('cy', (64 + Math.sin(-tSec * 2.6 + 1) * 24).toFixed(1));
  }
  if (eq) {
    let bars = '';
    for (let k = 0; k < 12; k++) {
      const h = 3 + (voiceVal * 16 + 4) * Math.abs(Math.sin(tSec * 9 + k * 0.65));
      bars += `<rect x="${20 + k * 23}" y="${132 - h}" width="10" height="${h.toFixed(1)}" rx="3" fill="${k % 2 ? '#38BDF8' : '#4ADE80'}"/>`;
    }
    eq.innerHTML = bars;
  }
  const w5pills = document.getElementById('w5-pills');
  const w5cur = document.getElementById('w5-cur');
  const w5star = document.getElementById('w5-star');
  const w5prev = document.getElementById('w5-prev');
  const w5lbl = document.getElementById('w5-lbl');
  const gp = PROFILE.galleryPresets || [['✦ Live','none'],['Mode 2','none'],['Mode 3','none'],['Mode 4','none']];
  const activeFilt = Math.floor(tSec * 0.85) % 4;
  if (w5pills) {
    Array.from(w5pills.children).forEach((pEl, idx) => pEl.classList.toggle('lit', idx === activeFilt));
  }
  if (MEDIA_URIS.length > 0) {
    const imgIdx = activeFilt % MEDIA_URIS.length;
    for (let k = 0; k < Math.min(4, MEDIA_URIS.length); k++) {
      const im = document.getElementById(`w5-img-${k}`);
      if (im) {
        im.style.opacity = k === imgIdx ? '1' : '0';
        im.style.filter = gp[activeFilt] ? gp[activeFilt][1] : 'none';
        const zoomP = 1.03 + 0.08 * Math.abs(Math.sin(tSec * 0.8 + k));
        const panX = Math.sin(tSec * 0.9 + k) * 6;
        im.style.transform = `scale(${zoomP.toFixed(3)}) translateX(${panX.toFixed(1)}px)`;
      }
    }
  } else if (w5prev) {
    w5prev.style.background = 'linear-gradient(135deg,#0F172A,#1E293B)';
  }
  const targetLeft = 36 + activeFilt * 102;
  if (w5cur) w5cur.style.left = `${targetLeft + 10}px`;
  if (w5star) {
    w5star.style.left = `${targetLeft - 4}px`;
    w5star.style.transform = `scale(${(0.85 + Math.abs(Math.sin(tSec * 6)) * 0.32).toFixed(2)})`;
  }
  if (w5lbl) w5lbl.textContent = `mode 0${activeFilt + 1} / 04 · ${gp[activeFilt] ? gp[activeFilt][0].replace('✦ ','') : ''}`;
}

// Mount Station Clusters
const stationsRoot = document.getElementById('stations-root');
STATIONS.forEach((st, idx) => {
  const lineCol = LINE_HEX[st.line] || '#D62828';
  const cardHtml = st.sign
    ? `<div class="st-sign-wrap">
         <div class="st-hang-bar"></div>
         <div class="st-hang-rods"><span></span><span></span></div>
         <div class="st-card sign-dark" style="--line-col:${lineCol};">
           <div class="st-repo-row"><div class="st-badge">${esc(st.code)}</div><div class="st-repo-txt">${esc(st.repoLabel)}</div></div>
           <div class="st-title">${esc(st.title)}</div>
           <div class="st-sub">${esc(st.sub)}</div>
         </div>
       </div>`
    : `<div class="st-card" style="--line-col:${lineCol};">
         <div class="st-repo-row"><div class="st-badge">${esc(st.code)}</div><div class="st-repo-txt">${esc(st.repoLabel)}</div></div>
         <div class="st-title">${esc(st.title)}</div>
         <div class="st-sub">${esc(st.sub)}</div>
       </div>`;

  const el = document.createElement('div');
  el.className = 'station-cluster' + (idx % 2 === 1 ? ' col' : '');
  el.style.left = st.x + 'px';
  el.style.top = st.y + 'px';
  const baseTilt = idx % 2 === 0 ? -1.8 : 1.5;
  el.style.transform = `translate(-50%, -50%) rotate(${baseTilt}deg)`;
  el.innerHTML = idx % 2 === 0 ? `${buildMiniWidgetHtml(st)}${cardHtml}` : `${buildMiniWidgetHtml(st)}${cardHtml}`;
  stationsRoot.appendChild(el);
});

// Mount Finale Columns
const finCols = document.getElementById('finale-cols');
STATIONS.forEach(st => {
  const col = LINE_HEX[st.line] || '#D62828';
  const item = document.createElement('div');
  item.className = 'fin-item';
  item.innerHTML = `
    <div class="fin-dot" style="background:${col};"></div>
    <div>
      <div class="fin-name">${esc(st.title)}</div>
      <div class="fin-sub">${esc(st.sub)}</div>
    </div>`;
  finCols.appendChild(item);
});

// Optional Lottie vector cue
let _lottieAnim = null;
try {
  const lEl = document.getElementById('lottie-badge');
  if (lEl && typeof lottie !== 'undefined' && LOTTIE_VECTORS && LOTTIE_VECTORS.spark_burst) {
    _lottieAnim = lottie.loadAnimation({
      container: lEl, renderer: 'svg', loop: true, autoplay: false, animationData: LOTTIE_VECTORS.spark_burst
    });
  }
} catch (_) {}

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function lerp(a, b, t) { return a + (b - a) * t; }
function easeInOutExpo(x) {
  return x === 0 ? 0 : x === 1 ? 1 : x < 0.5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2;
}
function easeInOutCubic(x) {
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

const worldEl = document.getElementById('world');
const beaconEl = document.getElementById('track-beacon');
const hudTerm = document.getElementById('hud-term');
const hudNext = document.getElementById('hud-next');
const finaleOv = document.getElementById('finale-ov');
const capWrap = document.getElementById('shorts-cap-wrap');
const capPill = document.getElementById('shorts-cap-pill');

// Deterministic Continuous Camera Track (6 Stations -> Full-Map Zoom-Out -> Finale Index Card)
window.__seekTo = function(tSec) {
  const p = clamp01(tSec / Math.max(1.0, TOTAL_DUR));
  const fIdx = Math.min(Math.max(0, Math.round(tSec * 30)), Math.max(0, VOICE_ENV.length - 1));
  const voiceVal = VOICE_ENV.length ? Number(VOICE_ENV[fIdx] || 0.35) : 0.4;
  updateLiveWidgets(tSec, p, voiceVal);
  if (_lottieAnim) {
    try { _lottieAnim.goToAndStop((tSec * 30) % 45, true); } catch (_) {}
  }

  const stationZoomBase = STAGE_H > STAGE_W * 1.4 ? (STAGE_W / 635) : (STAGE_W / 1020);
  let camX = 1600, camY = 1600, zoom = 1.0, rotDeg = 0, velBlur = 0;
  let beaconX = STATIONS[0].x, beaconY = STATIONS[0].y;
  let nextLabel = 'Overview';
  let finaleAlpha = 0, hudAlpha = 1, capAlpha = 1;

  const lastSt = STATIONS[STATIONS.length - 1];
  const hasRealTimings = Number(lastSt.end || 0) > 1.0;
  const tourEnd = Number(FINALE_START || 0) > 1.0 ? Number(FINALE_START) : (hasRealTimings ? Math.min(TOTAL_DUR - 1.8, Number(lastSt.end)) : (TOTAL_DUR * 0.80));
  const fullMapEnd = Math.min(TOTAL_DUR - 0.65, tourEnd + Math.max(0.55, (TOTAL_DUR - tourEnd) * 0.28));

  if (tSec < tourEnd) {
    let iA = STATIONS.length - 1;
    let segStart = 0, segEnd = tourEnd;
    if (hasRealTimings) {
      for (let k = 0; k < STATIONS.length; k++) {
        const sEnd = k === STATIONS.length - 1 ? tourEnd : Number(STATIONS[k].end);
        if (tSec <= sEnd || k === STATIONS.length - 1) {
          iA = k;
          segStart = k === 0 ? 0 : Number(STATIONS[k].start);
          segEnd = sEnd;
          break;
        }
      }
    } else {
      const segSpan = tourEnd / STATIONS.length;
      iA = Math.min(STATIONS.length - 1, Math.floor(tSec / Math.max(0.1, segSpan)));
      segStart = iA * segSpan;
      segEnd = (iA + 1) * segSpan;
    }

    const segDur = Math.max(0.6, segEnd - segStart);
    const localP = clamp01((tSec - segStart) / segDur);
    const transFrac = clamp01(Math.min(0.40, segDur * 0.24) / segDur);
    const holdFrac = 1.0 - transFrac;

    const sA = STATIONS[iA];
    const sB = iA + 1 < STATIONS.length ? STATIONS[iA + 1] : { x: 1460, y: 1460, nextLabel: 'Comment CTA' };
    nextLabel = sB.nextLabel || 'Overview';

    if (localP < holdFrac) {
      const drift = localP / Math.max(0.05, holdFrac);
      camX = sA.x + Math.sin(drift * Math.PI) * 14;
      camY = sA.y - 10 + drift * 18;
      zoom = stationZoomBase * (0.98 + drift * 0.06);
      rotDeg = (iA % 2 === 0 ? 1.5 : -1.5) + Math.sin(drift * Math.PI) * -1.2;
      velBlur = 0;
      beaconX = sA.x;
      beaconY = sA.y;
    } else {
      const tp = clamp01((localP - holdFrac) / Math.max(0.05, transFrac));
      const u = easeInOutExpo(tp);
      camX = lerp(sA.x, sB.x, u);
      camY = lerp(sA.y - 4, sB.y - 10, u);
      const bell = Math.sin(tp * Math.PI);
      zoom = stationZoomBase * (1.02 - bell * 0.34);
      rotDeg = bell * (iA % 2 === 0 ? 3.2 : -3.2);
      velBlur = bell * 4.8;
      beaconX = lerp(sA.x, sB.x, u);
      beaconY = lerp(sA.y, sB.y, u);
    }
  } else if (tSec < fullMapEnd) {
    const tp = clamp01((tSec - tourEnd) / Math.max(0.25, fullMapEnd - tourEnd));
    const moveU = easeInOutCubic(clamp01(tp / 0.80));
    const fullZoom = Math.min(STAGE_W / 2480, STAGE_H / 2680) * 0.96;
    camX = lerp(lastSt.x, 1440, moveU);
    camY = lerp(lastSt.y, 1440, moveU);
    zoom = lerp(stationZoomBase, fullZoom, moveU);
    rotDeg = 0;
    velBlur = tp < 0.65 ? Math.sin((tp / 0.65) * Math.PI) * 2.5 : 0;
    nextLabel = 'All Modules · Full Map';
    hudAlpha = 1 - tp * 0.85;
    capAlpha = 1;
    beaconX = lerp(lastSt.x, 1440, moveU);
    beaconY = lerp(lastSt.y, 1440, moveU);
  } else {
    const tp = clamp01((tSec - fullMapEnd) / Math.max(0.30, TOTAL_DUR - fullMapEnd));
    const fullZoom = Math.min(STAGE_W / 2480, STAGE_H / 2680) * 0.96;
    camX = 1440; camY = 1440; zoom = fullZoom;
    finaleAlpha = easeInOutCubic(clamp01(tp * 2.2));
    hudAlpha = 0;
    capAlpha = 1;
  }

  const tx = (STAGE_W / 2) - camX * zoom;
  const ty = (STAGE_H / 2) - camY * zoom;
  worldEl.style.transform = `translate(${tx.toFixed(2)}px, ${ty.toFixed(2)}px) scale(${zoom.toFixed(4)}) rotate(${rotDeg.toFixed(2)}deg)`;
  worldEl.style.filter = velBlur > 0.25 ? `blur(${velBlur.toFixed(2)}px)` : 'none';
  if (beaconEl) {
    beaconEl.style.left = beaconX.toFixed(1) + 'px';
    beaconEl.style.top = beaconY.toFixed(1) + 'px';
  }

  // Sync compact bottom Shorts caption pill cleanly
  if (capWrap && capPill) {
    let actC = null;
    for (let i = 0; i < CHUNKS.length; i++) {
      if (tSec >= CHUNKS[i].start && tSec <= CHUNKS[i].end) { actC = CHUNKS[i]; break; }
    }
    capPill.innerHTML = actC ? (actC.html || actC.plain || '') : (CHUNKS[0] ? (CHUNKS[0].plain || '') : '');
    capWrap.style.opacity = (actC && capAlpha > 0.1) ? capAlpha.toFixed(2) : '0';
  }

  hudTerm.style.opacity = hudAlpha.toFixed(2);
  hudNext.textContent = `next: ${nextLabel}▌`;
  finaleOv.style.opacity = finaleAlpha.toFixed(2);
};

window.__seekTo(0);
</script>
</body>
</html>"""


def _build_onetake_map_html(
    timed_scenes: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    target_info: Dict[str, Any],
    brand_text: str,
    total_duration: float,
    cta_keyword: str = "LINK",
    aspect_ratio: str = "9:16",
    voice_envelope: Optional[List[float]] = None,
    chunks: Optional[List[Dict[str, Any]]] = None,
) -> str:
    stage_w, stage_h, _ = resolve_aspect_dimensions(aspect_ratio)
    clean_brand = (brand_text or "falconspido.com").strip() or "falconspido.com"
    profile = _infer_repo_profile(target_info=target_info, media_items=media_items, brand_text=clean_brand)
    stations = _build_map_stations(
        timed_scenes=timed_scenes,
        target_info=target_info,
        media_items=media_items,
        brand_text=clean_brand,
        cta_keyword=cta_keyword,
        profile=profile,
    )
    uniq_media_uris: List[str] = []
    for s in stations:
        u = s.get("mediaUri")
        if u and u not in uniq_media_uris:
            uniq_media_uris.append(u)
    lottie_tag = f'<script src="{LOTTIE_JS_PATH.resolve().as_uri()}"></script>' if LOTTIE_JS_PATH.exists() else ""
    cta_txt = f"Comment {cta_keyword} · {clean_brand}"
    zl = profile["zoneLabels"]
    lg = profile["legend"]

    fin_start = float(timed_scenes[-1].get("finale_start") or 0.0) if timed_scenes else 0.0

    replacements = {
        "__LOTTIE_JS_TAG__": lottie_tag,
        "__LOTTIE_VECTORS_JSON__": build_lottie_procedural_vectors_json(),
        "__VOICE_ENV_JSON__": json.dumps(voice_envelope or [], ensure_ascii=False),
        "__CHUNKS_JSON__": json.dumps(chunks or [], ensure_ascii=False),
        "__FONT_FACES_CSS__": _build_local_font_faces_css(),
        "__STAGE_W__": str(stage_w),
        "__STAGE_H__": str(stage_h),
        "__CLEAN_BRAND__": html_lib.escape(clean_brand),
        "__NUM_STATIONS__": str(len(stations)),
        "__CTA_TEXT__": html_lib.escape(cta_txt),
        "__PROFILE_JSON__": json.dumps(profile, ensure_ascii=False),
        "__MEDIA_URIS_JSON__": json.dumps(uniq_media_uris[:4], ensure_ascii=False),
        "__ZONE_0__": html_lib.escape(zl[0]),
        "__ZONE_1__": html_lib.escape(zl[1]),
        "__ZONE_2__": html_lib.escape(zl[2]),
        "__ZONE_3__": html_lib.escape(zl[3]),
        "__LEG_0__": html_lib.escape(lg[0]),
        "__LEG_1__": html_lib.escape(lg[1]),
        "__LEG_2__": html_lib.escape(lg[2]),
        "__LEG_3__": html_lib.escape(lg[3]),
        "__STATIONS_JSON__": json.dumps(stations, ensure_ascii=False),
        "__FINALE_START_JSON__": json.dumps(fin_start),
        "__DURATION_JSON__": json.dumps(float(total_duration)),
    }
    out = _ONETAKE_HTML_TEMPLATE
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out


async def render_onetake_map_video(
    timed_scenes: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    mastered_audio_mp3: str,
    total_duration: float,
    output_mp4: str,
    target_info: Dict[str, Any],
    brand_text: str = "falconspido.com",
    work_dir: Path = Path("."),
    update_progress=None,
    cta_keyword: str = "LINK",
    aspect_ratio: str = "9:16",
    render_workers: int = 3,
    voice_envelope: Optional[List[float]] = None,
    chunks: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Renders continuous OneTake Transit-Map Shorts (9:16 default) video via Playwright CDP -> FFmpeg."""
    target_w, target_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    fps = 30
    total_frames = max(30, int(round(total_duration * fps)))
    n_workers = max(1, min(4, int(render_workers or 3)))

    html_str = _build_onetake_map_html(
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
    comp_html = work_dir / "onetake_map_composition.html"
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
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--allow-file-access-from-files",
                ],
            )
            ctx = await browser.new_context(viewport={"width": target_w, "height": target_h}, device_scale_factor=1)

            async def _open_worker():
                pg = await ctx.new_page()
                await pg.goto(comp_html.as_uri(), wait_until="domcontentloaded")
                await pg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                cdp_sess = await ctx.new_cdp_session(pg)
                return pg, cdp_sess

            workers = await asyncio.gather(*[_open_worker() for _ in range(n_workers)])

            async def _capture_one(wt, f_idx: int) -> bytes:
                pg, cdp_sess = wt
                await pg.evaluate("(t) => window.__seekTo(t)", f_idx / float(fps))
                shot = await cdp_sess.send("Page.captureScreenshot", {"format": "jpeg", "quality": 96})
                return _b64.b64decode(shot["data"])

            for base_idx in range(0, total_frames, n_workers):
                batch_indices = [base_idx + k for k in range(n_workers) if (base_idx + k) < total_frames]
                batch_bytes = await asyncio.gather(*[_capture_one(workers[k], fi) for k, fi in enumerate(batch_indices)])
                for jpg in batch_bytes:
                    proc.stdin.write(jpg)
                if update_progress and (base_idx == 0 or (base_idx // n_workers) % 15 == 0):
                    pct = min(94, 74 + int((base_idx / total_frames) * 20))
                    update_progress(pct, f"OneTake Transit Map ({min(total_frames, base_idx + len(batch_indices))}/{total_frames} frames)...")

            await ctx.close()
            await browser.close()

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed (rc={rc}): {stderr_out[-400:]}")
    finally:
        if proc.poll() is None:
            proc.kill()

    return output_mp4
