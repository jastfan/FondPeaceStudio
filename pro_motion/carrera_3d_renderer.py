"""
Carrera 3D Tactile Desk & Holographic Sticker World Engine (Phase 6).
True real-time WebGL Three.js studio world rendered deterministically at 1080x1920 via ANGLE D3D11:
  - Supports user-selectable `bg_theme`:
      * `claude-paper`   : Warm Claude Cream architectural drafting desk, champagne aluminum chassis,
                           terracotta ceramic mug, sage potted plant, ivory index sheet
      * `studio-walnut`  : Carrera signature dark espresso walnut desk planks, space-gray/silver brushed
                           MacBook Pro lid, teal matte ceramic cup, terracotta plant, warm lamp light
      * plus midnight-oled, cyber-purple, pastel-aurora, emerald-tech, sunset-fire
  - Tactile 3D Paper Peel-In Hero Sticker -> continuous curved 3D camera tour over 6 live animated
    holographic die-cut stickers + tilted sand-beige labels -> full-lid pull-out next to mug & plant ->
    clean pan & lock onto crisp printed index card sheet (`01..06` + sticky CTA pill).
"""

import asyncio
import base64 as _b64
import html as html_lib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.async_api import async_playwright

from config import FFMPEG_PATH, get_silent_subprocess_kwargs
from pro_motion.character_engine import get_character_renderer_js
from pro_motion.motion_renderer import (
    ASSETS_DIR,
    _build_local_font_faces_css,
    _get_prop_uris,
)

THREE_JS_PATH = ASSETS_DIR / "three.min.js"

_CARRERA_WIDGETS = (
    "crt_hero",
    "atom_counter",
    "morph_3d_badge",
    "wipe_cutout",
    "sharp_4x_lens",
    "ai_to_clean_ui",
    "node_pipeline",
    "clapper_director",
    "mp4_wave",
)


def compute_carrera_sfx_events(
    total_duration: float,
    num_modules: int = 6,
) -> List[Tuple[float, str]]:
    """Returns exact Carrera-timed SFX hits synced to peel-off, slap, module glides, pull-out, and index lock."""
    d = max(12.0, float(total_duration))
    events: List[Tuple[float, str]] = [
        (0.32, "swipe"),    # Paper peel takeoff
        (min(1.88, d * 0.08), "thud"),   # Hero sticker slaps onto aluminum lid
        (min(1.94, d * 0.083), "snap"),
    ]
    tour_start = min(2.4, d * 0.09)
    tour_end = d * 0.76
    span = max(2.0, tour_end - tour_start)
    sfx_cycle = ("flip", "sparkle", "click", "pop", "chime")
    for k in range(1, max(2, num_modules)):
        t_hit = tour_start + (k / max(1, num_modules - 1)) * span * 0.88
        events.append((round(t_hit, 3), sfx_cycle[(k - 1) % len(sfx_cycle)]))
    events.append((round(d * 0.75, 3), "riser"))    # Dramatic camera pull-out reveal
    events.append((round(d * 0.78, 3), "reveal"))
    events.append((round(d * 0.885, 3), "whoosh"))  # Pan to right index card sheet
    events.append((round(d * 0.91, 3), "stamp"))    # Index card locks full screen
    events.append((round(d * 0.93, 3), "coin"))
    return events


def _clean_short_title(raw: str, fallback: str) -> str:
    txt = re.sub(r"\s+", " ", (raw or "").strip())
    if not txt:
        return fallback
    words = txt.split(" ")
    if len(words) > 4:
        return " ".join(words[:4])
    return txt[:26]


def _build_carrera_modules(
    timed_scenes: List[Dict[str, Any]],
    target_info: Dict[str, Any],
    media_items: List[Dict[str, Any]],
    brand_text: str,
    cta_keyword: str,
) -> List[Dict[str, Any]]:
    """Converts any storyboard + repo/web research into 6 crisp live-animated 3D sticker modules."""
    raw_name = str(target_info.get("title") or target_info.get("name") or "Featured Tool")
    short_proj = re.sub(r"\s*[|·\-–].*$", "", raw_name).strip()
    if "/" in short_proj and target_info.get("source_type") != "website":
        short_proj = short_proj.split("/")[-1]
    short_proj = short_proj[:22] or "Featured"
    is_web_target = (target_info.get("source_type") == "website")
    raw_handle = target_info.get("domain") if is_web_target else target_info.get("name")
    handle_sub = re.sub(r"^https?://(?:www\.)?", "", str(raw_handle or brand_text or "falconspido.com")).strip("/")[:28]

    total_stars = str(target_info.get("total_stars") or "").strip()
    stars_today = str(target_info.get("stars_today") or "").strip()
    lang_label = str(target_info.get("language") or "AI").strip()

    default_widgets = [
        "crt_hero",
        "atom_counter",
        "sharp_4x_lens",
        "node_pipeline",
        "ai_to_clean_ui",
        "mp4_wave",
    ]
    mid_pool = [
        "atom_counter",
        "sharp_4x_lens",
        "node_pipeline",
        "live_media",
        "morph_3d_badge",
        "ai_to_clean_ui",
        "clapper_director",
    ]
    used_widgets = {"crt_hero", "mp4_wave"}

    modules: List[Dict[str, Any]] = []
    scenes = timed_scenes or []
    for i in range(6):
        sc = scenes[i] if i < len(scenes) else (scenes[-1] if scenes else {})
        stype = str(sc.get("type") or "")
        accent = str(sc.get("accent") or "").strip()
        headline = str(sc.get("headline") or "").strip()
        badge = str(sc.get("badge") or f"0{i+1}").strip()[:18]
        sub = str(sc.get("sub_text") or "").strip()

        if i == 0:
            title = short_proj
            subtitle = (sub or f"{headline} {accent}".strip() or "Next-gen workflow").strip()[:34]
            meta = handle_sub
            widget = "crt_hero"
            stat_val = total_stars or "LIVE"
        elif i == 5:
            title = f"Comment {cta_keyword}" if cta_keyword else "Get Full Link"
            subtitle = f"Full stack on {brand_text or 'falconspido.com'}"[:34]
            meta = brand_text or "falconspido.com"
            widget = "mp4_wave"
            stat_val = cta_keyword or "GO"
        else:
            raw_title = sc.get("card_title") or accent or headline or f"Step {i+1}"
            title = _clean_short_title(str(raw_title), f"Module {i+1}")
            subtitle = (
                sub
                or sc.get("hero_label")
                or sc.get("to_label")
                or sc.get("new_label")
                or headline
                or f"{lang_label} speed boost"
            )[:34]
            meta = handle_sub if i % 2 == 1 else (stars_today or f"{lang_label} · verified")[:28]

            # Smart widget choice matched to scene semantics + guaranteed unique visual diversity
            if sc.get("widget") in _CARRERA_WIDGETS:
                widget = str(sc["widget"])
            elif stype in ("takram_radial_infographic", "animated_chart_race", "apple_money_impact"):
                widget = "atom_counter"
            elif stype in ("media_tour_zoom", "media_showcase"):
                widget = "sharp_4x_lens" if i == 2 else "live_media"
            elif stype in ("node_architecture_flow", "exploded_3d_stack"):
                widget = "node_pipeline"
            elif stype in ("code_diff_studio", "workflow_terminal", "ai_chat_demo"):
                widget = "ai_to_clean_ui"
            elif stype in ("whiteboard_desk_story", "comic_story_panels"):
                widget = "clapper_director"
            elif stype in ("cuboid_turn_3d", "carousel_stage_3d", "deck_deal_grid"):
                widget = "morph_3d_badge"
            else:
                widget = default_widgets[i % len(default_widgets)]

            if i == 3 and len(media_items or []) >= 1 and widget not in ("clapper_director", "atom_counter"):
                widget = "live_media"

            if widget in used_widgets or (widget == "live_media" and not media_items):
                for cand in mid_pool:
                    if cand == "live_media" and not media_items:
                        continue
                    if cand not in used_widgets:
                        widget = cand
                        break
            used_widgets.add(widget)

            stat_val = str(
                sc.get("hero_stat")
                or sc.get("big")
                or sc.get("stat")
                or total_stars
                or ("4x" if widget == "sharp_4x_lens" else "64")
            )[:12]

            # Smart real media routing across Sticker 01 (CRT) & Sticker 04 (LIVE Browser) for websites & apps
            if len(media_items or []) > 1:
                m_idx = 1 if i == 3 else 0
            else:
                m_idx = 0

        m_start = float(sc.get("start") if isinstance(sc, dict) and sc.get("start") is not None else 0.0)
        m_end = float(sc.get("end") if isinstance(sc, dict) and sc.get("end") is not None else 0.0)
        modules.append({
            "index": i,
            "num": f"0{i+1}",
            "title": title,
            "subtitle": subtitle,
            "meta": meta,
            "badge": badge,
            "widget": widget,
            "stat": stat_val,
            "start": round(m_start, 3),
            "end": round(m_end, 3),
            "media_idx": m_idx if i != 0 else 0,
        })

    return modules


def _build_carrera_3d_html(
    timed_scenes: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    voice_envelope: List[float],
    target_info: Dict[str, Any],
    brand_text: str,
    total_duration: float,
    bg_theme: str = "claude-paper",
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    caption_style: str = "hormozi-classic",
    cta_keyword: str = "LINK",
    world_mode: str = "desk",
    aspect_ratio: str = "9:16",
) -> str:
    from pro_motion.visual_craft import (
        LOTTIE_JS_PATH,
        build_lottie_procedural_vectors_json,
        resolve_aspect_dimensions,
    )

    stage_w, stage_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    half_w, half_h = stage_w // 2, stage_h // 2
    cap_bottom = 72 if clean_ar == "9:16" else (48 if clean_ar == "4:5" else 38)
    footer_bottom = 38 if clean_ar == "9:16" else (22 if clean_ar == "4:5" else 16)
    cam_fov = 42 if clean_ar == "9:16" else (47 if clean_ar == "4:5" else 52)
    raw_b = (brand_text or "").strip()
    clean_brand = raw_b if brand_text != "" else ""
    safe_brand_html = html_lib.escape(clean_brand)
    brand_handle = html_lib.escape(clean_brand.split(".")[0].lstrip("@") or "") if clean_brand else ""

    valid_bgs = (
        "claude-paper",
        "studio-walnut",
        "pastel-aurora",
        "midnight-oled",
        "cyber-purple",
        "sunset-fire",
        "emerald-tech",
    )
    safe_bg = (bg_theme or "claude-paper").strip().lower()
    if safe_bg not in valid_bgs:
        safe_bg = "claude-paper"

    packed_media: List[Dict[str, Any]] = []
    for m in (media_items or [])[:3]:
        if isinstance(m, dict):
            packed_media.append({
                "uri": m.get("data_uri", ""),
                "frames": (m.get("frames") or [])[:24],
                "is_animated": bool(m.get("is_animated")),
                "label": (m.get("label") or "")[:36],
            })
        elif isinstance(m, str):
            packed_media.append({"uri": m, "frames": [], "is_animated": False, "label": ""})

    modules = _build_carrera_modules(
        timed_scenes=timed_scenes,
        target_info=target_info,
        media_items=packed_media,
        brand_text=clean_brand,
        cta_keyword=cta_keyword,
    )

    short_header = re.sub(
        r"\s*[|·\-–].*$", "",
        str(target_info.get("title") or target_info.get("name") or "6 modules"),
    ).strip()
    if "/" in short_header and target_info.get("source_type") != "website":
        short_header = short_header.split("/")[-1]
    sheet_heading = f"6 highlights · {short_header[:16]}"

    three_src_tag = f'<script src="{THREE_JS_PATH.resolve().as_uri()}"></script>' if THREE_JS_PATH.exists() else ""
    lottie_tag = f'<script src="{LOTTIE_JS_PATH.resolve().as_uri()}"></script>' if LOTTIE_JS_PATH.exists() else ""
    mascot_clean = (mascot_mode or "auto").strip().lower()
    char_style = mascot_clean if mascot_clean in ("sketch", "pixel", "zeke", "bot", "classic") else "sketch"
    show_corner_mascot = mascot_clean in ("sketch", "pixel", "zeke", "bot", "classic")

    replacements = {
        "__THREE_JS_TAG__": three_src_tag,
        "__LOTTIE_JS_TAG__": lottie_tag,
        "__LOTTIE_VECTORS_JSON__": build_lottie_procedural_vectors_json(),
        "__STAGE_W__": str(stage_w),
        "__STAGE_H__": str(stage_h),
        "__HALF_W__": str(half_w),
        "__HALF_H__": str(half_h),
        "__CAP_BOTTOM_PX__": str(cap_bottom),
        "__FOOTER_BOTTOM_PX__": str(footer_bottom),
        "__CAM_FOV__": str(cam_fov),
        "__FONT_FACES_CSS__": _build_local_font_faces_css(),
        "__CLEAN_BRAND__": safe_brand_html,
        "__BRAND_HANDLE__": brand_handle,
        "__BRAND_DISPLAY__": "inline-flex" if clean_brand else "none",
        "__FOOTER_DISPLAY__": "block" if brand_handle else "none",
        "__BG_THEME__": safe_bg,
        "__BG_THEME_JSON__": json.dumps(safe_bg),
        "__MODULES_JSON__": json.dumps(modules, ensure_ascii=False),
        "__FINALE_START_JSON__": json.dumps(float(timed_scenes[-1].get("finale_start") or 0.0) if timed_scenes else 0.0),
        "__CHUNKS_JSON__": json.dumps(chunks or [], ensure_ascii=False),
        "__MEDIA_JSON__": json.dumps(packed_media, ensure_ascii=False),
        "__PROPS_JSON__": json.dumps(_get_prop_uris(), ensure_ascii=False),
        "__VOICE_ENV_JSON__": json.dumps(voice_envelope or [], ensure_ascii=False),
        "__DURATION_JSON__": json.dumps(float(total_duration)),
        "__SHEET_HEADING_JSON__": json.dumps(sheet_heading, ensure_ascii=False),
        "__CTA_FOOTER_JSON__": json.dumps(f"Comment {cta_keyword} · {clean_brand}", ensure_ascii=False),
        "__CHAR_STYLE_JSON__": json.dumps(char_style),
        "__SHOW_MASCOT_JSON__": json.dumps(show_corner_mascot),
        "__FX_MODE_JSON__": json.dumps((fx_preset or "auto").strip().lower()),
        "__CAP_STYLE_JSON__": json.dumps((caption_style or "hormozi-classic").strip().lower()),
        "__WORLD_MODE_JSON__": json.dumps((world_mode or "desk").strip().lower()),
        "__CHARACTER_JS__": get_character_renderer_js(),
    }

    html_out = _CARRERA_HTML_TEMPLATE
    for k, v in replacements.items():
        html_out = html_out.replace(k, v)
    return html_out


async def render_carrera_3d_video(
    timed_scenes: List[Dict[str, Any]],
    chunks: List[Dict[str, Any]],
    media_items: List[Dict[str, Any]],
    mastered_audio_mp3: str,
    total_duration: float,
    output_mp4: str,
    target_info: Dict[str, Any],
    bg_theme: str = "claude-paper",
    brand_text: str = "falconspido.com",
    work_dir: Path = Path("."),
    update_progress=None,
    voice_envelope: Optional[List[float]] = None,
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    caption_style: str = "hormozi-classic",
    cta_keyword: str = "LINK",
    render_workers: int = 1,
    aspect_ratio: str = "9:16",
    world_mode: str = "desk",
) -> str:
    """
    Renders 3D Tactile Studio reel (1080x1920 / 1080x1350 / 1080x1080 @ 30fps) via ANGLE D3D11 Chromium.
    Uses a single WebGL page sequentially so ANGLE D3D11 never evicts static CanvasTextures.
    """
    from pro_motion.visual_craft import resolve_aspect_dimensions

    target_w, target_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    fps = 30
    total_frames = max(30, int(round(total_duration * fps)))
    n_workers = 1 if int(render_workers or 1) <= 1 else min(2, int(render_workers))

    html_str = _build_carrera_3d_html(
        timed_scenes=timed_scenes,
        chunks=chunks,
        media_items=media_items,
        voice_envelope=voice_envelope or [],
        target_info=target_info,
        brand_text=brand_text,
        total_duration=total_duration,
        bg_theme=bg_theme,
        mascot_mode=mascot_mode,
        fx_preset=fx_preset,
        caption_style=caption_style,
        cta_keyword=cta_keyword,
        world_mode=world_mode,
        aspect_ratio=clean_ar,
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    comp_html = work_dir / "carrera_3d_composition.html"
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
                    "--use-gl=angle",
                    "--use-angle=d3d11",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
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
                await pg.evaluate("() => window.__waitReady ? window.__waitReady() : Promise.resolve()")
                cdp_sess = await ctx.new_cdp_session(pg)
                return pg, cdp_sess

            workers = await asyncio.gather(*[_open_worker() for _ in range(n_workers)])

            async def _capture_one(worker_tuple, frame_index: int) -> bytes:
                pg, cdp_sess = worker_tuple
                t_sec = frame_index / float(fps)
                await pg.evaluate("(t) => window.__seekTo(t)", t_sec)
                for attempt in range(3):
                    try:
                        shot = await cdp_sess.send("Page.captureScreenshot", {"format": "jpeg", "quality": 96})
                        return _b64.b64decode(shot["data"])
                    except Exception:
                        await pg.wait_for_timeout(80 * (attempt + 1))
                        if attempt == 2:
                            return await pg.screenshot(type="jpeg", quality=96)

            for base_idx in range(0, total_frames, n_workers):
                batch_indices = [base_idx + k for k in range(n_workers) if (base_idx + k) < total_frames]
                batch_bytes = await asyncio.gather(
                    *[_capture_one(workers[k], f_idx) for k, f_idx in enumerate(batch_indices)]
                )
                for jb in batch_bytes:
                    proc.stdin.write(jb)

                last_done = batch_indices[-1] + 1
                if update_progress and (base_idx % 45 == 0 or last_done == total_frames):
                    pct = 74 + int(20 * last_done / total_frames)
                    update_progress(pct, f"3D Tactile Desk 1080p ({last_done}/{total_frames} frames, ANGLE D3D11)...")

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


_CARRERA_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FalconSpido 3D Tactile Studio</title>
__THREE_JS_TAG__
__LOTTIE_JS_TAG__
<style>
  __FONT_FACES_CSS__

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: __STAGE_W__px; height: __STAGE_H__px; overflow: hidden;
    background: #140b06;
    font-family: 'StudioBody', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }

  #gl-canvas {
    position: absolute; inset: 0; width: __STAGE_W__px; height: __STAGE_H__px; display: block; z-index: 1;
  }

  .hud-layer {
    position: absolute; inset: 0; width: __HALF_W__px; height: __HALF_H__px;
    transform: scale(2); transform-origin: top left; pointer-events: none; z-index: 10;
  }
  .lottie-corner-cue {
    position: absolute; top: 68px; left: 20px; width: 46px; height: 46px; pointer-events: none; z-index: 12;
  }

  .top-hud {
    position: absolute; top: 20px; left: 20px; right: 20px;
    display: flex; flex-direction: column; gap: 8px;
  }
  .top-row {
    display: flex; align-items: center; justify-content: space-between;
  }
  .brand-chip {
    display: inline-flex; align-items: center; gap: 7px; padding: 6px 13px;
    border-radius: 999px; font-size: 11px; font-weight: 800; letter-spacing: 0.35px;
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.20);
  }
  .theme-light .brand-chip {
    background: rgba(255, 253, 248, 0.90); color: #191715; border: 1px solid rgba(25, 23, 21, 0.14);
  }
  .theme-dark .brand-chip {
    background: rgba(16, 12, 10, 0.82); color: #FAF6EE; border: 1px solid rgba(255, 255, 255, 0.16);
  }
  .brand-dot {
    width: 7px; height: 7px; border-radius: 50%; background: #D96236;
  }

  .step-pill {
    padding: 5px 11px; border-radius: 999px; font-size: 10px; font-weight: 800; letter-spacing: 0.7px;
  }
  .theme-light .step-pill {
    background: rgba(255, 253, 248, 0.88); color: #594F43; border: 1px solid rgba(25, 23, 21, 0.14);
  }
  .theme-dark .step-pill {
    background: rgba(16, 12, 10, 0.80); color: #E8DEC8; border: 1px solid rgba(255, 255, 255, 0.15);
  }

  .prog-track {
    width: 100%; height: 3px; border-radius: 99px; overflow: hidden;
    background: rgba(255, 255, 255, 0.16);
  }
  .theme-light .prog-track { background: rgba(25, 23, 21, 0.12); }
  .prog-fill {
    height: 100%; width: 0%; background: linear-gradient(90deg, #D96236, #F59E0B); border-radius: 99px;
  }

  .mascot-pip {
    position: absolute; top: 68px; right: 20px; width: 70px;
    display: flex; flex-direction: column; align-items: center; padding: 5px 4px;
    border-radius: 15px; background: rgba(255, 253, 248, 0.90);
    border: 1.5px solid rgba(25, 23, 21, 0.15); box-shadow: 0 10px 22px rgba(0, 0, 0, 0.18);
  }
  .mascot-pip-tag { font-size: 7.5px; font-weight: 900; letter-spacing: 0.7px; color: #D96236; }

  .cap-wrap {
    position: absolute; bottom: __CAP_BOTTOM_PX__px; left: 24px; right: 24px;
    display: flex; align-items: center; justify-content: center; gap: 8px;
  }
  .cap-pill {
    border-radius: 14px; padding: 8px 16px; font-size: 18px; font-weight: 900;
    line-height: 1.25; text-align: center; max-width: 440px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.26);
  }
  .theme-light .cap-pill {
    background: rgba(255, 253, 248, 0.94); color: #191715; border: 1.5px solid rgba(25, 23, 21, 0.16);
  }
  .theme-dark .cap-pill {
    background: rgba(15, 13, 12, 0.90); color: #FAF6EE; border: 1.5px solid rgba(255, 245, 224, 0.18);
  }
  .cap-pill .hl-word, .cap-pill .hl-yellow { color: #D96236; font-style: italic; }
  .theme-dark .cap-pill .hl-word, .theme-dark .cap-pill .hl-yellow { color: #FF8C5A; }
  .cap-pill .hl-gold { color: #FACC15; }

  .footer-handle {
    position: absolute; bottom: __FOOTER_BOTTOM_PX__px; left: 0; right: 0; text-align: center;
    font-size: 10.5px; font-weight: 800; letter-spacing: 0.4px;
  }
  .theme-light .footer-handle { color: rgba(25, 23, 21, 0.70); }
  .theme-dark .footer-handle { color: rgba(250, 246, 238, 0.72); }

  .cinema-vignette {
    position: absolute; inset: 0; pointer-events: none; z-index: 5;
    background: radial-gradient(ellipse at 50% 45%, transparent 56%, rgba(0, 0, 0, 0.22) 100%);
  }
  .theme-light .cinema-vignette {
    background: radial-gradient(ellipse at 50% 45%, transparent 62%, rgba(84, 62, 36, 0.14) 100%);
  }
</style>
</head>
<body data-bg="__BG_THEME__">
  <canvas id="gl-canvas" width="__STAGE_W__" height="__STAGE_H__"></canvas>
  <div id="hud-root" class="hud-layer theme-light">
    <div class="cinema-vignette"></div>
    <div class="lottie-corner-cue" id="lottie-corner-cue"></div>
    <div class="top-hud">
      <div class="top-row">
        <div class="brand-chip" style="display:__BRAND_DISPLAY__;"><span class="brand-dot"></span><span>__CLEAN_BRAND__</span></div>
        <div class="step-pill" id="hud-step">STUDIO 3D</div>
      </div>
      <div class="prog-track"><div class="prog-fill" id="prog-fill"></div></div>
    </div>

    <div class="mascot-pip" id="mascot-pip" style="display:none;">
      <div id="mascot-pip-svg" style="width:58px;height:66px;"></div>
      <div class="mascot-pip-tag" id="mascot-pip-tag">SKETCH</div>
    </div>

    <div class="cap-wrap">
      <div class="cap-pill" id="cap-pill" style="opacity:0;"></div>
    </div>
    <div class="footer-handle" style="display:__FOOTER_DISPLAY__;">@__BRAND_HANDLE__</div>
  </div>

<script>
const BG_THEME = __BG_THEME_JSON__;
const MODULES = __MODULES_JSON__;
const FINALE_START = __FINALE_START_JSON__;
const CHUNKS = __CHUNKS_JSON__;
const MEDIA = __MEDIA_JSON__;
const PROPS = __PROPS_JSON__;
const VOICE_ENV = __VOICE_ENV_JSON__;
const TOTAL_DUR = __DURATION_JSON__;
const SHEET_HEADING = __SHEET_HEADING_JSON__;
const CTA_FOOTER = __CTA_FOOTER_JSON__;
const CHAR_STYLE = __CHAR_STYLE_JSON__;
const SHOW_MASCOT = __SHOW_MASCOT_JSON__;
const FX_MODE = __FX_MODE_JSON__;
const CAP_STYLE = __CAP_STYLE_JSON__;
const WORLD_MODE = __WORLD_MODE_JSON__;

__CHARACTER_JS__

const PALETTES = {
  'claude-paper': {
    isLight: true,
    deskMode: 'paper',
    deskBase: '#E9DEC8',
    deskGrid: 'rgba(116, 94, 68, 0.22)',
    deskSpot: '#FAF3E4',
    fogHex: 0xE2D5BC,
    lidHex: 0xD8CCB7,
    lidEdgeHex: 0x352E26,
    aluStreakLight: 'rgba(255,255,255,0.34)',
    aluStreakDark: 'rgba(104,82,58,0.12)',
    mugColor: 0xD96236,
    potColor: 0xC66B44,
    leafColor: 0x2F7A52,
    labelBg: '#FFFFFF',
    labelBorder: 'rgba(25,23,21,0.22)',
    stickerContour: '#FFFDF8',
    accent: '#D96236',
    accent2: '#2F7A52',
    sheetBg: '#FFFDF8',
    rowPillBg: '#EFE2C6',
    rowPillNum: '#D96236',
    ctaFooterBg: '#F4CE52',
    sunColor: 0xFFF3DE,
    sunInt: 1.42,
    ambInt: 0.72,
  },
  'studio-walnut': {
    isLight: false,
    deskMode: 'walnut',
    deskBase: '#3A2315',
    deskGrid: '#24140B',
    deskSpot: '#6B4229',
    fogHex: 0x160C07,
    lidHex: 0x8F9399,
    lidEdgeHex: 0x18181B,
    aluStreakLight: 'rgba(255,255,255,0.14)',
    aluStreakDark: 'rgba(0,0,0,0.13)',
    mugColor: 0x1B4E58,
    potColor: 0xC65D3B,
    leafColor: 0x2B7A4B,
    labelBg: '#EADEC6',
    labelBorder: 'rgba(25,23,21,0.18)',
    stickerContour: '#F3ECE0',
    accent: '#E05A2B',
    accent2: '#16A34A',
    sheetBg: '#F5EFE4',
    rowPillBg: '#E7DAC0',
    rowPillNum: '#C25934',
    ctaFooterBg: '#F2C94C',
    sunColor: 0xFFE9C8,
    sunInt: 1.85,
    ambInt: 0.70,
  },
  'pastel-aurora': {
    isLight: true,
    deskMode: 'paper',
    deskBase: '#EFF4FB',
    deskGrid: 'rgba(59, 130, 246, 0.14)',
    deskSpot: '#FFFFFF',
    fogHex: 0xDCE8F7,
    lidHex: 0xD2DAE6,
    lidEdgeHex: 0x334155,
    aluStreakLight: 'rgba(255,255,255,0.34)',
    aluStreakDark: 'rgba(51,65,85,0.08)',
    mugColor: 0x4F46E5,
    potColor: 0xD97757,
    leafColor: 0x16A34A,
    labelBg: '#FFFFFF',
    labelBorder: 'rgba(37,99,235,0.18)',
    stickerContour: '#FFFFFF',
    accent: '#4F46E5',
    accent2: '#0EA5E9',
    sheetBg: '#F9FBFF',
    rowPillBg: '#E7EEFC',
    rowPillNum: '#4F46E5',
    ctaFooterBg: '#FACC15',
    sunColor: 0xFFFFFF,
    sunInt: 1.50,
    ambInt: 0.96,
  },
  'midnight-oled': {
    isLight: false,
    deskMode: 'slate',
    deskBase: '#0B111E',
    deskGrid: 'rgba(148, 163, 184, 0.14)',
    deskSpot: '#1E293B',
    fogHex: 0x050811,
    lidHex: 0x5B6472,
    lidEdgeHex: 0x0F172A,
    aluStreakLight: 'rgba(255,255,255,0.14)',
    aluStreakDark: 'rgba(0,0,0,0.22)',
    mugColor: 0x0EA5E9,
    potColor: 0xC65D3B,
    leafColor: 0x22C55E,
    labelBg: '#EAE2D0',
    labelBorder: 'rgba(255,255,255,0.2)',
    stickerContour: '#F3EEE4',
    accent: '#38BDF8',
    accent2: '#34D399',
    sheetBg: '#F3F4F6',
    rowPillBg: '#E2E8F0',
    rowPillNum: '#0284C7',
    ctaFooterBg: '#FACC15',
    sunColor: 0xE2EEFF,
    sunInt: 1.75,
    ambInt: 0.65,
  },
  'cyber-purple': {
    isLight: false,
    deskMode: 'slate',
    deskBase: '#181034',
    deskGrid: 'rgba(168, 85, 247, 0.22)',
    deskSpot: '#3B1E75',
    fogHex: 0x0E0822,
    lidHex: 0x6F748C,
    lidEdgeHex: 0x1E1B4B,
    aluStreakLight: 'rgba(216,180,254,0.18)',
    aluStreakDark: 'rgba(0,0,0,0.22)',
    mugColor: 0x9333EA,
    potColor: 0xC65D3B,
    leafColor: 0x10B981,
    labelBg: '#F2ECE2',
    labelBorder: 'rgba(168,85,247,0.3)',
    stickerContour: '#F8F5FF',
    accent: '#A855F7',
    accent2: '#38BDF8',
    sheetBg: '#FAF8FF',
    rowPillBg: '#EDE7FA',
    rowPillNum: '#7C3AED',
    ctaFooterBg: '#FACC15',
    sunColor: 0xF3E8FF,
    sunInt: 1.75,
    ambInt: 0.72,
  },
  'sunset-fire': {
    isLight: false,
    deskMode: 'walnut',
    deskBase: '#3E1512',
    deskGrid: '#280B09',
    deskSpot: '#7C2D12',
    fogHex: 0x1A0806,
    lidHex: 0x8F8380,
    lidEdgeHex: 0x1F0F0D,
    aluStreakLight: 'rgba(255,220,190,0.16)',
    aluStreakDark: 'rgba(0,0,0,0.18)',
    mugColor: 0xEA580C,
    potColor: 0xD97706,
    leafColor: 0x16A34A,
    labelBg: '#F5E6D3',
    labelBorder: 'rgba(249,115,22,0.25)',
    stickerContour: '#FFF8F0',
    accent: '#F97316',
    accent2: '#EC4899',
    sheetBg: '#FFF8F2',
    rowPillBg: '#FDE8D7',
    rowPillNum: '#EA580C',
    ctaFooterBg: '#FACC15',
    sunColor: 0xFFDEC2,
    sunInt: 1.80,
    ambInt: 0.72,
  },
  'emerald-tech': {
    isLight: false,
    deskMode: 'slate',
    deskBase: '#07241D',
    deskGrid: 'rgba(52, 211, 153, 0.20)',
    deskSpot: '#0F4A3C',
    fogHex: 0x031410,
    lidHex: 0x7A8C87,
    lidEdgeHex: 0x052E24,
    aluStreakLight: 'rgba(167,243,208,0.18)',
    aluStreakDark: 'rgba(0,0,0,0.18)',
    mugColor: 0x0D9488,
    potColor: 0xC65D3B,
    leafColor: 0x34D399,
    labelBg: '#ECFDF5',
    labelBorder: 'rgba(16,185,129,0.25)',
    stickerContour: '#F6FFF9',
    accent: '#10B981',
    accent2: '#06B6D4',
    sheetBg: '#F5FFF9',
    rowPillBg: '#DCFCE7',
    rowPillNum: '#059669',
    ctaFooterBg: '#FACC15',
    sunColor: 0xD1FAE5,
    sunInt: 1.75,
    ambInt: 0.74,
  }
};

const P = PALETTES[BG_THEME] || PALETTES['claude-paper'];
const hudRoot = document.getElementById('hud-root');
hudRoot.classList.toggle('theme-light', !!P.isLight);
hudRoot.classList.toggle('theme-dark', !P.isLight);

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function lerp(a, b, t) { return a + (b - a) * t; }
function easeOutCubic(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
function easeInOutCubic(t) { t = clamp01(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
function easeOutBack(t) { t = clamp01(t); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }
function hashNoise(n) { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }

// Preload all real screenshots / animated demo GIF frames into Image objects
const LOADED_MEDIA = [];
function preloadMediaImages() {
  const proms = [];
  MEDIA.forEach((m, idx) => {
    const entry = { img: null, frames: [] };
    LOADED_MEDIA[idx] = entry;
    if (m && m.uri) {
      proms.push(new Promise((res) => {
        const im = new Image();
        im.onload = () => { entry.img = im; res(); };
        im.onerror = () => res();
        im.src = m.uri;
      }));
    }
    if (m && Array.isArray(m.frames)) {
      m.frames.forEach((fSrc, fi) => {
        proms.push(new Promise((res) => {
          const im = new Image();
          im.onload = () => { entry.frames[fi] = im; res(); };
          im.onerror = () => res();
          im.src = fSrc;
        }));
      });
    }
  });
  return Promise.all(proms);
}

const mediaReadyPromise = preloadMediaImages();
window.__waitReady = () => mediaReadyPromise;

// ===================== PROCEDURAL PBR TEXTURES =====================
function createDeskTexture() {
  const cv = document.createElement('canvas');
  cv.width = 1024; cv.height = 1024;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = P.deskBase;
  ctx.fillRect(0, 0, 1024, 1024);

  if (P.deskMode === 'walnut') {
    const plankH = 170;
    for (let p = 0; p < 7; p++) {
      const y0 = p * plankH;
      const tone = (hashNoise(p * 3.7) - 0.5) * 18;
      ctx.fillStyle = `rgb(${58 + tone}, ${36 + tone * 0.6}, ${22 + tone * 0.4})`;
      ctx.fillRect(0, y0, 1024, plankH - 2);
      // Warm wood grain streaks
      for (let i = 0; i < 65; i++) {
        const ly = y0 + hashNoise(p * 91 + i) * (plankH - 6);
        const alpha = 0.04 + hashNoise(i * 19 + p) * 0.10;
        ctx.strokeStyle = (i % 2 === 0) ? `rgba(18, 9, 4, ${alpha})` : `rgba(145, 92, 54, ${alpha * 0.7})`;
        ctx.lineWidth = 1 + hashNoise(i * 7) * 2.4;
        ctx.beginPath();
        ctx.moveTo(0, ly);
        ctx.bezierCurveTo(340, ly + (hashNoise(i) - 0.5) * 10, 680, ly - (hashNoise(i * 3) - 0.5) * 10, 1024, ly);
        ctx.stroke();
      }
      ctx.fillStyle = 'rgba(12, 6, 3, 0.72)';
      ctx.fillRect(0, y0 + plankH - 2, 1024, 2.5);
    }
  } else if (P.deskMode === 'paper') {
    // Claude architectural parchment grain + fine millimeter grid
    const g = ctx.createRadialGradient(512, 420, 60, 512, 512, 720);
    g.addColorStop(0, P.deskSpot);
    g.addColorStop(1, P.deskBase);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 1024, 1024);

    ctx.strokeStyle = P.deskGrid;
    ctx.lineWidth = 1;
    for (let k = 0; k <= 1024; k += 32) {
      ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(k, 1024); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, k); ctx.lineTo(1024, k); ctx.stroke();
    }
    ctx.lineWidth = 1.6;
    for (let k = 0; k <= 1024; k += 128) {
      ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(k, 1024); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, k); ctx.lineTo(1024, k); ctx.stroke();
    }
    // Soft paper fiber specks
    for (let i = 0; i < 600; i++) {
      const px = hashNoise(i * 1.1) * 1024;
      const py = hashNoise(i * 2.3) * 1024;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(110, 90, 65, 0.045)' : 'rgba(255, 255, 255, 0.25)';
      ctx.fillRect(px, py, 2, 1.5);
    }
  } else {
    ctx.strokeStyle = P.deskGrid;
    ctx.lineWidth = 1.2;
    for (let k = 0; k <= 1024; k += 48) {
      ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(k, 1024); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, k); ctx.lineTo(1024, k); ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  tex.anisotropy = 4;
  return tex;
}

function createBrushedAluminumTexture() {
  const cv = document.createElement('canvas');
  cv.width = 1024; cv.height = 1024;
  const ctx = cv.getContext('2d');
  const col = new THREE.Color(P.lidHex);
  const grad = ctx.createLinearGradient(0, 0, 1024, 1024);
  grad.addColorStop(0, '#' + col.clone().offsetHSL(0, 0, 0.05).getHexString());
  grad.addColorStop(0.5, '#' + col.getHexString());
  grad.addColorStop(1, '#' + col.clone().offsetHSL(0, 0, -0.07).getHexString());
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 1024);

  // Anisotropic brushed metal lines
  for (let i = 0; i < 1600; i++) {
    const y = hashNoise(i * 4.1) * 1024;
    ctx.strokeStyle = i % 2 === 0 ? P.aluStreakLight : P.aluStreakDark;
    ctx.lineWidth = 0.8 + hashNoise(i) * 1.4;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(1024, y);
    ctx.stroke();
  }
  // Faint diagonal micro-scratches matching realistic MacBook aluminum texture
  ctx.strokeStyle = 'rgba(255,255,255,0.10)';
  ctx.lineWidth = 1;
  for (let i = 0; i < 16; i++) {
    const x0 = hashNoise(i * 17.3) * 900 + 60;
    const y0 = hashNoise(i * 23.1) * 900 + 60;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x0 + 48 + hashNoise(i) * 50, y0 - 18 + hashNoise(i * 2) * 32);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = 8;
  return tex;
}

function createBackingSheetTexture() {
  const cv = document.createElement('canvas');
  cv.width = 768; cv.height = 1024;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = '#F3EFE7';
  ctx.fillRect(0, 0, 768, 1024);
  ctx.strokeStyle = 'rgba(130, 130, 130, 0.16)';
  ctx.lineWidth = 1.2;
  for (let x = 0; x <= 768; x += 48) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1024); ctx.stroke();
  }
  for (let y = 0; y <= 1024; y += 48) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(768, y); ctx.stroke();
  }
  // Crop registration L-marks
  ctx.strokeStyle = '#6B7280';
  ctx.lineWidth = 3;
  [[44,44,1,1],[724,44,-1,1],[44,980,1,-1],[724,980,-1,-1]].forEach(([x,y,dx,dy]) => {
    ctx.beginPath(); ctx.moveTo(x + dx*34, y); ctx.lineTo(x, y); ctx.lineTo(x, y + dy*34); ctx.stroke();
  });
  // Empty hollow silhouette cut-line where Hero Sticker 0 just peeled away
  ctx.save();
  ctx.translate(410, 480);
  ctx.strokeStyle = 'rgba(100, 100, 100, 0.45)';
  ctx.fillStyle = 'rgba(205, 200, 190, 0.35)';
  ctx.lineWidth = 3;
  roundRectPath(ctx, -170, -170, 340, 340, 64);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
  return new THREE.CanvasTexture(cv);
}

function createIndexSheetTexture() {
  const cv = document.createElement('canvas');
  cv.width = 1536; cv.height = 2048;
  const ctx = cv.getContext('2d');
  ctx.scale(1.5, 1.5);
  const g = ctx.createLinearGradient(0, 0, 1024, 1365);
  g.addColorStop(0, '#FFFFFF');
  g.addColorStop(1, '#F2EDE2');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 1024, 1365);

  // Millimeter sheet grid
  ctx.strokeStyle = 'rgba(110, 105, 95, 0.16)';
  ctx.lineWidth = 1.2;
  for (let x = 0; x <= 1024; x += 64) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1365); ctx.stroke(); }
  for (let y = 0; y <= 1365; y += 64) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke(); }

  // Faint ghost sticker outlines behind index pills (just like Carrera outro!)
  ctx.strokeStyle = 'rgba(120, 115, 110, 0.24)';
  ctx.lineWidth = 3;
  roundRectPath(ctx, 84, 240, 320, 260, 44); ctx.stroke();
  roundRectPath(ctx, 560, 280, 340, 250, 44); ctx.stroke();
  roundRectPath(ctx, 180, 680, 320, 290, 50); ctx.stroke();
  roundRectPath(ctx, 590, 740, 320, 270, 46); ctx.stroke();

  // Registration corners
  ctx.strokeStyle = '#6B7280';
  ctx.lineWidth = 3.5;
  [[46,46,1,1],[978,46,-1,1],[46,1319,1,-1],[978,1319,-1,-1]].forEach(([x,y,dx,dy]) => {
    ctx.beginPath(); ctx.moveTo(x + dx*32, y); ctx.lineTo(x, y); ctx.lineTo(x, y + dy*32); ctx.stroke();
  });

  // Main sheet heading pill (razor-sharp dark ink on clean pill)
  ctx.font = '800 46px "StudioDisplay", sans-serif';
  const hWidth = Math.min(896, Math.max(460, ctx.measureText(SHEET_HEADING).width + 72));
  ctx.save();
  ctx.shadowColor = 'rgba(0,0,0,0.20)';
  ctx.shadowBlur = 16; ctx.shadowOffsetY = 6;
  ctx.fillStyle = P.rowPillBg;
  roundRectPath(ctx, 64, 96, hWidth, 96, 20);
  ctx.fill();
  ctx.restore();
  ctx.strokeStyle = 'rgba(25, 23, 21, 0.28)';
  ctx.lineWidth = 2.5;
  roundRectPath(ctx, 64, 96, hWidth, 96, 20);
  ctx.stroke();
  ctx.fillStyle = '#0D0C0A';
  ctx.textBaseline = 'middle';
  ctx.fillText(SHEET_HEADING, 96, 146);

  // Numbered Feature Pills (`01` .. `06`) + razor-crisp black ink
  MODULES.forEach((m, idx) => {
    const col = idx < 3 ? 0 : 1;
    const row = idx % 3;
    const x = 64 + col * 468;
    const y = 300 + row * 280;

    ctx.save();
    ctx.shadowColor = 'rgba(20,16,12,0.24)';
    ctx.shadowBlur = 14; ctx.shadowOffsetY = 6;
    ctx.fillStyle = P.rowPillBg;
    roundRectPath(ctx, x, y, 428, 126, 22);
    ctx.fill();
    ctx.restore();
    ctx.strokeStyle = 'rgba(25, 23, 21, 0.28)';
    ctx.lineWidth = 2.5;
    roundRectPath(ctx, x, y, 428, 126, 22);
    ctx.stroke();

    ctx.fillStyle = P.rowPillNum;
    ctx.font = '800 36px "StudioDisplay", sans-serif';
    ctx.textBaseline = 'middle';
    ctx.fillText(m.num, x + 22, y + 48);

    ctx.fillStyle = '#0D0C0A';
    ctx.font = '800 30px "StudioBody", sans-serif';
    ctx.fillText((m.title || '').slice(0, 16), x + 84, y + 46);

    ctx.fillStyle = '#3B342D';
    ctx.font = '700 21px "StudioBody", sans-serif';
    ctx.fillText((m.subtitle || '').slice(0, 26), x + 24, y + 92);
  });

  // Crisp paper sheet frame border + vivid Marigold CTA bar
  ctx.strokeStyle = 'rgba(25, 23, 21, 0.24)';
  ctx.lineWidth = 5;
  ctx.strokeRect(2, 2, 1020, 1361);

  ctx.save();
  ctx.shadowColor = 'rgba(0,0,0,0.22)';
  ctx.shadowBlur = 16; ctx.shadowOffsetY = 6;
  ctx.fillStyle = P.ctaFooterBg;
  roundRectPath(ctx, 130, 1140, 764, 78, 18);
  ctx.fill();
  ctx.restore();
  ctx.fillStyle = '#191715';
  ctx.font = '800 32px "StudioBody", sans-serif';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  ctx.fillText(CTA_FOOTER, 512, 1180);
  ctx.textAlign = 'left';

  const tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = 8;
  return tex;
}

function createSoftShadowTexture() {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 256;
  const ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, 256, 256);
  ctx.save();
  ctx.filter = 'blur(18px)';
  ctx.fillStyle = 'rgba(0, 0, 0, 0.52)';
  roundRectPath(ctx, 40, 40, 176, 176, 36);
  ctx.fill();
  ctx.restore();
  return new THREE.CanvasTexture(cv);
}

function roundRectPath(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.lineTo(x + w - rad, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
  ctx.lineTo(x + w, y + h - rad);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  ctx.lineTo(x + rad, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
  ctx.lineTo(x, y + rad);
  ctx.quadraticCurveTo(x, y, x + rad, y);
  ctx.closePath();
}

// ===================== LIVE ANIMATED HOLOGRAPHIC STICKER ARTWORK =====================
function drawHoloContour(ctx, pad, size, radius, phase, intensity) {
  ctx.save();
  // Soft sticker vinyl thickness & outer cream contour
  ctx.shadowColor = 'rgba(0,0,0,0.34)';
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 9;
  ctx.fillStyle = P.stickerContour;
  roundRectPath(ctx, pad, pad, size, size, radius);
  ctx.fill();
  ctx.restore();

  // Dynamic Prismatic Rainbow Holographic Foil Ring shimmering with camera angle!
  const x0 = 256 + Math.cos(phase) * 260;
  const y0 = 256 + Math.sin(phase) * 260;
  const x1 = 512 - x0;
  const y1 = 512 - y0;
  const holo = ctx.createLinearGradient(x0, y0, x1, y1);
  holo.addColorStop(0.00, `hsla(${(phase * 110) % 360}, 95%, 68%, ${intensity})`);
  holo.addColorStop(0.28, `hsla(${(phase * 110 + 75) % 360}, 95%, 66%, ${intensity})`);
  holo.addColorStop(0.55, `hsla(${(phase * 110 + 165) % 360}, 95%, 64%, ${intensity})`);
  holo.addColorStop(0.82, `hsla(${(phase * 110 + 250) % 360}, 95%, 66%, ${intensity})`);
  holo.addColorStop(1.00, `hsla(${(phase * 110 + 340) % 360}, 95%, 68%, ${intensity})`);

  ctx.save();
  ctx.lineWidth = 14;
  ctx.strokeStyle = holo;
  roundRectPath(ctx, pad + 12, pad + 12, size - 24, size - 24, Math.max(16, radius - 10));
  ctx.stroke();
  ctx.restore();
}

function getLiveMediaFrame(mediaIdx, t) {
  const m = MEDIA[mediaIdx];
  const lm = LOADED_MEDIA[mediaIdx];
  if (!m || !lm) return null;
  if (lm.frames && lm.frames.length > 0) {
    const idx = Math.floor(t * 9) % lm.frames.length;
    return lm.frames[idx] || lm.img;
  }
  return lm.img;
}

function drawContainedMedia(ctx, img, x, y, w, h, r) {
  if (!img || !img.width || !img.height) return false;
  ctx.save();
  roundRectPath(ctx, x, y, w, h, r);
  ctx.clip();
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(x, y, w, h);
  const scale = Math.max(w / img.width, h / img.height);
  const dw = img.width * scale;
  const dh = img.height * scale;
  ctx.drawImage(img, x + (w - dw) * 0.5, y + (h - dh) * 0.5, dw, dh);
  ctx.restore();
  return true;
}

function renderStickerArtwork(ctx, mod, localT, camPhase, globalT) {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  const scaleF = ctx.canvas.width / 512.0;
  ctx.scale(scaleF, scaleF);
  const wType = mod.widget || 'crt_hero';
  const pulse = 0.5 + 0.5 * Math.sin(globalT * 4.2 + mod.index * 1.1);
  const sweep = easeInOutCubic((Math.sin(globalT * 1.7 + mod.index * 1.3) + 1) * 0.5);

  drawHoloContour(ctx, 26, 460, 88, camPhase + mod.index * 0.65, 0.92);

  // Subtle metallic specular sheen inside die-cut sticker
  ctx.save();
  roundRectPath(ctx, 46, 46, 420, 420, 70);
  ctx.clip();

  if (wType === 'crt_hero') {
    // TV antennas
    ctx.strokeStyle = '#1F1B18';
    ctx.lineWidth = 10; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(240, 128); ctx.lineTo(185, 68); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(272, 128); ctx.lineTo(327, 68); ctx.stroke();
    ctx.fillStyle = '#EAB308'; ctx.beginPath(); ctx.arc(185, 68, 12, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#A855F7'; ctx.beginPath(); ctx.arc(327, 68, 12, 0, Math.PI * 2); ctx.fill();

    // Retro TV / Monitor Shell (Orange/Terracotta like HyperFrames!)
    ctx.fillStyle = P.accent;
    ctx.strokeStyle = '#181411';
    ctx.lineWidth = 8;
    roundRectPath(ctx, 76, 126, 360, 290, 44);
    ctx.fill(); ctx.stroke();

    // TV Screen inset
    roundRectPath(ctx, 102, 152, 240, 236, 28);
    ctx.fillStyle = '#0F172A';
    ctx.fill();
    const realImg = getLiveMediaFrame(mod.media_idx, globalT);
    if (!drawContainedMedia(ctx, realImg, 102, 152, 240, 236, 28)) {
      const sg = ctx.createLinearGradient(102, 152, 342, 388);
      sg.addColorStop(0, '#312E81'); sg.addColorStop(0.55, '#EC4899'); sg.addColorStop(1, '#F59E0B');
      ctx.fillStyle = sg;
      ctx.fill();
      ctx.fillStyle = '#F8FAFC';
      ctx.font = '800 58px "StudioDisplay", monospace';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('</>', 222, 266 + Math.sin(globalT * 3) * 6);
      ctx.textAlign = 'left';
    }
    // Live audio-reactive equalizer dots inside CRT edge
    for (let b = 0; b < 5; b++) {
      const bh = 16 + Math.abs(Math.sin(globalT * 5 + b)) * 34;
      ctx.fillStyle = '#38BDF8';
      ctx.fillRect(120 + b * 20, 366 - bh, 12, bh);
    }

    // Dials on right bezel
    ctx.fillStyle = '#7C3AED'; ctx.beginPath(); ctx.arc(388, 206, 24, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#FEF3C7'; ctx.beginPath(); ctx.arc(388, 272, 20, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    for (let s = 0; s < 3; s++) {
      ctx.fillStyle = '#181411';
      ctx.fillRect(364, 326 + s * 16, 48, 7);
    }

  } else if (wType === 'atom_counter') {
    // Dark holographic medallion background
    ctx.fillStyle = '#131624';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    // 3 rotating electron rings (Remotion style!)
    const angles = [-0.55 + globalT * 0.45, 0.55 + globalT * 0.45, 1.57 + globalT * 0.45];
    const colors = ['#38BDF8', '#F472B6', '#FACC15'];
    angles.forEach((ang, idx) => {
      ctx.save();
      ctx.translate(256, 256);
      ctx.rotate(ang);
      ctx.strokeStyle = colors[idx];
      ctx.lineWidth = 10;
      ctx.setLineDash([16, 12]);
      ctx.beginPath();
      ctx.ellipse(0, 0, 152, 58, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      // Orbiting electron glow bead
      const ex = Math.cos(globalT * 3.8 + idx * 2.1) * 152;
      const ey = Math.sin(globalT * 3.8 + idx * 2.1) * 58;
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.arc(ex, ey, 11, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    });

    // Center Metric Nucleus
    ctx.fillStyle = '#1E293B';
    ctx.beginPath(); ctx.arc(256, 256, 62 + pulse * 4, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 6; ctx.strokeStyle = P.accent; ctx.stroke();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '800 44px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText((mod.stat || '64').slice(0, 7), 256, 258);
    ctx.textAlign = 'left';

  } else if (wType === 'morph_3d_badge') {
    // Three.js Donut Wireframe -> Glossy Coated Shaded Torus morph!
    ctx.fillStyle = '#18141E';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    const cx = 256, cy = 256;
    // Left half: Cyan wireframe torus ribs
    ctx.save();
    ctx.beginPath(); ctx.rect(54, 54, 404 * sweep, 404); ctx.clip();
    const gPink = ctx.createRadialGradient(cx - 24, cy - 28, 30, cx, cy, 160);
    gPink.addColorStop(0, '#FF85C0'); gPink.addColorStop(0.5, '#E11D48'); gPink.addColorStop(1, '#701A75');
    ctx.fillStyle = gPink;
    ctx.beginPath();
    ctx.arc(cx, cy, 148, 0, Math.PI * 2);
    ctx.arc(cx, cy, 52, 0, Math.PI * 2, true);
    ctx.fill();
    // Frosting + sprinkles
    ctx.strokeStyle = '#FBCFE8'; ctx.lineWidth = 22;
    ctx.beginPath(); ctx.arc(cx, cy, 98, -0.4, Math.PI * 1.45); ctx.stroke();
    ctx.fillStyle = '#FACC15'; ctx.fillRect(190, 152, 22, 8);
    ctx.fillStyle = '#38BDF8'; ctx.fillRect(306, 212, 20, 8);
    ctx.fillStyle = '#FFFFFF'; ctx.fillRect(240, 342, 24, 8);
    ctx.restore();

    // Right half: Precision Cyan Wireframe Torus
    ctx.save();
    ctx.beginPath(); ctx.rect(54 + 404 * sweep, 54, 404 * (1 - sweep), 404); ctx.clip();
    ctx.strokeStyle = '#38BDF8'; ctx.lineWidth = 3.2;
    for (let r = 64; r <= 148; r += 21) {
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    }
    for (let a = 0; a < 16; a++) {
      const th = (a / 16) * Math.PI * 2 + globalT * 0.4;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(th) * 52, cy + Math.sin(th) * 52);
      ctx.lineTo(cx + Math.cos(th) * 148, cy + Math.sin(th) * 148);
      ctx.stroke();
    }
    ctx.restore();

    // Vertical Light Wipe Divider
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(54 + 404 * sweep - 3, 74, 6, 364);

  } else if (wType === 'wipe_cutout' || wType === 'sharp_4x_lens') {
    const splitX = 256 + Math.sin(globalT * 1.4 + mod.index) * 84;
    function drawCrystalEmblem() {
      ctx.fillStyle = '#FFFDF8'; ctx.fillRect(60, 60, 392, 392);
      ctx.fillStyle = P.accent;
      ctx.beginPath(); ctx.moveTo(256, 386); ctx.lineTo(118, 226); ctx.lineTo(152, 108); ctx.lineTo(256, 178); ctx.lineTo(360, 108); ctx.lineTo(394, 226); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.moveTo(256, 386); ctx.lineTo(148, 250); ctx.lineTo(256, 286); ctx.lineTo(364, 250); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#18181B';
      ctx.beginPath(); ctx.arc(204, 232, 13, 0, Math.PI * 2); ctx.arc(308, 232, 13, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(256, 282, 11, 0, Math.PI * 2); ctx.fill();
    }
    // Left half: Pixelated low-res mosaic version of same emblem
    ctx.save();
    ctx.beginPath(); ctx.rect(60, 60, splitX - 60, 392); ctx.clip();
    ctx.fillStyle = '#273040'; ctx.fillRect(60, 60, 392, 392);
    for (let gx = 60; gx < 452; gx += 32) {
      for (let gy = 60; gy < 452; gy += 32) {
        const dx = Math.abs(gx + 16 - 256);
        const dy = gy + 16 - 235;
        const inFox = (dx < 126 && dy > -120 && dy < 140 && (dx / 132 + Math.max(0, dy) / 160) < 1.05);
        ctx.fillStyle = inFox ? (dy > 20 && dx < 62 ? '#D6D3CD' : P.accent) : ((gx + gy) % 64 === 0 ? '#334155' : '#1E293B');
        ctx.fillRect(gx + 1, gy + 1, 29, 29);
      }
    }
    ctx.restore();

    // Right half: Crystal sharp vector emblem
    ctx.save();
    ctx.beginPath(); ctx.rect(splitX, 60, 452 - splitX, 392); ctx.clip();
    drawCrystalEmblem();
    ctx.restore();

    // Glowing Sweep Bar + `4x` Pill Lens
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(splitX - 3, 66, 6, 380);
    ctx.fillStyle = '#2563EB';
    roundRectPath(ctx, splitX - 44, 108, 88, 44, 22);
    ctx.fill();
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 4; ctx.stroke();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '800 26px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText((mod.stat || '4x').slice(0, 5), splitX, 130);
    ctx.textAlign = 'left';

  } else if (wType === 'node_pipeline') {
    ctx.fillStyle = '#171923';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    // Bezier wires with moving glowing data pulses
    const nodes = [[102, 148, '#38BDF8', 'IN'], [102, 266, '#A855F7', 'CTX'], [102, 368, '#10B981', 'RUN']];
    nodes.forEach(([nx, ny, col, lbl], ni) => {
      ctx.strokeStyle = col; ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.moveTo(nx + 94, ny);
      ctx.bezierCurveTo(230, ny, 220, 256, 272, 256);
      ctx.stroke();

      // Traveling data spark
      const pt = (globalT * 0.9 + ni * 0.33) % 1;
      const sx = lerp(nx + 94, 272, pt);
      const sy = lerp(ny, 256, easeInOutCubic(pt));
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.arc(sx, sy, 8, 0, Math.PI * 2); ctx.fill();

      ctx.fillStyle = '#1E293B';
      ctx.strokeStyle = col; ctx.lineWidth = 5;
      roundRectPath(ctx, 76, ny - 28, 120, 56, 16);
      ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#F8FAFC';
      ctx.font = '800 22px "StudioDisplay", sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(lbl, 136, ny + 1);
    });

    // Glowing Output Canvas Preview Card
    const og = ctx.createLinearGradient(268, 148, 434, 366);
    og.addColorStop(0, '#F59E0B'); og.addColorStop(0.55, '#EC4899'); og.addColorStop(1, '#6366F1');
    ctx.fillStyle = og;
    roundRectPath(ctx, 266, 148, 166, 216, 24);
    ctx.fill();
    ctx.strokeStyle = '#F8FAFC'; ctx.lineWidth = 6; ctx.stroke();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '800 22px "StudioBody", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('OUT', 349, 258);
    ctx.textAlign = 'left';

  } else if (wType === 'clapper_director') {
    // Film Clapperboard snapping open/shut with sunrise scene inside!
    ctx.fillStyle = '#FAF5EC';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    // Base clapper body
    ctx.fillStyle = '#1C1917';
    roundRectPath(ctx, 92, 166, 328, 232, 24);
    ctx.fill();

    // Clapper striped slate bar hinged at left rotating dynamically!
    ctx.save();
    ctx.translate(96, 166);
    ctx.rotate(-0.18 * (1 - sweep));
    ctx.fillStyle = '#18181B';
    roundRectPath(ctx, 0, -48, 324, 48, 12);
    ctx.fill();
    ctx.fillStyle = '#FAF5EC';
    for (let s = 26; s < 300; s += 68) {
      ctx.beginPath(); ctx.moveTo(s, -46); ctx.lineTo(s + 26, -46); ctx.lineTo(s + 8, -2); ctx.lineTo(s - 18, -2); ctx.closePath(); ctx.fill();
    }
    ctx.restore();

    // Inside glowing animated stage screen with mini mascot silhouette!
    const mg = ctx.createLinearGradient(116, 198, 396, 376);
    mg.addColorStop(0, '#F59E0B'); mg.addColorStop(0.6, '#EA580C'); mg.addColorStop(1, '#991B1B');
    ctx.fillStyle = mg;
    roundRectPath(ctx, 116, 196, 280, 178, 18);
    ctx.fill();

    // Stick figure jumping on glowing horizon!
    const jump = Math.abs(Math.sin(globalT * 5.2)) * 18;
    ctx.strokeStyle = '#18181B'; ctx.fillStyle = '#18181B'; ctx.lineWidth = 8; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.arc(256, 258 - jump, 18, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.moveTo(256, 276 - jump); ctx.lineTo(256, 326 - jump); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(222, 294 - jump); ctx.lineTo(256, 286 - jump); ctx.lineTo(292, 268 - jump); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(234, 362 - jump * 0.5); ctx.lineTo(256, 326 - jump); ctx.lineTo(280, 362 - jump * 0.5); ctx.stroke();

  } else if (wType === 'live_media') {
    // Real fetched target UI/GIF frame inside rounded macOS window frame
    ctx.fillStyle = '#FFFDF8';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();
    ctx.fillStyle = '#E5E7EB';
    ctx.fillRect(66, 94, 380, 44);
    ['#EF4444','#F59E0B','#10B981'].forEach((dc, di) => {
      ctx.fillStyle = dc; ctx.beginPath(); ctx.arc(98 + di * 22, 116, 7, 0, Math.PI * 2); ctx.fill();
    });
    const realImg = getLiveMediaFrame(mod.media_idx, globalT);
    if (!drawContainedMedia(ctx, realImg, 66, 138, 380, 300, 18)) {
      ctx.fillStyle = '#1E293B';
      roundRectPath(ctx, 66, 138, 380, 300, 18);
      ctx.fill();
      ctx.fillStyle = '#38BDF8';
      ctx.font = '800 34px "StudioDisplay", monospace';
      ctx.textAlign = 'center';
      ctx.fillText(mod.title || 'LIVE DEMO', 256, 290);
      ctx.textAlign = 'left';
    }
    // Live red pill top-right
    ctx.fillStyle = '#DC2626';
    roundRectPath(ctx, 328, 102, 102, 28, 14);
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '800 15px "StudioBody", sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('LIVE', 379, 117);
    ctx.textAlign = 'left';

  } else if (wType === 'ai_to_clean_ui') {
    // Crisp Before/After Wipe centered neatly inside bounds
    const cutX = 256 + Math.sin(globalT * 1.35 + mod.index) * 82;
    ctx.fillStyle = '#FFFDF8';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    // Right layer: Clean editorial card (`CLEAN UI`)
    ctx.save();
    ctx.beginPath(); ctx.rect(cutX, 82, 438 - cutX, 348); ctx.clip();
    ctx.fillStyle = '#FAF4E8';
    roundRectPath(ctx, 76, 86, 360, 340, 26);
    ctx.fill();
    ctx.strokeStyle = '#191715'; ctx.lineWidth = 6; ctx.stroke();
    ctx.fillStyle = P.accent; roundRectPath(ctx, 182, 122, 150, 28, 14); ctx.fill();
    ctx.fillStyle = '#191715';
    ctx.font = '800 32px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('CLEAN UI', 256, 206);
    ctx.fillStyle = '#15803D';
    ctx.font = '800 23px "StudioBody", sans-serif';
    ctx.fillText('✓ Made Crisp', 256, 256);
    ctx.fillStyle = '#191715'; roundRectPath(ctx, 176, 310, 160, 52, 12); ctx.fill();
    ctx.fillStyle = '#FFFFFF'; ctx.font = '800 21px "StudioBody", sans-serif';
    ctx.fillText('SHIP NOW', 256, 343);
    ctx.textAlign = 'left';
    ctx.restore();

    // Left layer: Cluttered dark purple bloat
    ctx.save();
    ctx.beginPath(); ctx.rect(74, 82, Math.max(0, cutX - 74), 348); ctx.clip();
    const pg = ctx.createLinearGradient(76, 86, 436, 426);
    pg.addColorStop(0, '#4C1D95'); pg.addColorStop(1, '#9D174D');
    ctx.fillStyle = pg;
    roundRectPath(ctx, 76, 86, 360, 340, 26);
    ctx.fill();
    ctx.fillStyle = '#FDE047'; ctx.font = '800 28px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('OLD BLOAT', 256, 214);
    ctx.fillStyle = 'rgba(255,255,255,0.68)'; ctx.font = '700 20px "StudioBody", sans-serif';
    ctx.fillText('Cluttered Slop', 256, 258);
    ctx.textAlign = 'left';
    ctx.restore();

    ctx.fillStyle = '#191715';
    ctx.fillRect(cutX - 4, 82, 8, 348);

  } else {
    // mp4_wave: Shiny Green/Terracotta MP4 Media Ready Equalizer (`FFmpeg` H.264 style!)
    ctx.fillStyle = '#FAF5EC';
    roundRectPath(ctx, 54, 54, 404, 404, 68);
    ctx.fill();

    // Folder/clip shape
    ctx.fillStyle = P.accent2;
    ctx.strokeStyle = '#181411'; ctx.lineWidth = 8;
    roundRectPath(ctx, 88, 92, 336, 328, 34);
    ctx.fill(); ctx.stroke();

    // Header pill badge
    ctx.fillStyle = '#FFFFFF';
    roundRectPath(ctx, 114, 116, 134, 38, 12);
    ctx.fill();
    ctx.fillStyle = '#181411'; ctx.font = '800 22px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText((mod.stat || '1080p').slice(0, 6), 181, 136);

    // Middle color bar strip
    ['#EF4444','#F59E0B','#10B981','#3B82F6','#8B5CF6'].forEach((bc, bi) => {
      ctx.fillStyle = bc;
      ctx.fillRect(114 + bi * 56, 174, 56, 74);
    });

    // Animated waveform bars at bottom
    for (let i = 0; i < 14; i++) {
      const barH = 14 + Math.abs(Math.sin(globalT * 6.5 + i * 0.7)) * 46;
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(118 + i * 20, 382 - barH * 0.5, 11, barH);
    }
    ctx.textAlign = 'left';
  }
  ctx.restore(); // inner clip
  ctx.restore(); // hiDPI transform
}

function renderLabelSticker(mod) {
  const cv = document.createElement('canvas');
  cv.width = 960; cv.height = 324;
  const ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, 960, 324);
  ctx.scale(1.5, 1.5);

  ctx.save();
  ctx.shadowColor = 'rgba(0,0,0,0.34)';
  ctx.shadowBlur = 16; ctx.shadowOffsetY = 8;
  ctx.fillStyle = P.labelBg;
  roundRectPath(ctx, 18, 14, 604, 182, 26);
  ctx.fill();
  ctx.restore();

  ctx.strokeStyle = P.labelBorder;
  ctx.lineWidth = 3;
  roundRectPath(ctx, 18, 14, 604, 182, 26);
  ctx.stroke();

  // Left terracotta badge pill
  ctx.fillStyle = P.accent;
  ctx.font = '800 22px "StudioDisplay", sans-serif';
  ctx.fillText(mod.num, 42, 62);

  // Main Title
  ctx.fillStyle = '#191715';
  ctx.font = '800 44px "StudioDisplay", sans-serif';
  ctx.fillText((mod.title || '').slice(0, 17), 92, 68);

  // Crisp subtitle
  ctx.fillStyle = '#4B443C';
  ctx.font = '700 25px "StudioBody", sans-serif';
  ctx.fillText((mod.subtitle || '').slice(0, 32), 42, 118);

  // Monospace handle/domain line
  ctx.fillStyle = '#786E62';
  ctx.font = '700 21px Consolas, monospace';
  ctx.fillText((mod.meta || '').slice(0, 34), 42, 160);

  const tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = 8;
  return tex;
}

// ===================== BUILD THREE.JS 3D STUDIO WORLD =====================
const canvas = document.getElementById('gl-canvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setSize(__STAGE_W__, __STAGE_H__, false);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;

const maxAniso = Math.min(16, renderer.capabilities.getMaxAnisotropy() || 8);

const scene = new THREE.Scene();
scene.background = new THREE.Color(P.fogHex);
if (!P.isLight) {
  scene.fog = new THREE.Fog(P.fogHex, 28, 66);
}

const camera = new THREE.PerspectiveCamera(__CAM_FOV__, __STAGE_W__ / __STAGE_H__, 0.1, 75);
const LOTTIE_VECTORS = __LOTTIE_VECTORS_JSON__;
let _lottieCueAnim = null;
try {
  const lottieEl = document.getElementById('lottie-corner-cue');
  if (lottieEl && typeof lottie !== 'undefined' && LOTTIE_VECTORS && LOTTIE_VECTORS.pulse_ring) {
    _lottieCueAnim = lottie.loadAnimation({
      container: lottieEl, renderer: 'svg', loop: true, autoplay: false, animationData: LOTTIE_VECTORS.pulse_ring
    });
  }
} catch (_) {}

// Calibrated Crisp Studio Lighting (High contrast without milky ACES washout)
const ambLight = new THREE.AmbientLight(0xFFF9F0, P.isLight ? 0.80 : 0.72);
scene.add(ambLight);

const keyLight = new THREE.DirectionalLight(P.sunColor, P.isLight ? 0.65 : 1.15);
keyLight.position.set(4.5, 9.2, 5.2);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.camera.near = 1;
keyLight.shadow.camera.far = 25;
keyLight.shadow.camera.left = -8;
keyLight.shadow.camera.right = 8;
keyLight.shadow.camera.top = 8;
keyLight.shadow.camera.bottom = -8;
keyLight.shadow.bias = -0.0004;
scene.add(keyLight);

const rimLight = new THREE.DirectionalLight(0x93C5FD, 0.42);
rimLight.position.set(-5.0, 4.5, -5.5);
scene.add(rimLight);

// Desk Floor
const deskTex = createDeskTexture();
const deskMesh = new THREE.Mesh(
  new THREE.PlaneGeometry(34, 28),
  new THREE.MeshStandardMaterial({ map: deskTex, roughness: P.deskMode === 'walnut' ? 0.62 : 0.88, metalness: 0.05 })
);
deskMesh.rotation.x = -Math.PI / 2;
deskMesh.receiveShadow = true;
scene.add(deskMesh);

// Beveled 3D MacBook Aluminum Lid Slab
const lidGroup = new THREE.Group();
const lw = 6.3, lh = 4.4, r = 0.28;
const lidShape = new THREE.Shape();
lidShape.moveTo(-lw/2 + r, -lh/2);
lidShape.lineTo(lw/2 - r, -lh/2);
lidShape.quadraticCurveTo(lw/2, -lh/2, lw/2, -lh/2 + r);
lidShape.lineTo(lw/2, lh/2 - r);
lidShape.quadraticCurveTo(lw/2, lh/2, lw/2 - r, lh/2);
lidShape.lineTo(-lw/2 + r, lh/2);
lidShape.quadraticCurveTo(-lw/2, lh/2, -lw/2, lh/2 - r);
lidShape.lineTo(-lw/2, -lh/2 + r);
lidShape.quadraticCurveTo(-lw/2, -lh/2, -lw/2 + r, -lh/2);

const lidGeo = new THREE.ExtrudeGeometry(lidShape, {
  depth: 0.12, bevelEnabled: true, bevelSegments: 4, steps: 1, bevelSize: 0.04, bevelThickness: 0.045
});
lidGeo.rotateX(Math.PI / 2);
// Re-normalize UVs to [0,1] on top plane so brushed aluminum maps cleanly across full lid
const posAttr = lidGeo.attributes.position;
const uvAttr = lidGeo.attributes.uv;
for (let i = 0; i < posAttr.count; i++) {
  uvAttr.setXY(i, (posAttr.getX(i) + lw/2) / lw, (posAttr.getZ(i) + lh/2) / lh);
}
const lidMesh = new THREE.Mesh(
  lidGeo,
  new THREE.MeshStandardMaterial({ map: createBrushedAluminumTexture(), roughness: 0.34, metalness: 0.56 })
);
lidMesh.position.y = 0.14;
lidMesh.castShadow = true;
lidMesh.receiveShadow = true;
lidGroup.add(lidMesh);

// Laptop black hinge lip
const hingeMesh = new THREE.Mesh(
  new THREE.BoxGeometry(2.8, 0.11, 0.16),
  new THREE.MeshStandardMaterial({ color: P.lidEdgeHex, roughness: 0.45, metalness: 0.3 })
);
hingeMesh.position.set(0, 0.06, -lh/2 - 0.02);
hingeMesh.castShadow = true;
lidGroup.add(hingeMesh);

// Slight stylish desk angle matching pullout photo
lidGroup.rotation.y = -0.04;
scene.add(lidGroup);

// Desk Prop 1: Ceramic Coffee Mug (LatheGeometry + Handle Torus + Espresso Menu Surface)
const mugGroup = new THREE.Group();
const mugPts = [
  new THREE.Vector2(0.0, 0.0), new THREE.Vector2(0.42, 0.0), new THREE.Vector2(0.45, 0.08),
  new THREE.Vector2(0.46, 0.96), new THREE.Vector2(0.42, 1.00), new THREE.Vector2(0.39, 0.95),
  new THREE.Vector2(0.38, 0.14), new THREE.Vector2(0.0, 0.14)
];
const mugMesh = new THREE.Mesh(
  new THREE.LatheGeometry(mugPts, 40),
  new THREE.MeshStandardMaterial({ color: P.mugColor, roughness: 0.42, metalness: 0.08 })
);
mugMesh.castShadow = true; mugMesh.receiveShadow = true;
mugGroup.add(mugMesh);

const coffeeDisc = new THREE.Mesh(
  new THREE.CircleGeometry(0.385, 32),
  new THREE.MeshStandardMaterial({ color: 0x1A0F0A, roughness: 0.15, metalness: 0.1 })
);
coffeeDisc.rotation.x = -Math.PI / 2;
coffeeDisc.position.y = 0.84;
mugGroup.add(coffeeDisc);

const mugHandle = new THREE.Mesh(
  new THREE.TorusGeometry(0.24, 0.055, 14, 30, Math.PI),
  new THREE.MeshStandardMaterial({ color: P.mugColor, roughness: 0.42 })
);
mugHandle.rotation.z = -Math.PI / 2;
mugHandle.position.set(0.43, 0.52, 0);
mugHandle.castShadow = true;
mugGroup.add(mugHandle);

mugGroup.position.set(-2.05, 0.0, -3.12);
mugGroup.rotation.y = 0.25;
scene.add(mugGroup);

// Desk Prop 2: Terracotta Potted Plant with Glossy Radial Leaves
const plantGroup = new THREE.Group();
const potPts = [
  new THREE.Vector2(0.0, 0.0), new THREE.Vector2(0.44, 0.0), new THREE.Vector2(0.56, 0.82),
  new THREE.Vector2(0.59, 0.84), new THREE.Vector2(0.59, 0.96), new THREE.Vector2(0.51, 0.96),
  new THREE.Vector2(0.48, 0.80), new THREE.Vector2(0.0, 0.78)
];
const potMesh = new THREE.Mesh(
  new THREE.LatheGeometry(potPts, 36),
  new THREE.MeshStandardMaterial({ color: P.potColor, roughness: 0.74, metalness: 0.02 })
);
potMesh.castShadow = true; potMesh.receiveShadow = true;
plantGroup.add(potMesh);

const soilMesh = new THREE.Mesh(
  new THREE.CircleGeometry(0.49, 24),
  new THREE.MeshStandardMaterial({ color: 0x261B13, roughness: 0.95 })
);
soilMesh.rotation.x = -Math.PI / 2;
soilMesh.position.y = 0.81;
plantGroup.add(soilMesh);

const leafMat = new THREE.MeshStandardMaterial({ color: P.leafColor, roughness: 0.36, side: THREE.DoubleSide });
const leafShape = new THREE.Shape();
leafShape.moveTo(0, 0);
leafShape.quadraticCurveTo(0.28, 0.48, 0, 1.02);
leafShape.quadraticCurveTo(-0.28, 0.48, 0, 0);
const leafGeo = new THREE.ShapeGeometry(leafShape, 12);
for (let li = 0; li < 8; li++) {
  const leaf = new THREE.Mesh(leafGeo, leafMat);
  const ang = (li / 8) * Math.PI * 2 + 0.2;
  leaf.rotation.order = 'YXZ';
  leaf.position.set(Math.cos(ang) * 0.10, 0.82, Math.sin(ang) * 0.10);
  leaf.rotation.y = ang;
  leaf.rotation.x = 0.74 + (li % 2) * 0.22;
  leaf.scale.setScalar(0.88 + (li % 3) * 0.14);
  leaf.castShadow = true;
  plantGroup.add(leaf);
}
plantGroup.position.set(2.08, 0.0, -3.18);
scene.add(plantGroup);

// Left Sticker Backing Sheet (Peel-Off Sheet at 0.0s–2.5s!)
const backingSheet = new THREE.Mesh(
  new THREE.PlaneGeometry(3.2, 4.2),
  new THREE.MeshStandardMaterial({ map: createBackingSheetTexture(), roughness: 0.72, metalness: 0.02 })
);
backingSheet.rotation.set(-Math.PI / 2, 0, 0.12);
backingSheet.position.set(-4.35, 0.015, -0.35);
backingSheet.receiveShadow = true;
scene.add(backingSheet);

// Right Summary Index Sheet (Razor-sharp 2K MeshBasicMaterial + Soft Floor Shadow Slab!)
const INDEX_POS = new THREE.Vector3(5.65, 0.032, 0.0);
const indexTex = createIndexSheetTexture();
indexTex.anisotropy = maxAniso;
const indexSheetShadow = new THREE.Mesh(
  new THREE.PlaneGeometry(3.65, 4.78),
  new THREE.MeshBasicMaterial({ map: createSoftShadowTexture(), transparent: true, opacity: 0.44, depthWrite: false })
);
indexSheetShadow.rotation.set(-Math.PI / 2, 0, -0.02);
indexSheetShadow.position.set(INDEX_POS.x + 0.06, 0.012, INDEX_POS.z + 0.08);
scene.add(indexSheetShadow);

const indexSheet = new THREE.Mesh(
  new THREE.PlaneGeometry(3.4, 4.53),
  new THREE.MeshBasicMaterial({ map: indexTex })
);
indexSheet.rotation.set(-Math.PI / 2, 0, -0.02);
indexSheet.position.copy(INDEX_POS);
scene.add(indexSheet);

// ===================== 6 DIE-CUT STICKER PAIRS ON MACBOOK LID =====================
// 3 columns x 2 rows cleanly positioned on lid (width 6.3 x depth 4.4)
const SLOTS = [
  { x: -1.96, z: -0.94, tilt: -0.025 },
  { x:  0.00, z: -0.94, tilt:  0.018 },
  { x:  1.96, z: -0.94, tilt: -0.020 },
  { x: -1.96, z:  1.06, tilt:  0.022 },
  { x:  0.00, z:  1.06, tilt: -0.018 },
  { x:  1.96, z:  1.06, tilt:  0.026 },
];

const softShadowTex = createSoftShadowTexture();
const stickerObjects = [];
MODULES.forEach((mod, i) => {
  const slot = SLOTS[i] || SLOTS[0];
  const group = new THREE.Group();

  // Ultra-sharp 1024x1024 CanvasTexture for razor-crisp widget art + holographic glint
  const cv = document.createElement('canvas');
  cv.width = 1024; cv.height = 1024;
  const ctx = cv.getContext('2d');
  const tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = maxAniso;

  // Subdivided plane so Sticker 0 can physically peel and curl cleanly in 3D space!
  const artGeo = new THREE.PlaneGeometry(1.42, 1.42, 16, 16);
  const basePos = Float32Array.from(artGeo.attributes.position.array);
  const artMat = new THREE.MeshStandardMaterial({
    map: tex, transparent: true, alphaTest: 0.08,
    roughness: 0.24, metalness: 0.14, side: THREE.DoubleSide
  });
  const artMesh = new THREE.Mesh(artGeo, artMat);
  artMesh.rotation.x = -Math.PI / 2;
  artMesh.castShadow = true;
  artMesh.receiveShadow = true;
  group.add(artMesh);

  // Soft feathered rounded contact shadow decal beneath sticker (zero hard rectangle!)
  const shMat = new THREE.MeshBasicMaterial({ map: softShadowTex, transparent: true, opacity: 0.58, depthWrite: false });
  const shMesh = new THREE.Mesh(new THREE.PlaneGeometry(1.68, 1.68), shMat);
  shMesh.rotation.x = -Math.PI / 2;
  shMesh.position.y = -0.008;
  group.add(shMesh);

  // Sand-beige label strip sticker beneath art badge
  const lblTex = renderLabelSticker(mod);
  const lblMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(1.56, 0.52),
    new THREE.MeshStandardMaterial({
      map: lblTex, transparent: true, alphaTest: 0.08,
      roughness: 0.48, metalness: 0.04
    })
  );
  lblMesh.rotation.set(-Math.PI / 2, 0, slot.tilt);
  lblMesh.position.set(0, 0.004, 0.88);
  lblMesh.castShadow = true;
  group.add(lblMesh);

  group.position.set(slot.x, 0.195, slot.z - 0.18);
  lidGroup.add(group);

  stickerObjects.push({
    mod, slot, group, artMesh, artGeo, basePos, cv, ctx, tex, shMesh, lblMesh
  });
});

// Helper: Get lid slot world coords accounting for lidGroup rotation
function slotWorld(idx) {
  const sl = SLOTS[Math.min(idx, SLOTS.length - 1)];
  const v = new THREE.Vector3(sl.x, 0.195, sl.z + 0.08);
  v.applyAxisAngle(new THREE.Vector3(0, 1, 0), lidGroup.rotation.y);
  return v;
}

// Smooth piecewise 3D camera choreography curve across peel -> 6 live modules -> lid pullout -> index sheet!
function computeCameraAndRig(t) {
  const p = clamp01(t / Math.max(1.0, TOTAL_DUR));
  const lastModEnd = Number(MODULES[MODULES.length - 1]?.end || 0);
  const hasRealModTiming = lastModEnd > 1.0;
  const finSec = Number(FINALE_START || 0) > 1.0 ? Number(FINALE_START) : (hasRealModTiming ? lastModEnd : TOTAL_DUR * 0.76);
  const tourEnd = hasRealModTiming ? clamp01(finSec / Math.max(1.0, TOTAL_DUR)) : 0.76;
  const pullEnd = Math.min(0.95, tourEnd + Math.max(0.08, (1.0 - tourEnd) * 0.48));

  let eye = new THREE.Vector3();
  let target = new THREE.Vector3();
  let roll = 0;
  let activeModule = 0;

  if (p < 0.085) {
    // 0% -> 8.5%: Macro angled close-up watching Hero Sticker #0 peel off paper sheet & slap onto lid
    const u = easeInOutCubic(p / 0.085);
    const s0 = slotWorld(0);
    eye.set(lerp(-3.55, s0.x - 0.10, u), lerp(5.10, 4.35, u), lerp(2.55, s0.z + 2.85, u));
    target.set(lerp(-3.15, s0.x, u), 0.19, lerp(-0.55, s0.z + 0.14, u));
    roll = lerp(-0.06, 0.02, u);
    activeModule = 0;

    if (u > 0.78 && u < 0.96) {
      const imp = Math.sin((u - 0.78) * 35) * (1 - (u - 0.78) / 0.18) * 0.04;
      eye.y += imp;
    }
  } else if (p < tourEnd) {
    // Whisper-timed fluid glide visiting modules 0..5 cleanly inside 9:16 portrait width
    let idxA = 0, idxB = 1, localF = 0;
    if (hasRealModTiming) {
      const tTourStart = TOTAL_DUR * 0.085;
      for (let k = 0; k < MODULES.length; k++) {
        const s0 = k === 0 ? tTourStart : Math.max(tTourStart, Number(MODULES[k].start));
        const s1 = k === MODULES.length - 1 ? finSec : Math.min(finSec, Number(MODULES[k].end));
        if (t <= s1 || k === MODULES.length - 1) {
          idxA = k;
          idxB = Math.min(MODULES.length - 1, k + 1);
          localF = clamp01((t - s0) / Math.max(0.5, s1 - s0));
          break;
        }
      }
    } else {
      const tourU = (p - 0.085) / (tourEnd - 0.085);
      const scaled = tourU * 5.0;
      idxA = Math.min(4, Math.floor(scaled));
      idxB = Math.min(5, idxA + 1);
      localF = scaled - idxA;
    }
    const trans = idxA === idxB ? 0 : clamp01((localF - 0.62) / 0.38);
    const e = easeInOutCubic(trans);
    activeModule = e > 0.5 ? idxB : idxA;

    const wa = slotWorld(idxA);
    const wb = slotWorld(idxB);
    const arcLift = Math.sin(e * Math.PI) * 1.15;
    const tx = lerp(wa.x, wb.x, e);
    const tz = lerp(wa.z, wb.z, e);
    eye.set(
      tx + Math.sin(globalPhase(t) * 0.65) * 0.16,
      4.35 + arcLift,
      tz + 2.85 + arcLift * 0.45
    );
    target.set(tx, 0.19, tz + 0.14);
    roll = Math.sin(e * Math.PI) * (wb.x >= wa.x ? -0.045 : 0.045);
  } else if (p < pullEnd) {
    // 76% -> 89%: Dramatic 3D Pull-Out framing FULL MacBook lid + all 6 stickers + coffee mug & lush plant!
    const rawU = (p - tourEnd) / (pullEnd - tourEnd);
    const u = easeOutCubic(clamp01(rawU / 0.52));
    const wLast = slotWorld(5);
    eye.set(
      lerp(wLast.x, 0.0, u),
      lerp(4.35, 18.6, u),
      lerp(wLast.z + 2.85, 11.1, u)
    );
    target.set(lerp(wLast.x, 0.0, u), lerp(0.19, 0.12, u), lerp(wLast.z + 0.14, -0.72, u));
    roll = lerp(0.0, -0.008, u);
    activeModule = 5;
  } else {
    // 89% -> 100%: Crisp whip-pan onto right printed Index Card Sheet with full studio desk border!
    const u = easeOutCubic((p - pullEnd) / (1.0 - pullEnd));
    const uPan = clamp01(u / 0.58);
    const k = easeInOutCubic(uPan);
    eye.set(
      lerp(0.0, INDEX_POS.x, k),
      lerp(18.6, 8.95, k),
      lerp(11.1, INDEX_POS.z + 2.65, k)
    );
    target.set(
      lerp(0.0, INDEX_POS.x, k),
      lerp(0.12, 0.02, k),
      lerp(-0.72, INDEX_POS.z + 0.24, k)
    );
    roll = 0;
    activeModule = 5;
  }

  return { eye, target, roll, activeModule, p };
}

function globalPhase(t) { return t * 1.1; }

function updateStickersAtTime(t, eyePos) {
  const p = clamp01(t / Math.max(1.0, TOTAL_DUR));
  const tourU = clamp01((p - 0.085) / (0.76 - 0.085));

  stickerObjects.forEach((st, i) => {
    // Animate CanvasTexture content at 30fps!
    const camAngle = Math.atan2(eyePos.x - st.slot.x, eyePos.z - st.slot.z);
    renderStickerArtwork(st.ctx, st.mod, t, camAngle + t * 0.45, t);
    st.tex.needsUpdate = true;

    if (i === 0) {
      // Hero sticker #0 physical 3D curl & peel flight off paper sheet onto lid slot 0!
      const peelP = clamp01(t / 1.95);
      const flight = easeInOutCubic(peelP);
      const curl = Math.sin(flight * Math.PI); // peaks mid-air as vinyl bends!

      // World path from backing sheet (-4.35, 0.04, -0.35) -> lid slot 0 (-1.96, 0.195, -1.12)
      const startX = -4.25, startZ = -0.35;
      const endPos = slotWorld(0);
      const wx = lerp(startX, st.slot.x, flight);
      const wz = lerp(startZ, st.slot.z - 0.18, flight);
      const wy = lerp(0.06, 0.195, flight) + curl * 0.85;
      st.group.position.set(wx, wy, wz);

      // Physical vinyl curl deformation on top/right vertices
      const arr = st.artGeo.attributes.position.array;
      const base = st.basePos;
      for (let vi = 0; vi < arr.length; vi += 3) {
        const bx = base[vi];
        const by = base[vi + 1];
        const edge = clamp01((bx + 0.71) / 1.42);
        arr[vi] = bx;
        arr[vi + 1] = by + Math.sin(edge * Math.PI * 0.85) * curl * 0.18;
        arr[vi + 2] = base[vi + 2] + Math.pow(edge, 1.8) * curl * 0.55;
      }
      st.artGeo.attributes.position.needsUpdate = true;
      st.artGeo.computeVertexNormals();

      // Label tag glides softly in right after sticker lands!
      const lblP = easeOutBack(clamp01((t - 1.55) / 0.45));
      st.lblMesh.scale.setScalar(lblP);
      st.shMesh.material.opacity = lerp(0.14, 0.30, 1 - curl);
      st.shMesh.position.y = -wy + 0.182;
    } else {
      // Subsequent stickers pop cleanly with spring settle just ahead of camera arrival!
      const arriveAt = Math.max(0, ((i - 1) / 5) * 0.65);
      const popP = easeOutBack(clamp01((p - (0.04 + arriveAt * 0.45)) / 0.065));
      const popScale = lerp(0.86, 1.0, popP);
      st.group.scale.setScalar(popScale);
    }
  });
}

// ===================== CAPTION & MASCOT HUD SYNC =====================
const hudStep = document.getElementById('hud-step');
const progFill = document.getElementById('prog-fill');
const capPill = document.getElementById('cap-pill');
const mascotPip = document.getElementById('mascot-pip');
const mascotPipSvg = document.getElementById('mascot-pip-svg');
const mascotPipTag = document.getElementById('mascot-pip-tag');

function updateCaptionHud(t) {
  let active = null;
  for (let i = 0; i < CHUNKS.length; i++) {
    if (t >= CHUNKS[i].start - 0.05 && t <= CHUNKS[i].end + 0.08) {
      active = CHUNKS[i];
      break;
    }
  }
  if (!active && CHUNKS.length > 0) {
    // Hold nearest chunk cleanly during micro-pauses between words
    for (let i = CHUNKS.length - 1; i >= 0; i--) {
      if (t >= CHUNKS[i].start) {
        active = CHUNKS[i];
        break;
      }
    }
    if (!active) active = CHUNKS[0];
  }
  if (!active) {
    capPill.style.opacity = '0';
    return;
  }
  let htmlOut = '';
  if (active.html) {
    htmlOut = String(active.html);
  } else if (Array.isArray(active.words) && active.words.length) {
    htmlOut = active.words.map((w) => {
      const isNow = t >= w.start && t <= w.end;
      const esc = String(w.word || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      return isNow ? `<span class="hl-word">${esc}</span>` : esc;
    }).join(' ');
  } else if (active.plain || active.text) {
    htmlOut = String(active.plain || active.text).replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  if (!htmlOut.trim()) {
    capPill.style.opacity = '0';
    return;
  }
  capPill.style.opacity = '1';
  capPill.innerHTML = htmlOut;
}

function updateMascotHud(t, p) {
  if (!SHOW_MASCOT || !mascotPip) return;
  mascotPip.style.display = 'flex';
  mascotPipTag.textContent = CHAR_STYLE.toUpperCase();
  const vIdx = Math.min(Math.max(0, VOICE_ENV.length - 1), Math.floor(t * 30));
  const vVal = VOICE_ENV[vIdx] ?? 0.5;
  const mood = p > 0.76 ? 'win' : (p < 0.12 ? 'hook' : 'point');
  if (typeof buildCharacterSvg === 'function') {
    mascotPipSvg.innerHTML = buildCharacterSvg({ style: CHAR_STYLE, mood, t, voice: vVal, darkBg: false });
  }
}

// ===================== SECOND 3D WORLD: FLOATING TITANIUM SMARTPHONE + BENTO SLABS (cinema3d_phone) =====================
const phoneStageGroup = new THREE.Group();
scene.add(phoneStageGroup);
phoneStageGroup.visible = (WORLD_MODE === 'phone_stage');

const phoneScreenCv = document.createElement('canvas');
phoneScreenCv.width = 720; phoneScreenCv.height = 1440;
const phoneScreenCtx = phoneScreenCv.getContext('2d');
const phoneScreenTex = new THREE.CanvasTexture(phoneScreenCv);
phoneScreenTex.anisotropy = maxAniso;

const phoneCards = [];
let phoneHeroRig = null;

if (WORLD_MODE === 'phone_stage') {
  lidGroup.visible = false;
  mugGroup.visible = false;
  plantGroup.visible = false;
  backingSheet.visible = false;
  indexSheet.visible = false;
  indexSheetShadow.visible = false;

  phoneHeroRig = new THREE.Group();
  const pw = 2.45, ph = 5.0, pr = 0.28;
  const pShape = new THREE.Shape();
  pShape.moveTo(-pw/2 + pr, -ph/2); pShape.lineTo(pw/2 - pr, -ph/2);
  pShape.quadraticCurveTo(pw/2, -ph/2, pw/2, -ph/2 + pr);
  pShape.lineTo(pw/2, ph/2 - pr); pShape.quadraticCurveTo(pw/2, ph/2, pw/2 - pr, ph/2);
  pShape.lineTo(-pw/2 + pr, ph/2); pShape.quadraticCurveTo(-pw/2, ph/2, -pw/2, ph/2 - pr);
  pShape.lineTo(-pw/2, -ph/2 + pr); pShape.quadraticCurveTo(-pw/2, -ph/2, -pw/2 + pr, -ph/2);

  const phoneBody = new THREE.Mesh(
    new THREE.ExtrudeGeometry(pShape, { depth: 0.18, bevelEnabled: true, bevelSegments: 4, steps: 1, bevelSize: 0.035, bevelThickness: 0.035 }),
    new THREE.MeshStandardMaterial({ color: P.isLight ? 0xD2C7B8 : 0x3F4654, roughness: 0.28, metalness: 0.72 })
  );
  phoneBody.position.z = -0.09;
  phoneBody.castShadow = true;
  phoneHeroRig.add(phoneBody);

  // Obsidian Glass Front Bezel + Live Animated Screen
  const bezelMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(pw - 0.08, ph - 0.08),
    new THREE.MeshBasicMaterial({ color: 0x0B0F19 })
  );
  bezelMesh.position.z = 0.132;
  phoneHeroRig.add(bezelMesh);

  const screenMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(pw - 0.22, ph - 0.24),
    new THREE.MeshBasicMaterial({ map: phoneScreenTex })
  );
  screenMesh.position.z = 0.138;
  phoneHeroRig.add(screenMesh);

  // Dynamic Island Pill
  const islandMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(0.68, 0.16),
    new THREE.MeshBasicMaterial({ color: 0x050505 })
  );
  islandMesh.position.set(0, ph/2 - 0.30, 0.142);
  phoneHeroRig.add(islandMesh);

  phoneHeroRig.position.set(0, 3.05, 0);
  phoneStageGroup.add(phoneHeroRig);

  // Orbiting 3D Floating Bento Pillars (`MODULES[0..5]`) arranged around smartphone
  const cardSpots = [
    { x: -2.45, y: 4.35, z: -0.75, ry:  0.26 },
    { x:  2.45, y: 4.15, z: -0.65, ry: -0.26 },
    { x: -2.55, y: 2.75, z:  0.35, ry:  0.22 },
    { x:  2.55, y: 2.65, z:  0.35, ry: -0.22 },
    { x: -2.25, y: 1.25, z: -0.35, ry:  0.18 },
    { x:  2.25, y: 1.20, z: -0.35, ry: -0.18 },
  ];
  MODULES.forEach((mod, idx) => {
    const sp = cardSpots[idx] || cardSpots[0];
    const cCv = document.createElement('canvas');
    cCv.width = 640; cCv.height = 380;
    const cCtx = cCv.getContext('2d');
    const cTex = new THREE.CanvasTexture(cCv);
    cTex.anisotropy = maxAniso;

    const cardMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2.10, 1.25),
      new THREE.MeshBasicMaterial({ map: cTex, transparent: true })
    );
    cardMesh.position.set(sp.x, sp.y, sp.z);
    cardMesh.rotation.y = sp.ry;
    cardMesh.castShadow = true;
    phoneStageGroup.add(cardMesh);
    phoneCards.push({ mod, sp, mesh: cardMesh, cv: cCv, ctx: cCtx, tex: cTex });
  });
}

function drawPhoneStageFrame(t, p, activeMod) {
  // Draw Smartphone Interactive Live UI Screen (720x1440)
  const ctx = phoneScreenCtx;
  ctx.fillStyle = '#0F172A';
  ctx.fillRect(0, 0, 720, 1440);

  // Top Header inside 3D Phone
  const grad = ctx.createLinearGradient(0, 0, 720, 320);
  grad.addColorStop(0, P.accent); grad.addColorStop(1, '#7C3AED');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 720, 260);
  ctx.fillStyle = '#FFFFFF';
  ctx.font = '800 38px "StudioDisplay", sans-serif';
  ctx.fillText((MODULES[0]?.title || 'Showcase').slice(0, 18), 44, 140);
  ctx.font = '700 24px "StudioBody", sans-serif';
  ctx.fillStyle = 'rgba(255,255,255,0.88)';
  ctx.fillText((MODULES[0]?.meta || '').slice(0, 30), 44, 194);

  // Main Real Live Media / Demo Viewport inside 3D Phone Screen!
  const img = getLiveMediaFrame(p > 0.45 && MEDIA.length > 1 ? 1 : 0, t);
  if (!drawContainedMedia(ctx, img, 36, 290, 648, 520, 32)) {
    ctx.fillStyle = '#1E293B';
    roundRectPath(ctx, 36, 290, 648, 520, 32);
    ctx.fill();
    ctx.fillStyle = '#38BDF8';
    ctx.font = '800 54px "StudioDisplay", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText((MODULES[activeMod]?.stat || 'LIVE').slice(0, 8), 360, 560);
    ctx.textAlign = 'left';
  }

  // Live Active Feature Card inside Phone Screen
  const am = MODULES[activeMod] || MODULES[0];
  ctx.fillStyle = '#1E293B';
  roundRectPath(ctx, 36, 845, 648, 280, 30);
  ctx.fill();
  ctx.strokeStyle = P.accent; ctx.lineWidth = 5; ctx.stroke();
  ctx.fillStyle = P.accent;
  ctx.font = '800 28px "StudioDisplay", sans-serif';
  ctx.fillText(`STEP ${am.num} · ${(am.badge || 'LIVE').toUpperCase()}`, 68, 912);
  ctx.fillStyle = '#F8FAFC';
  ctx.font = '800 44px "StudioDisplay", sans-serif';
  ctx.fillText((am.title || '').slice(0, 20), 68, 982);
  ctx.fillStyle = '#94A3B8';
  ctx.font = '700 28px "StudioBody", sans-serif';
  ctx.fillText((am.subtitle || '').slice(0, 32), 68, 1048);

  // Live Audio / Progress Bars at bottom of Phone Screen
  for (let b = 0; b < 18; b++) {
    const bh = 18 + Math.abs(Math.sin(t * 6.0 + b * 0.5)) * 56;
    ctx.fillStyle = (b % 3 === 0) ? P.accent : '#38BDF8';
    ctx.fillRect(52 + b * 35, 1280 - bh * 0.5, 22, bh);
  }
  ctx.fillStyle = '#FACC15';
  roundRectPath(ctx, 36, 1320, 648, 82, 22);
  ctx.fill();
  ctx.fillStyle = '#11100F';
  ctx.font = '800 30px "StudioDisplay", sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(CTA_FOOTER, 360, 1370);
  ctx.textAlign = 'left';
  phoneScreenTex.needsUpdate = true;

  // Render Orbiting Bento Cards with animated progress bar & active focus glow!
  phoneCards.forEach((pc, i) => {
    const isAct = (i === activeMod);
    const ctxC = pc.ctx;
    ctxC.clearRect(0, 0, 640, 380);
    ctxC.save();
    ctxC.shadowColor = isAct ? P.accent : 'rgba(0,0,0,0.28)';
    ctxC.shadowBlur = isAct ? 28 : 16;
    ctxC.fillStyle = P.isLight ? 'rgba(255,253,248,0.96)' : 'rgba(18,22,34,0.94)';
    roundRectPath(ctxC, 18, 18, 604, 344, 34);
    ctxC.fill();
    ctxC.restore();

    ctxC.strokeStyle = isAct ? P.accent : (P.isLight ? 'rgba(25,23,21,0.20)' : 'rgba(255,255,255,0.22)');
    ctxC.lineWidth = isAct ? 8 : 3.5;
    roundRectPath(ctxC, 18, 18, 604, 344, 34);
    ctxC.stroke();

    ctxC.fillStyle = P.accent;
    ctxC.font = '800 28px "StudioDisplay", sans-serif';
    ctxC.fillText(`${pc.mod.num} · ${(pc.mod.stat || 'FEATURE').slice(0, 9)}`, 48, 82);

    ctxC.fillStyle = P.isLight ? '#0D0C0A' : '#FFFFFF';
    ctxC.font = '800 42px "StudioDisplay", sans-serif';
    ctxC.fillText((pc.mod.title || '').slice(0, 17), 48, 162);

    ctxC.fillStyle = P.isLight ? '#4B443C' : '#CBD5E1';
    ctxC.font = '700 27px "StudioBody", sans-serif';
    ctxC.fillText((pc.mod.subtitle || '').slice(0, 28), 48, 224);

    // Animated KPI bar inside Bento card
    ctxC.fillStyle = P.isLight ? 'rgba(25,23,21,0.10)' : 'rgba(255,255,255,0.12)';
    roundRectPath(ctxC, 48, 284, 544, 24, 12);
    ctxC.fill();
    const fillW = 180 + Math.abs(Math.sin(t * 1.4 + i)) * 364;
    ctxC.fillStyle = isAct ? P.accent : P.accent2;
    roundRectPath(ctxC, 48, 284, fillW, 24, 12);
    ctxC.fill();

    pc.tex.needsUpdate = true;
    const targetScale = isAct ? 1.15 : 0.96;
    pc.mesh.scale.setScalar(targetScale);
    pc.mesh.position.y = pc.sp.y + Math.sin(t * 1.8 + i * 1.1) * 0.10;
  });

  // Phone float & camera dramatic orbital sweep!
  phoneHeroRig.position.y = 3.05 + Math.sin(t * 1.4) * 0.08;
  phoneHeroRig.rotation.y = Math.sin(p * Math.PI * 2) * 0.24;
  phoneHeroRig.rotation.x = Math.cos(p * Math.PI * 2) * 0.04;

  let eye = new THREE.Vector3();
  let target = new THREE.Vector3(0, 2.95, 0);
  let roll = 0;

  if (p < 0.14) {
    const u = easeInOutCubic(p / 0.14);
    eye.set(lerp(-3.4, -1.8, u), lerp(1.6, 3.3, u), lerp(6.8, 7.6, u));
    roll = lerp(-0.04, 0.0, u);
  } else if (p < 0.78) {
    const tu = (p - 0.14) / 0.64;
    const ang = -0.58 + tu * 1.16;
    const sp = phoneCards[activeMod]?.sp || { x: 0, y: 2.95, z: 0 };
    eye.set(Math.sin(ang) * 7.8, 3.15 + Math.sin(tu * Math.PI * 3) * 0.45, Math.cos(ang) * 7.8);
    target.set(sp.x * 0.28, lerp(2.95, sp.y, 0.35), sp.z * 0.25);
    roll = Math.sin(tu * Math.PI * 4) * 0.025;
  } else if (p < 0.90) {
    const u = easeOutCubic((p - 0.78) / 0.12);
    eye.set(lerp(4.2, 0.0, u), lerp(3.4, 3.2, u), lerp(6.6, 9.2, u));
    target.set(0, 2.95, 0);
  } else {
    const u = easeInOutCubic((p - 0.90) / 0.10);
    eye.set(0, lerp(3.2, 3.05, u), lerp(9.2, 7.1, u));
    target.set(0, 2.95, 0);
  }
  return { eye, target, roll };
}

window.__seekTo = function(t) {
  const p = clamp01(t / Math.max(1.0, TOTAL_DUR));
  if (_lottieCueAnim) {
    try { _lottieCueAnim.goToAndStop((t * 30) % 45, true); } catch (_) {}
  }
  if (WORLD_MODE === 'phone_stage') {
    let activeMod = Math.min(5, Math.floor(p * 6));
    const lastME = Number(MODULES[MODULES.length - 1]?.end || 0);
    if (lastME > 1.0) {
      for (let k = 0; k < MODULES.length; k++) {
        if (t <= Number(MODULES[k].end) || k === MODULES.length - 1) { activeMod = k; break; }
      }
    }
    const { eye, target, roll } = drawPhoneStageFrame(t, p, activeMod);
    camera.position.copy(eye);
    camera.lookAt(target);
    camera.rotateZ(roll);
    renderer.render(scene, camera);
    hudStep.textContent = p >= 0.88 ? 'LAUNCH CARD' : (p >= 0.78 ? 'FULL 3D SYSTEM' : `0${activeMod + 1} / 06`);
    progFill.style.width = `${(p * 100).toFixed(1)}%`;
    updateCaptionHud(t);
    updateMascotHud(t, p);
    return;
  }

  const { eye, target, roll, activeModule } = computeCameraAndRig(t);
  camera.position.copy(eye);
  camera.lookAt(target);
  camera.rotateZ(roll);

  // Move lamp rim light smoothly for shifting brushed aluminum reflections!
  keyLight.position.x = 4.2 + Math.sin(t * 0.55) * 1.4;
  keyLight.position.z = 4.8 + Math.cos(t * 0.45) * 1.0;

  updateStickersAtTime(t, eye);
  renderer.render(scene, camera);

  hudStep.textContent = p >= 0.89 ? 'SUMMARY INDEX' : (p >= 0.76 ? 'ALL 6 MODULES' : `0${activeModule + 1} / 06`);
  progFill.style.width = `${(p * 100).toFixed(1)}%`;
  updateCaptionHud(t);
  updateMascotHud(t, p);
};

window.__seekTo(0);
</script>
</body>
</html>
"""
