"""
News & Creator Commentary Reel Studio Engine.
Transforms creator talking-head / source videos + web-researched context into
broadcast-grade 1080x1920 vertical reels with 6 selectable themes, editable overlays,
researched circular inset photo + curved arrow, structured caption & Indian Copyright
Act Section 52(1)(b) disclaimer.
"""

import base64
import html
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import requests
import whisper
from playwright.async_api import async_playwright

from config import BASE_DIR, FFMPEG_PATH, GEMINI_KEYS, OUTPUT_DIR, TEMP_DIR, get_silent_subprocess_kwargs

FONTS_DIR = BASE_DIR / "pro_motion" / "assets" / "fonts"

COPYRIGHT_DISCLAIMER = (
    "Copyright Disclaimer: Under Section 52(1) (b) of the Indian Copyright Act, 1957, "
    "this content is used for reporting current events and public awareness. "
    "All rights belong to their respective owners."
)

NEWS_CREATOR_THEMES: Dict[str, Dict[str, str]] = {
    "falcon_midnight": {
        "id": "falcon_midnight",
        "name": "Falcon Midnight",
        "desc": "Obsidian fade, Electric Blue highlight, Cyan inset ring",
        "kicker_bg": "#ffffff",
        "kicker_fg": "#0b1120",
        "pill_bg": "linear-gradient(90deg, #0284c7, #2563eb)",
        "pill_fg": "#ffffff",
        "headline_fg": "#f8fafc",
        "quote_fg": "#bae6fd",
        "ring_color": "#38bdf8",
        "arrow_color": "#e0f2fe",
        "watermark_bg": "rgba(11, 17, 32, 0.72)",
        "watermark_fg": "#f8fafc",
        "watermark_border": "rgba(56, 189, 248, 0.45)",
        "top_banner_bg": "rgba(2, 132, 199, 0.90)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(4, 7, 16, 0.96)",
    },
    "crimson_pulse": {
        "id": "crimson_pulse",
        "name": "Crimson Breaking",
        "desc": "Charcoal vignette, Vivid Crimson bar, crisp white headline",
        "kicker_bg": "#ffffff",
        "kicker_fg": "#0f172a",
        "pill_bg": "linear-gradient(90deg, #e11d48, #ec4899)",
        "pill_fg": "#ffffff",
        "headline_fg": "#ffffff",
        "quote_fg": "#cbd5e1",
        "ring_color": "#ffffff",
        "arrow_color": "#ffffff",
        "watermark_bg": "rgba(15, 23, 42, 0.72)",
        "watermark_fg": "#ffffff",
        "watermark_border": "rgba(244, 63, 94, 0.55)",
        "top_banner_bg": "rgba(225, 29, 72, 0.92)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(5, 5, 10, 0.96)",
    },
    "emerald_desk": {
        "id": "emerald_desk",
        "name": "Emerald Studio",
        "desc": "Deep slate fade, Emerald highlight bar, Mint border",
        "kicker_bg": "#ecfdf5",
        "kicker_fg": "#064e3b",
        "pill_bg": "linear-gradient(90deg, #059669, #10b981)",
        "pill_fg": "#ffffff",
        "headline_fg": "#f8fafc",
        "quote_fg": "#a7f3d0",
        "ring_color": "#34d399",
        "arrow_color": "#a7f3d0",
        "watermark_bg": "rgba(6, 78, 59, 0.78)",
        "watermark_fg": "#ecfdf5",
        "watermark_border": "rgba(52, 211, 153, 0.55)",
        "top_banner_bg": "rgba(5, 150, 105, 0.92)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(3, 12, 10, 0.96)",
    },
    "amber_editorial": {
        "id": "amber_editorial",
        "name": "Amber Gold",
        "desc": "Warm espresso fade, Gold highlight strip, High-contrast ink",
        "kicker_bg": "#fef3c7",
        "kicker_fg": "#1c1917",
        "pill_bg": "linear-gradient(90deg, #f59e0b, #fbbf24)",
        "pill_fg": "#111827",
        "headline_fg": "#fffbeb",
        "quote_fg": "#fde68a",
        "ring_color": "#fbbf24",
        "arrow_color": "#fde68a",
        "watermark_bg": "rgba(28, 25, 23, 0.78)",
        "watermark_fg": "#fef3c7",
        "watermark_border": "rgba(251, 191, 36, 0.55)",
        "top_banner_bg": "rgba(217, 119, 6, 0.94)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(12, 10, 8, 0.96)",
    },
    "violet_creator": {
        "id": "violet_creator",
        "name": "Violet Spotlight",
        "desc": "Indigo spotlight vignette, Electric Violet bar, Neon glow",
        "kicker_bg": "#f5f3ff",
        "kicker_fg": "#1e1b4b",
        "pill_bg": "linear-gradient(90deg, #7c3aed, #c026d3)",
        "pill_fg": "#ffffff",
        "headline_fg": "#ffffff",
        "quote_fg": "#ddd6fe",
        "ring_color": "#c084fc",
        "arrow_color": "#e9d5ff",
        "watermark_bg": "rgba(30, 27, 75, 0.76)",
        "watermark_fg": "#f5f3ff",
        "watermark_border": "rgba(192, 132, 252, 0.55)",
        "top_banner_bg": "rgba(124, 58, 237, 0.92)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(9, 7, 20, 0.96)",
    },
    "clean_ivory": {
        "id": "clean_ivory",
        "name": "Clean Newsroom",
        "desc": "Minimal frosted card footer, high-readability editorial typography",
        "kicker_bg": "#0f172a",
        "kicker_fg": "#f8fafc",
        "pill_bg": "linear-gradient(90deg, #f8fafc, #e2e8f0)",
        "pill_fg": "#0f172a",
        "headline_fg": "#ffffff",
        "quote_fg": "#e2e8f0",
        "ring_color": "#e2e8f0",
        "arrow_color": "#f8fafc",
        "watermark_bg": "rgba(255, 255, 255, 0.90)",
        "watermark_fg": "#0f172a",
        "watermark_border": "rgba(15, 23, 42, 0.25)",
        "top_banner_bg": "rgba(15, 23, 42, 0.88)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(8, 12, 22, 0.96)",
    },
}

_WHISPER_MODEL = None


def _get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        _WHISPER_MODEL = whisper.load_model("tiny")
    return _WHISPER_MODEL


def list_local_candidate_videos() -> List[Dict[str, Any]]:
    """Lists recent video files from the user's Downloads and studio output folders."""
    candidates: List[Dict[str, Any]] = []
    seen = set()
    search_dirs = [
        ("Downloads", Path.home() / "Downloads"),
        ("Studio Output", OUTPUT_DIR),
    ]
    for source_label, folder in search_dirs:
        if not folder.exists():
            continue
        try:
            files = sorted(
                (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm")),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )[:40]
        except OSError:
            continue
        for p in files:
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            try:
                mb = round(p.stat().st_size / (1024 * 1024), 2)
            except OSError:
                mb = 0.0
            candidates.append({
                "label": f"[{source_label}] {p.name} ({mb} MB)",
                "name": p.name,
                "path": key,
                "source": source_label,
                "size_mb": mb,
            })
    return candidates


def resolve_video_path(video_ref: str) -> Optional[Path]:
    """Resolves a local file path or studio upload/output filename safely."""
    raw = (video_ref or "").strip()
    if not raw:
        return None
    p = Path(raw)
    if p.is_file():
        return p.resolve()
    for base in (TEMP_DIR / "news_uploads", OUTPUT_DIR, Path.home() / "Downloads"):
        cand = (base / Path(raw).name)
        if cand.is_file():
            return cand.resolve()
    return None


def probe_video_info(video_path: Path) -> Dict[str, Any]:
    """Returns duration, width, height, and audio presence using FFmpeg / OpenCV."""
    cap = cv2.VideoCapture(str(video_path))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1080)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
    cap.release()
    dur = round(frames / fps, 2) if (fps > 0 and frames > 0) else 0.0

    has_audio = False
    try:
        res = subprocess.run(
            [FFMPEG_PATH, "-i", str(video_path)],
            capture_output=True,
            text=True,
            timeout=8,
            **get_silent_subprocess_kwargs(),
        )
        has_audio = "Audio:" in (res.stderr or "")
        if dur <= 0:
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
            if m:
                dur = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2)
    except Exception:
        pass
    return {"width": width, "height": height, "fps": round(fps, 2), "duration": dur, "has_audio": has_audio}


def transcribe_video_audio(video_path: Path) -> str:
    """Extracts short WAV snippet (22s) and transcribes spoken dialogue via Whisper tiny."""
    audio_tmp = TEMP_DIR / f"news_audio_{int(time.time() * 1000)}.wav"
    try:
        proc = subprocess.run(
            [
                FFMPEG_PATH, "-y", "-i", str(video_path),
                "-vn", "-ac", "1", "-ar", "16000", "-t", "22",
                str(audio_tmp),
            ],
            capture_output=True,
            timeout=25,
            **get_silent_subprocess_kwargs(),
        )
        if proc.returncode != 0 or not audio_tmp.exists() or audio_tmp.stat().st_size < 2000:
            return ""
        model = _get_whisper_model()
        res = model.transcribe(str(audio_tmp), fp16=False)
        return (res.get("text") or "").strip()
    except Exception as e:
        print(f"[NewsCreator] Whisper transcribe skipped: {e}")
        return ""
    finally:
        try:
            if audio_tmp.exists():
                audio_tmp.unlink()
        except OSError:
            pass


def extract_video_frame_data_uri(video_path: Path, timestamp_sec: float = 1.5) -> str:
    """Extracts a crisp frame from the source video as a data URI fallback."""
    out_jpg = TEMP_DIR / f"news_frame_{int(time.time() * 1000)}.jpg"
    try:
        subprocess.run(
            [
                FFMPEG_PATH, "-y", "-ss", str(max(0.2, timestamp_sec)),
                "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(out_jpg),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            **get_silent_subprocess_kwargs(),
        )
        if out_jpg.exists() and out_jpg.stat().st_size > 1000:
            b64 = base64.b64encode(out_jpg.read_bytes()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        pass
    finally:
        try:
            if out_jpg.exists():
                out_jpg.unlink()
        except OSError:
            pass
    return ""


def search_web_context_and_images(query: str) -> Dict[str, Any]:
    """
    Searches live web headlines, Wikipedia summary, and web image URLs
    so the circular inset photo and editorial caption stay grounded in real facts.
    """
    clean_q = re.sub(r"\s+", " ", (query or "").strip())[:140]
    snippets: List[str] = []
    images: List[str] = []
    if not clean_q:
        return {"snippets": snippets, "images": images}

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    # 1. DuckDuckGo HTML search for live web news context
    try:
        r = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": clean_q},
            headers=headers,
            timeout=8,
        )
        if r.ok:
            for m in re.finditer(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S):
                txt = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
                txt = re.sub(r"\s+", " ", txt).strip()
                if txt and len(txt) > 25:
                    snippets.append(txt)
                if len(snippets) >= 5:
                    break
    except Exception:
        pass

    # 2. Bing Image Search HTML (clean direct media URLs inside murl JSON attributes)
    try:
        r_img = requests.get(
            "https://www.bing.com/images/search",
            params={"q": clean_q, "form": "HDRSC2", "first": "1"},
            headers=headers,
            timeout=8,
        )
        if r_img.ok:
            for m in re.finditer(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', r_img.text):
                u = html.unescape(m.group(1))
                if not any(bad in u.lower() for bad in (
                    "shutterstock", "gettyimages", "alamy", "istockphoto", "123rf",
                    "ftcdn.net", "depositphotos", "dreamstime", "vecteezy",
                    "pinimg.com", "pinterest.", ".svg",
                )):
                    if u not in images:
                        images.append(u)
                if len(images) >= 6:
                    break
    except Exception:
        pass

    # 3. Wikipedia Media/Summary fallback for crisp clean topic images
    if len(images) < 3:
        try:
            wiki_r = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": clean_q,
                    "gsrlimit": 3,
                    "prop": "pageimages|extracts",
                    "exintro": 1,
                    "explaintext": 1,
                    "exsentences": 2,
                    "piprop": "thumbnail",
                    "pithumbsize": 600,
                    "format": "json",
                },
                headers={"User-Agent": "FondPeaceStudio/3.0"},
                timeout=7,
            )
            if wiki_r.ok:
                pages = (wiki_r.json().get("query") or {}).get("pages") or {}
                for page in pages.values():
                    ext = (page.get("extract") or "").strip()
                    if ext and ext not in snippets:
                        snippets.append(ext)
                    thumb = (page.get("thumbnail") or {}).get("source")
                    if thumb and thumb not in images:
                        images.append(thumb)
        except Exception:
            pass

    return {"snippets": snippets[:5], "images": images[:6]}


def _download_image_as_data_uri(url: str) -> str:
    """Downloads an image URL safely into an inline base64 data URI for deterministic Playwright render."""
    u = (url or "").strip()
    if not u:
        return ""
    if u.startswith("data:image/"):
        return u
    try:
        p = Path(u)
        if p.is_file():
            ext = p.suffix.lower().lstrip(".") or "jpeg"
            mime = "image/png" if ext == "png" else ("image/webp" if ext == "webp" else "image/jpeg")
            return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode('ascii')}"
    except Exception:
        pass
    if not u.startswith(("http://", "https://")):
        return ""
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 Chrome/131.0.0.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            ct = (resp.headers.get("Content-Type") or "").lower()
            raw = resp.read(5_000_000)
            if len(raw) < 800:
                return ""
            if "png" in ct:
                mime = "image/png"
            elif "webp" in ct:
                mime = "image/webp"
            else:
                mime = "image/jpeg"
            return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    except Exception:
        return ""


def _build_deterministic_editorial_pack(
    topic_text: str,
    transcript: str,
    web_snippets: List[str],
    credit_handle: str,
    watermark_text: str,
) -> Dict[str, Any]:
    """Deterministic news/creator editorial copy generator when Gemini keys are unavailable or exhausted."""
    combined = (topic_text or "").strip() or (transcript or "").strip() or "Latest Trending Update"
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", combined) if len(s.strip()) > 12]
    first = sentences[0] if sentences else combined[:90]
    words = re.findall(r"[A-Za-z0-9₹$%+-]+", first)

    highlight = " ".join(words[:5]) if words else "Trending Story Update"
    main_line = " ".join(words[5:15]) if len(words) > 5 else (sentences[1][:85] if len(sentences) > 1 else "Key Highlights And Complete Breakdown")
    quote_line = f'"{first[:78].rstrip(".")}"'

    p1 = " ".join(sentences[:2]) if sentences else combined
    p2 = " ".join(sentences[2:4]) if len(sentences) > 2 else (web_snippets[0] if web_snippets else "The update highlights why creators, builders, and everyday viewers are tracking this closely right now.")
    p3 = " ".join(sentences[4:6]) if len(sentences) > 4 else "Follow for daily visual breakdowns, verified context, and sharp stories."

    credit_clean = (credit_handle or "").strip() or "@creator"
    tags = ["#startup", "#startups", "#founder", "#india", "#trending"]
    keywords = ["StartUp", "StartUps", "Founder", "Founders", "Business", "Innovation", "Trending", "Creator", "Growth", "News"]

    caption_full = (
        f"{p1}\n\n"
        f"{p2}\n\n"
        f"{p3}\n\n"
        f"🎥: {credit_clean}\n"
        f"{' '.join(tags)}\n"
        f"[{', '.join(keywords)}]\n\n"
        f"{COPYRIGHT_DISCLAIMER}"
    )

    return {
        "top_banner_text": "",
        "watermark_text": (watermark_text or "falconspido.com").strip() or "falconspido.com",
        "kicker_text": "TRENDING:",
        "highlight_headline": highlight,
        "main_headline": main_line,
        "sub_quote": quote_line,
        "credit_handle": credit_clean,
        "search_query": " ".join(words[:6]) or "startup technology india",
        "caption_full": caption_full,
    }


def _generate_ai_editorial_pack(
    topic_text: str,
    transcript: str,
    web_snippets: List[str],
    credit_handle: str,
    watermark_text: str,
    niche: str = "Startups, Tech & Current Affairs",
) -> Dict[str, Any]:
    """Generates punchy viral reel overlays + 3-paragraph caption + disclaimer via Gemini."""
    if not GEMINI_KEYS:
        return _build_deterministic_editorial_pack(topic_text, transcript, web_snippets, credit_handle, watermark_text)

    context_block = "\n".join(f"- {s}" for s in (web_snippets or [])[:4]) or "- No extra web snippets"
    prompt = f"""You are the Lead News & Viral Commentary Reel Producer for {watermark_text or 'falconspido.com'}.
Turn the user's video/story input below into punchy broadcast overlay text + a crisp 3-paragraph caption.

USER INPUT / NOTES:
{(topic_text or '').strip()[:1600]}

VIDEO AUDIO TRANSCRIPT (Whisper):
{(transcript or '').strip()[:1400]}

LIVE WEB CONTEXT:
{context_block}

TARGET NICHE: {niche}
CREATOR / VIDEO CREDIT: {credit_handle or '@creator'}

RETURN STRICT JSON ONLY (no markdown code fences) with these exact keys:
{{
  "kicker_text": "Short uppercase category pill ending with colon, e.g. STARTUP:, AI TECH:, INDIA:, BREAKING:, FINANCE:",
  "highlight_headline": "3 to 6 punchy title-case words for the colored highlight bar",
  "main_headline": "7 to 13 crisp bold words that finish the hook cleanly",
  "sub_quote": "Short quote in double quotes under 65 chars summarizing the core fact",
  "search_query": "4 to 6 clear words to find the best real editorial photo for the circular inset",
  "paragraphs": [
    "Paragraph 1: 2-3 punchy journalistic sentences introducing the story with exact numbers/names.",
    "Paragraph 2: 2-3 sentences explaining how/why it works or what happened.",
    "Paragraph 3: 1-2 sentences on the broader impact or takeaway."
  ],
  "hashtags": ["#hashtag1", "#hashtag2", "#hashtag3", "#hashtag4", "#hashtag5"],
  "keywords": ["Keyword1", "Keyword2", "Keyword3", "Keyword4", "Keyword5", "Keyword6", "Keyword7", "Keyword8"]
}}"""

    for key in GEMINI_KEYS[:3]:
        for model in ("gemini-2.5-flash", "gemini-flash-latest"):
            try:
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                    timeout=6,
                )
                if resp.status_code in (400, 401, 403, 429):
                    break
                if not resp.ok:
                    continue
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
                raw = re.sub(r"\s*```$", "", raw)
                parsed = json.loads(raw)
                paras = [str(p).strip() for p in (parsed.get("paragraphs") or []) if str(p).strip()]
                while len(paras) < 3:
                    paras.append("Follow for daily high-impact visual breakdowns and verified updates.")
                hashtags = [str(h).strip() for h in (parsed.get("hashtags") or []) if str(h).strip()][:6]
                if not hashtags:
                    hashtags = ["#startup", "#startups", "#founder", "#india", "#trending"]
                keywords = [str(k).strip() for k in (parsed.get("keywords") or []) if str(k).strip()][:12]
                if not keywords:
                    keywords = ["StartUp", "Founder", "Business", "Innovation", "India", "Growth"]
                credit_clean = (credit_handle or "").strip() or "@creator"
                caption_full = (
                    f"{paras[0]}\n\n"
                    f"{paras[1]}\n\n"
                    f"{paras[2]}\n\n"
                    f"🎥: {credit_clean}\n"
                    f"{' '.join(hashtags)}\n"
                    f"[{', '.join(keywords)}]\n\n"
                    f"{COPYRIGHT_DISCLAIMER}"
                )
                return {
                    "top_banner_text": "",
                    "watermark_text": (watermark_text or "falconspido.com").strip() or "falconspido.com",
                    "kicker_text": str(parsed.get("kicker_text") or "TRENDING:").strip()[:24],
                    "highlight_headline": str(parsed.get("highlight_headline") or "Breaking Story Update").strip()[:70],
                    "main_headline": str(parsed.get("main_headline") or "Key Insights You Should Not Miss").strip()[:120],
                    "sub_quote": str(parsed.get("sub_quote") or '"Verified story breakdown"').strip()[:90],
                    "credit_handle": credit_clean,
                    "search_query": str(parsed.get("search_query") or "").strip(),
                    "caption_full": caption_full,
                }
            except Exception:
                continue
    return _build_deterministic_editorial_pack(topic_text, transcript, web_snippets, credit_handle, watermark_text)


def _derive_topic_from_filename(vpath: Optional[Path]) -> str:
    """Extracts readable topic words from descriptive downloaded reel filenames."""
    if not vpath:
        return ""
    stem = vpath.stem
    # Strip creator handle prefixes like "nicco - " and trailing random upload IDs
    stem = re.sub(r"^\d{8}_\d{6}_", "", stem)
    stem = re.sub(r"^[A-Za-z0-9._-]+_-_", "", stem)
    stem = re.sub(r"_[A-Za-z0-9]{5,8}$", "", stem)
    stem = re.sub(r"[_-]+", " ", stem).strip()
    return stem[:160]


def _extract_search_keywords(text: str) -> str:
    stop = {
        "the", "a", "an", "my", "your", "our", "these", "those", "this", "that",
        "are", "is", "was", "were", "look", "like", "made", "them", "they", "for",
        "with", "from", "and", "how", "why", "what", "when", "into", "about", "se",
    }
    words = [w for w in re.findall(r"[A-Za-z0-9₹$+-]+", text or "") if w.lower() not in stop and len(w) > 1]
    return " ".join(words[:7])


def analyze_news_creator_source(
    video_path_str: str = "",
    topic_text: str = "",
    credit_handle: str = "",
    watermark_text: str = "falconspido.com",
    niche: str = "Startups, Tech & Current Affairs",
) -> Dict[str, Any]:
    """Runs Whisper (when needed) + Web Search + Image Search + Editorial Packaging."""
    vpath = resolve_video_path(video_path_str)
    video_info = probe_video_info(vpath) if vpath else {"width": 1080, "height": 1920, "duration": 0, "has_audio": False}

    transcript = ""
    fallback_frame = ""
    clean_topic = (topic_text or "").strip()
    if vpath:
        # Skip heavy CPU Whisper when the user already supplied story/topic notes
        if video_info.get("has_audio") and len(clean_topic) < 25:
            transcript = transcribe_video_audio(vpath)
        fallback_frame = extract_video_frame_data_uri(vpath, min(2.0, max(0.5, (video_info.get("duration") or 3.0) * 0.25)))

    effective_topic = clean_topic or transcript or _derive_topic_from_filename(vpath)
    seed_words = _extract_search_keywords(effective_topic)
    web_data = search_web_context_and_images(seed_words) if seed_words else {"snippets": [], "images": []}

    pack = _generate_ai_editorial_pack(
        topic_text=effective_topic,
        transcript=transcript,
        web_snippets=web_data.get("snippets") or [],
        credit_handle=credit_handle,
        watermark_text=watermark_text,
        niche=niche,
    )

    # Second targeted image search if AI produced a cleaner search_query
    images = list(web_data.get("images") or [])
    if pack.get("search_query") and pack["search_query"].lower() != seed_words.lower():
        extra_web = search_web_context_and_images(pack["search_query"])
        for u in extra_web.get("images") or []:
            if u not in images:
                images.append(u)

    # Prefer clean video frame when no explicit topic/speech was given, while keeping web candidates selectable
    has_rich_context = bool(clean_topic or transcript)
    selected_inset = (images[0] if (has_rich_context and images) else (fallback_frame or (images[0] if images else "")))
    return {
        "video_info": video_info,
        "transcript": transcript,
        "web_snippets": web_data.get("snippets") or [],
        "suggested_images": ([fallback_frame] + images if fallback_frame else images)[:7],
        "fallback_frame": fallback_frame,
        "selected_inset": selected_inset,
        **pack,
    }


def _build_overlay_html(spec: Dict[str, Any], inset_data_uri: str) -> str:
    """Builds transparent 1080x1920 HTML editorial overlay PNG ready for FFmpeg composition."""
    theme = NEWS_CREATOR_THEMES.get(spec.get("theme_id") or "falcon_midnight", NEWS_CREATOR_THEMES["falcon_midnight"])

    watermark = html.escape((spec.get("watermark_text") or "falconspido.com").strip())
    show_wm = bool(spec.get("show_watermark", True)) and bool(watermark)
    wm_pos = (spec.get("watermark_pos") or "top-right").strip()

    top_banner = html.escape((spec.get("top_banner_text") or "").strip())
    kicker = html.escape((spec.get("kicker_text") or "BREAKING:").strip())
    highlight_txt = html.escape((spec.get("highlight_headline") or "").strip())
    main_txt = html.escape((spec.get("main_headline") or "").strip())
    quote_txt = html.escape((spec.get("sub_quote") or "").strip())

    show_inset = bool(spec.get("show_inset", True)) and bool(inset_data_uri)

    font_anton = (FONTS_DIR / "ArchivoBlack.ttf").as_uri() if (FONTS_DIR / "ArchivoBlack.ttf").exists() else ""
    font_nunito = (FONTS_DIR / "Nunito.ttf").as_uri() if (FONTS_DIR / "Nunito.ttf").exists() else ""

    wm_pos_css = "top: 44px; left: 48px;" if wm_pos == "top-left" else "top: 44px; right: 48px;"

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @font-face {{
    font-family: 'StudioHead';
    src: url('{font_anton}');
    font-weight: 800;
  }}
  @font-face {{
    font-family: 'StudioBody';
    src: url('{font_nunito}');
    font-weight: 400 900;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: transparent !important;
    font-family: 'StudioBody', 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
    position: relative;
  }}
  .top-scrim {{
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 280px;
    background: linear-gradient(180deg, rgba(0,0,0,0.68) 0%, rgba(0,0,0,0.22) 55%, rgba(0,0,0,0) 100%);
  }}
  .bottom-scrim {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: 920px;
    background: linear-gradient(
      0deg,
      {theme['scrim_bottom']} 0%,
      {theme['scrim_bottom']} 40%,
      rgba(6, 9, 18, 0.72) 72%,
      rgba(6, 9, 18, 0.0) 100%
    );
  }}
  .watermark {{
    position: absolute;
    {wm_pos_css}
    z-index: 10;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 11px 24px;
    border-radius: 999px;
    background: {theme['watermark_bg']};
    border: 2px solid {theme['watermark_border']};
    color: {theme['watermark_fg']};
    font-size: 27px;
    font-weight: 800;
    letter-spacing: 0.3px;
    box-shadow: 0 10px 28px rgba(0,0,0,0.45);
  }}
  .wm-dot {{
    width: 12px; height: 12px; border-radius: 50%;
    background: {theme['ring_color']};
    box-shadow: 0 0 12px {theme['ring_color']};
  }}
  .top-banner {{
    position: absolute;
    top: 126px;
    left: 48px;
    right: 48px;
    z-index: 9;
    display: flex;
    justify-content: center;
  }}
  .top-banner-pill {{
    background: {theme['top_banner_bg']};
    color: {theme['top_banner_fg']};
    padding: 13px 28px;
    border-radius: 18px;
    font-size: 32px;
    font-weight: 900;
    text-align: center;
    line-height: 1.25;
    box-shadow: 0 14px 34px rgba(0,0,0,0.45);
    border: 1.5px solid rgba(255,255,255,0.22);
  }}
  .lower-zone {{
    position: absolute;
    left: 56px;
    right: 56px;
    bottom: 128px;
    z-index: 10;
  }}
  .inset-row {{
    position: relative;
    height: 310px;
    margin-bottom: 14px;
  }}
  .kicker-wrap {{
    position: absolute;
    left: 0;
    bottom: 10px;
  }}
  .kicker-pill {{
    display: inline-block;
    background: {theme['kicker_bg']};
    color: {theme['kicker_fg']};
    padding: 10px 24px;
    border-radius: 13px;
    font-family: 'StudioHead', 'Segoe UI', sans-serif;
    font-size: 40px;
    font-weight: 900;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    box-shadow: 0 10px 26px rgba(0,0,0,0.52);
  }}
  .arrow-svg {{
    position: absolute;
    left: 265px;
    bottom: 42px;
    width: 280px;
    height: 170px;
    overflow: visible;
    filter: drop-shadow(0 6px 14px rgba(0,0,0,0.65));
  }}
  .inset-circle {{
    position: absolute;
    right: 6px;
    bottom: 24px;
    width: 310px;
    height: 310px;
    border-radius: 50%;
    border: 9px solid {theme['ring_color']};
    overflow: hidden;
    background: #0f172a;
    box-shadow: 0 22px 50px rgba(0,0,0,0.72), 0 0 36px rgba(255,255,255,0.14);
  }}
  .inset-circle img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .highlight-wrap {{
    margin-bottom: 14px;
  }}
  .highlight-pill {{
    display: inline-block;
    background: {theme['pill_bg']};
    color: {theme['pill_fg']};
    padding: 10px 24px;
    border-radius: 14px;
    font-size: 38px;
    font-weight: 900;
    line-height: 1.24;
    box-shadow: 0 12px 30px rgba(0,0,0,0.48);
  }}
  .main-headline {{
    color: {theme['headline_fg']};
    font-size: 48px;
    font-weight: 900;
    line-height: 1.18;
    letter-spacing: -0.4px;
    margin-bottom: 16px;
    text-shadow: 0 4px 18px rgba(0,0,0,0.75);
  }}
  .sub-quote {{
    color: {theme['quote_fg']};
    font-size: 27px;
    font-style: italic;
    font-weight: 600;
    line-height: 1.35;
    text-shadow: 0 2px 10px rgba(0,0,0,0.7);
  }}
</style>
</head>
<body>
  <div class="top-scrim"></div>
  <div class="bottom-scrim"></div>

  {f'<div class="watermark"><span class="wm-dot"></span><span>{watermark}</span></div>' if show_wm else ''}
  {f'<div class="top-banner"><div class="top-banner-pill">{top_banner}</div></div>' if top_banner else ''}

  <div class="lower-zone">
    <div class="inset-row" style="height:{'310px' if show_inset else '88px'};">
      {f'<div class="kicker-wrap"><div class="kicker-pill">{kicker}</div></div>' if kicker else ''}
      {f'''
      <svg class="arrow-svg" viewBox="0 0 280 170" fill="none">
        <path d="M 10 138 Q 95 22 248 48" stroke="{theme['arrow_color']}" stroke-width="8" stroke-linecap="round"/>
        <path d="M 222 26 L 254 48 L 228 74" stroke="{theme['arrow_color']}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <div class="inset-circle"><img src="{inset_data_uri}" /></div>
      ''' if show_inset else ''}
    </div>
    {f'<div class="highlight-wrap"><div class="highlight-pill">{highlight_txt}</div></div>' if highlight_txt else ''}
    {f'<div class="main-headline">{main_txt}</div>' if main_txt else ''}
    {f'<div class="sub-quote">{quote_txt}</div>' if quote_txt else ''}
  </div>
</body>
</html>"""


async def render_news_creator_reel(spec: Dict[str, Any], progress_callback=None) -> Dict[str, Any]:
    """
    Renders a broadcast-grade 1080x1920 MP4 by compositing the themed RGBA editorial
    overlay onto the source video while preserving crisp quality and audio.
    """
    def upd(pct: int, msg: str):
        if progress_callback:
            try:
                progress_callback(pct, msg)
            except Exception:
                pass

    upd(8, "Validating source video & theme settings...")
    vpath = resolve_video_path(spec.get("video_path") or "")
    if not vpath or not vpath.exists():
        raise FileNotFoundError("Please select a local video or upload an MP4 first.")

    video_info = probe_video_info(vpath)
    upd(22, "Preparing circular photo cutout & editorial overlay...")

    inset_uri = ""
    if spec.get("show_inset", True):
        raw_inset = (spec.get("inset_image_url") or "").strip()
        if raw_inset:
            inset_uri = _download_image_as_data_uri(raw_inset)
        if not inset_uri:
            inset_uri = extract_video_frame_data_uri(vpath, min(2.0, max(0.5, (video_info.get("duration") or 3.0) * 0.25)))

    run_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", (spec.get("kicker_text") or "creator_reel")).strip("_").lower()[:24] or "creator_reel"
    theme_id = (spec.get("theme_id") or "falcon_midnight").strip()
    stem = f"{run_stamp}_{safe_slug}_{theme_id}"

    overlay_png = TEMP_DIR / f"{stem}_overlay.png"
    final_mp4 = OUTPUT_DIR / f"{stem}_hd_reel.mp4"
    caption_txt = OUTPUT_DIR / f"{stem}_caption.txt"

    overlay_html = _build_overlay_html(spec, inset_uri)
    upd(40, "Rendering 1080x1920 HD graphic overlay layer...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page = await ctx.new_page()
        await page.set_content(overlay_html, wait_until="load")
        await page.wait_for_timeout(250)
        await page.screenshot(path=str(overlay_png), omit_background=True)
        await ctx.close()
        await browser.close()

    upd(62, "Encoding 1080x1920 High-Quality MP4 with FFmpeg...")

    fit_mode = (spec.get("fit_mode") or "cover").strip().lower()
    if fit_mode == "blur_fit":
        # Blurred atmospheric background + centered full source video
        vf_chain = (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4[bgblur];"
            "[fg]scale=1080:1460:force_original_aspect_ratio=decrease[fgfit];"
            "[bgblur][fgfit]overlay=(W-w)/2:80[base];"
            "[base][1:v]overlay=0:0:shortest=1[outv]"
        )
    else:
        # Clean vertical cover crop slightly biased upwards so speaker faces stay clear above the lower third
        vf_chain = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920:(iw-1080)/2:min(ih-1920\\,max(0\\,(ih-1920)/4)),"
            "setsar=1[base];"
            "[base][1:v]overlay=0:0:shortest=1[outv]"
        )

    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(vpath),
        "-loop", "1", "-i", str(overlay_png),
        "-filter_complex", vf_chain,
        "-map", "[outv]",
    ]
    if video_info.get("has_audio"):
        cmd.extend(["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
    else:
        cmd.extend(["-an"])
    cmd.extend([
        "-c:v", "libx264", "-preset", "faster", "-crf", "18",
        "-r", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-shortest", str(final_mp4),
    ])

    import asyncio as _asyncio
    proc = await _asyncio.to_thread(
        subprocess.run,
        cmd,
        capture_output=True,
        text=True,
        timeout=240,
        **get_silent_subprocess_kwargs(),
    )
    try:
        if overlay_png.exists():
            overlay_png.unlink()
    except OSError:
        pass

    if proc.returncode != 0 or not final_mp4.exists():
        raise RuntimeError(f"FFmpeg encode failed: {(proc.stderr or '')[-500:]}")

    upd(92, "Writing caption & synced export copy...")
    cap_text = (spec.get("caption_full") or "").strip()
    if not cap_text:
        credit = (spec.get("credit_handle") or "@creator").strip()
        cap_text = (
            f"{spec.get('highlight_headline', '')} — {spec.get('main_headline', '')}\n\n"
            f"🎥: {credit}\n"
            f"#startup #startups #founder #india #trending\n\n"
            f"{COPYRIGHT_DISCLAIMER}"
        )
    caption_txt.write_text(cap_text, encoding="utf-8")

    if spec.get("sync_to_downloads"):
        try:
            dl_dir = Path.home() / "Downloads"
            if dl_dir.exists():
                import shutil
                shutil.copyfile(final_mp4, dl_dir / final_mp4.name)
        except Exception:
            pass

    upd(100, "News & Creator Reel HD render complete!")
    return {
        "video_filename": final_mp4.name,
        "video_path": str(final_mp4),
        "caption_filename": caption_txt.name,
        "post_caption": cap_text,
    }
