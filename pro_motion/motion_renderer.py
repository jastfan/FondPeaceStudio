"""
Claude Paper Editorial + HyperFrames + Video-Shotcraft + Takram + Lemo-Opuscar Engine (Phase 5).
Brings genuine physical-world motion graphics & Claude Warm Cream Paper aesthetics to 1080x1920:
  - Light Warm Paper Themes by default ('editorial' Claude Cream, 'stickman' Whiteboard Paper, 'carousel3d' Ivory Gallery)
    plus 'cyber' Dark Neon Bento when dark mode is explicitly desired.
  - Brand-new non-repetitive Visual Scene Engines:
      * ink_underline_opener      (Ink Press marker highlight wipe + crimson brush underline + flying sticky notes)
      * whiteboard_desk_story     (Animated stickman straining at wobbly stack -> happy studio desk + lightbulb)
      * cuboid_turn_3d            (True 4-face CSS 3D rotating prism turning orthogonally in sunlit 3D space)
      * takram_radial_infographic (Concentric SVG radial gauges + circled hero metric + NYC-Paris style route arc)
      * deck_deal_grid            (Card deck fan deal + rubber ink stamp impact)
    Plus: code_diff_studio, ai_chat_demo, comic_story_panels (Dual Actors), apple_money_impact,
          carousel_stage_3d, exploded_3d_stack, node_architecture_flow, animated_chart_race,
          media_tour_zoom (Magnifying Loupe + Split Wipe), workflow_terminal, hook_hero, cta_closer.
"""

import asyncio
import base64 as _b64
import html as html_lib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.async_api import async_playwright

from config import FFMPEG_PATH, get_silent_subprocess_kwargs
from pro_motion.character_engine import get_character_renderer_js

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
PROPS_DIR = ASSETS_DIR / "props"
ANIMATE_CSS_PATH = ASSETS_DIR / "animate.min.css"


def _build_local_font_faces_css() -> str:
    """Builds file:/// @font-face rules for bundled high-craft OFL fonts."""
    font_specs = [
        ("StudioDisplay", "ArchivoBlack.ttf", "800", "normal"),
        ("StudioPoster", "Anton.ttf", "400", "normal"),
        ("StudioHand", "Caveat.ttf", "700", "normal"),
        ("StudioBody", "Nunito.ttf", "700", "normal"),
    ]
    rules: List[str] = []
    for fam, fname, wt, st in font_specs:
        fpath = FONTS_DIR / fname
        if fpath.exists():
            rules.append(
                f"@font-face {{ font-family: '{fam}'; src: url('{fpath.resolve().as_uri()}') format('truetype'); "
                f"font-weight: {wt}; font-style: {st}; font-display: swap; }}"
            )
    return "\n  ".join(rules)


def _get_prop_uris() -> Dict[str, str]:
    """Resolves local crayon/sketch PNG prop URIs if bundled cleanly."""
    mapping = {
        "bulb": "idea-bulb-crayon.png",
        "clapper": "clapper-crayon.png",
        "oss": "open-source-crayon.png",
        "camera": "camera-handdrawn.png",
        "script": "script-page-crayon.png",
    }
    out: Dict[str, str] = {}
    for k, fname in mapping.items():
        fpath = PROPS_DIR / fname
        out[k] = fpath.resolve().as_uri() if fpath.exists() else ""
    return out


def _compute_scene_timings(
    scenes: List[Dict[str, Any]],
    total_duration: float,
) -> Tuple[List[Dict[str, Any]], List[Tuple[float, str]]]:
    """
    Distributes total audio duration across storyboard scenes smoothly
    and emits Huashu ElevenLabs / Lemo-Opuscar matched SFX events.
    """
    n = max(1, len(scenes))
    weights: List[float] = []
    for i, sc in enumerate(scenes):
        stype = sc.get("type", "")
        if i == 0 or stype in ("hook_hero", "ink_underline_opener"):
            weights.append(0.96)
        elif stype == "cta_closer":
            weights.append(0.92)
        elif stype in (
            "whiteboard_desk_story", "cuboid_turn_3d", "takram_radial_infographic",
            "carousel_stage_3d", "node_architecture_flow", "media_tour_zoom",
            "media_showcase", "comic_story_panels", "code_diff_studio"
        ):
            weights.append(1.16)
        elif stype in (
            "deck_deal_grid", "exploded_3d_stack", "animated_chart_race",
            "apple_money_impact", "ai_chat_demo"
        ):
            weights.append(1.10)
        else:
            weights.append(1.0)

    w_sum = sum(weights) or 1.0
    timed: List[Dict[str, Any]] = []
    sfx_events: List[Tuple[float, str]] = []
    cur = 0.0

    for idx, (sc, wt) in enumerate(zip(scenes, weights)):
        dur = total_duration * (wt / w_sum)
        if idx == n - 1:
            dur = max(0.8, total_duration - cur)
        start = cur
        end = start + dur
        entry = dict(sc)
        entry["start"] = round(start, 4)
        entry["duration"] = round(dur, 4)
        entry["end"] = round(end, 4)
        entry["index"] = idx
        timed.append(entry)

        stype = sc.get("type", "")
        is_biz = sc.get("topic_kind") == "business"
        if stype == "ink_underline_opener":
            sfx_events.append((start + 0.02, "swipe"))
            sfx_events.append((start + dur * 0.34, "pop"))
            sfx_events.append((start + dur * 0.64, "clack"))
        elif stype == "whiteboard_desk_story":
            sfx_events.append((start + 0.02, "thud"))
            sfx_events.append((start + dur * 0.46, "swipe"))
            sfx_events.append((start + dur * 0.62, "sparkle"))
        elif stype == "cuboid_turn_3d":
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + dur * 0.33, "flip"))
            sfx_events.append((start + dur * 0.66, "flip"))
            sfx_events.append((start + dur * 0.78, "chime"))
        elif stype == "takram_radial_infographic":
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + dur * 0.35, "coin" if is_biz else "chime"))
            sfx_events.append((start + dur * 0.66, "pop"))
        elif stype == "deck_deal_grid":
            sfx_events.append((start + 0.03, "swipe"))
            sfx_events.append((start + dur * 0.25, "snap"))
            sfx_events.append((start + dur * 0.50, "snap"))
            sfx_events.append((start + dur * 0.70, "stamp"))
        elif idx == 0 or stype == "hook_hero":
            sfx_events.append((start + 0.02, "thud"))
            sfx_events.append((start + dur * 0.36, "toggle"))
            sfx_events.append((start + dur * 0.68, "pop"))
        elif stype == "node_architecture_flow":
            sfx_events.append((start + 0.03, "whoosh"))
            nodes = sc.get("nodes") or sc.get("items") or [1, 2, 3]
            gap = min(0.85, max(0.45, (dur - 0.6) / max(1, len(nodes))))
            for k in range(len(nodes)):
                sfx_events.append((start + 0.24 + k * gap, "clack" if k == 0 else "pop"))
            sfx_events.append((max(start + 0.4, end - 0.32), "sparkle"))
        elif stype == "code_diff_studio":
            sfx_events.append((start + 0.03, "swipe"))
            sfx_events.append((start + 0.28, "keystroke"))
            sfx_events.append((start + dur * 0.56, "chime"))
        elif stype == "ai_chat_demo":
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + 0.24, "ai_process"))
            sfx_events.append((start + dur * 0.54, "reveal"))
            sfx_events.append((start + dur * 0.78, "pop"))
        elif stype == "comic_story_panels":
            sfx_events.append((start + 0.03, "stamp"))
            sfx_events.append((start + dur * 0.36, "snap"))
            sfx_events.append((start + dur * 0.68, "chime"))
        elif stype == "apple_money_impact":
            sfx_events.append((start + 0.03, "thud"))
            sfx_events.append((start + dur * 0.32, "coin"))
            sfx_events.append((start + dur * 0.58, "chime"))
            sfx_events.append((max(start + 0.4, end - 0.32), "sparkle"))
        elif stype == "exploded_3d_stack":
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + 0.32, "flip"))
            sfx_events.append((start + dur * 0.58, "click"))
            if end + 0.4 < total_duration:
                sfx_events.append((max(start + 0.3, end - 0.36), "riser"))
        elif stype == "carousel_stage_3d":
            sfx_events.append((start + 0.03, "swipe"))
            sfx_events.append((start + dur * 0.34, "flip"))
            sfx_events.append((start + dur * 0.67, "snap"))
            sfx_events.append((start + dur * 0.74, "sparkle"))
        elif stype == "animated_chart_race":
            sfx_events.append((start + 0.03, "thud"))
            sfx_events.append((start + dur * 0.28, "coin" if is_biz else "click"))
            sfx_events.append((start + dur * 0.62, "coin" if is_biz else "chime"))
            sfx_events.append((max(start + 0.4, end - 0.35), "sparkle"))
        elif stype in ("media_tour_zoom", "media_showcase"):
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + dur * 0.35, "tap"))
            sfx_events.append((start + dur * 0.70, "click"))
        elif stype == "workflow_terminal":
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + 0.24, "keystroke"))
            if dur > 1.8:
                sfx_events.append((start + dur * 0.45, "enter"))
                sfx_events.append((start + dur * 0.76, "chime"))
        elif stype == "cta_closer":
            sfx_events.append((start + 0.03, "stamp"))
            sfx_events.append((start + 0.28, "sparkle"))
        else:
            sfx_events.append((start + 0.03, "whoosh"))
            sfx_events.append((start + 0.35, "pop"))

        cur = end

    return timed, sfx_events


def _resolve_mascot_style(theme: str, mascot_mode: str) -> Tuple[str, bool]:
    """Resolves mascot actor style ('sketch'|'zeke'|'pixel'|'bot'|'classic') and enabled state."""
    m = (mascot_mode or "auto").strip().lower()
    if m in ("none", "off"):
        return "sketch", False
    if m in ("sketch", "zeke", "pixel", "bot", "classic"):
        return m, True
    if theme in ("stickman", "printfilm"):
        return "sketch", True
    if theme == "cyber":
        return "bot", True
    if theme == "aseprite_retro":
        return "pixel", True
    if theme in ("carousel3d", "dramaclaw"):
        return "zeke", True
    return "sketch", True


def _resolve_fx_mode(theme: str, fx_preset: str) -> str:
    """Resolves camera + FX mode across presets (including EffectCraft Studio Bloom & Kinetic Prism)."""
    f = (fx_preset or "auto").strip().lower()
    if f in ("lemo_cinema", "studio_bloom", "kinetic_prism", "vhs_rgb", "crt_glitch", "halftone_pop", "light_leak", "film_zoom", "clean"):
        return f
    if theme in ("cyber", "aseprite_retro"):
        return "crt_glitch"
    if theme == "dramaclaw":
        return "halftone_pop"
    if theme == "printfilm":
        return "light_leak"
    if theme in ("carousel3d", "editorial"):
        return "studio_bloom"
    return "film_zoom"


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FalconSpido Pro Motion</title>
__ANIMATE_CSS_LINK__
__LOTTIE_JS_TAG__
<style>
  __FONT_FACES_CSS__

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: __STAGE_W__px; height: __STAGE_H__px; overflow: hidden;
    -webkit-font-smoothing: antialiased;
    font-family: 'StudioBody', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }

  .stage {
    position: relative; width: __HALF_W__px; height: __HALF_H__px;
    transform: scale(2); transform-origin: top left; overflow: hidden;
  }

  /* PRINTFILM SWISS BROADSHEET (Archival Newsprint, 35mm Sprocket Trim, Ink Crimson) */
  .theme-printfilm {
    background: linear-gradient(180deg, #FBF8F1 0%, #EFE7D6 100%);
    color: #141210;
    --card-bg: #FFFDF8;
    --card-border: rgba(20, 18, 16, 0.22);
    --card-shadow: 0 10px 24px rgba(20, 18, 16, 0.10);
    --muted: #5E564D;
    --accent: #C82333;
    --accent-2: #191715;
    --accent-3: #B45309;
    --accent-soft: rgba(200, 35, 51, 0.14);
    --green: #15803D;
    --red: #C82333;
    --pill-bg: #141210;
    --pill-text: #FAF6EE;
    --grid-dot: rgba(20, 18, 16, 0.08);
    --sticky-bg: #FEF08A;
  }
  .theme-printfilm::before, .theme-printfilm::after {
    content: ''; position: absolute; top: 0; bottom: 0; width: 12px; z-index: 44; pointer-events: none;
    background-image: repeating-linear-gradient(to bottom, rgba(20,18,16,0.22) 0 8px, transparent 8px 18px);
  }
  .theme-printfilm::before { left: 3px; }
  .theme-printfilm::after { right: 3px; }

  /* DRAMACLAW MANGA / COMIC STORYBOARD (Warm Amber-Paper, Crisp Ink Outlines & Action Gutters) */
  .theme-dramaclaw {
    background: radial-gradient(circle at 50% 22%, #FFFBEB 0%, #FEF3C7 55%, #FDE68A 100%);
    color: #18181B;
    --card-bg: #FFFFFF;
    --card-border: #18181B;
    --card-shadow: 5px 6px 0 #18181B;
    --muted: #52525B;
    --accent: #EA580C;
    --accent-2: #2563EB;
    --accent-3: #16A34A;
    --accent-soft: rgba(234, 88, 12, 0.16);
    --green: #15803D;
    --red: #DC2626;
    --pill-bg: #18181B;
    --pill-text: #FEF08A;
    --grid-dot: rgba(24, 24, 27, 0.12);
    --sticky-bg: #FFFFFF;
  }

  /* ASEPRITE RETRO PIXEL OS (Crisp Pixel Phosphor Bezel & Emerald Terminal Matrix) */
  .theme-aseprite_retro {
    background: radial-gradient(circle at 28% 20%, #0F291E 0%, #07130E 58%, #030806 100%);
    color: #ECFDF5;
    --card-bg: rgba(8, 28, 20, 0.94);
    --card-border: #34D399;
    --card-shadow: 4px 4px 0 #059669, 0 14px 32px rgba(0, 0, 0, 0.6);
    --muted: #A7F3D0;
    --accent: #22C55E;
    --accent-2: #FACC15;
    --accent-3: #38BDF8;
    --accent-soft: rgba(34, 197, 94, 0.22);
    --green: #4ADE80;
    --red: #FB7185;
    --pill-bg: #052E16;
    --pill-text: #ECFDF5;
    --grid-dot: rgba(52, 211, 153, 0.22);
    --sticky-bg: #064E3B;
  }

  /* CLAUDE PAPER EDITORIAL (Warm Linen Parchment, Terracotta & Espresso Ink) */
  .theme-editorial {
    background: radial-gradient(circle at 50% 24%, #FFFDF8 0%, #F5F0E5 58%, #EAE1CF 100%);
    color: #191715;
    --card-bg: #FFFFFF;
    --card-border: rgba(25, 23, 21, 0.12);
    --card-shadow: 0 12px 30px rgba(48, 36, 20, 0.08), 0 2px 6px rgba(48, 36, 20, 0.04);
    --muted: #6E655B;
    --accent: #D96236;
    --accent-2: #2F7A52;
    --accent-3: #2563EB;
    --accent-soft: rgba(217, 98, 54, 0.13);
    --green: #15803D;
    --green-soft: #DCFCE7;
    --red: #DC2626;
    --red-soft: #FEE2E2;
    --pill-bg: #FFFFFF;
    --pill-text: #191715;
    --grid-dot: rgba(61, 55, 48, 0.11);
    --sticky-bg: #FEF5D4;
  }

  /* WHITEBOARD PAPER STORY (Bright Sketch Ivory, Ink & Comic Markers) */
  .theme-stickman {
    background: radial-gradient(circle at 50% 28%, #FFFFFF 0%, #F8F4EA 62%, #EEE6D5 100%);
    color: #181715;
    --card-bg: #FFFFFF;
    --card-border: rgba(24, 23, 21, 0.16);
    --card-shadow: 4px 6px 0 rgba(24, 23, 21, 0.10), 0 10px 26px rgba(24, 23, 21, 0.07);
    --muted: #665E54;
    --accent: #D96236;
    --accent-2: #2563EB;
    --accent-3: #15803D;
    --accent-soft: rgba(217, 98, 54, 0.15);
    --green: #15803D;
    --green-soft: #DCFCE7;
    --red: #DC2626;
    --red-soft: #FEE2E2;
    --pill-bg: #FFFFFF;
    --pill-text: #181715;
    --grid-dot: rgba(37, 99, 235, 0.09);
    --sticky-bg: #FEF08A;
  }

  /* IVORY 3D GALLERY STAGE (Warm Build/InkPress Paper + Brass/Terracotta Depth) */
  .theme-carousel3d {
    background: radial-gradient(circle at 50% 24%, #FCFBF7 0%, #F2ECE0 58%, #E4DAC6 100%);
    color: #1A1816;
    --card-bg: #FFFFFF;
    --card-border: rgba(26, 24, 22, 0.13);
    --card-shadow: 0 18px 42px rgba(45, 34, 18, 0.13), 0 4px 10px rgba(45, 34, 18, 0.06);
    --muted: #6A6156;
    --accent: #C86428;
    --accent-2: #2563EB;
    --accent-3: #2F7A52;
    --accent-soft: rgba(200, 100, 40, 0.14);
    --green: #15803D;
    --green-soft: #DCFCE7;
    --red: #DC2626;
    --red-soft: #FEE2E2;
    --pill-bg: #FFFFFF;
    --pill-text: #1A1816;
    --grid-dot: rgba(48, 36, 20, 0.10);
    --sticky-bg: #FEF3C7;
  }

  /* DARK CYBER BENTO (Explicitly kept for users choosing dark neon style) */
  .theme-cyber {
    background: radial-gradient(circle at 24% 16%, #13224a 0%, #070c1a 54%, #03050b 100%);
    color: #f8fafc;
    --card-bg: rgba(15, 23, 42, 0.91);
    --card-border: rgba(56, 189, 248, 0.34);
    --card-shadow: 0 16px 38px rgba(0, 0, 0, 0.62), 0 0 24px rgba(56, 189, 248, 0.14);
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-2: #a855f7;
    --accent-3: #4ade80;
    --accent-soft: rgba(56, 189, 248, 0.16);
    --green: #34d399;
    --green-soft: rgba(16, 185, 129, 0.18);
    --red: #fb7185;
    --red-soft: rgba(244, 63, 94, 0.18);
    --pill-bg: rgba(12, 18, 34, 0.95);
    --pill-text: #f8fafc;
    --grid-dot: rgba(56, 189, 248, 0.18);
    --sticky-bg: rgba(30, 41, 59, 0.95);
  }

  /* THEME-SPECIFIC STRUCTURAL SIGNATURES (Visible across all user BG surfaces) */
  .stage.theme-printfilm .head-badge,
  .stage.theme-printfilm .cta-pill {
    border: 1.5px solid #141210;
    box-shadow: 3px 3px 0 #141210;
  }
  .stage.theme-printfilm .takram-panel,
  .stage.theme-printfilm .ui-card,
  .stage.theme-printfilm .chart-card {
    border: 2px solid #141210;
    border-radius: 6px;
    box-shadow: 5px 5px 0 rgba(20, 18, 16, 0.85);
  }
  .stage.theme-dramaclaw .comic-panel,
  .stage.theme-dramaclaw .ui-card,
  .stage.theme-dramaclaw .chart-card {
    border: 2.5px solid #18181B;
    border-radius: 10px;
    box-shadow: 5px 6px 0 #18181B;
  }
  .stage.theme-dramaclaw .cta-pill {
    border: 2.5px solid #18181B;
    box-shadow: 4px 4px 0 #18181B;
  }
  .stage.theme-aseprite_retro .ui-card,
  .stage.theme-aseprite_retro .terminal-window,
  .stage.theme-aseprite_retro .chart-card {
    background: #06140E;
    color: #ECFDF5;
    --muted: #86EFAC;
    --card-border: #34D399;
    border: 2px solid #34D399;
    border-radius: 6px;
    box-shadow: 4px 4px 0 #059669, 0 12px 26px rgba(0, 0, 0, 0.32);
  }
  .stage.theme-aseprite_retro .terminal-window { font-family: 'Cascadia Mono', Consolas, monospace; }

  /* USER-SELECTABLE UNIVERSAL STAGE BACKGROUND OVERRIDES (All Visual Engines) */
  .stage[data-bg="claude-paper"] {
    background: radial-gradient(circle at 50% 24%, #FFFDF8 0%, #F5F0E5 58%, #EAE1CF 100%) !important;
    color: #191715;
    --card-bg: #FFFFFF;
    --card-border: rgba(25, 23, 21, 0.12);
    --card-shadow: 0 12px 30px rgba(48, 36, 20, 0.08), 0 2px 6px rgba(48, 36, 20, 0.04);
    --muted: #6E655B;
    --accent: #D96236;
    --accent-2: #2F7A52;
    --accent-3: #2563EB;
    --accent-soft: rgba(217, 98, 54, 0.13);
    --green: #15803D;
    --red: #DC2626;
    --pill-bg: #FFFFFF;
    --pill-text: #191715;
    --grid-dot: rgba(61, 55, 48, 0.11);
    --sticky-bg: #FEF5D4;
  }
  .stage[data-bg="studio-walnut"] {
    background: radial-gradient(circle at 50% 26%, #452C1D 0%, #26160D 58%, #120905 100%) !important;
    color: #FAF6EE;
    --card-bg: rgba(30, 20, 14, 0.92);
    --card-border: rgba(235, 214, 182, 0.24);
    --card-shadow: 0 18px 40px rgba(0, 0, 0, 0.55);
    --muted: #D2C3AF;
    --accent: #E27A47;
    --accent-2: #5EEAD4;
    --accent-soft: rgba(226, 122, 71, 0.20);
    --pill-bg: rgba(22, 14, 10, 0.95);
    --pill-text: #FAF6EE;
    --grid-dot: rgba(240, 218, 188, 0.10);
    --sticky-bg: #2E2118;
  }
  .stage[data-bg="pastel-aurora"] {
    background: linear-gradient(135deg, #F6FAFF 0%, #EEF6FF 40%, #FFF3FA 100%) !important;
    color: #18181B;
    --card-bg: rgba(255, 255, 255, 0.94);
    --card-border: rgba(37, 99, 235, 0.16);
    --muted: #52525B;
    --pill-bg: #FFFFFF;
    --pill-text: #18181B;
    --grid-dot: rgba(37, 99, 235, 0.10);
  }
  .stage[data-bg="midnight-oled"] {
    background: radial-gradient(circle at 30% 20%, #1e293b 0%, #090d16 55%, #020617 100%) !important;
    color: #f8fafc;
    --card-bg: rgba(15, 23, 42, 0.92);
    --card-border: rgba(148, 163, 184, 0.25);
    --muted: #94a3b8;
    --pill-bg: rgba(12, 18, 34, 0.95);
    --pill-text: #f8fafc;
    --grid-dot: rgba(148, 163, 184, 0.16);
  }
  .stage[data-bg="cyber-purple"] {
    background: linear-gradient(135deg, #0f172a 0%, #312e81 45%, #581c87 80%, #0f172a 100%) !important;
    color: #f8fafc;
    --card-bg: rgba(15, 23, 42, 0.90);
    --card-border: rgba(168, 85, 247, 0.38);
    --muted: #cbd5e1;
    --accent: #38bdf8;
    --pill-bg: rgba(15, 23, 42, 0.95);
    --pill-text: #f8fafc;
    --grid-dot: rgba(168, 85, 247, 0.20);
  }
  .stage[data-bg="sunset-fire"] {
    background: linear-gradient(135deg, #7c2d12 0%, #991b1b 45%, #701a75 90%) !important;
    color: #fff7ed;
    --card-bg: rgba(38, 14, 14, 0.88);
    --card-border: rgba(251, 146, 60, 0.35);
    --muted: #fed7aa;
    --accent: #fb923c;
    --pill-bg: rgba(28, 10, 10, 0.94);
    --pill-text: #fff7ed;
    --grid-dot: rgba(251, 146, 60, 0.18);
  }
  .stage[data-bg="emerald-tech"] {
    background: linear-gradient(135deg, #022c22 0%, #0f766e 48%, #0f172a 100%) !important;
    color: #ecfdf5;
    --card-bg: rgba(6, 40, 34, 0.90);
    --card-border: rgba(52, 211, 153, 0.35);
    --muted: #a7f3d0;
    --accent: #34d399;
    --pill-bg: rgba(4, 28, 24, 0.95);
    --pill-text: #ecfdf5;
    --grid-dot: rgba(52, 211, 153, 0.18);
  }

  .bg-grid {
    position: absolute; inset: 0;
    background-image: radial-gradient(circle, var(--grid-dot) 1.25px, transparent 1.25px);
    background-size: 24px 24px; pointer-events: none;
  }
  /* Takram subtle editorial drafting rings */
  .takram-ring {
    position: absolute; border-radius: 50%; border: 1px solid var(--card-border);
    pointer-events: none; z-index: 1; opacity: 0.65;
  }
  .bg-canvas { position: absolute; inset: 0; width: __HALF_W__px; height: __HALF_H__px; pointer-events: none; z-index: 2; }
  .lottie-corner-cue {
    position: absolute; top: 88px; left: 20px; width: 56px; height: 56px;
    pointer-events: none; z-index: 36; opacity: 0.92;
  }
  .fx-effectcraft-bloom {
    position: absolute; inset: 0; pointer-events: none; z-index: 63; opacity: 0;
    background: radial-gradient(circle at 50% 42%, rgba(255, 240, 214, 0.34) 0%, rgba(217, 98, 54, 0.14) 48%, transparent 78%);
  }
  .fx-prism-sweep {
    position: absolute; inset: -30%; pointer-events: none; z-index: 64; opacity: 0;
    background: linear-gradient(115deg, transparent 36%, rgba(255, 255, 255, 0.36) 50%, rgba(56, 189, 248, 0.20) 56%, transparent 66%);
  }
  .floating-cutout-badge {
    position: absolute; right: -14px; top: -18px; width: 92px; height: 92px;
    object-fit: contain; pointer-events: none; z-index: 26;
    filter: drop-shadow(0 12px 18px rgba(15, 23, 42, 0.36));
  }

  .fx-vignette {
    position: absolute; inset: 0;
    background: radial-gradient(circle at 50% 45%, transparent 64%, rgba(45, 34, 18, 0.10) 100%);
    pointer-events: none; z-index: 60;
  }
  .theme-cyber .fx-vignette {
    background: radial-gradient(circle at 50% 45%, transparent 56%, rgba(0, 0, 0, 0.25) 100%);
  }
  .fx-scanlines {
    position: absolute; inset: 0;
    background: repeating-linear-gradient(to bottom, transparent 0px, transparent 2px, rgba(0, 0, 0, 0.08) 3px);
    opacity: 0.36; pointer-events: none; z-index: 61;
  }
  .fx-halftone {
    position: absolute; inset: 0; pointer-events: none; z-index: 61; opacity: 0.18;
    background-image: radial-gradient(circle, var(--accent) 2.2px, transparent 2.4px);
    background-size: 16px 16px;
    -webkit-mask-image: radial-gradient(circle at 50% 48%, transparent 54%, #000 96%);
    mask-image: radial-gradient(circle at 50% 48%, transparent 54%, #000 96%);
  }
  .fx-light-leak {
    position: absolute; inset: 0; pointer-events: none; z-index: 63; opacity: 0;
    background: radial-gradient(ellipse at 86% 18%, rgba(217, 98, 54, 0.40) 0%, rgba(245, 158, 11, 0.20) 40%, transparent 72%);
  }
  .fx-vhs-osd {
    position: absolute; top: 96px; left: 26px; z-index: 62;
    font-family: Consolas, monospace; font-size: 10px; font-weight: 800;
    color: var(--green); letter-spacing: 0.9px; pointer-events: none;
  }
  .fx-rgb-fringe {
    position: absolute; inset: 0; pointer-events: none; z-index: 64; opacity: 0;
    box-shadow: inset 4px 0 14px rgba(0, 220, 255, 0.35), inset -4px 0 14px rgba(255, 0, 120, 0.35);
  }
  .fx-flash { position: absolute; inset: 0; background: #ffffff; opacity: 0; pointer-events: none; z-index: 70; }

  .top-hud {
    position: absolute; top: 34px; left: 28px; right: 28px;
    display: flex; flex-direction: column; align-items: center; gap: 7px; z-index: 40;
  }
  .top-row { width: 100%; display: flex; align-items: center; justify-content: space-between; }
  .brand-chip {
    display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px;
    background: var(--card-bg); border: 1px solid var(--card-border); box-shadow: var(--card-shadow);
    font-size: 11px; font-weight: 800; letter-spacing: 0.2px;
  }
  .brand-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); }
  .step-pill {
    padding: 5px 12px; border-radius: 999px; background: var(--card-bg);
    border: 1px solid var(--card-border); font-size: 10px; font-weight: 800;
    letter-spacing: 1px; text-transform: uppercase; color: var(--muted);
  }
  .progress-segs { display: flex; gap: 5px; width: 220px; }
  .prog-seg { flex: 1; height: 3.5px; border-radius: 99px; background: var(--card-border); overflow: hidden; }
  .prog-fill { height: 100%; width: 0%; background: var(--accent); border-radius: 99px; }

  .mascot-pip {
    position: absolute; top: 88px; right: 22px; width: 76px; height: 92px;
    border-radius: 20px; background: var(--card-bg); border: 1.5px solid var(--card-border);
    box-shadow: var(--card-shadow); padding: 3px 3px 13px 3px; z-index: 38;
    display: flex; flex-direction: column; align-items: center; justify-content: center; overflow: hidden;
  }
  .mascot-pip-tag {
    position: absolute; bottom: 2px; font-size: 7px; font-weight: 900;
    letter-spacing: 0.7px; color: var(--accent); text-transform: uppercase;
  }

  .hypit-stamp {
    position: absolute; top: 92px; left: 26px; z-index: 44;
    padding: 5px 12px; border-radius: 999px;
    background: var(--accent); color: #ffffff;
    font-family: 'StudioPoster', 'StudioDisplay', sans-serif;
    font-size: 13px; letter-spacing: 0.8px; text-transform: uppercase;
    box-shadow: 0 8px 18px rgba(48, 36, 20, 0.18);
    border: 1.5px solid rgba(255, 255, 255, 0.75);
    pointer-events: none; display: none;
  }

  .stage-actor-dock {
    width: 220px; height: 138px; margin-top: 6px;
    display: flex; align-items: center; justify-content: center;
    pointer-events: none; position: relative; z-index: 25;
  }

  .camera-rig { position: absolute; inset: 0; transform-origin: 50% 48%; pointer-events: none; z-index: 15; }
  .scene-layer {
    position: absolute; top: __SCENE_TOP_PX__px; left: 26px; right: 38px; bottom: __SCENE_BOTTOM_PX__px;
    display: flex; flex-direction: column; justify-content: center; align-items: center;
    perspective: 1100px; pointer-events: auto;
  }

  .scene-head { text-align: center; margin-bottom: __HEAD_MB_PX__px; width: 100%; padding: 0 10px; }
  .head-badge {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 4px 12px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
    font-size: 10px; font-weight: 900; letter-spacing: 1px; text-transform: uppercase; margin-bottom: 6px;
  }
  .head-main {
    font-family: 'StudioDisplay', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 29px; font-weight: 900; line-height: 1.08; letter-spacing: -0.02em;
  }
  .head-accent {
    display: inline-block; font-family: 'StudioHand', Georgia, serif;
    font-style: italic; font-weight: 700; font-size: 36px; line-height: 1.04;
    color: var(--accent); margin-top: 2px; position: relative;
  }

  /* ====== SCENE: INK UNDERLINE & STICKY OPENER (Portrait Approved + Ink Press) ====== */
  .ink-opener-wrap {
    width: 100%; max-width: 444px; display: flex; flex-direction: column; align-items: center; gap: 14px;
  }
  .ink-sticky-stage {
    width: 100%; height: 224px; position: relative;
    display: flex; align-items: center; justify-content: center;
  }
  .sticky-note {
    position: absolute; width: 124px; min-height: 112px; padding: 10px;
    background: var(--sticky-bg); border: 1.8px solid rgba(25, 23, 21, 0.25);
    border-radius: 6px; box-shadow: 0 10px 20px rgba(48, 36, 20, 0.11);
    display: flex; flex-direction: column; gap: 5px;
  }
  .dashed-target-slot {
    position: absolute; right: 6px; top: 44px; width: 138px; height: 148px;
    border: 2.5px dashed rgba(25, 23, 21, 0.28); border-radius: 12px;
    background: rgba(255, 255, 255, 0.62); display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 10px; text-align: center;
  }
  .theme-cyber .dashed-target-slot { border-color: rgba(56,189,248,0.4); background: rgba(15,23,42,0.5); }

  /* ====== SCENE: WHITEBOARD DESK VIGNETTE STORY (Approved Motion Sheet) ====== */
  .whiteboard-card {
    width: 100%; max-width: 446px; background: var(--card-bg);
    border: 2px solid var(--card-border); border-radius: 22px;
    padding: 16px; box-shadow: var(--card-shadow);
    display: flex; flex-direction: column; align-items: center; gap: 10px;
  }
  .wb-toggle-row {
    width: 100%; display: flex; justify-content: space-between; align-items: center;
  }
  .wb-phase-pill {
    padding: 4px 12px; border-radius: 999px; font-size: 10.5px; font-weight: 900; letter-spacing: 0.6px;
  }

  /* ====== SCENE: CUBOID TURN 3D (HyperFrames cuboid-carousel inspired 3D Box) ====== */
  .cuboid-viewport {
    width: 266px; height: 266px; perspective: 1000px; margin: 10px auto 12px auto;
  }
  .cuboid-box {
    width: 100%; height: 100%; position: relative; transform-style: preserve-3d;
  }
  .cuboid-face {
    position: absolute; inset: 0; border-radius: 20px;
    background: var(--card-bg); border: 2px solid var(--card-border);
    box-shadow: var(--card-shadow); overflow: hidden;
    display: flex; flex-direction: column; justify-content: space-between; backface-visibility: hidden;
  }

  /* ====== SCENE: TAKRAM RADIAL INFOGRAPHIC + ROUTE ARC (Huashu + Flight) ====== */
  .takram-wrap {
    width: 100%; max-width: 446px; display: flex; flex-direction: column; gap: 12px;
  }
  .takram-top-grid {
    display: grid; grid-template-columns: 146px 1fr; gap: 12px; align-items: center;
    background: var(--card-bg); border: 1.5px solid var(--card-border);
    border-radius: 22px; padding: 14px; box-shadow: var(--card-shadow);
  }
  .takram-route-card {
    background: var(--card-bg); border: 1.5px solid var(--card-border);
    border-radius: 20px; padding: 13px 16px; box-shadow: var(--card-shadow);
  }

  /* ====== SCENE: DECK DEAL GRID + INK STAMP (Shotcraft + Carousel) ====== */
  .deck-stage {
    width: 100%; max-width: 446px; display: flex; flex-direction: column; gap: 11px; position: relative;
  }
  .dealt-card {
    background: var(--card-bg); border: 1.8px solid var(--card-border);
    border-radius: 18px; padding: 13px 15px; box-shadow: var(--card-shadow);
    display: flex; align-items: center; gap: 12px;
  }
  .rubber-stamp {
    position: absolute; top: -12px; right: 12px; z-index: 20;
    padding: 4px 12px; border: 2.5px solid var(--green); border-radius: 8px;
    color: var(--green); background: var(--green-soft); font-family: 'StudioPoster', sans-serif;
    font-size: 13px; letter-spacing: 1px; transform: rotate(7deg);
  }

  /* ====== EXISTING & UPGRADED VISUAL ARCHETYPES ====== */
  .codediff-card {
    width: 100%; max-width: 446px; background: #1e1b18; color: #f5f0e6;
    border: 2px solid var(--card-border); border-radius: 22px; overflow: hidden;
    box-shadow: 0 22px 44px rgba(32, 24, 14, 0.22); position: relative;
  }
  .codediff-top { padding: 9px 14px; background: #12100e; border-bottom: 1px solid rgba(255,255,255,0.08); display: flex; align-items: center; justify-content: space-between; }
  .diff-line { padding: 8px 14px; font-family: Consolas, monospace; font-size: 11.5px; font-weight: 700; display: flex; align-items: center; gap: 8px; border-left: 3px solid transparent; }
  .diff-del { background: rgba(220, 38, 38, 0.16); border-left-color: #ef4444; color: #fecaca; }
  .diff-add { background: rgba(21, 128, 61, 0.20); border-left-color: #22c55e; color: #bbf7d0; }

  .liquid-glass-stage { width: 100%; max-width: 444px; display: flex; flex-direction: column; gap: 10px; position: relative; }
  .ios-notif-banner {
    padding: 9px 13px; border-radius: 16px; background: var(--card-bg);
    border: 1.5px solid var(--card-border); box-shadow: var(--card-shadow);
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }
  .chat-prompt-pill { align-self: flex-end; max-width: 88%; padding: 10px 14px; border-radius: 18px 18px 4px 18px; background: var(--accent); color: #ffffff; font-size: 13px; font-weight: 800; box-shadow: 0 8px 18px var(--accent-soft); }
  .chat-reply-card { padding: 13px 15px; border-radius: 18px 18px 18px 4px; background: var(--card-bg); border: 1.5px solid var(--card-border); box-shadow: var(--card-shadow); display: flex; flex-direction: column; gap: 8px; }

  .comic-grid { width: 100%; max-width: 446px; display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
  .comic-panel { background: var(--card-bg); border: 2.5px solid #191715; border-radius: 16px; padding: 10px; position: relative; overflow: hidden; box-shadow: 4px 5px 0 rgba(25,23,21,0.18); display: flex; flex-direction: column; justify-content: space-between; min-height: 118px; }
  .theme-cyber .comic-panel { border-color: var(--accent); }
  .comic-panel.wide { grid-column: span 2; min-height: 104px; flex-direction: row; align-items: center; }
  .comic-sfx-burst { display: inline-block; padding: 3px 9px; border-radius: 6px; background: #dc2626; color: #ffffff; font-family: 'StudioPoster', sans-serif; font-size: 13px; letter-spacing: 0.8px; transform: rotate(-6deg); box-shadow: 2px 2px 0 rgba(0,0,0,0.3); }

  .money-stage { width: 100%; max-width: 446px; padding: 20px 18px; border-radius: 24px; background: var(--card-bg); border: 2px solid var(--accent); box-shadow: var(--card-shadow); position: relative; overflow: hidden; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .money-counter-val { font-family: 'StudioPoster', 'StudioDisplay', sans-serif; font-size: 56px; line-height: 1; color: var(--accent); position: relative; z-index: 4; }
  .money-burst-token { position: absolute; width: 22px; height: 22px; border-radius: 50%; background: var(--green); color: #ffffff; font-size: 12px; font-weight: 900; display: flex; align-items: center; justify-content: center; z-index: 2; pointer-events: none; }

  .exploder-wrap { width: 100%; max-width: 446px; display: flex; flex-direction: column; align-items: center; gap: 12px; }
  .exploder-stage { width: 290px; height: 214px; position: relative; display: flex; align-items: center; justify-content: center; perspective: 960px; transform-style: preserve-3d; }
  .exploder-card-base { width: 226px; height: 158px; position: relative; transform-style: preserve-3d; }
  .exp-layer { position: absolute; inset: 0; border-radius: 18px; display: flex; flex-direction: column; align-items: center; justify-content: center; backface-visibility: hidden; overflow: hidden; }
  .exp-aura { background: linear-gradient(135deg, var(--accent-soft), rgba(37, 99, 235, 0.16)); border: 1.5px dashed var(--accent); box-shadow: 0 20px 44px rgba(48,36,20,0.18); }
  .exp-media { background: var(--card-bg); border: 2px solid var(--card-border); box-shadow: var(--card-shadow); }
  .exp-media img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .exp-glass { background: rgba(25, 23, 21, 0.65); border: 1.5px solid rgba(255,255,255,0.45); padding: 10px; justify-content: space-between; align-items: stretch; }
  .exp-hud { background: transparent; border: none; pointer-events: none; justify-content: space-between; align-items: flex-end; padding: 8px; }
  .exp-callouts { width: 100%; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .exp-tag-card { background: var(--card-bg); border: 1.5px solid var(--card-border); border-radius: 14px; padding: 9px 8px; text-align: center; box-shadow: var(--card-shadow); }
  .exp-tag-card.lit { border-color: var(--accent); transform: translateY(-2px); }

  .car3d-deck-stage { width: 454px; height: 332px; position: relative; perspective: 1050px; display: flex; align-items: center; justify-content: center; }
  .car3d-card { position: absolute; width: 252px; height: 292px; border-radius: 22px; background: var(--card-bg); border: 2px solid var(--card-border); box-shadow: var(--card-shadow); overflow: hidden; display: flex; flex-direction: column; justify-content: space-between; }
  .car3d-card.is-hero { border-color: var(--accent); }
  .car3d-media { flex: 1; position: relative; overflow: hidden; background: rgba(0,0,0,0.04); display: flex; align-items: center; justify-content: center; }
  .car3d-media img { width: 100%; height: 100%; object-fit: contain; display: block; }
  .car3d-foot { padding: 10px 13px; background: var(--card-bg); border-top: 1px solid var(--card-border); }
  .car3d-sheen { position: absolute; inset: 0; pointer-events: none; background: linear-gradient(115deg, transparent 30%, rgba(255,255,255,0.34) 49%, transparent 66%); }
  .car3d-reflection { width: 248px; height: 30px; margin-top: 4px; border-radius: 16px; background: linear-gradient(to bottom, var(--accent-soft), transparent 88%); opacity: 0.72; transform: perspective(500px) rotateX(62deg); }
  .car3d-dots { display: flex; gap: 7px; margin-top: 2px; }
  .car3d-dot { width: 8px; height: 8px; border-radius: 99px; background: var(--card-border); }
  .car3d-dot.active { width: 22px; background: var(--accent); }

  .flow-board { width: 100%; max-width: 446px; height: 336px; position: relative; background: var(--card-bg); border: 1.5px solid var(--card-border); border-radius: 24px; padding: 14px; box-shadow: var(--card-shadow); overflow: hidden; }
  .flow-node { position: absolute; width: 196px; padding: 10px 12px; border-radius: 16px; background: var(--pill-bg); border: 1.8px solid var(--card-border); box-shadow: var(--card-shadow); z-index: 5; display: flex; align-items: center; gap: 10px; }
  .flow-node.lit { border-color: var(--accent); box-shadow: 0 0 22px var(--accent-soft); }
  .flow-ico { width: 34px; height: 34px; border-radius: 11px; background: var(--accent-soft); color: var(--accent); display: flex; align-items: center; justify-content: center; font-size: 16px; font-weight: 900; flex-shrink: 0; }
  .flow-node.lit .flow-ico { background: var(--accent); color: #ffffff; }

  .chart-card { width: 100%; max-width: 446px; background: var(--card-bg); border: 1.5px solid var(--card-border); border-radius: 24px; padding: 16px; box-shadow: var(--card-shadow); display: flex; flex-direction: column; gap: 12px; }
  .chart-top-metrics { display: flex; align-items: baseline; justify-content: space-between; }
  .chart-hero-num { font-family: 'StudioPoster', 'StudioDisplay', sans-serif; font-size: 40px; line-height: 1; color: var(--accent); }
  .bar-race-list { display: flex; flex-direction: column; gap: 9px; }
  .bar-row { display: flex; flex-direction: column; gap: 4px; }
  .bar-track { width: 100%; height: 15px; border-radius: 99px; background: rgba(128,128,128,0.14); overflow: hidden; padding: 2px; }
  .bar-fill { height: 100%; border-radius: 99px; position: relative; }

  .tour-stage { width: 100%; max-width: 442px; display: flex; flex-direction: column; align-items: center; gap: 9px; }
  .browser-frame { width: 100%; border-radius: 20px; background: var(--card-bg); border: 2px solid var(--card-border); box-shadow: var(--card-shadow); overflow: hidden; }
  .browser-top { height: 28px; padding: 0 12px; display: flex; align-items: center; justify-content: space-between; background: rgba(128,128,128,0.08); border-bottom: 1px solid var(--card-border); }
  .browser-dots { display: flex; gap: 5px; }
  .browser-dots span { width: 8px; height: 8px; border-radius: 50%; display: block; }
  .tour-viewport { position: relative; width: 100%; height: __VIEWPORT_H_PX__px; overflow: hidden; background: #faf8f2; }
  .theme-cyber .tour-viewport { background: #090d1a; }
  .tour-viewport img.main-shot { width: 100%; height: 100%; object-fit: contain; transform-origin: 50% 50%; display: block; }
  .loupe-ring {
    position: absolute; width: 68px; height: 68px; border-radius: 50%;
    border: 3px solid var(--accent);
    background: radial-gradient(circle, rgba(255, 255, 255, 0.22) 0%, transparent 66%);
    box-shadow: 0 0 0 4px rgba(217, 98, 54, 0.22), 0 10px 24px rgba(25, 23, 21, 0.22);
    transform: translate(-50%, -50%); pointer-events: none; z-index: 12;
  }
  .demo-live-pill { position: absolute; top: 10px; left: 10px; z-index: 18; padding: 3px 9px; border-radius: 999px; background: rgba(220,38,38,0.92); color: #fff; font-size: 9px; font-weight: 900; letter-spacing: 0.7px; display: inline-flex; align-items: center; gap: 5px; }
  .filmstrip-sprockets { height: 10px; width: 100%; background: repeating-linear-gradient(to right, rgba(25,23,21,0.18) 0 10px, transparent 10px 20px); background-color: rgba(25,23,21,0.06); }
  .media-chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 14px; border-radius: 999px; background: var(--card-bg); border: 1px solid var(--card-border); box-shadow: var(--card-shadow); font-size: 11.5px; font-weight: 800; }

  .ui-card { width: 100%; max-width: 440px; background: var(--card-bg); border: 1.5px solid var(--card-border); border-radius: 22px; padding: 14px; box-shadow: var(--card-shadow); }
  .ui-card-head { display: flex; align-items: center; justify-content: space-between; padding-bottom: 9px; margin-bottom: 9px; border-bottom: 1px solid var(--card-border); }
  .ui-card-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 800; }
  .ui-card-mode { font-size: 9px; font-weight: 800; letter-spacing: 0.8px; padding: 4px 9px; border-radius: 8px; background: var(--accent-soft); color: var(--accent); }
  .ui-row { display: flex; align-items: center; justify-content: space-between; padding: 10px 13px; border-radius: 13px; background: rgba(128,128,128,0.06); margin-bottom: 7px; border: 1px solid var(--card-border); }
  .ui-row:last-child { margin-bottom: 0; }
  .ui-row-left { display: flex; align-items: center; gap: 10px; font-size: 14.5px; font-weight: 800; }
  .ui-icon-badge { width: 27px; height: 27px; border-radius: 8px; background: var(--accent-soft); color: var(--accent); display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 900; }
  .status-pill { padding: 4px 10px; border-radius: 999px; font-size: 10.5px; font-weight: 900; }
  .status-off { background: var(--red-soft); color: var(--red); }
  .status-on { background: var(--green-soft); color: var(--green); }

  .stack-list { width: 100%; max-width: 444px; display: flex; flex-direction: column; gap: 10px; }
  .pill-item { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 18px; background: var(--card-bg); border: 1.5px solid var(--card-border); box-shadow: var(--card-shadow); }
  .pill-num { width: 36px; height: 36px; border-radius: 11px; color: #fff; font-size: 15px; font-weight: 900; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  .pill-body { flex: 1; min-width: 0; }
  .pill-title { font-size: 15.5px; font-weight: 900; line-height: 1.15; }
  .pill-sub { font-size: 11.5px; font-weight: 600; color: var(--muted); margin-top: 2px; }
  .pill-check { width: 26px; height: 26px; border-radius: 8px; background: #16a34a; color: #fff; font-weight: 900; font-size: 13px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  .pill-cross { width: 26px; height: 26px; border-radius: 999px; background: #dc2626; color: #fff; font-weight: 900; font-size: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  .strike-wrap { position: relative; display: inline-block; }
  .strike-line { position: absolute; left: -2px; top: 52%; height: 3.5px; background: #dc2626; border-radius: 4px; }

  .terminal-window { width: 100%; max-width: 432px; background: #1c1917; color: #f5f0e6; border: 2px solid var(--card-border); border-radius: 22px; overflow: hidden; box-shadow: 0 24px 48px rgba(48,36,20,0.24); }
  .term-header { padding: 9px 14px; background: #292524; border-bottom: 1px solid rgba(255,255,255,0.08); display: flex; align-items: center; justify-content: space-between; }
  .term-body { padding: 14px 16px; font-family: Consolas, monospace; font-size: 12px; display: flex; flex-direction: column; gap: 10px; }
  .term-cmd-row { background: rgba(255,255,255,0.06); border: 1px solid rgba(217,98,54,0.45); border-radius: 11px; padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .term-run-btn { padding: 4px 10px; border-radius: 8px; background: var(--accent); color: #ffffff; font-family: 'StudioBody', sans-serif; font-weight: 900; font-size: 10.5px; flex-shrink: 0; }
  .prog-track { width: 100%; height: 9px; border-radius: 99px; background: rgba(255,255,255,0.14); overflow: hidden; }
  .prog-bar-inner { height: 100%; background: linear-gradient(90deg, var(--accent), #22c55e); border-radius: 99px; }

  .cta-box { position: relative; padding: 24px 22px; border-radius: 24px; background: var(--card-bg); border: 2px solid var(--accent); box-shadow: var(--card-shadow); text-align: center; max-width: 420px; width: 100%; }
  .cta-pill { display: inline-block; padding: 12px 26px; border-radius: 999px; background: var(--accent); color: #ffffff; font-size: 20px; font-weight: 900; margin-bottom: 10px; box-shadow: 0 10px 26px var(--accent-soft); }

  .cap-wrap { position: absolute; bottom: __CAP_BOTTOM_PX__px; left: 26px; right: 38px; display: flex; align-items: center; justify-content: center; gap: 9px; z-index: 50; }
  .cap-sparkle { width: 36px; height: 36px; border-radius: 999px; background: var(--pill-bg); border: 2px solid var(--accent); display: flex; align-items: center; justify-content: center; box-shadow: var(--card-shadow); flex-shrink: 0; }
  .cap-pill { background: var(--pill-bg); color: var(--pill-text); border: 1.5px solid var(--card-border); box-shadow: var(--card-shadow); border-radius: 16px; padding: 10px 16px; font-size: 19px; font-weight: 900; line-height: 1.24; text-align: center; max-width: 400px; }
  .cap-pill .hl-yellow { color: var(--accent); font-style: italic; }
  .footer-handle { position: absolute; bottom: __FOOTER_BOTTOM_PX__px; left: 0; right: 0; text-align: center; font-size: 11px; font-weight: 800; color: var(--muted); opacity: 0.90; z-index: 40; }
</style>
</head>
<body>
  <div id="hf-stage"
       class="stage theme-__SAFE_THEME__"
       data-bg="__SAFE_BG_THEME__"
       data-composition-id="falconspido-claude-v5"
       data-width="__STAGE_W__"
       data-height="__STAGE_H__"
       data-duration="__DURATION_STR__">
    <div class="bg-grid"></div>
    <div class="takram-ring" style="width:360px;height:360px;top:-120px;right:-110px;"></div>
    <div class="takram-ring" style="width:280px;height:280px;bottom:140px;left:-100px;"></div>
    <canvas class="bg-canvas" id="bg-fx-canvas" width="__HALF_W__" height="__HALF_H__"></canvas>
    <div class="lottie-corner-cue" id="lottie-corner-cue"></div>

    <div class="top-hud">
      <div class="top-row">
        <div class="brand-chip"><span class="brand-dot"></span><span>__CLEAN_BRAND__</span></div>
        <div class="step-pill" id="hud-step">STEP 1 / __NUM_SCENES__</div>
      </div>
      <div class="progress-segs" id="hud-segs"></div>
    </div>

    <div class="hypit-stamp" id="hypit-stamp">LIVE</div>

    <div class="mascot-pip" id="mascot-pip" style="display:none;">
      <div id="mascot-pip-svg" style="width:66px;height:74px;"></div>
      <div class="mascot-pip-tag" id="mascot-pip-tag">__CHAR_STYLE_UPPER__</div>
    </div>

    <div class="camera-rig" id="camera-rig">
      <div class="scene-layer" id="scene-layer"></div>
    </div>

    <div id="media-preload-bin" style="position:absolute; width:1px; height:1px; overflow:hidden; opacity:0.001; pointer-events:none;"></div>

    <div class="cap-wrap">
      <div class="cap-sparkle" id="cap-sparkle">
        <svg width="19" height="19" viewBox="0 0 24 24" fill="var(--accent)">
          <path d="M12 1l2.2 7.5L21 6l-5.2 5.4L22 14l-7.2 1.2L17 22l-5-5.5L7 22l2.2-6.8L2 14l6.2-2.6L3 6l6.8 2.5z"/>
        </svg>
      </div>
      <div class="cap-pill" id="cap-pill">LOADING...</div>
    </div>

    <div class="footer-handle">@__BRAND_HANDLE__</div>

    __FX_OVERLAYS_HTML__
    <div class="fx-light-leak" id="fx-light-leak"></div>
    <div class="fx-rgb-fringe" id="fx-rgb-fringe"></div>
    <div class="fx-vhs-osd" id="fx-vhs-osd" style="display:none;">▶ PLAY  00:00:00</div>
    <div class="fx-flash" id="fx-flash"></div>
  </div>

<script>
const SCENES = __SCENES_JSON__;
const CHUNKS = __CHUNKS_JSON__;
const MEDIA = __MEDIA_JSON__;
const PROPS = __PROPS_JSON__;
const VOICE_ENV = __VOICE_ENV_JSON__;
const THEME = __THEME_JSON__;
const BG_THEME = __BG_THEME_JSON__;
const CHAR_STYLE = __CHAR_STYLE_JSON__;
const CHAR_ENABLED = __CHAR_ENABLED_JSON__;
const FX_MODE = __FX_MODE_JSON__;
const CLEAN_BRAND = __BRAND_STR_JSON__;
const FPS = 30;
const IS_DARK_THEME = (['studio-walnut', 'midnight-oled', 'cyber-purple', 'sunset-fire', 'emerald-tech'].includes(BG_THEME) || ((THEME === 'cyber' || THEME === 'aseprite_retro') && !['claude-paper', 'pastel-aurora'].includes(BG_THEME)));

const hudStep = document.getElementById('hud-step');
const hudSegs = document.getElementById('hud-segs');
const sceneLayer = document.getElementById('scene-layer');
const cameraRig = document.getElementById('camera-rig');
const capPill = document.getElementById('cap-pill');
const capSparkle = document.getElementById('cap-sparkle');
const preloadBin = document.getElementById('media-preload-bin');
const mascotPip = document.getElementById('mascot-pip');
const mascotPipSvg = document.getElementById('mascot-pip-svg');
const hypitStamp = document.getElementById('hypit-stamp');
const fxFlash = document.getElementById('fx-flash');
const fxVhsOsd = document.getElementById('fx-vhs-osd');
const fxLightLeak = document.getElementById('fx-light-leak');
const fxRgbFringe = document.getElementById('fx-rgb-fringe');
const bgCanvas = document.getElementById('bg-fx-canvas');
const bgCtx = bgCanvas ? bgCanvas.getContext('2d') : null;

hudSegs.innerHTML = SCENES.map(() => '<div class="prog-seg"><div class="prog-fill"></div></div>').join('');
const segFills = Array.from(hudSegs.querySelectorAll('.prog-fill'));

(function preloadAssets() {
  if (!preloadBin) return;
  if (Array.isArray(MEDIA)) {
    MEDIA.forEach((item) => {
      if (item && item.uri) { const i = document.createElement('img'); i.src = item.uri; preloadBin.appendChild(i); }
      if (item && Array.isArray(item.frames)) {
        item.frames.forEach((f) => { const fi = document.createElement('img'); fi.src = f; preloadBin.appendChild(fi); });
      }
    });
  }
  Object.values(PROPS || {}).forEach((uri) => {
    if (uri) { const pi = document.createElement('img'); pi.src = uri; preloadBin.appendChild(pi); }
  });
})();

__CHARACTER_JS__

function clamp01(v) { return Math.max(0, Math.min(1, v)); }

function bezierCurve(x1, y1, x2, y2) {
  if (x1 === y1 && x2 === y2) return (t) => clamp01(t);
  const ax = 1 - 3 * x2 + 3 * x1, bx = 3 * x2 - 6 * x1, cx = 3 * x1;
  const ay = 1 - 3 * y2 + 3 * y1, by = 3 * y2 - 6 * y1, cy = 3 * y1;
  const sx = (u) => ((ax * u + bx) * u + cx) * u;
  const sy = (u) => ((ay * u + by) * u + cy) * u;
  const dx = (u) => (3 * ax * u + 2 * bx) * u + cx;
  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    let u = t;
    for (let i = 0; i < 6; i++) {
      const err = sx(u) - t;
      if (Math.abs(err) < 1e-6) break;
      const d = dx(u);
      if (Math.abs(d) < 1e-6) break;
      u -= err / d;
    }
    return sy(u);
  };
}
const EASE = {
  snappy: bezierCurve(0.16, 1, 0.3, 1),
  smooth: bezierCurve(0.65, 0, 0.35, 1),
  overshoot: bezierCurve(0.34, 1.56, 0.64, 1),
  anticip: bezierCurve(0.68, -0.55, 0.27, 1.55),
};
function easeOutCubic(x) { x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
function easeInOutCubic(x) { return EASE.smooth(clamp01(x)); }
function easeOutBack(x) { return EASE.overshoot(clamp01(x)); }

function animCss(animName, durSec, localT) {
  const t = Math.max(0, Math.min(durSec, localT));
  return `animation: ${animName} ${durSec}s both paused; animation-delay: -${t.toFixed(3)}s;`;
}
function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function iconGlyph(name) {
  const map = {
    eye: '👁', voice: '🎙', ears: '👂', bolt: '⚡', check: '✓', spark: '✦',
    code: '💻', chart: '📈', rocket: '🚀', gear: '⚙', cpu: '🧠', money: '💸', lock: '🔓'
  };
  return map[String(name || '').toLowerCase()] || '⚡';
}

function cursorSvgHtml(xPct, yPct, isClicking, clickProg) {
  const scale = isClicking ? 0.86 : 1.0;
  const ring = (clickProg > 0 && clickProg < 1)
    ? `<circle cx="4" cy="4" r="${(6 + clickProg * 28).toFixed(1)}" fill="none" stroke="var(--accent)" stroke-width="${(3 * (1 - clickProg)).toFixed(1)}" opacity="${(1 - clickProg).toFixed(2)}"/>`
    : '';
  return `
    <div style="position:absolute; left:${xPct.toFixed(1)}%; top:${yPct.toFixed(1)}%; pointer-events:none; z-index:30; transform:translate(-4px,-4px) scale(${scale});">
      <svg width="46" height="46" viewBox="-14 -14 52 52" overflow="visible">
        ${ring}
        <path d="M2 2 L10 25 L14.5 16.5 L23 13 Z" fill="#ffffff" stroke="#191715" stroke-width="2.4" stroke-linejoin="round"/>
      </svg>
    </div>`;
}

const LOTTIE_VECTORS = __LOTTIE_VECTORS_JSON__;
const HALF_W = __HALF_W__;
const HALF_H = __HALF_H__;
let _lottieCueAnim = null;
try {
  const lottieEl = document.getElementById('lottie-corner-cue');
  if (lottieEl && typeof lottie !== 'undefined' && LOTTIE_VECTORS && LOTTIE_VECTORS.spark_burst) {
    _lottieCueAnim = lottie.loadAnimation({
      container: lottieEl, renderer: 'svg', loop: true, autoplay: false, animationData: LOTTIE_VECTORS.spark_burst,
    });
  }
} catch (_) {}

const _PARTS = Array.from({ length: 18 }, (_, idx) => ({
  x: ((idx * 173) % HALF_W), y: ((idx * 257) % HALF_H),
  r: 1.4 + (idx % 3) * 0.8, spd: 6 + (idx % 4) * 3.5, phase: idx * 0.7,
}));

function drawAmbientCanvas(t, lt) {
  if (!bgCtx) return;
  bgCtx.clearRect(0, 0, HALF_W, HALF_H);
  if (FX_MODE === 'clean') return;
  const dotCol = IS_DARK_THEME ? 'rgba(56, 189, 248, 0.24)' : 'rgba(217, 98, 54, 0.14)';

  if (FX_MODE === 'lemo_cinema' || FX_MODE === 'studio_bloom' || FX_MODE === 'kinetic_prism' || FX_MODE === 'halftone_pop' || FX_MODE === 'crt_glitch') {
    for (let i = 0; i < _PARTS.length; i++) {
      const p = _PARTS[i];
      const py = (p.y - t * p.spd + 9600) % HALF_H;
      const px = (p.x + Math.sin(t * 0.8 + p.phase) * 12 + HALF_W) % HALF_W;
      bgCtx.beginPath();
      bgCtx.arc(px, py, p.r, 0, Math.PI * 2);
      bgCtx.fillStyle = dotCol;
      bgCtx.fill();
    }
  }
  const fxBloom = document.querySelector('.fx-effectcraft-bloom');
  if (fxBloom) {
    fxBloom.style.opacity = (FX_MODE === 'studio_bloom' || FX_MODE === 'kinetic_prism') ? (lt < 0.45 ? (0.48 - lt * 0.7).toFixed(2) : '0.16') : '0';
  }
  const fxPrism = document.querySelector('.fx-prism-sweep');
  if (fxPrism) {
    if (FX_MODE === 'kinetic_prism' || FX_MODE === 'studio_bloom') {
      const sweepP = clamp01(lt / 0.55);
      fxPrism.style.opacity = lt < 0.55 ? ((1 - sweepP) * 0.85).toFixed(2) : '0';
      fxPrism.style.transform = `translateX(${(-45 + sweepP * 110).toFixed(1)}%)`;
    } else {
      fxPrism.style.opacity = '0';
    }
  }
  if (FX_MODE === 'vhs_rgb') {
    const barY = (t * 95) % HALF_H;
    bgCtx.fillStyle = IS_DARK_THEME ? 'rgba(255,255,255,0.04)' : 'rgba(25,23,21,0.03)';
    bgCtx.fillRect(0, barY, HALF_W, 18);
  }
  if (fxVhsOsd) {
    if (FX_MODE === 'vhs_rgb') {
      const secs = Math.floor(t);
      const ms = Math.floor((t - secs) * 30);
      fxVhsOsd.style.display = 'block';
      fxVhsOsd.textContent = `▶ PLAY  00:${String(secs).padStart(2, '0')}:${String(ms).padStart(2, '0')}`;
    } else {
      fxVhsOsd.style.display = 'none';
    }
  }
  if (fxLightLeak) {
    const leakOp = FX_MODE === 'light_leak' ? (lt < 0.75 ? (1 - lt / 0.75) * 0.55 : 0.12) : 0;
    fxLightLeak.style.opacity = leakOp.toFixed(2);
  }
  if (fxRgbFringe) {
    const rgbOp = (FX_MODE === 'vhs_rgb' || FX_MODE === 'crt_glitch') ? (lt < 0.22 ? (1 - lt / 0.22) * 0.75 : 0.18) : 0;
    fxRgbFringe.style.opacity = rgbOp.toFixed(2);
  }
}

function renderProgressSegs(activeIdx, localProg) {
  const safeIdx = Number.isFinite(Number(activeIdx)) ? Number(activeIdx) : 0;
  hudStep.textContent = `STEP ${safeIdx + 1} / ${Math.max(1, SCENES.length)}`;
  for (let i = 0; i < segFills.length; i++) {
    const pct = i < safeIdx ? 100 : (i === safeIdx ? Math.round(localProg * 100) : 0);
    segFills[i].style.width = pct + '%';
  }
}

function applyCameraAndTransition(sc, lt) {
  const dur = Math.max(0.5, sc.duration || 3.5);
  const lp = clamp01(lt / dur);
  const trans = sc.transition || 'zoom_punch';
  const cam = sc.camera || 'steady';
  let tx = 0, ty = 0, scScale = 1.0, skew = 0, blurPx = 0, op = 1.0, flashOp = 0;

  if (FX_MODE !== 'clean') {
    const tr = clamp01(lt / 0.24);
    const eTr = EASE.snappy(tr);
    if (trans === 'whip_left') {
      tx += (1 - eTr) * 76; skew = (1 - eTr) * -2.5; op = Math.min(1, 0.35 + 0.65 * eTr);
    } else if (trans === 'zoom_punch') {
      scScale *= 1.0 + (1 - eTr) * 0.11; blurPx = (1 - eTr) * 2.5;
    } else if (trans === 'flash_cut') {
      flashOp = lt < 0.13 ? (1 - lt / 0.13) * 0.18 : 0;
    } else if (trans === 'blur_dissolve') {
      blurPx = (1 - eTr) * 4.5; op = eTr;
    }
    if (cam === 'push_in') scScale *= 1.0 + lp * 0.042;
    else if (cam === 'shake_hit' && lt < 0.24) {
      const d = 1 - lt / 0.24;
      tx += Math.sin(lt * 58) * 3.5 * d; ty += Math.cos(lt * 49) * 2.5 * d;
    } else if (cam === 'pan_drift') {
      tx += Math.sin(lp * Math.PI) * 4.5; ty += Math.cos(lp * Math.PI) * -3.5;
    }
  }
  if (cameraRig) {
    cameraRig.style.transform = `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${scScale.toFixed(4)}) skewX(${skew.toFixed(2)}deg)`;
    cameraRig.style.filter = blurPx > 0.1 ? `blur(${blurPx.toFixed(1)}px)` : 'none';
    cameraRig.style.opacity = op.toFixed(3);
  }
  if (fxFlash) fxFlash.style.opacity = flashOp.toFixed(3);
}

function sampleBezier(p0, p1, p2, p3, u) {
  const m = 1 - u;
  return {
    x: m*m*m*p0.x + 3*m*m*u*p1.x + 3*m*u*u*p2.x + u*u*u*p3.x,
    y: m*m*m*p0.y + 3*m*m*u*p1.y + 3*m*u*u*p2.y + u*u*u*p3.y
  };
}

function updateHypitWordPopup(actChunk, t) {
  if (!hypitStamp) return;
  if (!actChunk) { hypitStamp.style.display = 'none'; return; }
  const hlMatch = String(actChunk.html || '').match(/<span class="hl-yellow">(.*?)<\/span>/i);
  const plain = String(actChunk.plain || '');
  const numMatch = plain.match(/\b(\d+[%xXkKmM+★]*|₹[\d,]+|\$[\d,]+|FREE|ZERO|30X|10X|RUST|AI)\b/i);
  const word = (hlMatch && hlMatch[1]) ? hlMatch[1].replace(/<[^>]+>/g, '').trim() : (numMatch ? numMatch[1] : '');
  if (!word || word.length < 2 || word.length > 16) {
    hypitStamp.style.display = 'none';
    return;
  }
  const chunkLt = Math.max(0, t - Number(actChunk.start || 0));
  hypitStamp.style.display = 'block';
  hypitStamp.textContent = word;
  hypitStamp.setAttribute('style', `display:block; ${animCss('jackInTheBox', 0.42, chunkLt)}`);
}

function renderScene(sc, lt, voiceVal, globalT) {
  const dur = Math.max(0.5, sc.duration || 3.5);
  const lp = clamp01(lt / dur);
  const st = sc.type;
  const inkStroke = IS_DARK_THEME ? '#f8fafc' : '#191715';

  const badgePropUri = sc.mood === 'shock' ? (PROPS.bulb || '') : (st === 'cta_closer' ? (PROPS.clapper || '') : '');
  // Self-drawing ink underline under scene accent phrase for Claude / Ink Press warmth
  const ulDraw = EASE.snappy(clamp01((lt - 0.16) / 0.42));
  const accentHtml = sc.accent
    ? `<span class="head-accent">${esc(sc.accent)}
         <svg viewBox="0 0 220 14" preserveAspectRatio="none" style="position:absolute;left:-4%;bottom:-4px;width:108%;height:11px;overflow:visible;">
           <path d="M 4 9 Q 110 2 216 8" fill="none" stroke="var(--red)" stroke-width="3.2" stroke-linecap="round"
                 stroke-dasharray="230" stroke-dashoffset="${((1 - ulDraw) * 230).toFixed(1)}"/>
         </svg>
       </span>`
    : '';
  const headHtml = `
    <div class="scene-head" style="${animCss('backInDown', 0.50, lt)}">
      ${sc.badge ? `<div class="head-badge">${badgePropUri ? `<img src="${badgePropUri}" style="width:14px;height:14px;object-fit:contain;"/>` : ''}<span>${esc(sc.badge)}</span></div>` : ''}
      <div class="head-main">${esc(sc.headline || '')}</div>
      ${accentHtml}
    </div>`;

  const bubbleMap = { hook: 'WAIT!', shock: 'NO WAY!', explain: 'WATCH', point: 'LOOK ->', chart: 'UP 30X!', type: 'RUN IT!', win: 'DONE!' };
  const useSingleOpenDock = (THEME === 'stickman' && CHAR_ENABLED && st !== 'media_tour_zoom' && st !== 'media_showcase' && st !== 'comic_story_panels' && st !== 'whiteboard_desk_story');
  const actorDockHtml = useSingleOpenDock
    ? `<div class="stage-actor-dock">${buildCharacterSvg({
         t: globalT, lt: lt, voice: voiceVal, style: CHAR_STYLE, mood: sc.mood || 'explain',
         darkBg: IS_DARK_THEME, fullStage: true, bubbleText: bubbleMap[sc.mood || 'explain'] || ''
       })}</div>`
    : '';

  // ===================== NEW A: INK UNDERLINE & STICKY NOTE OPENER (Portrait Approved + Claude Paper) =====================
  if (st === 'ink_underline_opener') {
    const notes = (sc.notes || sc.rows || [
      { title: 'Old Method', sub: 'Slow & Manual' },
      { title: sc.card_title || 'New Engine', sub: 'Automated Flow' }
    ]).slice(0, 2);
    const flyP = EASE.smooth(clamp01((lt - 0.35) / Math.max(0.6, dur * 0.45)));
    const arrowDraw = EASE.snappy(clamp01((lt - 0.25) / 0.42));
    const slotTitle = sc.card_mode || '1-CLICK LIVE';
    const stickX = 142 + flyP * 16;
    const stickY = 58 + Math.sin(flyP * Math.PI) * -12;
    const thumbUri = (MEDIA[0] && MEDIA[0].uri) ? MEDIA[0].uri : (PROPS.bulb || '');

    sceneLayer.innerHTML = headHtml + `
      <div class="ink-opener-wrap">
        <div class="ink-sticky-stage">
          <!-- Static back sticky note -->
          <div class="sticky-note" style="left:6px; top:56px; transform:rotate(-4deg); opacity:${clamp01(lt / 0.24).toFixed(2)};">
            <div style="font-size:10px;font-weight:900;color:var(--red);">OLD WAY</div>
            <div style="font-size:12.5px;font-weight:900;line-height:1.2;">${esc(notes[0].title || notes[0].label || 'Manual Setup')}</div>
            <div style="font-size:10px;color:var(--muted);font-weight:700;">${esc(notes[0].sub || notes[0].status || 'Hours lost')}</div>
          </div>
          <!-- Animated flying sticky note sliding across clean center lane -->
          <div class="sticky-note" style="left:${stickX.toFixed(1)}px; top:${stickY.toFixed(1)}px; width:132px; transform:rotate(${(3 - flyP * 2.5).toFixed(1)}deg); z-index:6; background:#FFFFFF; border-color:var(--accent);">
            <div style="font-size:10px;font-weight:900;color:var(--accent);">UPGRADED</div>
            <div style="font-size:12.5px;font-weight:900;line-height:1.2;">${esc(notes[1] ? (notes[1].title || notes[1].label) : 'Fast Engine')}</div>
            <div style="font-size:10px;color:var(--green);font-weight:800;">✓ ${esc(notes[1] ? (notes[1].sub || notes[1].status) : 'Instant')}</div>
          </div>
          <!-- Top curved hand-drawn ink arrow clearly visible above sticky notes -->
          <svg viewBox="0 0 444 224" width="100%" height="100%" style="position:absolute;inset:0;pointer-events:none;z-index:8;overflow:visible;">
            <path d="M 88 46 Q 214 4 348 38" fill="none" stroke="${inkStroke}" stroke-width="2.8" stroke-linecap="round"
                  stroke-dasharray="280" stroke-dashoffset="${((1 - arrowDraw) * 280).toFixed(1)}"/>
            ${arrowDraw > 0.8 ? `<path d="M 336 29 L 348 38 L 334 45" fill="none" stroke="${inkStroke}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>` : ''}
          </svg>
          <!-- Dashed Target Container -->
          <div class="dashed-target-slot">
            ${thumbUri ? `<img src="${thumbUri}" style="width:56px;height:56px;border-radius:10px;object-fit:cover;border:1px solid var(--card-border);margin-bottom:6px;"/>` : ''}
            <div style="font-size:11px;font-weight:900;color:var(--accent);">${esc(slotTitle)}</div>
            <div style="font-size:10px;color:var(--muted);font-weight:700;margin-top:2px;">${esc(sc.card_title || 'Ready Now')}</div>
          </div>
        </div>
        <div style="font-family:'StudioHand',serif; font-size:24px; color:var(--muted); font-weight:700; opacity:${clamp01((lt - 0.5)/0.3).toFixed(2)};">
          ${esc(sc.sub_text || 'Clean speed without manual friction.')}
        </div>
      </div>` + actorDockHtml;
    return;
  }

  // ===================== NEW B: WHITEBOARD DESK VIGNETTE STORY (Approved Motion Sheet) =====================
  if (st === 'whiteboard_desk_story') {
    const isSolve = lp > 0.45;
    const phaseSvg = buildDeskVignetteSvg({ t: globalT, voice: voiceVal, phase: isSolve ? 'solve' : 'struggle', darkBg: IS_DARK_THEME, accent: 'var(--accent)' });
    const oldText = sc.old_label || 'Manual setup takes hours';
    const newText = sc.new_label || 'Automated pipeline finishes in seconds';
    bodyHtml = `
      <div class="whiteboard-card" style="${animCss('flipInX', 0.46, lt)}">
        <div class="wb-toggle-row">
          <span class="wb-phase-pill" style="background:${isSolve ? 'var(--green-soft)' : 'var(--red-soft)'}; color:${isSolve ? 'var(--green)' : 'var(--red)'};">
            ${isSolve ? '✓ WITH AUTOMATION' : '✕ WITHOUT IT'}
          </span>
          <span style="font-size:11px;font-weight:800;color:var(--muted);">${esc(isSolve ? newText : oldText)}</span>
        </div>
        <div style="width:100%;height:208px;display:flex;align-items:center;justify-content:center;">
          ${phaseSvg}
        </div>
        <div style="width:100%;height:4px;border-radius:99px;background:var(--card-border);overflow:hidden;">
          <div style="height:100%;width:${Math.round(lp * 100)}%;background:${isSolve ? 'var(--green)' : 'var(--red)'};"></div>
        </div>
      </div>`;

  // ===================== NEW C: CUBOID TURN 3D (HyperFrames cuboid-carousel) =====================
  } else if (st === 'cuboid_turn_3d') {
    const rawFaces = (sc.faces || sc.cards || sc.layers || []).slice(0, 3);
    while (rawFaces.length < 3) rawFaces.push({ tag: `0${rawFaces.length+1}`, title: `Module ${rawFaces.length+1}`, sub: 'Built-in core' });
    let rotY = 0;
    if (lp < 0.34) rotY = 0;
    else if (lp < 0.67) rotY = -90 * easeInOutCubic((lp - 0.34) / 0.18);
    else rotY = -90 - 90 * easeInOutCubic((lp - 0.67) / 0.18);
    const tiltX = -7 + Math.sin(lt * 2.0) * 3;
    const faceRots = [0, 90, 180];
    const facesHtml = rawFaces.map((f, idx) => {
      const mItem = MEDIA[idx % Math.max(1, MEDIA.length)];
      const mUri = (mItem && mItem.uri) ? mItem.uri : '';
      const propIco = [PROPS.bulb, PROPS.oss, PROPS.clapper][idx % 3];
      return `
        <div class="cuboid-face" style="transform: rotateY(${faceRots[idx]}deg) translateZ(133px);">
          <div style="flex:1;position:relative;overflow:hidden;background:rgba(128,128,128,0.06);display:flex;align-items:center;justify-content:center;">
            ${mUri ? `<img src="${mUri}" style="width:100%;height:100%;object-fit:contain;"/>` : (propIco ? `<img src="${propIco}" style="width:84px;height:84px;object-fit:contain;"/>` : `<div style="font-size:48px;">${iconGlyph(f.icon || 'spark')}</div>`)}
            <div style="position:absolute;top:10px;left:10px;padding:3px 9px;border-radius:999px;background:var(--accent);color:#fff;font-size:9px;font-weight:900;">${esc(f.tag || `SIDE 0${idx+1}`)}</div>
          </div>
          <div style="padding:11px 14px;border-top:1px solid var(--card-border);background:var(--card-bg);">
            <div style="font-size:15px;font-weight:900;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(f.title || f.label || '')}</div>
            <div style="font-size:11px;color:var(--muted);font-weight:700;margin-top:2px;">${esc(f.sub || '')}</div>
          </div>
        </div>`;
    }).join('');
    bodyHtml = `
      <div style="display:flex;flex-direction:column;align-items:center;">
        <div class="cuboid-viewport">
          <div class="cuboid-box" style="transform: translateZ(-133px) rotateX(${tiltX.toFixed(1)}deg) rotateY(${rotY.toFixed(1)}deg);">
            ${facesHtml}
          </div>
        </div>
        <div class="car3d-reflection" style="width:220px;height:24px;"></div>
      </div>`;

  // ===================== NEW D: TAKRAM RADIAL INFOGRAPHIC + ROUTE ARC (Huashu + Flight) =====================
  } else if (st === 'takram_radial_infographic') {
    const heroStat = String(sc.hero_stat || sc.big || '10x');
    const heroLabel = String(sc.hero_label || 'EFFICIENCY GAIN');
    const fromLabel = String(sc.from_label || 'Manual Setup');
    const toLabel = String(sc.to_label || 'Automated Flow');
    const ringP = easeOutCubic(clamp01((lt - 0.10) / Math.max(0.6, dur * 0.45)));
    const ovalDraw = EASE.snappy(clamp01((lt - 0.25) / 0.48));
    const routeP = EASE.smooth(clamp01((lt - 0.28) / Math.max(0.7, dur * 0.52)));
    const outerCirc = 2 * Math.PI * 52;
    const innerCirc = 2 * Math.PI * 38;
    const pctNum = Math.round(94 * ringP);
    const rp0 = { x: 26, y: 54 }, rp1 = { x: 130, y: 8 }, rp2 = { x: 240, y: 8 }, rp3 = { x: 354, y: 54 };
    const routePt = sampleBezier(rp0, rp1, rp2, rp3, routeP);
    const routeD = `M ${rp0.x} ${rp0.y} C ${rp1.x} ${rp1.y}, ${rp2.x} ${rp2.y}, ${rp3.x} ${rp3.y}`;
    bodyHtml = `
      <div class="takram-wrap">
        <div class="takram-top-grid">
          <svg viewBox="0 0 130 130" width="130" height="130">
            <circle cx="65" cy="65" r="52" fill="none" stroke="var(--card-border)" stroke-width="10"/>
            <circle cx="65" cy="65" r="52" fill="none" stroke="var(--green)" stroke-width="10" stroke-linecap="round"
                    transform="rotate(-90 65 65)" stroke-dasharray="${outerCirc.toFixed(1)}" stroke-dashoffset="${(outerCirc * (1 - 0.94 * ringP)).toFixed(1)}"/>
            <circle cx="65" cy="65" r="38" fill="none" stroke="var(--card-border)" stroke-width="8"/>
            <circle cx="65" cy="65" r="38" fill="none" stroke="var(--accent)" stroke-width="8" stroke-linecap="round"
                    transform="rotate(-90 65 65)" stroke-dasharray="${innerCirc.toFixed(1)}" stroke-dashoffset="${(innerCirc * (1 - 0.78 * ringP)).toFixed(1)}"/>
            <text x="65" y="71" font-family="StudioPoster, sans-serif" font-size="24" fill="${inkStroke}" text-anchor="middle">${pctNum}%</text>
          </svg>
          <div style="position:relative; padding:6px;">
            <div style="font-size:10px;font-weight:900;letter-spacing:0.9px;color:var(--muted);">${esc(heroLabel)}</div>
            <div style="position:relative;display:inline-block;margin-top:4px;padding:6px 20px;">
              <div style="font-family:'StudioPoster',sans-serif;font-size:44px;line-height:1;color:var(--accent);">${esc(heroStat)}</div>
              <svg viewBox="0 0 180 76" preserveAspectRatio="none" style="position:absolute;inset:-6px;width:calc(100% + 12px);height:calc(100% + 12px);overflow:visible;pointer-events:none;">
                <ellipse cx="90" cy="38" rx="82" ry="31" fill="none" stroke="var(--red)" stroke-width="3"
                         stroke-dasharray="400" stroke-dashoffset="${((1 - ovalDraw) * 400).toFixed(1)}"/>
              </svg>
            </div>
            <div style="font-size:11.5px;color:var(--muted);font-weight:700;margin-top:6px;">${esc(sc.sub_text || 'Verified speed & workflow jump')}</div>
          </div>
        </div>
        <div class="takram-route-card">
          <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:900;margin-bottom:4px;">
            <span style="color:var(--red);">● ${esc(fromLabel)}</span>
            <span style="color:var(--green);">★ ${esc(toLabel)}</span>
          </div>
          <svg viewBox="0 0 380 68" width="100%" height="64">
            <path d="${routeD}" fill="none" stroke="var(--card-border)" stroke-width="3" stroke-dasharray="6 5"/>
            <path d="${routeD}" fill="none" stroke="var(--accent-2)" stroke-width="4" stroke-linecap="round"
                  stroke-dasharray="400" stroke-dashoffset="${((1 - routeP) * 400).toFixed(1)}"/>
            <circle cx="${rp0.x}" cy="${rp0.y}" r="6" fill="var(--red)"/>
            <circle cx="${rp3.x}" cy="${rp3.y}" r="7" fill="var(--green)"/>
            <circle cx="${routePt.x.toFixed(1)}" cy="${routePt.y.toFixed(1)}" r="9" fill="var(--accent)" stroke="#ffffff" stroke-width="2.5"/>
          </svg>
        </div>
      </div>`;

  // ===================== NEW E: DECK DEAL GRID + INK STAMP (Shotcraft + Ink Press) =====================
  } else if (st === 'deck_deal_grid') {
    const items = (sc.items || sc.cards || []).slice(0, 3);
    while (items.length < 3) items.push({ title: `Feature ${items.length + 1}`, sub: 'Built-in tool', num: String(items.length + 1) });
    const stampTxt = String(sc.stamp_text || 'VERIFIED FREE');
    const stampLt = Math.max(0, lt - dur * 0.56);
    const tilts = [-1.8, 1.4, -1.2];
    const cardsHtml = items.map((it, idx) => {
      const p = EASE.overshoot(clamp01((lt - (0.10 + idx * 0.24)) / 0.34));
      const dropY = (1 - p) * -42;
      return `
        <div class="dealt-card" style="opacity:${clamp01(p).toFixed(2)}; transform:translateY(${dropY.toFixed(1)}px) rotate(${(tilts[idx] * p).toFixed(1)}deg);">
          <div style="width:36px;height:36px;border-radius:10px;background:${['var(--accent)','var(--accent-2)','var(--green)'][idx % 3]};color:#fff;font-weight:900;font-size:15px;display:flex;align-items:center;justify-content:center;flex-shrink:0;">
            ${esc(it.num || (idx + 1))}
          </div>
          <div style="min-width:0;flex:1;">
            <div style="font-size:15px;font-weight:900;line-height:1.15;">${esc(it.title || it.label || '')}</div>
            ${it.sub ? `<div style="font-size:11.5px;color:var(--muted);font-weight:700;margin-top:2px;">${esc(it.sub)}</div>` : ''}
          </div>
          <div style="color:var(--green);font-weight:900;font-size:15px;">✓</div>
        </div>`;
    }).join('');
    bodyHtml = `
      <div class="deck-stage">
        ${cardsHtml}
        ${lp > 0.55 ? `<div class="rubber-stamp" style="${animCss('jackInTheBox', 0.35, stampLt)}">${esc(stampTxt)}</div>` : ''}
      </div>`;

  // ===================== MEDIA TOUR ZOOM (Upscaled + Floating Cutout + Focal Zoom Loupe + Split Wipe) =====================
  } else if (st === 'media_tour_zoom' || st === 'media_showcase') {
    const mIdx = Math.min(Math.max(0, Number(sc.media_index || 0)), Math.max(0, MEDIA.length - 1));
    const item = MEDIA[mIdx] || { uri: '', frames: [], is_animated: false, label: 'Live Preview', cutout_uri: '', focal_uri: '' };
    const altItem = MEDIA.length > 1 ? MEDIA[(mIdx + 1) % MEDIA.length] : null;
    const isAnim = Boolean(item.is_animated && item.frames && item.frames.length > 1);
    const useFocal = Boolean(sc.use_cutout && item.focal_uri && lp > 0.36 && !isAnim);
    const frameSrc = isAnim
      ? item.frames[Math.floor(lt * 12) % item.frames.length]
      : (useFocal ? item.focal_uri : (item.uri || ''));
    const floatCutoutUri = !isAnim ? (item.cutout_uri || '') : '';

    const p = easeOutBack(clamp01(lt / 0.34));
    const tiltY = Math.sin(lp * Math.PI * 1.3) * (THEME === 'carousel3d' ? 8.5 : 4.0);
    const spots = [ { x: 30, y: 28, z: 1.05 }, { x: 66, y: 48, z: 1.22 }, { x: 44, y: 70, z: 1.14 } ];
    const segF = lp * (spots.length - 1);
    const sA = Math.min(spots.length - 1, Math.floor(segF));
    const sB = Math.min(spots.length - 1, sA + 1);
    const uS = easeInOutCubic(segF - sA);
    const curX = spots[sA].x + (spots[sB].x - spots[sA].x) * uS;
    const curY = spots[sA].y + (spots[sB].y - spots[sA].y) * uS;
    const zScale = isAnim ? (1.01 + lp * 0.04) : (spots[sA].z + (spots[sB].z - spots[sA].z) * uS);
    const panX = isAnim ? 0 : (50 - curX) * 0.25;
    const panY = isAnim ? 0 : (50 - curY) * 0.22;
    const clickPulse = lp > 0.68 ? clamp01((lp - 0.72) / 0.16) : clamp01((lp - 0.34) / 0.16);
    const isClick = (lp > 0.32 && lp < 0.38) || (lp > 0.70 && lp < 0.76);
    const doCompare = Boolean(sc.compare && altItem && altItem.uri && !isAnim);
    const wipePct = 22 + 56 * (0.5 - 0.5 * Math.cos(lp * Math.PI * 1.4));
    const showFilmstrip = (THEME === 'carousel3d' || FX_MODE === 'lemo_cinema');

    let compareHtml = '';
    if (doCompare) {
      compareHtml = `
        <div style="position:absolute;inset:0;clip-path:inset(0 ${(100 - wipePct).toFixed(1)}% 0 0);pointer-events:none;background:var(--card-bg);">
          <img src="${altItem.uri}" style="width:100%;height:100%;object-fit:contain;"/>
        </div>
        <div style="position:absolute;top:0;bottom:0;left:${wipePct.toFixed(1)}%;width:2.5px;background:var(--accent);pointer-events:none;z-index:6;">
          <div style="position:absolute;top:50%;left:-11px;width:24px;height:24px;border-radius:50%;background:var(--accent);color:#fff;font-size:11px;font-weight:900;display:flex;align-items:center;justify-content:center;">↔</div>
        </div>`;
    }

    sceneLayer.innerHTML = headHtml + `
      <div class="tour-stage" style="opacity:${clamp01(p).toFixed(2)}; transform: translateY(${((1 - p) * 26).toFixed(1)}px) perspective(980px) rotateY(${tiltY.toFixed(2)}deg);">
        <div class="browser-frame">
          <div class="browser-top">
            <div class="browser-dots"><span style="background:#ef4444;"></span><span style="background:#f59e0b;"></span><span style="background:#22c55e;"></span></div>
            <div style="font-size:9.5px;font-weight:800;color:var(--muted);">${esc(item.label || CLEAN_BRAND)}</div>
            <div style="font-size:9px;font-weight:900;color:var(--accent);">HD</div>
          </div>
          ${showFilmstrip ? '<div class="filmstrip-sprockets"></div>' : ''}
          <div class="tour-viewport">
            ${frameSrc ? `<img class="main-shot" src="${frameSrc}" style="transform: translate(${panX.toFixed(1)}%, ${panY.toFixed(1)}%) scale(${zScale.toFixed(3)});"/>` : `<div style="padding:48px;text-align:center;color:var(--muted);font-weight:800;">Visual Spotlight Stage</div>`}
            ${compareHtml}
            ${isAnim ? '<div class="demo-live-pill"><span>●</span><span>LIVE DEMO</span></div>' : ''}
            ${!doCompare ? `<div class="loupe-ring" style="left:${curX.toFixed(1)}%;top:${curY.toFixed(1)}%;"></div>${cursorSvgHtml(curX, curY, isClick, clickPulse)}` : ''}
          </div>
          ${showFilmstrip ? '<div class="filmstrip-sprockets"></div>' : ''}
        </div>
        <div class="car3d-reflection" style="width:82%; height:22px; margin-top:-2px;"></div>
        ${floatCutoutUri ? `<img class="floating-cutout-badge" src="${floatCutoutUri}" style="transform: translateY(${(Math.sin(lt * 3.1) * 5).toFixed(1)}px) rotate(${(Math.cos(lt * 2.2) * 3).toFixed(1)}deg);"/>` : ''}
        <div class="media-chip"><span>✨</span><span>${esc(sc.caption_chip || item.label || 'Live Feature Tour')}</span></div>
      </div>`;
    return;

  // ===================== ALL OTHER SUPPORTED VISUAL ARCHETYPES =====================
  } else if (st === 'code_diff_studio') {
    const oldLines = (sc.old_lines || ['- manual config setup...', '- slow sequential loops']).slice(0, 2);
    const newLines = (sc.new_lines || ['+ auto-configured pipeline', '+ 30x parallel engine ready']).slice(0, 2);
    const pCard = EASE.snappy(clamp01(lt / 0.35));
    const sweepP = EASE.smooth(clamp01((lt - 0.35) / Math.max(0.6, dur * 0.45)));
    bodyHtml = `
      <div class="codediff-card" style="opacity:${pCard.toFixed(2)}; transform:translateY(${((1 - pCard) * 24).toFixed(1)}px);">
        <div class="codediff-top">
          <div class="browser-dots"><span style="background:#f85149;"></span><span style="background:#f59e0b;"></span><span style="background:#3fb950;"></span></div>
          <div style="font-family:Consolas,monospace;font-size:10px;color:#a8a29e;">${esc(sc.filename || 'workflow.diff')}</div>
          <div style="font-size:9.5px;font-weight:900;color:#4ade80;">UPGRADED</div>
        </div>
        <div style="padding:8px 0;">
          ${oldLines.map((ln, i) => `<div class="diff-line diff-del" style="opacity:${clamp01((lt - i * 0.14) / 0.2).toFixed(2)}; text-decoration:${sweepP > 0.3 ? 'line-through' : 'none'};"><span>-</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(String(ln).replace(/^[+-]\s*/,''))}</span></div>`).join('')}
          <div style="height:2px;width:${Math.round(sweepP * 100)}%;background:linear-gradient(90deg, #f85149, #3fb950);margin:6px 0;"></div>
          ${newLines.map((ln, i) => {
            const lpLine = EASE.snappy(clamp01((lt - (0.48 + i * 0.25)) / 0.28));
            return `<div class="diff-line diff-add" style="opacity:${lpLine.toFixed(2)}; transform:translateX(${((1 - lpLine) * -18).toFixed(1)}px);"><span>+</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(String(ln).replace(/^[+-]\s*/,''))}</span></div>`;
          }).join('')}
        </div>
        ${cursorSvgHtml(78, 35 + sweepP * 44, lp > 0.55 && lp < 0.65, clamp01((lp - 0.56) / 0.16))}
      </div>`;
  } else if (st === 'ai_chat_demo') {
    const promptTxt = String(sc.prompt_text || 'Build a faster workflow in seconds');
    const typedLen = Math.max(1, Math.round(promptTxt.length * clamp01(lt / Math.max(0.55, dur * 0.32))));
    const replyReady = lp > 0.38;
    const chips = (sc.reply_chips || ['⚡ Instant Output', '✓ Zero Manual Work', '★ Open Access']).slice(0, 3);
    const notifShow = EASE.overshoot(clamp01((lp - 0.60) / 0.22));
    bodyHtml = `
      <div class="liquid-glass-stage">
        <div class="ios-notif-banner" style="opacity:${notifShow.toFixed(2)}; transform:translateY(${((1 - notifShow) * -16).toFixed(1)}px) scale(${(0.92 + 0.08 * notifShow).toFixed(3)});">
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="width:24px;height:24px;border-radius:7px;background:var(--accent);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:12px;">✦</span>
            <div><div style="font-size:11.5px;font-weight:900;">${esc(sc.notif_title || 'Pipeline Complete')}</div><div style="font-size:9.5px;color:var(--muted);font-weight:700;">${esc(sc.notif_sub || 'Ready to ship')}</div></div>
          </div>
          <span style="font-size:9.5px;font-weight:900;color:var(--green);">NOW</span>
        </div>
        <div class="chat-prompt-pill" style="${animCss('flipInX', 0.45, lt)}">${esc(promptTxt.slice(0, typedLen))}${typedLen < promptTxt.length ? '▌' : ''}</div>
        <div class="chat-reply-card" style="opacity:${clamp01((lp - 0.25) / 0.22).toFixed(2)};">
          <div style="font-size:11px;font-weight:900;color:var(--accent);">${replyReady ? '✦ AI RESPONSE READY' : '✦ GENERATING...'}</div>
          ${replyReady ? `<div style="font-size:13.5px;font-weight:800;line-height:1.3;">${esc(sc.reply_text || 'Workflow automated cleanly without manual overhead.')}</div><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:2px;">${chips.map((c, idx) => `<span style="padding:4px 9px;border-radius:999px;background:var(--accent-soft);color:var(--accent);font-size:10px;font-weight:900;opacity:${clamp01((lp - (0.42 + idx * 0.10)) / 0.14).toFixed(2)};">${esc(c)}</span>`).join('')}</div>` : `<div style="font-size:18px;letter-spacing:4px;color:var(--muted);">•••</div>`}
        </div>
      </div>`;
  } else if (st === 'comic_story_panels') {
    const panels = (sc.panels || [
      { title: 'Old Problem', sub: 'Hours lost switching tools', sfx: 'UGHH!' },
      { title: 'Host Reaction', sub: 'Wait — really?', sfx: 'NO WAY!' },
      { title: 'AI Partner', sub: 'Done in 1 click!', sfx: 'DONE!' }
    ]).slice(0, 3);
    const actIdx = Math.min(2, Math.floor(lp * 3));
    const hostSvg = buildCharacterSvg({ t: globalT, lt: lt, voice: voiceVal, style: CHAR_STYLE, mood: 'shock', darkBg: IS_DARK_THEME, fullStage: true, facing: 1, bubbleText: 'HOW?!' });
    const botStyle = CHAR_STYLE === 'bot' ? 'pixel' : 'bot';
    const coHostSvg = buildCharacterSvg({ t: globalT, lt: lt, voice: voiceVal * 0.8, style: botStyle, mood: 'explain', darkBg: IS_DARK_THEME, fullStage: true, facing: -1, bubbleText: 'EASY!' });
    bodyHtml = `
      <div class="comic-grid">
        <div class="comic-panel wide" style="${animCss('flipInX', 0.48, lt)}; border-color:${actIdx === 0 ? 'var(--accent)' : 'var(--card-border)'};">
          <div style="flex:1;"><span class="comic-sfx-burst">${esc(panels[0].sfx || 'WAIT!')}</span><div style="font-size:16px;font-weight:900;margin-top:6px;">${esc(panels[0].title)}</div><div style="font-size:11.5px;color:var(--muted);font-weight:700;">${esc(panels[0].sub)}</div></div>
          ${PROPS.bulb ? `<img src="${PROPS.bulb}" style="width:52px;height:52px;object-fit:contain;"/>` : ''}
        </div>
        <div class="comic-panel" style="opacity:${clamp01((lp - 0.18) / 0.2).toFixed(2)}; border-color:${actIdx === 1 ? 'var(--accent)' : 'var(--card-border)'};">
          <div style="display:flex;justify-content:space-between;align-items:center;"><span style="font-size:10px;font-weight:900;color:var(--accent);">${esc(panels[1].title)}</span><span class="comic-sfx-burst" style="background:var(--accent);">${esc(panels[1].sfx || 'NO WAY!')}</span></div>
          <div style="width:100%;height:112px;display:flex;justify-content:center;">${hostSvg}</div>
        </div>
        <div class="comic-panel" style="opacity:${clamp01((lp - 0.36) / 0.2).toFixed(2)}; border-color:${actIdx === 2 ? 'var(--green)' : 'var(--card-border)'};">
          <div style="display:flex;justify-content:space-between;align-items:center;"><span style="font-size:10px;font-weight:900;color:var(--green);">${esc(panels[2].title)}</span><span class="comic-sfx-burst" style="background:#16a34a;">${esc(panels[2].sfx || 'WIN!')}</span></div>
          <div style="width:100%;height:112px;display:flex;justify-content:center;">${coHostSvg}</div>
        </div>
      </div>`;
  } else if (st === 'apple_money_impact') {
    const heroStat = String(sc.hero_stat || '$10,000');
    const mNum = heroStat.match(/(\d[\d,.]*)/);
    const progCount = easeOutCubic(clamp01(lt / Math.max(0.65, dur * 0.55)));
    let shownCounter = heroStat;
    if (mNum) {
      const targetV = parseFloat(mNum[1].replace(/,/g, '')) || 100;
      const nowV = Math.round(targetV * progCount);
      shownCounter = heroStat.replace(mNum[1], mNum[1].includes(',') ? nowV.toLocaleString() : String(nowV));
    }
    const burstP = easeOutCubic(clamp01((lp - 0.52) / 0.45));
    let burstHtml = '';
    for (let i = 0; i < 14; i++) {
      const ang = i * 2.3999632;
      const dist = (84 + (i % 3) * 28) * burstP;
      const bx = 50 + Math.cos(ang) * (dist * 0.45);
      const by = 50 + Math.sin(ang) * (dist * 0.36);
      const op = burstP > 0.05 ? (1 - burstP * 0.65) : 0;
      burstHtml += `<div class="money-burst-token" style="left:${bx.toFixed(1)}%;top:${by.toFixed(1)}%;opacity:${op.toFixed(2)};transform:translate(-50%,-50%) scale(${(0.5 + 0.6 * burstP).toFixed(2)});">${i % 2 === 0 ? '★' : '$'}</div>`;
    }
    let wavePath = 'M 10 30 ';
    for (let x = 10; x <= 370; x += 12) {
      const amp = (4 + voiceVal * 20) * Math.sin(x * 0.045 + globalT * 11) * Math.sin((x / 380) * Math.PI);
      wavePath += `L ${x} ${(30 + amp).toFixed(1)} `;
    }
    bodyHtml = `
      <div class="money-stage" style="${animCss('tada', 0.72, Math.max(0, lt - dur * 0.48))}">
        ${burstHtml}
        <div style="font-size:10px;font-weight:900;letter-spacing:1.1px;color:var(--muted);">${esc(sc.hero_label || 'MEASURED RESULT')}</div>
        <div class="money-counter-val">${esc(shownCounter)}</div>
        <svg viewBox="0 0 380 60" width="100%" height="56" style="position:relative;z-index:4;"><path d="${wavePath}" fill="none" stroke="var(--green)" stroke-width="3" stroke-linecap="round"/></svg>
        <div style="font-size:12.5px;font-weight:800;color:var(--muted);position:relative;z-index:4;">${esc(sc.sub_text || 'Zero bloat · Verified workflow')}</div>
      </div>`;
  } else if (st === 'carousel_stage_3d') {
    const rawCards = (sc.cards || sc.items || []).slice(0, 3);
    while (rawCards.length < 3) rawCards.push({ title: `Feature ${rawCards.length + 1}`, sub: 'Built-in studio module', tag: 'MODULE' });
    let activePos = 0;
    if (lp < 0.34) activePos = 0;
    else if (lp < 0.67) activePos = easeInOutCubic((lp - 0.34) / 0.16);
    else activePos = 1 + easeInOutCubic((lp - 0.67) / 0.16);
    const activeIdx = Math.round(activePos);
    const pEnter = easeOutBack(clamp01(lt / 0.32));
    const cardsHtml = rawCards.map((c, idx) => {
      const offset = idx - activePos;
      const dist = Math.abs(offset);
      const tx = offset * 126, tz = -dist * 95, ry = -offset * 24, scCard = Math.max(0.76, 1.0 - dist * 0.16);
      const zIdx = Math.round(20 - dist * 8), bright = Math.max(0.72, 1.0 - dist * 0.18);
      const mItem = MEDIA[idx % Math.max(1, MEDIA.length)];
      const mUri = (mItem && mItem.uri) ? mItem.uri : '';
      const fallbackIco = [PROPS.bulb, PROPS.oss, PROPS.clapper][idx % 3];
      const visualContent = mUri ? `<img src="${mUri}"/>` : `<div style="display:flex;flex-direction:column;align-items:center;gap:8px;padding:18px;text-align:center;">${fallbackIco ? `<img src="${fallbackIco}" style="width:66px;height:66px;object-fit:contain;"/>` : ''}<div style="font-size:20px;font-weight:900;color:var(--accent);">${esc(c.tag || `0${idx+1}`)}</div></div>`;
      const sheenX = dist < 0.3 ? (-40 + ((lt * 130) % 210)) : -120;
      return `<div class="car3d-card ${dist < 0.25 ? 'is-hero' : ''}" style="z-index:${zIdx}; filter:brightness(${bright.toFixed(2)}); transform: translateX(${tx.toFixed(1)}px) translateZ(${tz.toFixed(1)}px) rotateY(${ry.toFixed(1)}deg) scale(${scCard.toFixed(3)});"><div class="car3d-media">${visualContent}<div style="position:absolute;top:10px;left:10px;padding:3px 9px;border-radius:999px;background:var(--accent);color:#fff;font-size:9px;font-weight:900;">${esc(c.tag || `STAGE ${idx+1}`)}</div><div class="car3d-sheen" style="transform:translateX(${sheenX.toFixed(0)}%);"></div></div><div class="car3d-foot"><div style="font-size:15px;font-weight:900;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(c.title || c.label || '')}</div><div style="font-size:11px;font-weight:600;color:var(--muted);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(c.sub || '')}</div></div></div>`;
    }).join('');
    bodyHtml = `<div style="display:flex;flex-direction:column;align-items:center;opacity:${clamp01(pEnter).toFixed(2)};transform:scale(${(0.9+0.1*pEnter).toFixed(3)});"><div class="car3d-deck-stage">${cardsHtml}</div><div class="car3d-reflection"></div><div class="car3d-dots">${[0,1,2].map(d=>`<div class="car3d-dot ${d===activeIdx?'active':''}"></div>`).join('')}</div></div>`;
  } else if (st === 'exploded_3d_stack') {
    const layers = (sc.layers || []).slice(0, 3);
    while (layers.length < 3) layers.push({ title: ['Core Layer', 'Logic Mesh', 'Instant Output'][layers.length], sub: 'Modular execution' });
    const explodeP = easeOutBack(clamp01((lt - 0.10) / 0.55));
    const floatY = Math.sin(lt * 2.2) * 5, tiltX = 21 + Math.sin(lt * 1.4) * 3.5, tiltY = -18 + Math.cos(lt * 1.2) * 4.5;
    const activeLayer = Math.min(2, Math.floor(lp * 3));
    const mediaHero = (MEDIA[0] && MEDIA[0].uri) ? `<img src="${MEDIA[0].uri}"/>` : `<div style="width:100%;height:100%;background:linear-gradient(135deg,#1c1917,#292524);padding:14px;display:flex;flex-direction:column;justify-content:space-between;color:#f5f0e6;"><div style="font-size:10px;font-weight:900;color:var(--accent);">⚡ ENGINE CORE</div><div style="font-size:11px;">${esc(layers[0].title)}</div></div>`;
    const calloutHtml = layers.map((ly, idx) => `<div class="exp-tag-card ${idx === activeLayer ? 'lit' : ''}" style="opacity:${clamp01((lt - idx * 0.16) / 0.25).toFixed(2)};"><div style="font-size:9px;font-weight:900;color:var(--accent);">LAYER 0${idx+1}</div><div style="font-size:12.5px;font-weight:900;margin-top:2px;">${esc(ly.title)}</div><div style="font-size:10px;font-weight:600;color:var(--muted);margin-top:2px;">${esc(ly.sub)}</div></div>`).join('');
    bodyHtml = `<div class="exploder-wrap"><div class="exploder-stage"><div class="exploder-card-base" style="transform: translateY(${floatY.toFixed(1)}px) rotateX(${tiltX.toFixed(1)}deg) rotateY(${tiltY.toFixed(1)}deg);"><div class="exp-layer exp-aura" style="transform: translateZ(${(-16*explodeP).toFixed(1)}px) scale(1.06);"></div><div class="exp-layer exp-media" style="transform: translateZ(${(18*explodeP).toFixed(1)}px);">${mediaHero}</div><div class="exp-layer exp-glass" style="transform: translateZ(${(52*explodeP).toFixed(1)}px);"><div style="display:flex;justify-content:space-between;font-size:9.5px;font-weight:900;color:#fff;"><span>✦ ${esc(layers[1].title)}</span><span style="color:#4ade80;">ACTIVE</span></div><div style="height:6px;width:100%;border-radius:99px;background:rgba(255,255,255,0.2);overflow:hidden;"><div style="height:100%;width:${Math.round(clamp01(lt/(dur*0.7))*100)}%;background:var(--accent);"></div></div></div><div class="exp-layer exp-hud" style="transform: translateZ(${(86*explodeP).toFixed(1)}px);"><div style="padding:5px 10px;border-radius:999px;background:var(--accent);color:#fff;font-size:10px;font-weight:900;">⚡ ${esc(layers[2].title)}</div>${PROPS.bulb ? `<img src="${PROPS.bulb}" style="width:42px;height:42px;object-fit:contain;"/>` : ''}</div></div></div><div class="exp-callouts">${calloutHtml}</div></div>`;
  } else if (st === 'node_architecture_flow') {
    const rawNodes = (sc.nodes || sc.items || []).slice(0, 3);
    while (rawNodes.length < 3) rawNodes.push({ title: ['1. Input Source', '2. Smart Engine', '3. Instant Result'][rawNodes.length], sub: 'Automated step', icon: 'bolt' });
    const coords = [ { left: 18, top: 22 }, { left: 224, top: 132 }, { left: 32, top: 242 } ];
    const activeNode = Math.min(2, Math.floor(lp * 3));
    const drawP1 = easeOutCubic(clamp01((lt - 0.18) / 0.48));
    const drawP2 = easeOutCubic(clamp01((lt - 0.56) / 0.48));
    const c1 = [{x: 214, y: 52}, {x: 322, y: 52}, {x: 322, y: 94}, {x: 322, y: 132}];
    const c2 = [{x: 224, y: 164}, {x: 130, y: 164}, {x: 130, y: 202}, {x: 130, y: 242}];
    const d1 = `M ${c1[0].x} ${c1[0].y} C ${c1[1].x} ${c1[1].y}, ${c1[2].x} ${c1[2].y}, ${c1[3].x} ${c1[3].y}`;
    const d2 = `M ${c2[0].x} ${c2[0].y} C ${c2[1].x} ${c2[1].y}, ${c2[2].x} ${c2[2].y}, ${c2[3].x} ${c2[3].y}`;
    const orb1 = sampleBezier(c1[0], c1[1], c1[2], c1[3], (lt * 0.85) % 1.0);
    const orb2 = sampleBezier(c2[0], c2[1], c2[2], c2[3], ((lt * 0.85) + 0.5) % 1.0);
    const nodesHtml = rawNodes.map((nd, idx) => {
      const np = easeOutBack(clamp01((lt - idx * 0.22) / 0.28));
      const isLit = idx === activeNode;
      const pos = coords[idx];
      return `<div class="flow-node ${isLit ? 'lit' : ''}" style="left:${pos.left}px; top:${pos.top}px; opacity:${clamp01(np).toFixed(2)}; transform: scale(${((0.90 + 0.10 * np) * (isLit ? 1.05 : 0.98)).toFixed(3)});"><div class="flow-ico">${iconGlyph(nd.icon || (idx === 2 ? 'spark' : 'bolt'))}</div><div style="min-width:0;flex:1;"><div style="font-size:13.5px;font-weight:900;line-height:1.15;">${esc(nd.title || nd.label || '')}</div>${nd.sub ? `<div style="font-size:10.5px;font-weight:600;color:var(--muted);margin-top:2px;">${esc(nd.sub)}</div>` : ''}</div></div>`;
    }).join('');
    const curNodePos = coords[activeNode];
    const curHtml = cursorSvgHtml(((curNodePos.left + 168) / 446) * 100, ((curNodePos.top + 38) / 336) * 100, true, clamp01(((lp * 3) % 1) / 0.45));
    bodyHtml = `<div class="flow-board"><svg viewBox="0 0 446 336" width="100%" height="100%" style="position:absolute;inset:0;pointer-events:none;"><path d="${d1}" fill="none" stroke="var(--card-border)" stroke-width="3" stroke-dasharray="6 5"/><path d="${d2}" fill="none" stroke="var(--card-border)" stroke-width="3" stroke-dasharray="6 5"/><path d="${d1}" fill="none" stroke="var(--accent)" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="240" stroke-dashoffset="${((1-drawP1)*240).toFixed(1)}"/><path d="${d2}" fill="none" stroke="var(--accent-2)" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="240" stroke-dashoffset="${((1-drawP2)*240).toFixed(1)}"/>${drawP1>0.3?`<circle cx="${orb1.x.toFixed(1)}" cy="${orb1.y.toFixed(1)}" r="5.5" fill="var(--accent)"/>`:''}${drawP2>0.3?`<circle cx="${orb2.x.toFixed(1)}" cy="${orb2.y.toFixed(1)}" r="5.5" fill="var(--accent-2)"/>`:''}</svg>${nodesHtml}${curHtml}</div>`;
  } else if (st === 'animated_chart_race') {
    const heroStat = String(sc.hero_stat || sc.big || '10x');
    const heroLabel = String(sc.hero_label || 'WORKFLOW SPEEDUP');
    const bars = (sc.bars || [{ label: 'Old Manual Way', pct: 24, display: 'Slow', tone: 'muted' }, { label: sc.headline || 'With This Tool', pct: 94, display: 'Instant', tone: 'accent' }]).slice(0, 3);
    const drawCurveP = easeOutCubic(clamp01((lt - 0.08) / Math.max(0.7, dur * 0.52)));
    const barRaceP = easeOutCubic(clamp01((lt - 0.25) / Math.max(0.7, dur * 0.48)));
    const numMatch = heroStat.match(/(\d[\d,.]*)/);
    let shownHero = heroStat;
    if (numMatch) {
      const rawN = parseFloat(numMatch[1].replace(/,/g, '')) || 0;
      const curN = Math.round(rawN * easeOutCubic(clamp01(lt / Math.max(0.6, dur * 0.5))));
      shownHero = heroStat.replace(numMatch[1], numMatch[1].includes(',') ? curN.toLocaleString() : String(curN));
    }
    const p0 = { x: 16, y: 108 }, p1 = { x: 128, y: 102 }, p2 = { x: 226, y: 54 }, p3 = { x: 364, y: 16 };
    const dotPt = sampleBezier(p0, p1, p2, p3, drawCurveP);
    const clipW = (drawCurveP * 380).toFixed(1);
    const barsHtml = bars.map((b, idx) => {
      const targetW = Math.max(12, Math.min(100, Number(b.pct || 70)));
      const wNow = (targetW * barRaceP).toFixed(1);
      const isAcc = b.tone !== 'muted' && idx === bars.length - 1;
      const bgStyle = isAcc ? 'background: linear-gradient(90deg, var(--accent), #22c55e);' : 'background: rgba(220, 38, 38, 0.72);';
      return `<div class="bar-row"><div style="display:flex;justify-content:space-between;font-size:11.5px;font-weight:800;"><span>${esc(b.label)}</span><span style="color:${isAcc ? 'var(--accent)' : 'var(--muted)'};">${esc(b.display || (Math.round(targetW * barRaceP) + '%'))}</span></div><div class="bar-track"><div class="bar-fill" style="width:${wNow}%; ${bgStyle}"></div></div></div>`;
    }).join('');
    const cardP = easeOutBack(clamp01(lt / 0.28));
    bodyHtml = `<div class="chart-card" style="opacity:${clamp01(cardP).toFixed(2)}; transform: scale(${(0.92 + 0.08 * cardP).toFixed(3)});"><div class="chart-top-metrics"><div><div style="font-size:9.5px;font-weight:900;letter-spacing:0.9px;color:var(--muted);">${esc(heroLabel)}</div><div class="chart-hero-num">${esc(shownHero)}</div></div><div style="padding:5px 10px;border-radius:999px;background:var(--green-soft);color:var(--green);font-size:10.5px;font-weight:900;">▲ VERIFIED TREND</div></div><svg viewBox="0 0 380 124" width="100%" height="114" style="overflow:visible;"><defs><linearGradient id="chartGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--accent)" stop-opacity="0.28"/><stop offset="100%" stop-color="var(--accent)" stop-opacity="0.01"/></linearGradient><clipPath id="curveRevealClip"><rect x="0" y="0" width="${clipW}" height="124"/></clipPath></defs><line x1="12" y1="26" x2="368" y2="26" stroke="var(--card-border)" stroke-dasharray="4 4"/><line x1="12" y1="68" x2="368" y2="68" stroke="var(--card-border)" stroke-dasharray="4 4"/><line x1="12" y1="110" x2="368" y2="110" stroke="var(--card-border)"/><g clip-path="url(#curveRevealClip)"><path d="M ${p0.x} ${p0.y} C ${p1.x} ${p1.y}, ${p2.x} ${p2.y}, ${p3.x} ${p3.y} L ${p3.x} 112 L ${p0.x} 112 Z" fill="url(#chartGrad)"/><path d="M ${p0.x} ${p0.y} C ${p1.x} ${p1.y}, ${p2.x} ${p2.y}, ${p3.x} ${p3.y}" fill="none" stroke="var(--accent)" stroke-width="4" stroke-linecap="round"/></g><circle cx="${dotPt.x.toFixed(1)}" cy="${dotPt.y.toFixed(1)}" r="10" fill="var(--accent-soft)"/><circle cx="${dotPt.x.toFixed(1)}" cy="${dotPt.y.toFixed(1)}" r="5" fill="var(--accent)" stroke="#ffffff" stroke-width="2"/></svg><div class="bar-race-list">${barsHtml}</div></div>`;
  } else if (st === 'hook_hero') {
    const cardT = easeOutBack(clamp01((lt - 0.08) / 0.32));
    const rows = (sc.rows || []).slice(0, 3);
    const thumbUri = (MEDIA[0] && MEDIA[0].uri) ? MEDIA[0].uri : (PROPS.bulb || '');
    const eqBars = [0.4, 0.7, 1.0, 0.85, 0.55, 0.9, 0.6].map((w, idx) => {
      const h = Math.round(6 + (voiceVal * 16 + 4) * w * (0.65 + 0.35 * Math.sin(globalT * 14 + idx)));
      return `<div style="width:4px;height:${h}px;border-radius:9px;background:var(--accent);"></div>`;
    }).join('');
    const rowsHtml = rows.map((r, idx) => {
      const rt = easeOutBack(clamp01((lt - (0.20 + idx * 0.34)) / 0.25));
      const isNegativeRow = /manual|slow|old|waste|boring|legacy/i.test(String(r.label || ''));
      const flipped = !isNegativeRow && String(r.status || '').toUpperCase() === 'OFF' && lt > (0.68 + idx * 0.38);
      const tone = flipped ? 'on' : (r.tone || 'off');
      const stTxt = flipped ? 'ON' : (r.status || 'ON');
      return `<div class="ui-row" style="opacity:${clamp01(rt).toFixed(2)}; transform: translateY(${((1 - rt) * 16).toFixed(1)}px);"><div class="ui-row-left"><span class="ui-icon-badge">${iconGlyph(r.icon)}</span><span>${esc(r.label)}</span></div><span class="status-pill status-${tone === 'off' ? 'off' : 'on'}">• ${esc(stTxt)}</span></div>`;
    }).join('');
    const curMoveP = easeInOutCubic(clamp01((lt - 0.35) / 0.45));
    bodyHtml = `<div class="ui-card" style="position:relative; opacity:${clamp01(cardT).toFixed(2)}; transform: translateY(${((1 - cardT) * 26).toFixed(1)}px) scale(${(0.91 + 0.09 * cardT).toFixed(3)});"><div class="ui-card-head"><div class="ui-card-title">${thumbUri ? `<img src="${thumbUri}" style="width:28px;height:28px;border-radius:8px;object-fit:cover;border:1px solid var(--card-border);"/>` : '<span>✦</span>'}<span>${esc(sc.card_title || 'System Ready')}</span></div><div style="display:flex;align-items:center;gap:8px;"><div style="display:flex;align-items:center;gap:2.5px;height:20px;">${eqBars}</div><span class="ui-card-mode">${esc(sc.card_mode || 'LIVE')}</span></div></div>${rowsHtml}${cursorSvgHtml(84, 48 + curMoveP * 32, lp > 0.45 && lp < 0.56, clamp01((lp - 0.46) / 0.16))}</div>`;
  } else if (st === 'workflow_terminal') {
    const p = easeOutBack(clamp01(lt / 0.30));
    const fullCmd = String(sc.input_text || 'npx run-tool');
    const typedLen = Math.max(1, Math.round(fullCmd.length * clamp01(lt / Math.max(0.7, dur * 0.42))));
    const shownCmd = fullCmd.slice(0, typedLen);
    const targetPct = Number(sc.progress_pct || 94);
    const runClicked = lp > 0.45;
    const barPct = Math.round(targetPct * easeOutCubic(clamp01((lt - 0.42) / Math.max(0.55, dur * 0.48))));
    const curX = runClicked ? 86 : 62 + easeInOutCubic(lp / 0.45) * 24;
    const curY = runClicked ? 44 : 68 - easeInOutCubic(lp / 0.45) * 24;
    bodyHtml = `<div class="terminal-window" style="position:relative; opacity:${clamp01(p).toFixed(2)}; transform: translateY(${((1 - p) * 26).toFixed(1)}px) scale(${(0.92 + 0.08 * p).toFixed(3)});"><div class="term-header"><div class="browser-dots"><span style="background:#ef4444;"></span><span style="background:#f59e0b;"></span><span style="background:#22c55e;"></span></div><div style="font-size:10px;font-weight:800;color:#a8a29e;">QUICKSTART TERMINAL</div><div style="font-size:10px;color:#4ade80;font-weight:800;">READY</div></div><div class="term-body"><div class="term-cmd-row"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#fde68a;">$ ${esc(shownCmd)}${typedLen < fullCmd.length ? '▌' : ''}</span><span class="term-run-btn">▶ RUN</span></div><div style="display:flex;flex-direction:column;gap:4px;font-size:11px;min-height:42px;"><div style="opacity:${lp > 0.48 ? 1 : 0};color:#4ade80;">✓ Resolving dependencies & pipeline...</div><div style="opacity:${lp > 0.66 ? 1 : 0};color:#38bdf8;">✓ ${esc(sc.progress_label || 'Running workflow...')}</div></div><div><div style="display:flex;justify-content:space-between;font-size:10.5px;margin-bottom:5px;"><span style="color:#a8a29e;">Progress</span><span style="color:#4ade80;font-weight:900;">${barPct}%</span></div><div class="prog-track"><div class="prog-bar-inner" style="width:${barPct}%;"></div></div></div></div>${cursorSvgHtml(curX, curY, lp > 0.44 && lp < 0.54, clamp01((lp - 0.45) / 0.16))}</div>`;
  } else {
    const pulse = 1.0 + 0.045 * Math.sin(lt * 7.2);
    const orbOffsetL = Math.sin(lt * 2.5) * 6;
    const orbOffsetR = Math.cos(lt * 2.5) * 6;
    bodyHtml = `
      <div class="cta-box" style="${animCss('jackInTheBox', 0.54, lt)}">
        ${PROPS.clapper ? `<img src="${PROPS.clapper}" style="position:absolute;left:-14px;top:${(-18 + orbOffsetL).toFixed(1)}px;width:44px;height:44px;object-fit:contain;"/>` : ''}
        ${PROPS.oss ? `<img src="${PROPS.oss}" style="position:absolute;right:-12px;bottom:${(-14 + orbOffsetR).toFixed(1)}px;width:42px;height:42px;object-fit:contain;"/>` : ''}
        <div class="cta-pill" style="transform: scale(${pulse.toFixed(3)});">${esc(sc.pill_text || 'Comment LINK')}</div>
        <div style="font-size:13.5px; font-weight:800; color:var(--muted); margin-top:4px;">${esc(sc.sub_text || CLEAN_BRAND)}</div>
        ${cursorSvgHtml(74, 52 + Math.sin(lt * 5) * 5, lp > 0.35 && lp < 0.45, clamp01((lp - 0.36) / 0.18))}
      </div>`;
  }

  sceneLayer.innerHTML = headHtml + bodyHtml + actorDockHtml;
}

window.__seekTo = function(tSec) {
  const t = Math.max(0, Number(tSec || 0));
  const fIdx = Math.min(Math.max(0, Math.round(t * FPS)), Math.max(0, VOICE_ENV.length - 1));
  const voiceVal = VOICE_ENV.length ? Number(VOICE_ENV[fIdx] || 0) : 0.3;

  if (capSparkle) capSparkle.style.transform = `rotate(${(t * 55).toFixed(1)}deg)`;

  let activeIdx = SCENES.length - 1;
  for (let i = 0; i < SCENES.length; i++) {
    if (t >= SCENES[i].start && t < SCENES[i].end) {
      activeIdx = i;
      break;
    }
  }
  const active = SCENES[activeIdx];
  const activeDur = Math.max(0.4, Number(active.duration || (Number(active.end || 0) - Number(active.start || 0)) || 3.5));
  if (!active.duration) active.duration = activeDur;
  const lt = Math.max(0, t - Number(active.start || 0));
  drawAmbientCanvas(t, lt);
  if (_lottieCueAnim) {
    try { _lottieCueAnim.goToAndStop((lt * 30) % 45, true); } catch (_) {}
  }
  renderProgressSegs(Number.isFinite(Number(active.index)) ? Number(active.index) : activeIdx, clamp01(lt / activeDur));
  applyCameraAndTransition(active, lt);
  renderScene(active, lt, voiceVal, t);

  const inOpenDock = (THEME === 'stickman' && CHAR_ENABLED && active.type !== 'media_tour_zoom' && active.type !== 'media_showcase' && active.type !== 'comic_story_panels' && active.type !== 'whiteboard_desk_story');
  const showCornerPip = CHAR_ENABLED && !inOpenDock && active.type !== 'comic_story_panels' && active.type !== 'whiteboard_desk_story';
  if (mascotPip && mascotPipSvg) {
    if (showCornerPip) {
      mascotPip.style.display = 'flex';
      mascotPipSvg.innerHTML = buildCharacterSvg({
        t: t, lt: lt, voice: voiceVal, style: CHAR_STYLE,
        mood: active.mood || 'explain', darkBg: IS_DARK_THEME, fullStage: false
      });
    } else {
      mascotPip.style.display = 'none';
    }
  }

  let actChunk = null, lastChunk = null;
  for (let i = 0; i < CHUNKS.length; i++) {
    const c = CHUNKS[i];
    if (t >= c.start && t <= c.end) { actChunk = c; break; }
    if (t > c.end) lastChunk = c;
  }
  updateHypitWordPopup(actChunk, t);
  if (actChunk) capPill.innerHTML = actChunk.html;
  else if (lastChunk) capPill.innerHTML = lastChunk.plain || lastChunk.html;
  else if (CHUNKS.length > 0) capPill.innerHTML = CHUNKS[0].plain || CHUNKS[0].html;
};

window.__seekTo(0);
</script>
</body>
</html>"""


def _build_hyperframes_html(
    timed_scenes: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    voice_envelope: List[float],
    theme: str,
    brand_text: str,
    total_duration: float,
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    bg_theme: str = "claude-paper",
    aspect_ratio: str = "9:16",
) -> str:
    from pro_motion.visual_craft import (
        LOTTIE_JS_PATH,
        build_lottie_procedural_vectors_json,
        resolve_aspect_dimensions,
    )

    stage_w, stage_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    half_w, half_h = stage_w // 2, stage_h // 2
    cap_bottom = 118 if clean_ar == "9:16" else (72 if clean_ar == "4:5" else 56)
    footer_bottom = 78 if clean_ar == "9:16" else (38 if clean_ar == "4:5" else 22)
    scene_top = 102 if clean_ar == "9:16" else (88 if clean_ar == "4:5" else 78)
    scene_bottom = 208 if clean_ar == "9:16" else (142 if clean_ar == "4:5" else 118)
    viewport_h = 296 if clean_ar == "9:16" else (210 if clean_ar == "4:5" else 172)
    head_mb = 12 if clean_ar == "9:16" else 8
    clean_brand = (brand_text or "falconspido.com").strip() or "falconspido.com"
    safe_brand_html = html_lib.escape(clean_brand)
    brand_handle = html_lib.escape(clean_brand.split(".")[0].lstrip("@") or "falconspido")
    safe_theme = theme if theme in ("editorial", "cyber", "carousel3d", "stickman", "printfilm", "dramaclaw", "aseprite_retro") else "editorial"
    valid_bgs = ("claude-paper", "studio-walnut", "pastel-aurora", "midnight-oled", "cyber-purple", "sunset-fire", "emerald-tech")
    raw_bg = (bg_theme or "claude-paper").strip().lower()
    if safe_theme == "cyber" and raw_bg == "claude-paper":
        # Keep Cyber Neon dark if user chose Cyber theme without manually forcing paper, OR honor explicit choice?
        # Wait: let's honor bg_theme directly unless Cyber is picked? No, user explicitly asked:
        # "claude ka bg hai wah har video me use krna ko bola tha ya aisa usko karo ki wah user select kar sake"
        pass
    safe_bg_theme = raw_bg if raw_bg in valid_bgs else "claude-paper"
    normalized_scenes: List[Dict[str, Any]] = []
    for idx_sc, sc_item in enumerate(timed_scenes or []):
        sc_copy = dict(sc_item)
        sc_copy.setdefault("index", idx_sc)
        if not sc_copy.get("duration"):
            sc_copy["duration"] = round(max(0.5, float(sc_copy.get("end", 0.0)) - float(sc_copy.get("start", 0.0))), 3)
        normalized_scenes.append(sc_copy)
    char_style, char_enabled = _resolve_mascot_style(safe_theme, mascot_mode)
    fx_mode = _resolve_fx_mode(safe_theme, fx_preset)

    packed_media: List[Dict[str, Any]] = []
    for m in (media_items or [])[:4]:
        if isinstance(m, dict):
            packed_media.append({
                "uri": m.get("data_uri", ""),
                "cutout_uri": m.get("cutout_uri", ""),
                "focal_uri": m.get("focal_uri", ""),
                "frames": m.get("frames") or [],
                "is_animated": bool(m.get("is_animated")),
                "label": (m.get("label") or "")[:36],
            })
        elif isinstance(m, str):
            packed_media.append({"uri": m, "cutout_uri": "", "focal_uri": "", "frames": [], "is_animated": False, "label": ""})

    fx_overlays = []
    if fx_mode != "clean":
        fx_overlays.append("<div class='fx-vignette'></div>")
    if fx_mode in ("studio_bloom", "kinetic_prism", "film_zoom", "lemo_cinema"):
        fx_overlays.append("<div class='fx-effectcraft-bloom'></div>")
        fx_overlays.append("<div class='fx-prism-sweep'></div>")
    if fx_mode in ("crt_glitch", "vhs_rgb"):
        fx_overlays.append("<div class='fx-scanlines'></div>")
    if fx_mode == "halftone_pop":
        fx_overlays.append("<div class='fx-halftone'></div>")

    anim_link = f'<link rel="stylesheet" href="{ANIMATE_CSS_PATH.resolve().as_uri()}">' if ANIMATE_CSS_PATH.exists() else ""
    lottie_tag = f'<script src="{LOTTIE_JS_PATH.resolve().as_uri()}"></script>' if LOTTIE_JS_PATH.exists() else ""

    replacements = {
        "__ANIMATE_CSS_LINK__": anim_link,
        "__LOTTIE_JS_TAG__": lottie_tag,
        "__LOTTIE_VECTORS_JSON__": build_lottie_procedural_vectors_json(),
        "__STAGE_W__": str(stage_w),
        "__STAGE_H__": str(stage_h),
        "__HALF_W__": str(half_w),
        "__HALF_H__": str(half_h),
        "__CAP_BOTTOM_PX__": str(cap_bottom),
        "__FOOTER_BOTTOM_PX__": str(footer_bottom),
        "__SCENE_TOP_PX__": str(scene_top),
        "__SCENE_BOTTOM_PX__": str(scene_bottom),
        "__VIEWPORT_H_PX__": str(viewport_h),
        "__HEAD_MB_PX__": str(head_mb),
        "__FONT_FACES_CSS__": _build_local_font_faces_css(),
        "__SAFE_THEME__": safe_theme,
        "__DURATION_STR__": f"{total_duration:.3f}",
        "__CLEAN_BRAND__": safe_brand_html,
        "__NUM_SCENES__": str(len(normalized_scenes)),
        "__CHAR_STYLE_UPPER__": html_lib.escape(char_style.upper()),
        "__BRAND_HANDLE__": brand_handle,
        "__FX_OVERLAYS_HTML__": "\n    ".join(fx_overlays),
        "__SCENES_JSON__": json.dumps(normalized_scenes, ensure_ascii=False),
        "__CHUNKS_JSON__": json.dumps(chunks or [], ensure_ascii=False),
        "__MEDIA_JSON__": json.dumps(packed_media, ensure_ascii=False),
        "__PROPS_JSON__": json.dumps(_get_prop_uris(), ensure_ascii=False),
        "__VOICE_ENV_JSON__": json.dumps(voice_envelope or [], ensure_ascii=False),
        "__THEME_JSON__": json.dumps(safe_theme),
        "__BG_THEME_JSON__": json.dumps(safe_bg_theme),
        "__SAFE_BG_THEME__": safe_bg_theme,
        "__CHAR_STYLE_JSON__": json.dumps(char_style),
        "__CHAR_ENABLED_JSON__": json.dumps(char_enabled),
        "__FX_MODE_JSON__": json.dumps(fx_mode),
        "__BRAND_STR_JSON__": json.dumps(clean_brand),
        "__CHARACTER_JS__": get_character_renderer_js(),
    }

    html_out = _HTML_TEMPLATE
    for key, val in replacements.items():
        html_out = html_out.replace(key, val)
    return html_out


async def render_hyper_motion_video(
    timed_scenes: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    mastered_audio_mp3: str,
    total_duration: float,
    output_mp4: str,
    theme: str = "editorial",
    brand_text: str = "falconspido.com",
    work_dir: Path = Path("."),
    update_progress=None,
    voice_envelope: Optional[List[float]] = None,
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    render_workers: int = 3,
    bg_theme: str = "claude-paper",
    aspect_ratio: str = "9:16",
) -> str:
    """
    Renders exact deterministic frames (1080x1920 / 1080x1350 / 1080x1080) @ 30fps using N parallel
    Chromium CDP pages piped cleanly into FFmpeg H.264 + 320k mastered audio.
    """
    from pro_motion.visual_craft import resolve_aspect_dimensions

    target_w, target_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    fps = 30
    total_frames = max(30, int(round(total_duration * fps)))
    n_workers = max(1, min(6, int(render_workers or 3)))

    html_str = _build_hyperframes_html(
        timed_scenes=timed_scenes,
        chunks=chunks,
        media_items=media_items,
        voice_envelope=voice_envelope or [],
        theme=theme,
        brand_text=brand_text,
        total_duration=total_duration,
        mascot_mode=mascot_mode,
        fx_preset=fx_preset,
        bg_theme=bg_theme,
        aspect_ratio=clean_ar,
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    comp_html = work_dir / "hyper_composition.html"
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
            ctx = await browser.new_context(
                viewport={"width": target_w, "height": target_h},
                device_scale_factor=1,
            )

            async def _open_worker():
                pg = await ctx.new_page()
                await pg.goto(comp_html.as_uri(), wait_until="domcontentloaded")
                await pg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                cdp_sess = await ctx.new_cdp_session(pg)
                return pg, cdp_sess

            workers = await asyncio.gather(*[_open_worker() for _ in range(n_workers)])

            async def _capture_one(worker_tuple, frame_index: int) -> bytes:
                pg, cdp_sess = worker_tuple
                t_sec = frame_index / float(fps)
                await pg.evaluate("(t) => window.__seekTo(t)", t_sec)
                shot = await cdp_sess.send("Page.captureScreenshot", {"format": "jpeg", "quality": 96})
                return _b64.b64decode(shot["data"])

            for base_idx in range(0, total_frames, n_workers):
                batch_indices = [base_idx + k for k in range(n_workers) if (base_idx + k) < total_frames]
                batch_bytes = await asyncio.gather(
                    *[_capture_one(workers[k], f_idx) for k, f_idx in enumerate(batch_indices)]
                )
                for jb in batch_bytes:
                    proc.stdin.write(jb)

                last_done = batch_indices[-1] + 1
                if update_progress and (base_idx % 48 == 0 or last_done == total_frames):
                    pct = 74 + int(20 * last_done / total_frames)
                    update_progress(pct, f"HyperFrames 1080p ({last_done}/{total_frames} frames, {n_workers}x parallel)...")

            await ctx.close()
            await browser.close()

        proc.stdin.close()
        _, stderr_bytes = proc.communicate(timeout=90)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg mux failed ({proc.returncode}): {stderr_bytes.decode(errors='ignore')[-400:]}")
    except Exception:
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            proc.kill()
        except Exception:
            pass
        raise

    return output_mp4
