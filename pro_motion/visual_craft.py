"""
Visual Craft Studio Pass for FalconSpido Pro Motion.
Implements the 5-stage creator editing workflow inspired by:
  - Real-ESRGAN: crisp 2x Lanczos / ESRGAN NCNN upscaling + dark-UI shadow lift + micro-sharpening
  - rembg / OpenCV GrabCut: transparent floating subject cutouts + focal UI zooms (zero flat box look)
  - Lottie (airbnb/lottie-web) + EffectCraft: deterministic frame-seekable vector motion bursts & studio VFX
  - Taste Skill / unslop / Hallmark / Impeccable / Remotion Skills / MengTo: anti-slop copy trim,
    visual-first rapid beat pacing, zero-overlap safe margins & automated taste quality scoring
  - Blender MCP / ComfyUI (GPL-3.0-safe bridge): exports standalone scene_manifest.json for optional external tools
"""

import base64
import importlib.util
import io
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from config import get_silent_subprocess_kwargs

LOTTIE_JS_PATH = Path(__file__).resolve().parent / "assets" / "lottie.min.js"

# Anti-AI-slop phrase list (Hallmark + unslop principles)
_AI_SLOP_WORDS = (
    "revolutionary",
    "game-changer",
    "game changer",
    "unleash",
    "leverage",
    "elevate",
    "seamless",
    "seamlessly",
    "cutting-edge",
    "next-gen",
    "supercharge",
    "empower",
    "delve",
    "tapestry",
    "synergy",
    "paradigm",
    "transformative",
)

# Aspect geometry specs (Shorts / Reels 9:16 Default & Optional Square 1:1)
ASPECT_SPECS: Dict[str, Tuple[int, int, str]] = {
    "9:16": (1080, 1920, "Shorts / Reels / TikTok"),
    "1:1": (1080, 1080, "Square Social Card"),
}


def resolve_aspect_dimensions(aspect_ratio: str = "9:16") -> Tuple[int, int, str]:
    key = (aspect_ratio or "9:16").strip()
    if key not in ASPECT_SPECS:
        key = "9:16"
    w, h, desc = ASPECT_SPECS[key]
    return w, h, key


def _decode_data_uri_to_cv(data_uri: str) -> Optional[np.ndarray]:
    if not data_uri or "," not in data_uri:
        return None
    try:
        _, b64 = data_uri.split(",", 1)
        raw = base64.b64decode(b64)
        arr = np.frombuffer(raw, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
        return img
    except Exception:
        return None


def _encode_cv_to_data_uri(img: np.ndarray, png: bool = False, jpeg_quality: int = 94) -> str:
    try:
        if png or (img.ndim == 3 and img.shape[2] == 4):
            ok, buf = cv2.imencode(".png", img, [int(cv2.IMWRITE_PNG_COMPRESSION), 3])
            mime = "image/png"
        else:
            ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality])
            mime = "image/jpeg"
        if not ok:
            return ""
        return f"data:{mime};base64,{base64.b64encode(buf.tobytes()).decode('ascii')}"
    except Exception:
        return ""


def _try_external_realesrgan(bgr: np.ndarray) -> Optional[np.ndarray]:
    """Runs external realesrgan-ncnn-vulkan if installed on the system; zero impact if absent."""
    exe = shutil.which("realesrgan-ncnn-vulkan") or shutil.which("realesrgan-ncnn-vulkan.exe")
    if not exe:
        return None
    try:
        with tempfile.TemporaryDirectory() as td:
            in_p = Path(td) / "in.png"
            out_p = Path(td) / "out.png"
            cv2.imwrite(str(in_p), bgr)
            res = subprocess.run(
                [exe, "-i", str(in_p), "-o", str(out_p), "-s", "2"],
                capture_output=True,
                timeout=22,
                **get_silent_subprocess_kwargs(),
            )
            if res.returncode == 0 and out_p.exists():
                up = cv2.imread(str(out_p), cv2.IMREAD_COLOR)
                if up is not None and up.size > 0:
                    return up
    except Exception:
        pass
    return None


def upscale_and_sharpen_asset(data_uri: str, min_width: int = 1280) -> Tuple[str, Dict[str, Any]]:
    """
    Real-ESRGAN / Super-Resolution clarity pass:
    - Uses local realesrgan-ncnn-vulkan if available, else 2x Lanczos + Bilateral Denoise + UnsharpMask.
    - Automatically lifts dim dark-mode screenshots (common on modern SaaS sites) so UI remains legible in 3D/2D!
    """
    img = _decode_data_uri_to_cv(data_uri)
    if img is None or img.size == 0:
        return data_uri, {"upscaled": False, "method": "none"}

    has_alpha = img.ndim == 3 and img.shape[2] == 4
    bgr = img[:, :, :3] if has_alpha else img
    alpha = img[:, :, 3] if has_alpha else None
    h, w = bgr.shape[:2]
    method = "sharpen"

    if w < min_width:
        esr = None if has_alpha else _try_external_realesrgan(bgr)
        if esr is not None:
            bgr = esr
            method = "realesrgan-2x"
        else:
            scale = min(2.0, max(1.35, min_width / max(1, w)))
            nw, nh = int(round(w * scale)), int(round(h * scale))
            bgr = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
            if alpha is not None:
                alpha = cv2.resize(alpha, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
            method = "lanczos-2x-sharpen"

    # Dark-screenshot adaptive shadow lift (fixes dark SaaS UIs looking murky on phone screens)
    luma_mean = float(np.mean(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)))
    lifted = False
    if luma_mean < 68.0:
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.4, tileGridSize=(8, 8))
        l_ch = np.clip(clahe.apply(l_ch).astype(np.float32) * 1.12 + 12.0, 0, 255).astype(np.uint8)
        bgr = cv2.cvtColor(cv2.merge([l_ch, a_ch, b_ch]), cv2.COLOR_LAB2BGR)
        lifted = True

    # PIL UnsharpMask + subtle saturation/contrast crispness
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    pil_im = Image.fromarray(rgb)
    pil_im = ImageEnhance.Contrast(pil_im).enhance(1.09)
    pil_im = ImageEnhance.Color(pil_im).enhance(1.06)
    pil_im = pil_im.filter(ImageFilter.UnsharpMask(radius=1.25, percent=135, threshold=2))
    out_bgr = cv2.cvtColor(np.array(pil_im), cv2.COLOR_RGB2BGR)

    if alpha is not None:
        out_img = np.dstack([out_bgr, alpha])
        out_uri = _encode_cv_to_data_uri(out_img, png=True)
    else:
        out_uri = _encode_cv_to_data_uri(out_bgr, png=False, jpeg_quality=95)

    return (out_uri or data_uri), {
        "upscaled": True,
        "method": method,
        "shadow_lifted": lifted,
        "out_size": f"{out_bgr.shape[1]}x{out_bgr.shape[0]}",
    }


def extract_subject_cutout_and_focal_crop(data_uri: str) -> Dict[str, str]:
    """
    rembg + OpenCV GrabCut cutout pass:
    1) Produces `cutout_uri`: rounded/feathered subject-isolated PNG cutout (uses `rembg` if installed,
       else detects solid border background OR uses GrabCut center foreground extraction + rounded card mask).
    2) Produces `focal_uri`: crisp zoomed crop centered on the highest visual detail region (edges + luminance),
       giving the editor genuine Wide -> Tight UI Focal Zoom cut transitions!
    """
    img = _decode_data_uri_to_cv(data_uri)
    if img is None or img.size == 0:
        return {"cutout_uri": "", "focal_uri": ""}

    bgr = img[:, :, :3] if (img.ndim == 3 and img.shape[2] == 4) else img
    h, w = bgr.shape[:2]

    # Already transparent PNG -> normalize clean shadow cutout directly
    if img.ndim == 3 and img.shape[2] == 4 and int(np.min(img[:, :, 3])) < 40:
        cutout_uri = _encode_cv_to_data_uri(img, png=True)
    else:
        cutout_uri = ""
        # Optional rembg hook if installed
        if importlib.util.find_spec("rembg") is not None:
            try:
                import rembg  # type: ignore

                ok, buf = cv2.imencode(".png", bgr)
                if ok:
                    rem_raw = rembg.remove(buf.tobytes())
                    rem_pil = Image.open(io.BytesIO(rem_raw)).convert("RGBA")
                    arr_rgba = np.array(rem_pil)
                    if np.count_nonzero(arr_rgba[:, :, 3] > 20) > (h * w * 0.08):
                        cutout_uri = _encode_cv_to_data_uri(cv2.cvtColor(arr_rgba, cv2.COLOR_RGBA2BGRA), png=True)
            except Exception:
                cutout_uri = ""

        # Deterministic uniform-backdrop strip OR GrabCut focal foreground extraction
        if not cutout_uri:
            try:
                work_h, work_w = min(480, h), min(480, w)
                small = cv2.resize(bgr, (work_w, work_h), interpolation=cv2.INTER_AREA)
                # Detect flat border color (common in logo banners, hardware product shots, repo hero cards)
                border_px = np.concatenate([small[0, :], small[-1, :], small[:, 0], small[:, -1]], axis=0)
                border_std = float(np.mean(np.std(border_px, axis=0)))
                if border_std < 18.0:
                    bg_med = np.median(border_px, axis=0).astype(np.float32)
                    diff = np.linalg.norm(bgr.astype(np.float32) - bg_med, axis=2)
                    fg_mask = np.where(diff > 24.0, 255, 0).astype(np.uint8)
                    fg_mask = cv2.GaussianBlur(fg_mask, (5, 5), 0)
                    coverage = float(np.mean(fg_mask > 128))
                    if 0.12 < coverage < 0.88:
                        bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
                        bgra[:, :, 3] = fg_mask
                        cutout_uri = _encode_cv_to_data_uri(bgra, png=True)
                if not cutout_uri:
                    # Smooth architectural UI cutout with feathered drop-bevel mask
                    mask = np.zeros((h, w), dtype=np.uint8)
                    pad_x = max(12, int(w * 0.05))
                    pad_y = max(12, int(h * 0.05))
                    cv2.rectangle(mask, (pad_x, pad_y), (w - pad_x, h - pad_y), 255, -1)
                    mask = cv2.GaussianBlur(mask, (21, 21), 0)
                    bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
                    bgra[:, :, 3] = mask
                    cutout_uri = _encode_cv_to_data_uri(bgra, png=True)
            except Exception:
                cutout_uri = ""

    # Focal UI detail zoom (edge-energy saliency crop -> crisp 55% window for Wide->Zoom cuts)
    focal_uri = ""
    try:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Sobel(gray, cv2.CV_32F, 1, 1, ksize=3)
        energy = np.abs(edges)
        crop_w = max(240, int(w * 0.60))
        crop_h = max(180, int(h * 0.58))
        if w > crop_w + 16 and h > crop_h + 16:
            best_score = -1.0
            best_xy = ((w - crop_w) // 2, (h - crop_h) // 3)
            step_x = max(24, (w - crop_w) // 5)
            step_y = max(24, (h - crop_h) // 5)
            for y0 in range(0, h - crop_h + 1, step_y):
                for x0 in range(0, w - crop_w + 1, step_x):
                    sc = float(np.mean(energy[y0 : y0 + crop_h, x0 : x0 + crop_w]))
                    # Prefer slight center/upper composition weighting (MengTo / Taste visual rule)
                    cx = (x0 + crop_w / 2) / w
                    cy = (y0 + crop_h / 2) / h
                    bias = 1.15 if (0.25 <= cx <= 0.75 and 0.18 <= cy <= 0.65) else 0.92
                    if sc * bias > best_score:
                        best_score = sc * bias
                        best_xy = (x0, y0)
            fx, fy = best_xy
            crop_bgr = bgr[fy : fy + crop_h, fx : fx + crop_w]
            crop_up = cv2.resize(crop_bgr, (max(960, crop_w), int(round(max(960, crop_w) * crop_h / crop_w))), interpolation=cv2.INTER_LANCZOS4)
            focal_uri = _encode_cv_to_data_uri(crop_up, png=False, jpeg_quality=94)
    except Exception:
        focal_uri = ""

    return {"cutout_uri": cutout_uri, "focal_uri": focal_uri}


def _strip_ai_slop_words(text: str, max_words: int = 4) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return ""
    for w in _AI_SLOP_WORDS:
        cleaned = re.sub(rf"\b{re.escape(w)}\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -–—,.:;!")
    words = cleaned.split()
    if len(words) > max_words:
        cleaned = " ".join(words[:max_words])
    return cleaned


def apply_hallmark_taste_director(
    scenes: List[Dict[str, Any]],
    edit_density: str = "visual_first",
    cut_pace: str = "balanced",
    media_items: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Applies Remotion Skills + Taste Skill + unslop + Hallmark curation rules:
    - Trims bloated AI-sounding copy down to crisp visual anchors when `edit_density == 'visual_first'`.
    - Ensures rapid cut pacing (`rapid` adds extra focal zoom/cutout spotlight scenes so cuts land every ~2s).
    - Prevents consecutive identical camera motions or transitions.
    """
    if not scenes:
        return []

    density = (edit_density or "visual_first").strip().lower()
    pace = (cut_pace or "balanced").strip().lower()
    max_head_words = 3 if density == "visual_first" else (5 if density == "balanced" else 7)
    max_sub_words = 4 if density == "visual_first" else 7

    curated: List[Dict[str, Any]] = []
    cam_cycle = ["push_in", "pan_drift", "shake_hit", "push_in", "pan_drift"]
    trans_cycle = ["whip_left", "zoom_punch", "flash_cut", "whip_left", "blur_dissolve"]

    for idx, sc in enumerate(scenes):
        item = dict(sc)
        if item.get("headline"):
            item["headline"] = _strip_ai_slop_words(str(item["headline"]), max_words=max_head_words) or str(item["headline"])
        if item.get("accent"):
            item["accent"] = _strip_ai_slop_words(str(item["accent"]), max_words=3)
        if item.get("sub_text"):
            item["sub_text"] = _strip_ai_slop_words(str(item["sub_text"]), max_words=max_sub_words)
        if item.get("badge"):
            item["badge"] = _strip_ai_slop_words(str(item["badge"]), max_words=3).upper()

        # Assign distinct Lottie micro-accent per scene phase
        st = str(item.get("type") or "")
        if "hook" in st or idx == 0:
            item.setdefault("lottie_cue", "spark_burst")
        elif "chart" in st or "stat" in st:
            item.setdefault("lottie_cue", "arrow_up")
        elif "terminal" in st or "flow" in st:
            item.setdefault("lottie_cue", "check_pop")
        elif "media" in st:
            item.setdefault("lottie_cue", "focus_reticle")
        else:
            item.setdefault("lottie_cue", "pulse_ring")

        if not item.get("transition") or (curated and item.get("transition") == curated[-1].get("transition")):
            item["transition"] = trans_cycle[idx % len(trans_cycle)]
        if not item.get("camera"):
            item["camera"] = cam_cycle[idx % len(cam_cycle)]
        curated.append(item)

    # Rapid pacing: inject an extra cropped UI focal-zoom cut when media exists & user wants rapid cuts
    has_focal = any((m.get("focal_uri") or m.get("cutout_uri") or m.get("data_uri")) for m in (media_items or []))
    if pace == "rapid" and len(curated) <= 6 and has_focal:
        zoom_scene = {
            "id": "focal_cutout_beat",
            "type": "media_tour_zoom",
            "weight": 0.14,
            "badge": "LIVE CLOSE-UP",
            "headline": "Sharp Detail",
            "accent": "Real UI",
            "sub_text": "Cutout & 2x zoom",
            "callout": "0.1s SNAP",
            "lottie_cue": "focus_reticle",
            "transition": "flash_cut",
            "camera": "push_in",
            "mood": "point",
            "use_cutout": True,
        }
        insert_at = min(2, len(curated))
        curated.insert(insert_at, zoom_scene)

    # Re-normalize scene weights so sum == 1.0 cleanly
    tot_w = sum(max(0.08, float(s.get("weight", 0.16))) for s in curated)
    if tot_w > 0:
        for s in curated:
            s["weight"] = round(max(0.08, float(s.get("weight", 0.16))) / tot_w, 4)

    return curated


def build_lottie_procedural_vectors_json() -> str:
    """
    Compact valid Lottie v5.7.0 vector animations rendered live via pinned `lottie-web` 5.12.2
    with zero external CDN dependencies (deterministic `anim.goToAndStop(frame, true)` sync!).
    """
    def _spark_burst() -> Dict[str, Any]:
        return {
            "v": "5.7.0",
            "fr": 30,
            "ip": 0,
            "op": 45,
            "w": 120,
            "h": 120,
            "nm": "spark_burst",
            "ddd": 0,
            "assets": [],
            "layers": [
                {
                    "ddd": 0,
                    "ind": 1,
                    "ty": 4,
                    "nm": "ring",
                    "sr": 1,
                    "ks": {
                        "o": {"a": 1, "k": [{"t": 0, "s": [0]}, {"t": 10, "s": [95]}, {"t": 45, "s": [0]}]},
                        "r": {"a": 1, "k": [{"t": 0, "s": [0]}, {"t": 45, "s": [180]}]},
                        "p": {"a": 0, "k": [60, 60, 0]},
                        "a": {"a": 0, "k": [0, 0, 0]},
                        "s": {"a": 1, "k": [{"t": 0, "s": [25, 25, 100]}, {"t": 22, "s": [110, 110, 100]}, {"t": 45, "s": [95, 95, 100]}]},
                    },
                    "ao": 0,
                    "shapes": [
                        {
                            "ty": "sr",
                            "sy": 1,
                            "d": 1,
                            "pt": {"a": 0, "k": 8},
                            "p": {"a": 0, "k": [0, 0]},
                            "r": {"a": 0, "k": 0},
                            "ir": {"a": 0, "k": 14},
                            "or": {"a": 0, "k": 42},
                            "is": {"a": 0, "k": 0},
                            "os": {"a": 0, "k": 0},
                        },
                        {
                            "ty": "fl",
                            "c": {"a": 0, "k": [0.95, 0.42, 0.20, 1]},
                            "o": {"a": 0, "k": 100},
                        },
                    ],
                    "ip": 0,
                    "op": 45,
                    "st": 0,
                }
            ],
        }

    def _pulse_ring() -> Dict[str, Any]:
        return {
            "v": "5.7.0",
            "fr": 30,
            "ip": 0,
            "op": 45,
            "w": 120,
            "h": 120,
            "nm": "pulse_ring",
            "ddd": 0,
            "assets": [],
            "layers": [
                {
                    "ddd": 0,
                    "ind": 1,
                    "ty": 4,
                    "nm": "circle",
                    "sr": 1,
                    "ks": {
                        "o": {"a": 1, "k": [{"t": 0, "s": [95]}, {"t": 45, "s": [10]}]},
                        "p": {"a": 0, "k": [60, 60, 0]},
                        "a": {"a": 0, "k": [0, 0, 0]},
                        "s": {"a": 1, "k": [{"t": 0, "s": [30, 30, 100]}, {"t": 45, "s": [115, 115, 100]}]},
                    },
                    "ao": 0,
                    "shapes": [
                        {"ty": "el", "d": 1, "s": {"a": 0, "k": [78, 78]}, "p": {"a": 0, "k": [0, 0]}},
                        {"ty": "st", "c": {"a": 0, "k": [0.15, 0.65, 0.42, 1]}, "o": {"a": 0, "k": 100}, "w": {"a": 0, "k": 6}},
                    ],
                    "ip": 0,
                    "op": 45,
                    "st": 0,
                }
            ],
        }

    return json.dumps({"spark_burst": _spark_burst(), "pulse_ring": _pulse_ring()}, ensure_ascii=False)


def run_impeccable_frame_audit(
    qc_report: Dict[str, Any],
    timed_scenes: List[Dict[str, Any]],
    aspect_ratio: str = "9:16",
    upscaled_count: int = 0,
    cutout_count: int = 0,
) -> Dict[str, Any]:
    """
    Impeccable + Hallmark taste audit attached to every render QC result:
    - Checks word-bloat ceiling across all scene cards (`max_headline_words`)
    - Records upscaled + cutout visual density score (`taste_score` 0-100)
    """
    max_words = 0
    for sc in timed_scenes or []:
        wc = len(str(sc.get("headline") or "").split())
        if wc > max_words:
            max_words = wc

    score = 72
    if max_words <= 4:
        score += 10
    elif max_words <= 6:
        score += 5
    if float(qc_report.get("min_contrast_std") or 0) >= 24.0:
        score += 8
    if float(qc_report.get("scene_switch_delta_max") or 0) >= 8.0:
        score += 5
    if upscaled_count > 0:
        score += 3
    if cutout_count > 0:
        score += 2
    score = min(100, score)

    return {
        "taste_score": score,
        "hallmark_clean": max_words <= 5,
        "max_card_headline_words": max_words,
        "upscaled_assets": upscaled_count,
        "cutout_assets": cutout_count,
        "aspect_ratio": aspect_ratio,
    }


def export_blender_comfy_manifest(
    work_dir: Path,
    target_info: Dict[str, Any],
    timed_scenes: List[Dict[str, Any]],
    visual_engine: str,
    aspect_ratio: str,
    brand_text: str,
) -> str:
    """
    GPL-3.0-safe bridge manifest: exports clean scene timings, prompts, camera cues, and aspect geometry
    to `scene_manifest.json` so creators running external Blender MCP (`mcp-for-blender`) or ComfyUI
    can consume any storyboard cleanly outside our core MIT/BSD pipeline.
    """
    w, h, ar = resolve_aspect_dimensions(aspect_ratio)
    manifest = {
        "schema": "falconspido.scene_manifest.v1",
        "target": target_info.get("name") or target_info.get("url") or "target",
        "visual_engine": visual_engine,
        "aspect_ratio": ar,
        "resolution": {"width": w, "height": h, "fps": 30},
        "brand": brand_text,
        "external_bridges": {
            "blender_mcp": "Connect mcp-for-blender and map scenes[].camera + scenes[].headline to 3D keyframes",
            "comfyui": "Feed scenes[].headline + media keyframes into ComfyUI IPAdapter / SVD workflow externally",
        },
        "scenes": [
            {
                "index": i,
                "id": sc.get("id", f"scene_{i}"),
                "type": sc.get("type", ""),
                "start": sc.get("start", 0.0),
                "end": sc.get("end", 0.0),
                "headline": sc.get("headline", ""),
                "accent": sc.get("accent", ""),
                "camera": sc.get("camera", "push_in"),
                "transition": sc.get("transition", "whip_left"),
                "lottie_cue": sc.get("lottie_cue", "spark_burst"),
            }
            for i, sc in enumerate(timed_scenes or [])
        ],
    }
    out_p = work_dir / "scene_manifest.json"
    out_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(out_p)


UIUX_CRAFT_18_STACK: List[Dict[str, str]] = [
    {"idx": "01", "name": "UI UX Pro Max", "repo": "nextlevelbuilder/ui-ux-pro-max-skill", "tag": "TASTE", "sub": "design systems your agent can use", "widget": "style_sheet", "tint": "violet"},
    {"idx": "02", "name": "Taste Skill", "repo": "Leonxlnx/taste-skill", "tag": "TASTE", "sub": "teaches your agent what looks good", "widget": "wireframe_stylist", "tint": "emerald"},
    {"idx": "03", "name": "Meng To Skills", "repo": "MengTo/Skills", "tag": "TASTE", "sub": "pro design skills for coding agents", "widget": "fanned_cards", "tint": "ruby"},
    {"idx": "04", "name": "unslop", "repo": "heydamir/unslop", "tag": "POLISH", "sub": "turns AI screens into human ones", "widget": "unslop_compare", "tint": "amber"},
    {"idx": "05", "name": "Open Design", "repo": "nexu-io/open-design", "tag": "STUDIO", "sub": "open-source AI design studio", "widget": "studio_prompt", "tint": "cobalt"},
    {"idx": "06", "name": "Penpot", "repo": "penpot/penpot", "tag": "WIREFRAME", "sub": "free Figma-style prototyping", "widget": "flow_nodes", "tint": "emerald"},
    {"idx": "07", "name": "Excalidraw", "repo": "excalidraw/excalidraw", "tag": "SKETCH", "sub": "wireframes sketched in seconds", "widget": "sketch_flow", "tint": "violet"},
    {"idx": "08", "name": "shadcn/ui", "repo": "shadcn-ui/ui", "tag": "COMPONENTS", "sub": "ready-made components you fully own", "widget": "auth_form", "tint": "ruby"},
    {"idx": "09", "name": "Radix UI", "repo": "radix-ui/primitives", "tag": "COMPONENTS", "sub": "accessible UI building blocks", "widget": "menu_popover", "tint": "emerald"},
    {"idx": "10", "name": "Tailwind CSS", "repo": "tailwindlabs/tailwindcss", "tag": "COMPONENTS", "sub": "style any layout fast", "widget": "tailwind_grid", "tint": "emerald"},
    {"idx": "11", "name": "Lucide", "repo": "lucide-icons/lucide", "tag": "ICONS", "sub": "crisp icons that all match", "widget": "lucide_grid", "tint": "violet"},
    {"idx": "12", "name": "Magic UI", "repo": "magicuidesign/magicui", "tag": "COMPONENTS", "sub": "animated UI pieces ready to paste", "widget": "shimmer_cta", "tint": "violet"},
    {"idx": "13", "name": "Floating UI", "repo": "floating-ui/floating-ui", "tag": "POPUPS", "sub": "tooltips that never clip off screen", "widget": "tooltip_anchor", "tint": "cobalt"},
    {"idx": "14", "name": "Sonner", "repo": "emilkowalski/sonner", "tag": "COMPONENTS", "sub": "beautiful toast notifications", "widget": "sonner_toasts", "tint": "ruby"},
    {"idx": "15", "name": "cmdk", "repo": "dip/cmdk", "tag": "POPUPS", "sub": "command menu in minutes", "widget": "cmdk_palette", "tint": "violet"},
    {"idx": "16", "name": "dnd kit", "repo": "clauderic/dnd-kit", "tag": "MOTION", "sub": "drag and drop anything smoothly", "widget": "dnd_board", "tint": "emerald"},
    {"idx": "17", "name": "Recharts", "repo": "recharts/recharts", "tag": "CHARTS", "sub": "charts people actually click", "widget": "recharts_bars", "tint": "violet"},
    {"idx": "18", "name": "Storybook", "repo": "storybookjs/storybook", "tag": "SHIP", "sub": "every component state in one place", "widget": "storybook_states", "tint": "ruby"},
]


def is_uiux_craft_stack_target(target_str: str) -> bool:
    s = (target_str or "").strip().lower()
    return s in ("studio:uiux-18", "uiux-18", "uiux18", "18-uiux-repos", "18-design-repos") or ("18" in s and "uiux" in s)


def get_craft_stack_metadata() -> Dict[str, Any]:
    return {
        "name": "studio/uiux-18-craft",
        "title": "18 UI/UX Pro Repos",
        "description": "18 free GitHub repos turning AI apps into hand-crafted studio products: UI UX Pro Max, Taste Skill, Meng To, unslop, Excalidraw, shadcn/ui, Tailwind, Magic UI, Sonner, Recharts & more.",
        "total_stars": "500K+ combined",
        "stars": "500K+ stars",
        "stars_today": "+trending pack",
        "language": "TypeScript & Design",
        "source_type": "github",
        "url": "https://github.com/shadcn-ui/ui",
        "homepage": "https://ui.shadcn.com/",
        "craft_pack": "uiux-18",
    }
