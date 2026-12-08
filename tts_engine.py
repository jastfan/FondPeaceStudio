import os
import sys
import json
import base64
import time
import re
import threading
import requests
import subprocess
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Tuple, Dict, Optional
from mutagen.mp3 import MP3
import edge_tts
import imageio_ffmpeg

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from config import (
    TEMP_DIR, 
    FFMPEG_PATH, 
    GEMINI_KEYS, 
    DEFAULT_DEEPMIND_VOICE, 
    FALLBACK_EDGE_VOICE,
    get_silent_subprocess_kwargs
)

# Locked to the single verified natural Google DeepMind TTS model:
# - gemini-3.1/3.8 models drift/act weirdly on 20s+ scripts
# - gemini-2.5-pro-preview-tts has 0 free-tier quota and differs in timbre
TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
]

# Thread-safe per-key quota/cooldown tracker so exhausted keys are skipped cleanly
_POOL_LOCK = threading.Lock()
_KEY_COOLDOWN_UNTIL: Dict[str, float] = {}
_KEY_COOLDOWN_REASON: Dict[str, str] = {}
_INVALID_KEYS = set()
_RR_CURSOR = 0
_LAST_SUCCESSFUL_KEY_LABEL = 1


def get_tts_pool_status() -> dict:
    """
    Returns live in-memory health and quota status for the Gemini key pool.
    Does NOT ping the external API on every render, keeping video production instant.
    """
    global _LAST_SUCCESSFUL_KEY_LABEL
    now = time.time()
    total_keys = len(GEMINI_KEYS)
    if total_keys == 0:
        return {
            "online": False,
            "total_keys": 0,
            "ready_count": 0,
            "active_key": 0,
            "all_exhausted": True,
            "summary": "No Gemini API Keys Loaded",
            "tooltip": "Configure Gemini API keys in config.py / capcut config"
        }

    with _POOL_LOCK:
        ready_indices = []
        exhausted_indices = []
        cooldown_info = []

        for idx, key in enumerate(GEMINI_KEYS, start=1):
            if key in _INVALID_KEYS:
                cooldown_info.append(f"Key #{idx}: Auth/Invalid")
                continue
            cd_until = _KEY_COOLDOWN_UNTIL.get(key, 0.0)
            if cd_until <= now:
                ready_indices.append(idx)
            else:
                rem = cd_until - now
                reason = _KEY_COOLDOWN_REASON.get(key, "quota")
                exhausted_indices.append(idx)
                if reason == "rpd":
                    cooldown_info.append(f"Key #{idx}: Daily quota full")
                else:
                    cooldown_info.append(f"Key #{idx}: Cooldown {rem:.0f}s ({reason.upper()})")

    active_idx = _LAST_SUCCESSFUL_KEY_LABEL
    if active_idx not in ready_indices and ready_indices:
        active_idx = ready_indices[0]

    ready_count = len(ready_indices)
    if ready_count > 0:
        summary = f"🎙️ DeepMind Puck · Key #{active_idx} Active ({ready_count}/{total_keys} Ready)"
        tooltip = f"Active: Key #{active_idx} | Ready keys: {ready_indices} of {total_keys}"
        if cooldown_info:
            tooltip += " | " + "; ".join(cooldown_info)
        all_exhausted = False
    else:
        summary = "⏳ DeepMind Quota Cooldown"
        tooltip = "; ".join(cooldown_info) or "All Gemini keys currently in cooldown"
        all_exhausted = True

    return {
        "online": True,
        "total_keys": total_keys,
        "ready_count": ready_count,
        "ready_indices": ready_indices,
        "active_key": active_idx,
        "all_exhausted": all_exhausted,
        "summary": summary,
        "tooltip": tooltip
    }

# Spoken-only phonetic dictionary ONLY for terms that DeepMind/Edge TTS mispronounces or slurs
SPOKEN_PHONETIC_REPLACEMENTS = {
    "spido": "Spydoh",
    "fondpeace": "Fond Peace",
    "falconspido": "Falcon Spydoh",
    "saas": "Sass",
    "openmotion": "Open Motion",
    "fastapi": "Fast A P I",
    "openwebui": "Open Web U I",
    "openai": "Open A I",
    "graphql": "Graph Q L",
    "postgresql": "Post gres Q L",
    "mysql": "My S Q L",
    "sqlite": "S Q Lite",
    "macos": "Mac O S",
    "ios": "I O S",
    "oauth": "Oh Auth",
    "nginx": "Engine X",
    "pypi": "Pie P I",
    "kubectl": "Kube C T L",
    "readme": "Read me",
    "tailwindcss": "Tailwind C S S",
    "nextjs": "Next J S",
    "nodejs": "Node J S",
    "reactjs": "React J S",
    "vuejs": "Vue J S",
}

# Tech & dev acronyms that TTS reads unreliably as fake words instead of crisp letters
SPOKEN_ACRONYM_MAP = {
    "API": "A P I",
    "APIS": "A P I s",
    "CLI": "C L I",
    "GUI": "G U I",
    "MCP": "M C P",
    "SDK": "S D K",
    "SDKS": "S D K s",
    "LLM": "L L M",
    "LLMS": "L L M s",
    "UI": "U I",
    "UX": "U X",
    "BYOA": "B Y O A",
    "BYOK": "B Y O K",
    "HTML": "H T M L",
    "CSS": "C S S",
    "SQL": "S Q L",
    "CSV": "C S V",
    "URL": "U R L",
    "URLS": "U R L s",
    "HTTP": "H T T P",
    "HTTPS": "H T T P S",
    "SSH": "S S H",
    "SSL": "S S L",
    "DNS": "D N S",
    "CDN": "C D N",
    "DOM": "D O M",
    "ORM": "O R M",
    "JWT": "J W T",
    "SSE": "S S E",
    "RPC": "R P C",
    "GRPC": "G R P C",
    "ASGI": "A S G I",
    "WSGI": "W S G I",
    "IDE": "I D E",
    "CPU": "C P U",
    "CPUS": "C P U s",
    "GPU": "G P U",
    "GPUS": "G P U s",
    "NPU": "N P U",
    "VRAM": "V RAM",
    "NPM": "N P M",
    "NPX": "N P X",
    "PDF": "P D F",
    "PNG": "P N G",
    "SVG": "S V G",
    "MP4": "M P 4",
    "PWA": "P W A",
    "SEO": "S E O",
    "TTS": "T T S",
    "B2B": "B 2 B",
    "B2C": "B 2 C",
    "CI": "C I",
    "CD": "C D",
    "FPS": "F P S",
    "AAC": "A A C",
    "YAML": "Yaml",
    "JSON": "Jason",
}

# Well-known compound brands TTS already pronounces accurately (do not split into two awkward words)
_PRESERVE_COMPOUNDS = {
    "github", "youtube", "instagram", "tiktok", "facebook", "threads",
    "typescript", "javascript", "pytorch", "tensorflow", "huggingface",
    "deepseek", "chatgpt", "langchain", "langgraph", "playwright",
    "deepmind", "powershell", "whatsapp", "linkedin", "tailwindcss",
    "anthropic", "cloudflare", "vercel", "supabase", "cloudflare",
}


def _split_camel_token(tok: str) -> str:
    """Splits unknown CamelCase/PascalCase compounds (e.g. AutoCoder -> Auto Coder) for clearer TTS."""
    if not tok or tok.lower() in _PRESERVE_COMPOUNDS or tok.lower() in SPOKEN_PHONETIC_REPLACEMENTS:
        return tok
    parts = re.sub(r'([a-z])([A-Z])', r'\1 \2', tok)
    return re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', parts)


def _pronounce_brand_host(host: str) -> str:
    """Normalizes hyphenated/compound/CamelCase brand hosts for crisp DeepMind TTS speech."""
    clean_host = re.sub(r'[-_]+', ' ', (host or '').strip())
    words = []
    for raw_w in clean_host.split():
        low = raw_w.lower()
        if low in SPOKEN_PHONETIC_REPLACEMENTS:
            words.append(SPOKEN_PHONETIC_REPLACEMENTS[low])
            continue
        split_w = _split_camel_token(raw_w)
        sub_out = []
        for sub in split_w.split():
            sl = sub.lower()
            if sl in SPOKEN_PHONETIC_REPLACEMENTS:
                sub_out.append(SPOKEN_PHONETIC_REPLACEMENTS[sl])
            else:
                # Handle embedded suffixes like myfalconspido -> my Falcon Spydoh
                patched = re.sub(r'falconspido', 'Falcon Spydoh', sub, flags=re.IGNORECASE)
                patched = re.sub(r'fondpeace', 'Fond Peace', patched, flags=re.IGNORECASE)
                patched = re.sub(r'spido', 'Spydoh', patched, flags=re.IGNORECASE)
                sub_out.append(patched)
        words.append(" ".join(sub_out))
    return re.sub(r'\s{2,}', ' ', " ".join(words)).strip()


def prepare_tts_spoken_text(text: str) -> str:
    """
    Preprocesses text ONLY for TTS speech synthesis so DeepMind / Edge voices articulate
    brand domains, technical acronyms, versions, file types, and symbols crisply without
    slurring. On-screen captions still use the authoritative unmodified script tokens.
    """
    if not text:
        return ""
    s = text.strip()
    # Strip markdown/protocol noise so TTS never reads asterisks or 'h-t-t-p-s'
    s = re.sub(r'https?://(?:www\.)?', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\bwww\.', '', s, flags=re.IGNORECASE)
    s = re.sub(r'(?<!\w)@([a-zA-Z0-9_.-]+)', lambda m: _pronounce_brand_host(m.group(1)), s)
    s = re.sub(r'[*_`#]+', '', s)

    # Pronounce common code/file/framework phrases cleanly
    s = re.sub(r'\bC\+\+', 'C plus plus', s)
    s = re.sub(r'\bC#', 'C sharp', s)
    s = re.sub(r'\bF#', 'F sharp', s)
    s = re.sub(r'(?<!\w)\.NET\b', 'dot net', s, flags=re.IGNORECASE)
    s = re.sub(r'\bREADME\.md\b', 'Read me', s, flags=re.IGNORECASE)
    s = re.sub(r'\b(Next|Node|React|Vue|Three|Nuxt)\.js\b', lambda m: f"{m.group(1)} J S", s, flags=re.IGNORECASE)

    # Handle general domains & file extensions (preserve crisp consonant before 'dot' using a gentle pause)
    _file_or_tech_tlds = {
        "ai": "A I", "io": "I O", "ui": "U I", "ml": "M L",
        "py": "P Y", "js": "J S", "ts": "T S", "md": "M D",
        "sh": "S H", "rs": "R S", "tv": "T V", "fm": "F M",
        "in": "I N", "json": "Jason", "yaml": "Yaml", "yml": "Yaml",
    }

    def _expand_domain(m):
        host = _pronounce_brand_host(m.group(1))
        tld = m.group(2).lower()
        tld_spoken = _file_or_tech_tlds.get(tld, tld)
        return f"{host} dot {tld_spoken}"

    s = re.sub(
        r'\b([a-zA-Z0-9_-]+)\.(com|org|net|io|ai|dev|app|xyz|co|in|tech|ui|ml|js|py|ts|md|sh|rs|tv|fm|json|yaml|yml)\b(?:/[^\s,.;!?]*)?',
        _expand_domain,
        s,
        flags=re.IGNORECASE,
    )

    # Normalize explicit spoken 'dot com' spacing cleanly
    s = re.sub(r'\s+dot\s+(com|org|net|io|ai|dev|app|tech|co|in)\b', r' dot \1', s, flags=re.IGNORECASE)
    s = re.sub(r',\s*,', ',', s)

    # Expand technical abbreviations/metrics naturally
    s = re.sub(r'\bUI/UX\b', 'U I and U X', s, flags=re.IGNORECASE)
    s = re.sub(r'\bCI/CD\b', 'C I C D', s, flags=re.IGNORECASE)
    s = re.sub(r'\b24/7\b', '24 7', s)
    s = re.sub(r'\s*&\s*', ' and ', s)
    s = re.sub(r'\bv(\d+\.\d+(?:\.\d+)*)\b', lambda m: f"version {m.group(1).replace('.', ' point ')}", s, flags=re.IGNORECASE)
    s = re.sub(r'\b(\d+(?:\.\d+)?)[kK]\+?(?!\s*(?:video|display|screen|resolution|uhd|hdr|monitor|tv)\b)', r'\1 thousand', s)
    s = re.sub(r'\b(\d+(?:\.\d+)?)[mM]\+?', r'\1 million', s)
    s = re.sub(r'\b(\d+)x\b', r'\1 times', s, flags=re.IGNORECASE)

    # Apply word-by-word CamelCase splitting + phonetic map + uppercase acronym spacing
    def _transform_word(m):
        word = m.group(0)
        low = word.lower()
        if low in SPOKEN_PHONETIC_REPLACEMENTS:
            return SPOKEN_PHONETIC_REPLACEMENTS[low]
        upper = word.upper()
        if upper in SPOKEN_ACRONYM_MAP and (word.isupper() or word in ("SaaS", "macOS", "iOS")):
            return SPOKEN_ACRONYM_MAP[upper]
        if any(c.islower() for c in word) and any(c.isupper() for c in word[1:]):
            split_camel = _split_camel_token(word)
            mapped_parts = []
            for p in split_camel.split():
                pl = p.lower()
                pu = p.upper()
                if pl in SPOKEN_PHONETIC_REPLACEMENTS:
                    mapped_parts.append(SPOKEN_PHONETIC_REPLACEMENTS[pl])
                elif pu in SPOKEN_ACRONYM_MAP and p.isupper():
                    mapped_parts.append(SPOKEN_ACRONYM_MAP[pu])
                else:
                    mapped_parts.append(p)
            return " ".join(mapped_parts)
        return word

    s = re.sub(r'\b[A-Za-z][A-Za-z0-9]{1,}\b', _transform_word, s)

    # Clean repeated spaces while preserving paragraph breaks
    s = re.sub(r'[ \t]{2,}', ' ', s)
    s = re.sub(r' +([,.;!?])', r'\1', s)
    return s.strip()

def split_text_into_chunks(text: str, max_words: int = 120) -> List[str]:
    """
    Splits text into optimal narrative chunks (~80-120 words) at natural sentence and paragraph boundaries.
    Prevents API duration limits and allows lossless part-by-part saving with multi-key failover.
    """
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    chunks = []
    current_chunk = []
    current_count = 0

    for p in paragraphs:
        words = p.split()
        if len(words) > max_words:
            sentences = re.split(r'([।\.!\?]+[\s\n]*)', p)
            temp_sent = ""
            for s in sentences:
                temp_sent += s
                if len(temp_sent.split()) >= max_words:
                    if current_chunk:
                        chunks.append(" ".join(current_chunk))
                        current_chunk = []
                        current_count = 0
                    chunks.append(temp_sent.strip())
                    temp_sent = ""
            if temp_sent.strip():
                if current_count + len(temp_sent.split()) <= max_words:
                    current_chunk.append(temp_sent.strip())
                    current_count += len(temp_sent.split())
                else:
                    if current_chunk:
                        chunks.append(" ".join(current_chunk))
                    current_chunk = [temp_sent.strip()]
                    current_count = len(temp_sent.split())
        else:
            if current_count + len(words) <= max_words:
                current_chunk.append(p)
                current_count += len(words)
            else:
                if current_chunk:
                    chunks.append(" ".join(current_chunk))
                current_chunk = [p]
                current_count = len(words)

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    cleaned = [c.strip() for c in chunks if c.strip()]
    if len(cleaned) > 1 and len(cleaned[-1].split()) < 20:
        if len(cleaned[-2].split()) + len(cleaned[-1].split()) <= max_words + 30:
            cleaned[-2] = f"{cleaned[-2]} {cleaned[-1]}".strip()
            cleaned.pop()

    return cleaned or [text]

def merge_audio_chunks(file_list: List[str], output_path: str) -> str:
    """Merges multiple MP3 audio chunks into one single continuous 320kbps MP3 file seamlessly via FFmpeg."""
    if len(file_list) == 1:
        import shutil
        shutil.copyfile(file_list[0], output_path)
        return output_path

    concat_txt = output_path + ".concat.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for fp in file_list:
            f.write(f"file '{os.path.abspath(fp).replace(os.sep, '/')}'\n")

    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_txt,
        "-c:a", "libmp3lame",
        "-b:a", "320k",
        output_path
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
    finally:
        if os.path.exists(concat_txt):
            os.remove(concat_txt)

    return output_path

_TTS_TONE_PRESETS = (
    (("calm", "doc", "edu", "explain", "steady"), "in a calm, clear, well-paced conversational narrator voice"),
    (("dramatic", "intense", "urgent", "serious", "deep"), "in a crisp, focused, confident creator voice with steady natural emphasis"),
    (("hype", "high", "excit", "energy", "viral", "fast"), "in a warm, upbeat, natural conversational creator voice"),
)


def _build_grounded_tts_prompt(text: str, emotion_style: str) -> str:
    """Builds a grounded narrator prompt so Gemini TTS stays steady without over-acting."""
    raw = (emotion_style or "").lower()
    tone = next(
        (desc for keys, desc in _TTS_TONE_PRESETS if any(k in raw for k in keys)),
        "in a clear, steady, natural conversational American English voice",
    )
    return (
        f"Read aloud {tone}. Keep steady pacing and natural pronunciation without theatrical acting, "
        f"artificial breathing, forced whispers, or exaggerated pitch drops:\n\n{text}"
    )


def _parse_gemini_429(res: requests.Response) -> Tuple[str, float]:
    """
    Classifies a Gemini HTTP 429 response into ('rpm'|'rpd'|'disabled', cooldown_seconds).
    Reads Google's RetryInfo.retryDelay and QuotaFailure violations so we wait cleanly on
    per-minute rate limits while skipping daily-exhausted keys immediately.
    """
    retry_sec = 0.0
    reason = "rpm"
    try:
        err = res.json().get("error", {})
        msg = str(err.get("message", ""))
        details = err.get("details", []) or []
        is_daily = False
        is_zero_limit = ("limit: 0" in msg)

        for d in details:
            dtype = str(d.get("@type", ""))
            if "RetryInfo" in dtype:
                raw_delay = str(d.get("retryDelay", "")).strip()
                m = re.search(r"([\d.]+)\s*s", raw_delay)
                if m:
                    retry_sec = float(m.group(1))
            elif "QuotaFailure" in dtype:
                for v in d.get("violations", []) or []:
                    qid = str(v.get("quotaId", ""))
                    desc = str(v.get("description", ""))
                    if "PerDay" in qid or "per day" in desc.lower():
                        is_daily = True

        if not retry_sec:
            m = re.search(r"retry in ([\d.]+)\s*s", msg, flags=re.IGNORECASE)
            if m:
                retry_sec = float(m.group(1))

        if is_daily or retry_sec > 65.0:
            reason = "rpd"
            cooldown = min(max(retry_sec or 900.0, 65.0), 1800.0)
        elif is_zero_limit:
            reason = "disabled"
            cooldown = 1800.0
        else:
            reason = "rpm"
            cooldown = min(max(retry_sec or 12.0, 6.0), 65.0)
        return reason, cooldown
    except Exception:
        return "rpm", 15.0


def _validate_audio_file(audio_path: str, min_duration: float = 0.8) -> float:
    """Verifies generated MP3 is non-empty, valid, and has realistic audio duration."""
    if not os.path.exists(audio_path) or os.path.getsize(audio_path) < 4096:
        raise ValueError(f"Generated audio file is missing or too small: {audio_path}")
    dur = float(MP3(audio_path).info.length)
    if dur < min_duration:
        raise ValueError(f"Generated audio duration too short ({dur:.2f}s): {audio_path}")
    return dur


def _run_async_safely(coro) -> None:
    """Runs an async coroutine even if called from inside an already-running event loop."""
    try:
        asyncio.get_running_loop()
        in_running_loop = True
    except RuntimeError:
        in_running_loop = False

    if not in_running_loop:
        asyncio.run(coro)
        return

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, coro).result()


def _get_key_label(active_key: str, all_keys: List[str]) -> int:
    try:
        return GEMINI_KEYS.index(active_key) + 1
    except ValueError:
        try:
            return all_keys.index(active_key) + 1
        except ValueError:
            return 0


def synthesize_deepmind_audio(
    keys: List[str],
    voice_name: str,
    text: str,
    output_path: str,
    emotion_style: str = "engaging storytelling"
) -> str:
    """
    Synthesizes speech using Google DeepMind native TTS (gemini-2.5-flash-preview-tts only).
    Features round-robin load sharing, smart RPM vs RPD quota cooldowns, and HTTP 400
    transcript-prompt recovery so quota spikes never switch to weird/drifting models.
    """
    global _RR_CURSOR, _LAST_SUCCESSFUL_KEY_LABEL
    candidate_keys = [k for k in (keys or []) if k]
    if not candidate_keys:
        raise ValueError("Google Gemini API Key is required for Google DeepMind Voice synthesis.")

    headers = {"Content-Type": "application/json"}
    # [PRO_MOTION_HOOK] Natural Indian Hinglish pronunciation guidance when requested
    is_hinglish = "hinglish" in (emotion_style or "").lower()
    lang_directive = "natural Indian Hinglish (conversational Hindi words in Roman script mixed with English)" if is_hinglish else "English"
    prompt_variants = [
        f"Speak with natural human inflection, realistic micro-pauses, and {emotion_style} in {lang_directive}: {text}",
        f"Say the following transcript verbatim in {lang_directive}:\n\n{text}",
        f"Read aloud:\n{text}",
    ]

    last_error = "Unknown error"
    max_wait_cycles = 2
    waits_used = 0

    while True:
        now = time.time()
        with _POOL_LOCK:
            eligible = [k for k in candidate_keys if k not in _INVALID_KEYS]
            if not eligible:
                break

            start_off = _RR_CURSOR % len(eligible)
            rotated = eligible[start_off:] + eligible[:start_off]
            ready_keys = [k for k in rotated if _KEY_COOLDOWN_UNTIL.get(k, 0.0) <= now]

            if not ready_keys:
                soonest_key = min(eligible, key=lambda k: _KEY_COOLDOWN_UNTIL.get(k, 0.0))
                wait_sec = max(0.5, _KEY_COOLDOWN_UNTIL.get(soonest_key, now) - now)
            else:
                wait_sec = 0.0

        if not ready_keys:
            if waits_used < max_wait_cycles and wait_sec <= 65.0:
                waits_used += 1
                sleep_for = min(wait_sec + 0.5, 65.5)
                print(f"[DeepMind TTS] ⏳ All keys in short RPM cooldown — waiting {sleep_for:.1f}s to preserve real DeepMind voice...")
                time.sleep(sleep_for)
                continue
            last_error = f"All {len(eligible)} Gemini keys in cooldown (next ready in {wait_sec:.0f}s)"
            break

        for model_name in TTS_MODELS:
            for active_key in ready_keys:
                key_idx = _get_key_label(active_key, candidate_keys)
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={active_key}"
                prompt_idx = 0
                for attempt in range(3):
                    payload = {
                        "contents": [{"parts": [{"text": prompt_variants[min(prompt_idx, len(prompt_variants) - 1)]}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {
                                    "prebuiltVoiceConfig": {
                                        "voiceName": voice_name or "Puck"
                                    }
                                }
                            }
                        }
                    }
                    try:
                        res = requests.post(url, headers=headers, json=payload, timeout=45)
                        if res.status_code == 200:
                            data = res.json()
                            candidates = data.get("candidates", [])
                            if not candidates or "content" not in candidates[0]:
                                raise ValueError("No audio content returned from Google DeepMind Voice API.")

                            parts = candidates[0]["content"].get("parts", [])
                            audio_parts = [
                                p for p in parts
                                if isinstance(p, dict) and p.get("inlineData", {}).get("data")
                            ]
                            if not audio_parts:
                                raise ValueError("Audio inlineData missing in Google Voice response.")

                            audio_inline = audio_parts[0]["inlineData"]
                            audio_b64 = audio_inline.get("data", "")
                            mime_type = str(audio_inline.get("mimeType", ""))
                            rate_m = re.search(r"rate=(\d+)", mime_type)
                            pcm_rate = rate_m.group(1) if rate_m else "24000"
                            raw_pcm = base64.b64decode(audio_b64)
                            if len(raw_pcm) < 2048:
                                raise ValueError(f"PCM payload too small ({len(raw_pcm)} bytes)")

                            temp_pcm = output_path + f"_{attempt}.pcm"
                            with open(temp_pcm, "wb") as f:
                                f.write(raw_pcm)

                            conv_cmd = [
                                FFMPEG_PATH, "-y",
                                "-f", "s16le",
                                "-ar", pcm_rate,
                                "-ac", "1",
                                "-i", temp_pcm,
                                "-c:a", "libmp3lame",
                                "-b:a", "320k",
                                output_path
                            ]
                            try:
                                subprocess.run(conv_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
                            finally:
                                if os.path.exists(temp_pcm):
                                    os.remove(temp_pcm)

                            _validate_audio_file(output_path)
                            with _POOL_LOCK:
                                _KEY_COOLDOWN_UNTIL.pop(active_key, None)
                                _KEY_COOLDOWN_REASON.pop(active_key, None)
                                _LAST_SUCCESSFUL_KEY_LABEL = key_idx
                                _RR_CURSOR = (_RR_CURSOR + 1) % max(1, len(candidate_keys))

                            print(f"[DeepMind TTS] Synthesized via {model_name} (Voice: {voice_name or 'Puck'}, Key #{key_idx})")
                            return output_path

                        elif res.status_code == 429:
                            reason, cooldown_sec = _parse_gemini_429(res)
                            with _POOL_LOCK:
                                _KEY_COOLDOWN_UNTIL[active_key] = time.time() + cooldown_sec
                                _KEY_COOLDOWN_REASON[active_key] = reason
                            last_error = f"Rate limit (429/{reason}, {cooldown_sec:.0f}s) on {model_name} (Key #{key_idx})"
                            print(f"[DeepMind TTS] {reason.upper()} limit on {model_name} (Key #{key_idx}, cooldown {cooldown_sec:.0f}s)... Failing over to next key...")
                            break

                        elif res.status_code == 400:
                            last_error = f"HTTP 400: {res.text[:150]}"
                            if prompt_idx + 1 < len(prompt_variants):
                                prompt_idx += 1
                                print(f"[DeepMind TTS] Prompt rejected on Key #{key_idx} (HTTP 400); retrying with strict transcript prompt...")
                                continue
                            break

                        elif res.status_code in [401, 403]:
                            last_error = f"Authentication Error ({res.status_code}) on Key #{key_idx}"
                            with _POOL_LOCK:
                                _INVALID_KEYS.add(active_key)
                            break

                        elif res.status_code in [500, 502, 503, 504]:
                            last_error = f"HTTP {res.status_code} on Key #{key_idx}"
                            time.sleep(1.0)
                            continue

                        else:
                            last_error = f"HTTP {res.status_code}: {res.text[:150]}"
                            time.sleep(0.8)
                    except Exception as e:
                        last_error = str(e)
                        time.sleep(0.8)

    raise RuntimeError(f"Google DeepMind Voice Synthesis Error: {last_error}")


async def synthesize_edge_tts_fallback(text: str, voice: str, output_path: str):
    last_err: Optional[Exception] = None
    for attempt in range(3):
        raw_mp3 = f"{output_path}.{attempt}.edge_raw.mp3"
        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(raw_mp3)
            conv_cmd = [
                FFMPEG_PATH, "-y",
                "-i", raw_mp3,
                "-af", "highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=8",
                "-c:a", "libmp3lame",
                "-b:a", "320k",
                output_path,
            ]
            subprocess.run(conv_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
            _validate_audio_file(output_path)
            return
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                await asyncio.sleep(1.0 * (attempt + 1))
        finally:
            if os.path.exists(raw_mp3):
                try:
                    os.remove(raw_mp3)
                except OSError:
                    pass
    raise RuntimeError(f"Edge-TTS Fallback Error: {last_err}")


def generate_voiceover_audio(
    text: str, 
    voice_name: str = DEFAULT_DEEPMIND_VOICE, 
    emotion_style: str = "high-energy viral storytelling",
    filename: str = "voiceover.mp3"
) -> Tuple[str, float]:
    """
    Robust multi-tier voiceover generator with single-shot priority, smart multi-key failover,
    consistent multi-chunk assembly, and async-safe Tier 2 fallback.
    Returns: (output_path, duration_seconds)
    """
    clean_text = prepare_tts_spoken_text(text)
    output_path = str(TEMP_DIR / filename)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    word_count = len(clean_text.split())

    # 1. Tier 1: Google DeepMind Native Studio Voice (locked to gemini-2.5-flash-preview-tts)
    if GEMINI_KEYS:
        try:
            print(f"[TTS] Synthesizing with Google DeepMind Native Studio Voice ({voice_name}, {emotion_style})...")

            # Keep up to ~90s reel scripts in 1 single DeepMind TTS request (saves quota & guarantees 1 consistent voice)
            chunks = split_text_into_chunks(clean_text, max_words=240)

            if len(chunks) == 1:
                synthesize_deepmind_audio(
                    keys=GEMINI_KEYS,
                    voice_name=voice_name,
                    text=chunks[0],
                    output_path=output_path,
                    emotion_style=emotion_style
                )
            else:
                print(f"[TTS] Processing {len(chunks)} chunks on consistent DeepMind voice ({word_count} words)...")
                part_files = []
                base_name, ext = os.path.splitext(output_path)
                try:
                    for idx, chunk in enumerate(chunks):
                        part_file = f"{base_name}_part_{idx+1}{ext}"
                        print(f"[TTS] Synthesizing Part {idx+1}/{len(chunks)}...")
                        synthesize_deepmind_audio(
                            keys=GEMINI_KEYS,
                            voice_name=voice_name,
                            text=chunk,
                            output_path=part_file,
                            emotion_style=emotion_style
                        )
                        part_files.append(part_file)
                        if idx < len(chunks) - 1:
                            time.sleep(0.8)

                    merge_audio_chunks(part_files, output_path)
                finally:
                    for pf in part_files:
                        try:
                            if os.path.exists(pf):
                                os.remove(pf)
                        except OSError:
                            pass

            dur = _validate_audio_file(output_path)
            print(f"✅ DeepMind Studio voice synthesized successfully! Duration: {dur:.2f}s")
            return output_path, dur

        except Exception as e:
            print(f"[Warning] DeepMind TTS pool error: {e}. Switching to Tier 2 Neural Fallback ({FALLBACK_EDGE_VOICE})...")

    # 2. Tier 2: Async-safe Edge-TTS Fallback (never crashes inside running event loops)
    print(f"[TTS] Using Tier 2 Neural Voice ({FALLBACK_EDGE_VOICE})...")
    _run_async_safely(synthesize_edge_tts_fallback(clean_text, FALLBACK_EDGE_VOICE, output_path))
    dur = _validate_audio_file(output_path)
    print(f"✅ Neural voice synthesized successfully! Duration: {dur:.2f}s")
    return output_path, dur

if __name__ == "__main__":
    sample = "Your AI agent is blind without internet access. Give it full vision with this breakout repo."
    f, d = generate_voiceover_audio(sample, voice_name="Puck", filename="test_deepmind.mp3")
    print(f"Result: {f} ({d:.2f}s)")
