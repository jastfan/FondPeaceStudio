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
        "desc": "Pure overlay, Vibrant Magenta #D81B60 bar, crisp #FFFFFF headline",
        "kicker_bg": "#ffffff",
        "kicker_fg": "#000000",
        "kicker_shadow": "#D81B60",
        "pill_bg": "#D81B60",
        "pill_fg": "#ffffff",
        "headline_fg": "#ffffff",
        "quote_fg": "#F2F2F2",
        "ring_color": "#ffffff",
        "arrow_color": "#ffffff",
        "watermark_bg": "transparent",
        "watermark_fg": "#ffffff",
        "watermark_border": "transparent",
        "top_banner_bg": "rgba(216, 27, 96, 0.94)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "transparent",
    },
    "emerald_desk": {
        "id": "emerald_desk",
        "name": "Emerald Studio",
        "desc": "Deep matte black scrim, Emerald #059669 bar, crisp editorial type",
        "kicker_bg": "#ffffff",
        "kicker_fg": "#000000",
        "kicker_shadow": "#10b981",
        "pill_bg": "linear-gradient(90deg, #059669, #10b981)",
        "pill_fg": "#ffffff",
        "headline_fg": "#ffffff",
        "quote_fg": "#F3F4F6",
        "ring_color": "#ffffff",
        "arrow_color": "#ffffff",
        "watermark_bg": "transparent",
        "watermark_fg": "#ffffff",
        "watermark_border": "transparent",
        "top_banner_bg": "rgba(5, 150, 105, 0.92)",
        "top_banner_fg": "#ffffff",
        "scrim_bottom": "rgba(0, 0, 0, 0.98)",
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
    audio_codec = ""
    try:
        res = subprocess.run(
            [FFMPEG_PATH, "-i", str(video_path)],
            capture_output=True,
            text=True,
            timeout=8,
            **get_silent_subprocess_kwargs(),
        )
        stderr_txt = res.stderr or ""
        has_audio = "Audio:" in stderr_txt
        ma = re.search(r"Audio:\s*([A-Za-z0-9_]+)", stderr_txt)
        if ma:
            audio_codec = ma.group(1).lower()
        if dur <= 0:
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr_txt)
            if m:
                dur = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2)
    except Exception:
        pass
    return {"width": width, "height": height, "fps": round(fps, 2), "duration": dur, "has_audio": has_audio, "audio_codec": audio_codec}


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


def _parse_raw_user_story(raw_text: str, credit_handle: str = "") -> Dict[str, Any]:
    """
    Cleans raw Instagram/Facebook/X pasted captions into clean paragraphs,
    detected credit handle, clean hashtags, and bracket keywords while
    stripping markdown explore-tag URLs and leading social-spam lines.
    """
    txt = (raw_text or "").strip()
    # Unwrap markdown links like [#tag](https://...) -> #tag or [@user](url) -> @user
    txt = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", txt)

    # Extract 🎥 credit if embedded in raw text
    detected_credit = (credit_handle or "").strip()
    m_cred = re.search(r"🎥\s*:?\s*([^\n#\[]+)", txt)
    if m_cred:
        cand = re.sub(r"https?://\S+", "", m_cred.group(1)).strip(" ,.;:-")
        if cand and not detected_credit:
            detected_credit = cand
        txt = txt[:m_cred.start()] + " " + txt[m_cred.end():]

    # Strip Copyright Disclaimer boilerplate so it doesn't pollute headlines/body
    txt = re.sub(r"Copyright Disclaimer\s*:[\s\S]*$", "", txt, flags=re.IGNORECASE).strip()

    # Extract bracket keywords [StartUp, StartUps, ...]
    extracted_keywords: List[str] = []
    m_kw = re.search(r"\[([^\[\]]{6,300})\]", txt)
    if m_kw:
        extracted_keywords = [k.strip() for k in m_kw.group(1).split(",") if k.strip() and len(k.strip()) < 36][:15]
        txt = (txt[:m_kw.start()] + " " + txt[m_kw.end():]).strip()

    # Extract hashtags cleanly
    extracted_tags: List[str] = []
    for ht in re.findall(r"#[A-Za-z0-9_]+", txt):
        if ht.lower() not in {t.lower() for t in extracted_tags}:
            extracted_tags.append(ht)
    txt = re.sub(r"#[A-Za-z0-9_]+", " ", txt)
    txt = re.sub(r"https?://\S+", " ", txt)

    # Remove leading short social-question + concatenated tag mashups ONLY if it happens BEFORE any full sentence period
    m_spam = re.match(r"^[^.!?]{1,180}\?[^.!?\n]{0,160},\s*", txt)
    if m_spam:
        rest_after = txt[m_spam.end():].strip()
        if len(rest_after) > 50:
            txt = rest_after

    txt = re.sub(r"\bstartupindia\b", " ", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s+", " ", txt).strip(" ,.;:-")
    return {
        "clean_story": txt,
        "credit": detected_credit or "@creator",
        "hashtags": extracted_tags[:8],
        "keywords": extracted_keywords,
    }


def _extract_visual_entity_query(story_text: str) -> str:
    """
    Extracts concrete real-world entities (organizations, places, products, people)
    so Wikipedia & image search return authentic photos rather than generic art.
    """
    s = (story_text or "").strip()
    if not s:
        return ""
    stop_entities = {"India", "Indian", "The", "This", "That", "From", "Even", "With", "And", "For", "In", "On", "At", "An", "Its", "US"}
    # Match multi-word capitalized phrases (e.g. "IIT Kharagpur", "IG Defence", "Applied AI Lab", "Pokhran Field")
    phrases = re.findall(r"\b(?:[A-Z]{2,}[A-Za-z0-9]*|[A-Z][a-zA-Z0-9]+)(?:\s+(?:[A-Z]{2,}[A-Za-z0-9]*|[A-Z][a-zA-Z0-9]+)){0,2}", s)
    clean_phrases = []
    for ph in phrases:
        parts = [w for w in ph.split() if w not in stop_entities]
        cand = " ".join(parts).strip()
        if len(cand) >= 3 and cand.lower() not in {p.lower() for p in clean_phrases}:
            clean_phrases.append(cand)
    if clean_phrases:
        return clean_phrases[0][:80]
    return _extract_search_keywords(s)


def _img_headers_for_url(url: str) -> Dict[str, str]:
    if "wikimedia.org" in (url or "").lower() or "wikipedia.org" in (url or "").lower():
        return {"User-Agent": "FondPeaceStudio/3.0 (https://github.com/jastfan/FondPeaceStudio)"}
    return {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"}


def _is_url_reachable_image(url: str) -> bool:
    """Verifies candidate image URL loads cleanly (> 1.5 KB real image) before showing in UI."""
    try:
        req = urllib.request.Request(url, headers=_img_headers_for_url(url))
        with urllib.request.urlopen(req, timeout=4) as resp:
            ct = (resp.headers.get("Content-Type") or "").lower()
            if "image/" not in ct:
                return False
            chunk = resp.read(4096)
            return len(chunk) >= 1200
    except Exception:
        return False


def search_web_context_and_images(query: str, entity_query: str = "") -> Dict[str, Any]:
    """
    Searches Wikipedia/Wikimedia FIRST for authentic concrete entity photos,
    then DuckDuckGo HTML for fresh web headlines/snippets, then relevance-gated Bing Images.
    """
    wiki_q = re.sub(r"\s+", " ", (entity_query or query or "").strip())[:90]
    web_q = re.sub(r"\s+", " ", (query or entity_query or "").strip())[:140]
    snippets: List[str] = []
    wiki_images: List[str] = []
    bing_images: List[str] = []
    if not web_q and not wiki_q:
        return {"snippets": snippets, "images": []}

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    # 1. Wikipedia / Wikimedia FIRST for concrete real-world entity photography (e.g. IIT Kharagpur, Anthropic, Pokhran)
    for wq in dict.fromkeys([wiki_q, web_q]):
        if not wq or len(wiki_images) >= 4:
            continue
        try:
            wiki_r = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": wq,
                    "gsrlimit": 4,
                    "prop": "pageimages|extracts",
                    "exintro": 1,
                    "explaintext": 1,
                    "exsentences": 2,
                    "piprop": "thumbnail",
                    "pithumbsize": 800,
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
                    if thumb and not thumb.lower().endswith(".svg") and thumb not in wiki_images:
                        wiki_images.append(thumb)
        except Exception:
            pass

    # 2. DuckDuckGo HTML search for latest live web context
    if web_q:
        try:
            r = requests.get(
                "https://html.duckduckgo.com/html/",
                params={"q": web_q},
                headers=headers,
                timeout=8,
            )
            if r.ok:
                for m in re.finditer(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S):
                    txt = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
                    txt = re.sub(r"\s+", " ", txt).strip()
                    if txt and len(txt) > 25 and txt not in snippets:
                        snippets.append(txt)
                    if len(snippets) >= 5:
                        break
        except Exception:
            pass

    # 3. Relevance-gated Bing Image Search ONLY as secondary candidate list
    entity_tokens = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", wiki_q or web_q)]
    ban_domains = (
        "shutterstock", "gettyimages", "alamy", "istockphoto", "123rf",
        "ftcdn.net", "depositphotos", "dreamstime", "vecteezy",
        "pinimg.com", "pinterest.", "wattpad", "deviantart", "tenor.com",
        "giphy.com", "quoracdn.net", "lookaside", ".svg",
    )
    if len(wiki_images) < 4 and (wiki_q or web_q):
        try:
            r_img = requests.get(
                "https://www.bing.com/images/search",
                params={"q": (wiki_q or web_q), "form": "HDRSC2", "first": "1"},
                headers=headers,
                timeout=7,
            )
            if r_img.ok:
                for m in re.finditer(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', r_img.text):
                    u = html.unescape(m.group(1))
                    ul = u.lower()
                    if any(bad in ul for bad in ban_domains):
                        continue
                    # Gate strictly: require entity token in URL/filename unless fallback needed
                    if entity_tokens and not any(tok in ul for tok in entity_tokens):
                        continue
                    if u not in wiki_images and u not in bing_images:
                        bing_images.append(u)
                    if len(bing_images) >= 4:
                        break
        except Exception:
            pass

    # Verify reachability in parallel so UI gets fast, zero-broken thumbnails
    cands = (wiki_images + bing_images)[:7]
    verified: List[str] = []
    if cands:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(6, len(cands))) as pool:
            results = list(pool.map(_is_url_reachable_image, cands))
        for cand, ok in zip(cands, results):
            if ok:
                verified.append(cand)
            if len(verified) >= 6:
                break

    return {"snippets": snippets[:5], "images": verified}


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
        for attempt in range(2):
            try:
                req = urllib.request.Request(u, headers=_img_headers_for_url(u))
                with urllib.request.urlopen(req, timeout=12) as resp:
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
                if attempt == 0:
                    continue
                raise
    except Exception:
        return ""


def _trim_complete_words(text: str, max_chars: int) -> str:
    """Trims cleanly on word boundaries, keeps currency+unit pairs intact, and drops hanging words."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    all_words = t.split()
    if len(t) <= max_chars:
        return t.strip(" ,.;:-")

    chosen = []
    cur_len = 0
    for idx, w in enumerate(all_words):
        add = len(w) + (1 if chosen else 0)
        # Allow slight slack (+10 chars) to finish a currency+unit pair (e.g. "Rs 9 crore") or short final word
        limit = max_chars + (12 if (chosen and re.match(r"^(?:crore|lakh|lakhs|million|billion|km|hours|%|viral)\.?$", w, re.I)) else 0)
        if cur_len + add > limit and len(chosen) >= 3:
            break
        chosen.append(w)
        cur_len += add

    hanging = {
        "is", "are", "was", "were", "has", "have", "had", "been", "being", "going",
        "a", "an", "the", "to", "of", "on", "in", "for", "from", "with", "at", "by",
        "and", "or", "that", "as", "rs", "rs.",
    }
    while len(chosen) > 3 and (chosen[-1].lower().strip(".,:;-") in hanging or re.match(r"^\d+(?:\.\d+)?$", chosen[-1])):
        chosen.pop()
    return " ".join(chosen).strip(" ,.;:-")


def _to_headline_case(text: str) -> str:
    """Formats short news headlines in crisp Title Case while keeping acronyms/currency intact."""
    minor = {"a", "an", "the", "of", "on", "in", "for", "to", "and", "or", "with", "at", "by", "vs"}
    words = (text or "").split()
    out = []
    for i, w in enumerate(words):
        if re.match(r"^(?:IIT|US|AI|TCS|HUD|GPT|API|Rs\.?|KAL|IG|MSA|MP4|[A-Z]{2,})$", w):
            out.append(w)
        elif "-" in w:
            parts = [p[0].upper() + p[1:] if len(p) > 1 else p.upper() for p in w.split("-") if p]
            out.append("-".join(parts))
        elif i > 0 and w.lower() in minor:
            out.append(w.lower())
        else:
            out.append(w[0].upper() + w[1:] if len(w) > 1 else w.upper())
    return " ".join(out)


def _distill_punchy_overlays(clean_body: str, sentences: List[str]) -> Tuple[str, str, str]:
    """
    Produces short, complete, non-blog broadcast overlay text:
      - highlight (4-6 punchy words, <= 34 chars, 1 crisp line)
      - main_headline (7-10 punchy words, <= 58 chars, 2 lines max)
      - sub_quote (complete short 1-line quote, <= 56 chars)
    """
    # Strip parenthetical appositives like ", the company behind Claude," for cleaner headline distillation
    cleaned = re.sub(r",\s*(?:the\s+)?(?:company|firm|startup|organization)\s+behind\s+[^,]+,", "", clean_body, flags=re.I)
    cleaned_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if len(s.strip()) > 10]
    lead = cleaned_sents[0] if cleaned_sents else cleaned
    metric_sent = next(
        (s for s in cleaned_sents[:4] if re.search(r"(?:Rs\.?|₹|\$)\s*\d|(?:\d[\d,.]*\s*(?:crore|lakh|km|hours|billion|million))", s, re.I)),
        lead,
    )

    # 1. Highlight pill (1 crisp short line, 4-6 words, <= 32 chars — exact same font weight/size as headline)
    m_daily = re.search(r"((?:Rs\.?|₹|\$)\s*\d[\d.]*\s*(?:lakh|crore)\s+(?:a|per|every\s+single)\s+day)", clean_body, re.I)
    m_per = m_daily or re.search(r"((?:Rs\.?|₹|\$)\s*\d[\d.]*\s*(?:lakh|crore)\s+(?:a|per|every\s+single)\s+(?:month|year))", clean_body, re.I)
    m_money = re.search(r"((?:Rs\.?|₹|\$)\s*\d[\d.]*\s*(?:crore|lakh|billion|million))", clean_body, re.I)
    m_km = re.search(r"(\d[\d,]*\s*(?:km|kg|hours)\b)", clean_body, re.I)

    entity_short = _extract_visual_entity_query(clean_body)
    if m_per:
        hook_core = re.sub(r"\b(?:a|every\s+single)\b", "Per", m_per.group(1), flags=re.I)
        if re.search(r"comic|standup", clean_body, re.I):
            highlight = f"{_to_headline_case(hook_core)}: A Comic"
        else:
            highlight = _to_headline_case(hook_core)
    elif m_money and entity_short:
        highlight = _to_headline_case(f"{entity_short} Lands {m_money.group(1)}")
    elif m_km and entity_short:
        highlight = _to_headline_case(f"{entity_short}'s {m_km.group(1)} Reach")
    else:
        no_fill = re.sub(r"\b(?:is|are|was|were|has|have|had|setting up|building|dedicated|a|an|the|in India)\b", " ", lead, flags=re.I)
        no_fill = re.sub(r"\s+", " ", no_fill).strip(" ,.")
        highlight = _to_headline_case(_trim_complete_words(no_fill, 30))
    highlight = _trim_complete_words(highlight, 32) or "Latest Trending Story"

    # 2. Main Bold Headline (2 full-width crisp lines, complete thought, <= 58 chars so zero '...' clamp)
    cand_sents = [s for s in cleaned_sents[:4] if s != metric_sent]
    base_hl = cand_sents[0] if cand_sents else lead
    condensed = re.sub(
        r"\b(?:a Noida-based [^,]+,\s*|at the [^,]+Range in [^o]+on [^.]+\.?|for Indian needs)\b",
        " ",
        base_hl,
        flags=re.I,
    )
    if len(condensed) > 58:
        condensed = re.sub(r"\b(?:is\s+going\s+viral|that\s+is\s+going\s+viral)\b", "", condensed, flags=re.I)
    condensed = re.sub(r"\s+", " ", condensed).strip(" ,.")
    main_line = _to_headline_case(_trim_complete_words(condensed, 58))
    if not main_line or len(main_line) < 18:
        main_line = _to_headline_case(_trim_complete_words(lead, 58))

    # 3. Short 1-line COMPLETE Sub-Quote (<= 62 chars, clean tight statement)
    q_cand = next((s for s in cleaned_sents[:3] if re.search(r"crore|test-fired|setting up|lab in India", s, re.I)), cleaned_sents[0] if cleaned_sents else lead)
    q_clean = re.sub(r"\b(?:from a US quant firm|at the Pokhran Field Firing Range in Rajasthan on [^.]*)\b", "", q_cand, flags=re.I)
    q_clean = re.sub(r"\s+", " ", q_clean).strip(" .,\"")
    quote_line = f'"{_trim_complete_words(q_clean, 62)}"'
    return highlight, main_line, quote_line


def _build_deterministic_editorial_pack(
    topic_text: str,
    transcript: str,
    web_snippets: List[str],
    credit_handle: str,
    watermark_text: str,
    parsed_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Preserves authentic user facts/numbers/hashtags/credit and builds concise
    broadcast overlay lines + clean 3-paragraph caption.
    """
    meta = parsed_meta or _parse_raw_user_story(topic_text, credit_handle)
    clean_body = meta["clean_story"] or (transcript or "").strip() or "Latest Story Update"
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_body) if len(s.strip()) > 10]

    highlight, main_line, quote_line = _distill_punchy_overlays(clean_body, sentences)

    # Keep user's real paragraphs cleanly split into 3 readable sections
    if len(sentences) >= 5:
        n = len(sentences)
        p1 = " ".join(sentences[: max(2, n // 3)])
        p2 = " ".join(sentences[max(2, n // 3) : max(4, (2 * n) // 3)])
        p3 = " ".join(sentences[max(4, (2 * n) // 3) :])
    elif len(sentences) >= 3:
        p1 = " ".join(sentences[:2])
        p2 = sentences[2]
        p3 = web_snippets[0] if web_snippets else "Follow for daily stories, real context, and concise visual breakdowns."
    else:
        p1 = clean_body
        p2 = web_snippets[0] if web_snippets else "Shared for informational awareness and community discussion."
        p3 = web_snippets[1] if len(web_snippets) > 1 else "Follow for verified updates and creator perspectives."

    credit_clean = (credit_handle or "").strip() or meta.get("credit") or "@creator"
    tags = meta.get("hashtags") or ["#startup", "#startups", "#founder", "#india", "#trending"]
    keywords = meta.get("keywords") or ["StartUp", "StartUps", "Founder", "Founders", "Business", "India", "Trending", "Story"]

    caption_full = (
        f"{p1}\n\n"
        f"{p2}\n\n"
        f"{p3}\n\n"
        f"🎥: {credit_clean}\n"
        f"{' '.join(tags)}\n"
        f"[{', '.join(keywords)}]\n\n"
        f"{COPYRIGHT_DISCLAIMER}"
    )

    kicker = "STARTUP:" if any("startup" in t.lower() or "founder" in t.lower() for t in tags + keywords) else "TRENDING:"

    return {
        "top_banner_text": "",
        "watermark_text": (watermark_text or "falconspido.com").strip() or "falconspido.com",
        "kicker_text": kicker,
        "highlight_headline": highlight,
        "main_headline": main_line,
        "sub_quote": quote_line,
        "credit_handle": credit_clean,
        "search_query": _extract_visual_entity_query(clean_body),
        "caption_full": caption_full,
    }


def _generate_ai_editorial_pack(
    topic_text: str,
    transcript: str,
    web_snippets: List[str],
    credit_handle: str,
    watermark_text: str,
    niche: str = "Startups, Tech & Current Affairs",
    parsed_meta: Optional[Dict[str, Any]] = None,
    preserve_exact: bool = False,
) -> Dict[str, Any]:
    """Generates punchy viral reel overlays + 3-paragraph caption + disclaimer via Gemini or deterministic exact-preserve."""
    meta = parsed_meta or _parse_raw_user_story(topic_text, credit_handle)
    if preserve_exact or not GEMINI_KEYS:
        return _build_deterministic_editorial_pack(topic_text, transcript, web_snippets, credit_handle, watermark_text, parsed_meta=meta)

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
    return _build_deterministic_editorial_pack(topic_text, transcript, web_snippets, credit_handle, watermark_text, parsed_meta=meta)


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
    preserve_exact: bool = False,
) -> Dict[str, Any]:
    """Runs Whisper (when needed) + Wikipedia/Web Search + Verified Image Search + Editorial Packaging."""
    vpath = resolve_video_path(video_path_str)
    video_info = probe_video_info(vpath) if vpath else {"width": 1080, "height": 1920, "duration": 0, "has_audio": False}

    raw_topic = (topic_text or "").strip()
    parsed_meta = _parse_raw_user_story(raw_topic, credit_handle)
    clean_topic = parsed_meta["clean_story"]

    transcript = ""
    fallback_frame = ""
    if vpath:
        if video_info.get("has_audio") and len(clean_topic) < 25:
            transcript = transcribe_video_audio(vpath)
        fallback_frame = extract_video_frame_data_uri(vpath, min(2.0, max(0.5, (video_info.get("duration") or 3.0) * 0.25)))

    effective_topic = clean_topic or transcript or _derive_topic_from_filename(vpath)
    entity_query = _extract_visual_entity_query(effective_topic)
    seed_words = _extract_search_keywords(effective_topic)
    web_data = search_web_context_and_images(seed_words, entity_query=entity_query) if (seed_words or entity_query) else {"snippets": [], "images": []}

    pack = _generate_ai_editorial_pack(
        topic_text=effective_topic,
        transcript=transcript,
        web_snippets=web_data.get("snippets") or [],
        credit_handle=parsed_meta.get("credit") or credit_handle,
        watermark_text=watermark_text,
        niche=niche,
        parsed_meta=parsed_meta,
        preserve_exact=preserve_exact,
    )

    images = list(web_data.get("images") or [])
    if len(images) < 2 and pack.get("search_query") and pack["search_query"].lower() not in (entity_query.lower(), seed_words.lower()):
        extra_web = search_web_context_and_images(pack["search_query"], entity_query=pack["search_query"])
        for u in extra_web.get("images") or []:
            if u not in images:
                images.append(u)

    has_rich_context = bool(clean_topic or transcript)
    selected_inset = images[0] if (has_rich_context and images) else (fallback_frame or "")
    sugg = list(images)
    if fallback_frame:
        sugg.append(fallback_frame)
    return {
        "video_info": video_info,
        "transcript": transcript,
        "web_snippets": web_data.get("snippets") or [],
        "entity_query": entity_query,
        "suggested_images": sugg[:7],
        "fallback_frame": fallback_frame,
        "selected_inset": selected_inset,
        **pack,
    }


def _get_inset_shape_geometry(shape: str, base_size: int) -> Tuple[int, int, str]:
    """Returns (width_px, height_px, css_rules) for supported inset frame shapes."""
    sz = max(180, min(520, int(base_size or 356)))
    s = (shape or "circle").strip().lower()
    if s == "rounded_rect":
        return sz, sz, "border-radius: 28px;"
    if s == "square":
        return sz, sz, "border-radius: 10px;"
    if s == "wide_card":
        return int(round(sz * 1.24)), int(round(sz * 0.78)), "border-radius: 22px;"
    if s == "pill":
        return int(round(sz * 0.78)), int(round(sz * 1.12)), "border-radius: 999px;"
    if s == "octagon":
        poly = "polygon(24% 0%, 76% 0%, 100% 24%, 100% 76%, 76% 100%, 24% 100%, 0% 76%, 0% 24%)"
        return sz, sz, f"border: none; padding: 6px; background: #FFFFFF; clip-path: {poly};"
    return sz, sz, "border-radius: 50%;"


def _compute_arrowhead_paths(x2: float, y2: float, dx: float, dy: float, stroke_color: str, stroke_width: int = 8) -> str:
    """Computes crisp chevron arrowhead lines aligned with the final tangent vector (dx, dy)."""
    import math
    mag = math.hypot(dx, dy) or 1.0
    ux, uy = dx / mag, dy / mag
    px, py = -uy, ux
    head_len = 32.0
    wing = 22.0
    lx = x2 - ux * head_len + px * wing
    ly = y2 - uy * head_len + py * wing
    rx = x2 - ux * head_len - px * wing
    ry = y2 - uy * head_len - py * wing
    return (
        f'<path d="M {lx:.1f} {ly:.1f} L {x2:.1f} {y2:.1f} L {rx:.1f} {ry:.1f}" '
        f'stroke="{stroke_color}" stroke-width="{stroke_width}" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def _build_arrow_svg_markup(style: str, stroke_color: str = "#FFFFFF", curve: float = 0.0) -> str:
    """Returns clean SVG path markup for 6 selectable arrow styles with manual curve/bend adjustment (-100..100)."""
    st = (style or "arc_45").strip().lower()
    if st == "none":
        return ""
    cv = max(-100.0, min(100.0, float(curve or 0.0)))
    bend = cv * 1.35

    if st == "straight_clean":
        x1, y1, x2, y2 = 18.0, 190.0, 188.0, 44.0
        if abs(cv) < 1.5:
            head = _compute_arrowhead_paths(x2, y2, x2 - x1, y2 - y1, stroke_color, 9)
            return f'<path d="M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="9" stroke-linecap="round"/>{head}'
        cx = 103.0 - bend * 0.75
        cy = 117.0 - bend * 0.85
        head = _compute_arrowhead_paths(x2, y2, x2 - cx, y2 - cy, stroke_color, 9)
        return f'<path d="M {x1:.1f} {y1:.1f} Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="9" stroke-linecap="round"/>{head}'

    if st == "tight_swoosh":
        x1, y1, x2, y2 = 16.0, 196.0, 192.0, 52.0
        c1x, c1y = 18.0 - bend * 0.35, 110.0 - bend * 0.5
        c2x, c2y = 92.0 - bend * 0.45, 40.0 - bend * 0.65
        head = _compute_arrowhead_paths(x2, y2, x2 - c2x, y2 - c2y, stroke_color, 9)
        return f'<path d="M {x1:.1f} {y1:.1f} C {c1x:.1f} {c1y:.1f} {c2x:.1f} {c2y:.1f} {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="9" stroke-linecap="round"/>{head}'

    if st == "double_curve":
        x1, y1, x2, y2 = 12.0, 198.0, 192.0, 48.0
        c1x, c1y = 70.0 + bend * 0.4, 202.0 + bend * 0.35
        c2x, c2y = 104.0 - bend * 0.55, 68.0 - bend * 0.6
        head = _compute_arrowhead_paths(x2, y2, x2 - c2x, y2 - c2y, stroke_color, 8)
        return f'<path d="M {x1:.1f} {y1:.1f} C {c1x:.1f} {c1y:.1f} {c2x:.1f} {c2y:.1f} {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="8" stroke-linecap="round"/>{head}'

    if st == "hand_drawn":
        x1, y1, x2, y2 = 16.0, 196.0, 190.0, 48.0
        cx, cy = 68.0 - bend * 0.45, 42.0 - bend * 0.45
        head = _compute_arrowhead_paths(x2, y2, x2 - cx, y2 - cy, stroke_color, 8)
        return (
            f'<path d="M {x1:.1f} {y1:.1f} Q {28.0 - bend * 0.15:.1f} {118.0 - bend * 0.15:.1f} 82 126 '
            f'Q 48 156 54 110 Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" '
            f'stroke="{stroke_color}" stroke-width="8" stroke-linecap="round"/>{head}'
        )

    if st == "dashed_pro":
        x1, y1, x2, y2 = 16.0, 196.0, 186.0, 48.0
        cx, cy = 22.0 - bend * 0.65, 70.0 - bend * 0.65
        head = _compute_arrowhead_paths(x2, y2, x2 - cx, y2 - cy, stroke_color, 8)
        return f'<path d="M {x1:.1f} {y1:.1f} Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="8" stroke-dasharray="16 14" stroke-linecap="round"/>{head}'

    # Default: arc_45
    x1, y1, x2, y2 = 14.0, 206.0, 186.0, 48.0
    cx, cy = 16.0 - bend * 0.65, 72.0 - bend * 0.65
    head = _compute_arrowhead_paths(x2, y2, x2 - cx, y2 - cy, stroke_color, 8)
    return f'<path d="M {x1:.1f} {y1:.1f} Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" stroke="{stroke_color}" stroke-width="8" stroke-linecap="round"/>{head}'


def _resolve_watermark_style(theme: Dict[str, str], bg_style: str) -> Tuple[str, str, str]:
    """Resolves clean broadcast watermark badge (background, border, foreground)."""
    s = (bg_style or "theme").strip()
    if s == "magenta":
        return "#D81B60", "rgba(255,255,255,0.28)", "#ffffff"
    if s == "dark_glass":
        return "rgba(10, 14, 24, 0.82)", "rgba(255,255,255,0.26)", "#ffffff"
    if s == "white_pill":
        return "rgba(255, 255, 255, 0.94)", "rgba(15,23,42,0.12)", "#0f172a"
    if s == "transparent":
        return "transparent", "transparent", "#ffffff"
    if re.match(r"^#[0-9a-fA-F]{6}$", s):
        return s, "rgba(255,255,255,0.32)", "#ffffff"
    accent = theme.get("kicker_shadow") or theme.get("ring_color") or "#D81B60"
    return "rgba(12, 16, 28, 0.78)", accent, "#ffffff"


def _compute_scrim_geometry(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Computes validated scrim overlay percentages and even FFmpeg crop pixels."""
    color = (spec.get("scrim_color") or "black").strip().lower()
    if color not in ("black", "white", "none"):
        color = "black"
    w_pct = max(25.0, min(100.0, float(spec.get("scrim_w_pct") or 100.0)))
    h_pct = max(12.0, min(90.0, float(spec.get("scrim_h_pct") or 43.75)))
    x_raw = spec.get("scrim_x_pct")
    y_raw = spec.get("scrim_y_pct")
    x_pct = max(-10.0, min(95.0, float(x_raw))) if x_raw is not None else 0.0
    y_pct = max(-5.0, min(95.0, float(y_raw))) if y_raw is not None else (100.0 - h_pct)
    opacity = max(0.0, min(1.0, float(spec.get("scrim_opacity") if spec.get("scrim_opacity") is not None else 1.0)))

    ix = max(0, min(1060, int(round((x_pct / 100.0) * 1080.0))))
    iy = max(0, min(1900, int(round((y_pct / 100.0) * 1920.0))))
    iw_raw = int(round((w_pct / 100.0) * 1080.0))
    ih_raw = int(round((h_pct / 100.0) * 1920.0))
    iw = max(64, min(1080 - ix, iw_raw))
    ih = max(64, min(1920 - iy, ih_raw))
    iw = max(64, iw - (iw % 2))
    ih = max(64, ih - (ih % 2))
    return {
        "color": color,
        "x_pct": x_pct,
        "y_pct": y_pct,
        "w_pct": w_pct,
        "h_pct": h_pct,
        "opacity": opacity,
        "ix": ix,
        "iy": iy,
        "iw": iw,
        "ih": ih,
    }


def _build_overlay_html(spec: Dict[str, Any], inset_data_uri: str, wm_logo_uri: str = "") -> str:
    """Builds transparent 1080x1920 HTML editorial overlay PNG ready for FFmpeg composition."""
    theme = NEWS_CREATOR_THEMES.get(spec.get("theme_id") or "crimson_pulse", NEWS_CREATOR_THEMES["crimson_pulse"])

    watermark = html.escape((spec.get("watermark_text") if spec.get("watermark_text") is not None else "falconspido.com").strip())
    if not wm_logo_uri and spec.get("watermark_logo_url"):
        wm_logo_uri = _download_image_as_data_uri(str(spec.get("watermark_logo_url")))
    show_wm = bool(spec.get("show_watermark", True)) and (bool(watermark) or bool(wm_logo_uri))
    wm_pos = (spec.get("watermark_pos") or "top-right").strip()
    wm_bg, wm_border, wm_fg = _resolve_watermark_style(theme, spec.get("watermark_bg_style") or "theme")
    wm_transparent = wm_bg == "transparent"
    wm_scale = max(0.5, min(2.4, float(spec.get("watermark_scale") or 1.0)))
    wm_x_pct = spec.get("watermark_x_pct")
    wm_y_pct = spec.get("watermark_y_pct")
    if wm_x_pct is not None and wm_y_pct is not None:
        wm_pos_css = f"left: {max(-4.0, min(94.0, float(wm_x_pct))):.2f}%; top: {max(0.0, min(94.0, float(wm_y_pct))):.2f}%; transform: scale({wm_scale:.3f}); transform-origin: top left;"
    elif wm_pos == "top-left":
        wm_pos_css = f"top: 76px; left: 60px; transform: scale({wm_scale:.3f}); transform-origin: top left;"
    else:
        wm_pos_css = f"top: 76px; right: 60px; transform: scale({wm_scale:.3f}); transform-origin: top right;"

    top_banner = html.escape((spec.get("top_banner_text") or "").strip())
    kicker = html.escape((spec.get("kicker_text") or "BREAKING:").strip())
    highlight_txt = html.escape((spec.get("highlight_headline") or "").strip())
    main_txt = html.escape((spec.get("main_headline") or "").strip())
    quote_txt = html.escape((spec.get("sub_quote") or "").strip())

    inset_shape = (spec.get("inset_shape") or "circle").strip().lower()
    show_inset = bool(spec.get("show_inset", True)) and bool(inset_data_uri)
    in_w, in_h, in_shape_css = _get_inset_shape_geometry(inset_shape, spec.get("inset_size_px") or 356)
    in_x_pct = spec.get("inset_x_pct")
    in_y_pct = spec.get("inset_y_pct")
    if in_x_pct is not None and in_y_pct is not None:
        in_pos_css = f"left: {max(-4.0, min(94.0, float(in_x_pct))):.2f}%; top: {max(0.0, min(94.0, float(in_y_pct))):.2f}%;"
    else:
        # Default: aligned cleanly right above Line 2 (highlight-pill at top=1318px, only 1px gap above)
        default_x = round((1080 - 82 - in_w) / 1080 * 100, 2)
        default_y = round((1317 - in_h) / 1920 * 100, 2)
        in_pos_css = f"left: {default_x}%; top: {default_y}%;"

    arrow_style = (spec.get("arrow_style") or "arc_45").strip().lower()
    arrow_curve = float(spec.get("arrow_curve") or 0.0)
    arrow_paths = _build_arrow_svg_markup(arrow_style, "#FFFFFF", curve=arrow_curve)
    arr_x_pct = max(-4.0, min(94.0, float(spec.get("arrow_x_pct")))) if spec.get("arrow_x_pct") is not None else 40.74
    arr_y_pct = max(0.0, min(94.0, float(spec.get("arrow_y_pct")))) if spec.get("arrow_y_pct") is not None else 57.81
    arr_rot = float(spec.get("arrow_rotate") or 0.0)
    arr_scale = max(0.5, min(2.0, float(spec.get("arrow_scale") or 1.0)))
    arr_flip_x = -1 if spec.get("arrow_flip") else 1
    arr_tx_css = f"transform: scaleX({arr_flip_x}) rotate({arr_rot:.1f}deg) scale({arr_scale:.3f}); transform-origin: center center;"

    font_black = (
        (FONTS_DIR / "Poppins-Black.ttf").as_uri()
        if (FONTS_DIR / "Poppins-Black.ttf").exists()
        else ((FONTS_DIR / "Poppins-ExtraBold.ttf").as_uri() if (FONTS_DIR / "Poppins-ExtraBold.ttf").exists() else "")
    )
    font_extra = (
        (FONTS_DIR / "Poppins-ExtraBold.ttf").as_uri()
        if (FONTS_DIR / "Poppins-ExtraBold.ttf").exists()
        else ((FONTS_DIR / "Poppins-Bold.ttf").as_uri() if (FONTS_DIR / "Poppins-Bold.ttf").exists() else "")
    )
    font_med = (
        (FONTS_DIR / "Poppins-Medium.ttf").as_uri()
        if (FONTS_DIR / "Poppins-Medium.ttf").exists()
        else ((FONTS_DIR / "Poppins-Bold.ttf").as_uri() if (FONTS_DIR / "Poppins-Bold.ttf").exists() else "")
    )
    def _pct_pos_css(x_key: str, y_key: str, def_x: float, def_y: float) -> str:
        xv = spec.get(x_key)
        yv = spec.get(y_key)
        px = max(-4.0, min(94.0, float(xv))) if xv is not None else def_x
        py = max(0.0, min(96.0, float(yv))) if yv is not None else def_y
        return f"left: {px:.2f}%; top: {py:.2f}%;"

    top_pos_css = _pct_pos_css("top_banner_x_pct", "top_banner_y_pct", 5.56, 8.44)
    kicker_pos_css = _pct_pos_css("kicker_x_pct", "kicker_y_pct", 5.56, 63.44)
    highlight_pos_css = _pct_pos_css("highlight_x_pct", "highlight_y_pct", 5.56, 68.65)
    headline_pos_css = _pct_pos_css("headline_x_pct", "headline_y_pct", 5.56, 73.44)
    quote_pos_css = _pct_pos_css("quote_x_pct", "quote_y_pct", 5.56, 81.15)

    kicker_shadow = theme.get("kicker_shadow") or theme["ring_color"]
    main_len = len((spec.get("main_headline") or "").strip())
    shared_sz = 46 if main_len > 62 else 52
    scrim = _compute_scrim_geometry(spec)
    if scrim["color"] == "white":
        op = scrim["opacity"]
        scrim_bg_css = (
            f"linear-gradient(0deg, rgba(255,255,255,{0.96*op:.3f}) 0%, "
            f"rgba(255,255,255,{0.92*op:.3f}) 24%, rgba(255,255,255,{0.80*op:.3f}) 50%, "
            f"rgba(255,255,255,{0.44*op:.3f}) 74%, rgba(255,255,255,{0.14*op:.3f}) 89%, rgba(255,255,255,0) 100%)"
        )
    else:
        op = scrim["opacity"]
        scrim_bg_css = (
            f"linear-gradient(0deg, rgba(0,0,0,{1.0*op:.3f}) 0%, "
            f"rgba(0,0,0,{1.0*op:.3f}) 24%, rgba(0,0,0,{0.88*op:.3f}) 50%, "
            f"rgba(0,0,0,{0.50*op:.3f}) 74%, rgba(0,0,0,{0.16*op:.3f}) 89%, rgba(0,0,0,0) 100%)"
        )
    scrim_radius_css = "border-radius: 36px;" if (scrim["w_pct"] < 99.0 or scrim["y_pct"] + scrim["h_pct"] < 98.5) else ""
    scrim_display_css = "display: none;" if (scrim["color"] == "none" or scrim["opacity"] <= 0.02) else ""

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @font-face {{
    font-family: 'StudioBlack';
    src: url('{font_black}');
    font-weight: 900;
  }}
  @font-face {{
    font-family: 'StudioExtra';
    src: url('{font_extra}');
    font-weight: 800;
  }}
  @font-face {{
    font-family: 'StudioMed';
    src: url('{font_med}');
    font-weight: 500;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: transparent !important;
    font-family: 'StudioExtra', 'Poppins', 'Montserrat', sans-serif;
    -webkit-font-smoothing: antialiased;
    position: relative;
  }}
  .bottom-scrim {{
    position: absolute;
    left: {scrim['x_pct']:.2f}%;
    top: {scrim['y_pct']:.2f}%;
    width: {scrim['w_pct']:.2f}%;
    height: {scrim['h_pct']:.2f}%;
    z-index: 2;
    {scrim_radius_css}
    {scrim_display_css}
    background: {scrim_bg_css};
  }}
  .watermark {{
    position: absolute;
    {wm_pos_css}
    z-index: 14;
    display: inline-flex;
    align-items: center;
    gap: 12px;
    padding: {"4px 10px" if wm_transparent else "11px 26px"};
    border-radius: 999px;
    background: {wm_bg};
    border: {"none" if wm_transparent else f"2px solid {wm_border}"};
    color: {wm_fg};
    font-family: 'StudioExtra', 'Poppins', sans-serif;
    font-size: 38px;
    font-weight: 800;
    letter-spacing: -0.2px;
    white-space: nowrap;
    box-shadow: {"none" if wm_transparent else "0 10px 26px rgba(0,0,0,0.48)"};
    text-shadow: {"0 2px 10px rgba(0,0,0,0.75)" if wm_transparent else "none"};
  }}
  .wm-logo {{
    height: {"56px" if not watermark else "44px"};
    width: auto;
    max-width: {"240px" if not watermark else "160px"};
    object-fit: contain;
    border-radius: 6px;
    display: block;
  }}
  .top-banner {{
    position: absolute;
    {top_pos_css}
    width: 960px;
    max-width: 960px;
    z-index: 12;
    display: flex;
    justify-content: center;
  }}
  .top-banner-pill {{
    background: {theme['top_banner_bg']};
    color: {theme['top_banner_fg']};
    padding: 10px 22px;
    border-radius: 10px;
    font-size: 30px;
    font-weight: 800;
    text-align: center;
    line-height: 1.25;
    white-space: pre-line;
    box-shadow: 0 8px 24px rgba(0,0,0,0.4);
  }}
  .kicker-pill {{
    position: absolute;
    {kicker_pos_css}
    z-index: 12;
    display: inline-block;
    width: fit-content;
    max-width: 960px;
    background: {theme['kicker_bg']};
    color: {theme['kicker_fg']};
    padding: 6px 18px;
    border-radius: 6px;
    font-family: 'StudioBlack', 'Poppins', 'Montserrat', sans-serif;
    font-size: 54px;
    font-weight: 900;
    line-height: 1.04;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    white-space: pre-line;
    box-shadow: -10px 10px 0px {kicker_shadow}, 0 6px 18px rgba(0,0,0,0.4);
  }}
  .arrow-svg {{
    position: absolute;
    left: {arr_x_pct:.2f}%;
    top: {arr_y_pct:.2f}%;
    width: 210px;
    height: 215px;
    z-index: 13;
    overflow: visible;
    {arr_tx_css}
    filter: drop-shadow(0 4px 10px rgba(0,0,0,0.75));
  }}
  .inset-circle {{
    position: absolute;
    {in_pos_css}
    width: {in_w}px;
    height: {in_h}px;
    z-index: 11;
    border: 6px solid #FFFFFF;
    {in_shape_css}
    overflow: hidden;
    background: {"#FFFFFF" if inset_shape == "octagon" else "#0f172a"};
    box-shadow: 0 14px 32px rgba(0,0,0,0.58);
  }}
  .inset-circle img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    {"clip-path: polygon(24% 0%, 76% 0%, 100% 24%, 100% 76%, 76% 100%, 24% 100%, 0% 76%, 0% 24%);" if inset_shape == "octagon" else ""}
  }}
  .highlight-pill {{
    position: absolute;
    {highlight_pos_css}
    z-index: 12;
    display: inline-block;
    width: fit-content;
    max-width: 960px;
    background: {theme['pill_bg']};
    color: {theme['pill_fg']};
    padding: 8px 18px;
    border-radius: 7px;
    font-family: 'StudioExtra', 'Poppins', sans-serif;
    font-size: {shared_sz}px;
    font-weight: 800;
    line-height: 1.12;
    letter-spacing: -0.3px;
    white-space: pre-line;
    box-shadow: 0 8px 22px rgba(0,0,0,0.4);
  }}
  .main-headline {{
    position: absolute;
    {headline_pos_css}
    width: 960px;
    max-width: 960px;
    z-index: 12;
    color: {theme['headline_fg']};
    font-family: 'StudioExtra', 'Poppins', sans-serif;
    font-size: {shared_sz}px;
    font-weight: 800;
    line-height: 1.15;
    letter-spacing: -0.3px;
    text-wrap: balance;
    white-space: pre-line;
    word-break: break-word;
    text-shadow: 0 3px 12px rgba(0, 0, 0, 0.88);
  }}
  .sub-quote {{
    position: absolute;
    {quote_pos_css}
    width: 960px;
    max-width: 960px;
    z-index: 12;
    color: {theme['quote_fg']};
    font-family: 'StudioMed', 'Poppins', sans-serif;
    font-size: 30px;
    font-style: normal;
    font-weight: 500;
    line-height: 1.25;
    white-space: pre-line;
    word-break: break-word;
    text-shadow: 0 2px 8px rgba(0, 0, 0, 0.85);
  }}
</style>
</head>
<body>
  <div class="bottom-scrim"></div>
  {f'<div class="watermark">{f"<img class=wm-logo src={chr(34)}{wm_logo_uri}{chr(34)} />" if wm_logo_uri else ""}{f"<span>{watermark}</span>" if watermark else ""}</div>' if show_wm else ''}
  {f'<div class="top-banner"><div class="top-banner-pill">{top_banner}</div></div>' if top_banner else ''}

  {f'<div class="kicker-pill">{kicker}</div>' if kicker else ''}
  {f'''<svg class="arrow-svg" viewBox="0 0 210 215" fill="none">{arrow_paths}</svg>''' if (show_inset and arrow_paths) else ''}
  {f'<div class="inset-circle"><img src="{inset_data_uri}" /></div>' if show_inset else ''}
  {f'<div class="highlight-pill">{highlight_txt}</div>' if highlight_txt else ''}
  {f'<div class="main-headline">{main_txt}</div>' if main_txt else ''}
  {f'<div class="sub-quote">{quote_txt}</div>' if quote_txt else ''}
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

    wm_logo_uri = ""
    raw_wm_logo = (spec.get("watermark_logo_url") or "").strip()
    if raw_wm_logo:
        wm_logo_uri = _download_image_as_data_uri(raw_wm_logo)

    overlay_html = _build_overlay_html(spec, inset_uri, wm_logo_uri=wm_logo_uri)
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

    upd(62, "Checking optional AI Voiceover & FFmpeg composition...")

    import asyncio as _asyncio
    voice_mode = (spec.get("voice_mode") or "keep_original").strip().lower()
    ai_vo_path: Optional[Path] = None
    if voice_mode in ("add_ai_replace", "add_ai_mix"):
        spoken_text = (spec.get("voiceover_text") or "").strip()
        if not spoken_text:
            spoken_text = ". ".join(
                p.strip()
                for p in [
                    spec.get("highlight_headline") or "",
                    spec.get("main_headline") or "",
                    spec.get("sub_quote") or "",
                ]
                if p and p.strip()
            )
        if spoken_text:
            upd(64, f"Synthesizing AI Voiceover ({spec.get('voice_name') or 'Puck'})...")
            from tts_engine import generate_voiceover_audio
            vo_file, _vo_dur = await _asyncio.to_thread(
                generate_voiceover_audio,
                spoken_text,
                voice_name=spec.get("voice_name") or "Puck",
                emotion_style=spec.get("emotion_style") or "high-energy viral storytelling",
                filename=f"{stem}_news_vo.mp3",
            )
            if vo_file and Path(vo_file).exists():
                ai_vo_path = Path(vo_file)

    upd(70, "Encoding 1080x1920 High-Quality MP4 with FFmpeg...")

    scrim = _compute_scrim_geometry(spec)
    use_dynamic_blur = scrim["color"] != "none" and scrim["opacity"] > 0.02
    blur_mask: Optional[Path] = None
    fit_mode = (spec.get("fit_mode") or "cover").strip().lower()

    if fit_mode == "blur_fit" or not use_dynamic_blur:
        if fit_mode == "blur_fit":
            vf_chain = (
                "[0:v]split=2[bg][fg];"
                "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4[bgblur];"
                "[fg]scale=1080:1460:force_original_aspect_ratio=decrease[fgfit];"
                "[bgblur][fgfit]overlay=(W-w)/2:80[base];"
                "[base][1:v]overlay=0:0:shortest=1[outv]"
            )
        else:
            vf_chain = (
                "[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,"
                "crop=1080:1920:(iw-1080)/2:min(ih-1920\\,max(0\\,(ih-1920)/4)),"
                "setsar=1[base];"
                "[base][1:v]overlay=0:0:shortest=1[outv]"
            )
        cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(vpath),
            "-loop", "1", "-i", str(overlay_png),
        ]
        vo_input_idx = 2
    else:
        from PIL import Image as _PilImg
        import numpy as _np
        ix, iy, iw, ih = scrim["ix"], scrim["iy"], scrim["iw"], scrim["ih"]
        blur_mask = TEMP_DIR / f"{stem}_blur_mask.png"
        ramp_top_px = max(60.0, ih * 0.48)
        y_ramp = _np.clip(_np.arange(ih, dtype=_np.float32)[:, None] / ramp_top_px, 0.0, 1.0)
        if iw < 1070:
            edge_x = max(24.0, iw * 0.08)
            xs = _np.arange(iw, dtype=_np.float32)[None, :]
            x_ramp = _np.minimum(xs / edge_x, (iw - 1.0 - xs) / edge_x)
            x_ramp = _np.clip(x_ramp, 0.0, 1.0)
            mask_f = y_ramp * x_ramp
        else:
            mask_f = _np.repeat(y_ramp, iw, axis=1)
        mask_arr = _np.clip(mask_f * scrim["opacity"] * 255.0, 0.0, 255.0).astype(_np.uint8)
        _PilImg.fromarray(mask_arr).save(blur_mask)

        sw = max(64, (iw // 3) & ~1)
        sh = max(64, (ih // 3) & ~1)
        vf_chain = (
            "[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,"
            "crop=1080:1920:(iw-1080)/2:min(ih-1920\\,max(0\\,(ih-1920)/4)),"
            "setsar=1,split=2[base][braw];"
            f"[braw]crop={iw}:{ih}:{ix}:{iy},scale={sw}:{sh}:flags=bilinear,boxblur=4:1,scale={iw}:{ih}:flags=bilinear,format=yuva420p[bblur];"
            "[2:v]format=gray[amask];"
            "[bblur][amask]alphamerge[bsoft];"
            f"[base][bsoft]overlay={ix}:{iy}[softbg];"
            "[softbg][1:v]overlay=0:0:shortest=1[outv]"
        )
        cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(vpath),
            "-loop", "1", "-i", str(overlay_png),
            "-loop", "1", "-i", str(blur_mask),
        ]
        vo_input_idx = 3

    if ai_vo_path and ai_vo_path.exists():
        cmd.extend(["-i", str(ai_vo_path)])
        if voice_mode == "add_ai_mix" and video_info.get("has_audio"):
            filter_complex = (
                f"{vf_chain};"
                f"[0:a]volume=0.22[origa];"
                f"[{vo_input_idx}:a]volume=1.15[voa];"
                f"[origa][voa]amix=inputs=2:duration=first:dropout_transition=2[outa]"
            )
            cmd.extend(["-filter_complex", filter_complex, "-map", "[outv]", "-map", "[outa]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
        else:
            cmd.extend(["-filter_complex", vf_chain, "-map", "[outv]", "-map", f"{vo_input_idx}:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
    else:
        cmd.extend(["-filter_complex", vf_chain, "-map", "[outv]"])
        if video_info.get("has_audio"):
            if video_info.get("audio_codec") in ("aac", "mp3"):
                cmd.extend(["-map", "0:a:0", "-c:a", "copy"])
            else:
                cmd.extend(["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
        else:
            cmd.extend(["-an"])
    cmd.extend([
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-maxrate", "6500k", "-bufsize", "12000k",
        "-r", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-shortest", str(final_mp4),
    ])

    try:
        proc = await _asyncio.to_thread(
            subprocess.run,
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
            **get_silent_subprocess_kwargs(),
        )
    finally:
        for tmp_p in (overlay_png, blur_mask, ai_vo_path):
            try:
                if tmp_p and tmp_p.exists():
                    tmp_p.unlink()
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
