"""
Pro Motion Caption & Audio Envelope Tools:
1. Sentence-aware Hormozi caption alignment: respects `.`, `!`, `?`, `;` boundaries
   so chunks never bleed across two sentences (e.g., eliminates "CHUKE HAIN SMALL").
2. 30fps normalized speech-energy envelope extractor for deterministic animated
   character lip-sync and energetic reaction bounces.
"""

import html
import re
import subprocess
from typing import Any, Dict, List

import numpy as np

from caption_aligner import (
    _OUTER_STRIP_CHARS,
    _extract_whisper_words,
    align_script_to_whisper,
)
from config import FFMPEG_PATH, get_silent_subprocess_kwargs

_SENTENCE_END_RE = re.compile(r"[.!?;\n]+$")


def extract_sentence_aware_tokens(script_text: str) -> List[Dict[str, Any]]:
    """
    Tokenizes spoken script while preserving sentence boundary flags (`end_sentence`).
    Safely ignores internal dots in domains (falconspido.com) and numbers (2.4, v2.5).
    """
    if not script_text or not script_text.strip():
        return [{"word": "TRENDING", "end_sentence": False}, {"word": "PROJECT", "end_sentence": True}]

    tokens: List[Dict[str, Any]] = []
    # Preserve explicit punctuation cues without splitting domain dots
    for raw in script_text.strip().split():
        has_punct_end = False
        # Trailing punctuation excluding closing quotes/parens
        trimmed_quotes = raw.rstrip('"\'”’)]}')
        if trimmed_quotes.endswith((".", "!", "?", ";", "।")):
            # Check that a trailing dot isn't an abbreviation or initialism followed by letter
            # Domains/versions like falconspido.com or v2.4 don't end with '.'
            has_punct_end = True

        w = raw.strip(_OUTER_STRIP_CHARS)
        while w.endswith("."):
            w = w[:-1]
            has_punct_end = True
        w = w.strip(_OUTER_STRIP_CHARS)
        if not w or not re.search(r"[A-Za-z0-9]", w):
            if tokens and has_punct_end:
                tokens[-1]["end_sentence"] = True
            continue

        tokens.append({
            "word": w.upper(),
            "end_sentence": has_punct_end,
        })

    if tokens:
        tokens[-1]["end_sentence"] = True
    return tokens or [{"word": "TRENDING", "end_sentence": True}]


def build_sentence_aware_captions(
    audio_file: str,
    script_text: str,
    whisper_model: Any,
    audio_duration: float,
    script_lang: str = "english",
) -> List[Dict[str, Any]]:
    """
    Aligns spoken audio onto original script tokens and groups into 2-to-3 word
    kinetic caption cards that ALWAYS break cleanly at sentence endings.
    """
    tok_meta = extract_sentence_aware_tokens(script_text)
    script_words = [t["word"] for t in tok_meta]

    whisper_tokens: List[Dict[str, Any]] = []
    if whisper_model is not None:
        try:
            # For Hinglish, omitting fixed language="en" lets Whisper catch Hindi phonetics accurately too
            transcribe_kwargs: Dict[str, Any] = {
                "word_timestamps": True,
                "condition_on_previous_text": False,
            }
            if (script_lang or "").lower() != "hinglish":
                transcribe_kwargs["language"] = "en"
            w_res = whisper_model.transcribe(audio_file, **transcribe_kwargs)
            whisper_tokens = _extract_whisper_words(w_res)
            if len(whisper_tokens) < max(3, int(len(script_words) * 0.42)):
                print(f"[ProMotion Captions] Whisper coverage low ({len(whisper_tokens)}/{len(script_words)}), using proportional script timing.")
                whisper_tokens = []
        except Exception as e:
            print(f"[ProMotion Captions] Whisper fallback ({e})")

    aligned_words = align_script_to_whisper(script_words, whisper_tokens, audio_duration)
    for item, meta in zip(aligned_words, tok_meta):
        item["end_sentence"] = bool(meta.get("end_sentence", False))

    groups: List[List[Dict[str, Any]]] = []
    cur_group: List[Dict[str, Any]] = []
    for item in aligned_words:
        cur_chars = sum(len(x["word"]) + 1 for x in cur_group)
        if cur_group and (len(cur_group) >= 3 or (len(cur_group) >= 2 and cur_chars + len(item["word"]) > 23)):
            groups.append(cur_group)
            cur_group = []
        cur_group.append(item)
        if item.get("end_sentence"):
            groups.append(cur_group)
            cur_group = []
    if cur_group:
        groups.append(cur_group)

    # Rebalance trailing orphan 1-word cards inside the same sentence (e.g. ["BUILT IN MILTE", "HAIN"] -> ["BUILT IN", "MILTE HAIN"])
    for idx in range(len(groups) - 1, 0, -1):
        g_cur = groups[idx]
        g_prev = groups[idx - 1]
        if len(g_cur) == 1 and len(g_prev) == 3 and not g_prev[-1].get("end_sentence"):
            moved = g_prev.pop()
            g_cur.insert(0, moved)

    chunks: List[Dict[str, Any]] = []
    for grp in groups:
        safe_words = [html.escape(w["word"], quote=False) for w in grp]
        plain_str = " ".join(safe_words)
        for active_idx, w in enumerate(grp):
            formatted = [
                f'<span class="hl-yellow">{sw}</span>' if idx == active_idx else sw
                for idx, sw in enumerate(safe_words)
            ]
            chunks.append({
                "start": round(w["start"], 3),
                "end": round(w["end"], 3),
                "html": " ".join(formatted),
                "plain": plain_str,
            })

    return chunks


def align_scenes_to_whisper_chunks(
    scenes: List[Dict[str, Any]],
    script_text: str,
    chunks: List[Dict[str, Any]],
    audio_duration: float,
    reserve_finale_cta: bool = False,
    finale_cta_vo: str = "",
) -> tuple[List[Dict[str, Any]], List[tuple[float, str]]]:
    """
    Locks every storyboard scene's [start, end] window directly to the real Whisper
    spoken word timestamps (`chunks`) for its `vo_line` (and reserves the exact spoken CTA
    closing sentence cleanly for `finale_start` when `reserve_finale_cta=True`).
    """
    if not scenes:
        return [], []
    n = len(scenes)
    tot_dur = max(2.0, float(audio_duration or 25.0))
    total_words = max(1, len(chunks))

    active_word_end = total_words
    finale_start: float = tot_dur
    if reserve_finale_cta and chunks and total_words > 12:
        cta_cnt = len(extract_sentence_aware_tokens(finale_cta_vo)) if finale_cta_vo else 0
        # First prefer exact spoken word cue ("COMMENT" / "DIRECT LINK") in the tail half of chunks
        cta_idx = None
        for k in range(max(n * 2, int(total_words * 0.55)), total_words - 2):
            pl = str(chunks[k].get("plain") or "").upper()
            if re.search(r"\bCOMMENT\b", pl):
                cta_idx = k
                break
        if cta_idx is None and cta_cnt >= 4 and total_words - cta_cnt > n * 2:
            cta_idx = total_words - cta_cnt
        if cta_idx is None:
            cta_idx = total_words - min(10, max(5, total_words // 7))
        cta_idx = max(n * 2, min(total_words - 3, cta_idx))
        active_word_end = cta_idx
        finale_start = max(2.0 * n, float(chunks[cta_idx].get("start") or (tot_dur * 0.85)))

    scene_word_total = max(n, active_word_end)
    tour_dur = finale_start if reserve_finale_cta else tot_dur

    vo_lines = [str(sc.get("vo_line") or "").strip() for sc in scenes]
    vo_counts = [len(extract_sentence_aware_tokens(vl)) if vl else 0 for vl in vo_lines]
    sum_vo = sum(vo_counts)

    spans: List[tuple[int, int]] = []
    if chunks and sum_vo > 0 and abs(sum_vo - scene_word_total) <= max(6, int(scene_word_total * 0.30)):
        cur_w = 0
        for idx, cnt in enumerate(vo_counts):
            if idx == n - 1:
                spans.append((cur_w, max(cur_w, scene_word_total - 1)))
            else:
                scaled = max(2, int(round((cnt / max(1, sum_vo)) * scene_word_total)))
                end_w = min(scene_word_total - 1 - (n - 1 - idx), cur_w + scaled - 1)
                spans.append((cur_w, max(cur_w, end_w)))
                cur_w = min(scene_word_total - 1, end_w + 1)
    elif chunks:
        raw_weights = [max(0.08, float(sc.get("weight") or 1.0)) for sc in scenes]
        w_sum = sum(raw_weights) or 1.0
        cur_w = 0
        for idx, wt in enumerate(raw_weights):
            if idx == n - 1:
                spans.append((cur_w, max(cur_w, scene_word_total - 1)))
            else:
                cnt = max(2, int(round((wt / w_sum) * scene_word_total)))
                end_w = min(scene_word_total - 1 - (n - 1 - idx), cur_w + cnt - 1)
                spans.append((cur_w, max(cur_w, end_w)))
                cur_w = min(scene_word_total - 1, end_w + 1)

    timed: List[Dict[str, Any]] = []
    sfx_events: List[tuple[float, str]] = []
    prev_end = 0.0
    for idx, sc in enumerate(scenes):
        if chunks and idx < len(spans):
            s_i, e_i = spans[idx]
            start_t = 0.0 if idx == 0 else prev_end
            raw_end = tour_dur if idx == n - 1 else float(chunks[e_i].get("end") or ((idx + 1) / n * tour_dur))
            if idx < n - 1 and e_i + 1 < scene_word_total:
                nxt_s = float(chunks[e_i + 1].get("start") or raw_end)
                if nxt_s > raw_end:
                    raw_end = (raw_end + nxt_s) * 0.5
            min_end = min(tour_dur - 0.8 * (n - 1 - idx), start_t + 1.5)
            end_t = tour_dur if idx == n - 1 else max(min_end, raw_end)
        else:
            start_t = prev_end
            end_t = tour_dur if idx == n - 1 else tour_dur * ((idx + 1) / n)

        dur_t = max(0.8, end_t - start_t)
        entry = dict(sc)
        entry["start"] = round(start_t, 4)
        entry["end"] = round(end_t, 4)
        entry["duration"] = round(dur_t, 4)
        entry["index"] = idx
        if reserve_finale_cta:
            entry["finale_start"] = round(tour_dur, 4)
        timed.append(entry)

        stype = str(sc.get("type") or "")
        if idx == 0:
            sfx_events.append((0.02, "thud"))
        else:
            sfx_events.append((max(0.05, start_t - 0.04), "whoosh"))
        if stype in ("code_diff_studio", "ai_chat_demo", "workflow_terminal"):
            sfx_events.append((start_t + min(0.55, dur_t * 0.28), "click"))
        elif stype in ("takram_radial_infographic", "apple_money_impact", "animated_chart_race"):
            sfx_events.append((start_t + min(0.5, dur_t * 0.30), "thud"))
        else:
            sfx_events.append((start_t + min(0.45, dur_t * 0.25), "pop"))

        prev_end = end_t

    return timed, sfx_events


def extract_voice_envelope_30fps(audio_file: str, total_duration: float, fps: int = 30) -> List[float]:
    """
    Computes a deterministic per-frame speech amplitude envelope [0.0 .. 1.0] from the
    mastered/trimmed voiceover audio so animated characters lip-sync cleanly at 30fps.
    """
    n_frames = max(30, int(round(total_duration * fps)))
    sr = 16000
    try:
        cmd = [
            FFMPEG_PATH, "-y",
            "-i", audio_file,
            "-f", "f32le",
            "-ac", "1",
            "-ar", str(sr),
            "pipe:1",
        ]
        res = subprocess.run(
            cmd,
            capture_output=True,
            check=True,
            **get_silent_subprocess_kwargs(),
        )
        pcm = np.frombuffer(res.stdout, dtype=np.float32)
        if pcm.size < 160:
            return [0.0] * n_frames

        win = max(1, sr // fps)
        energies: List[float] = []
        for idx in range(n_frames):
            s = idx * win
            e = min(pcm.size, s + win)
            if s >= pcm.size:
                energies.append(0.0)
            else:
                seg = pcm[s:e]
                energies.append(float(np.sqrt(np.mean(seg * seg))))

        arr = np.array(energies, dtype=np.float32)
        hi = float(np.percentile(arr, 95)) if arr.size else 1.0
        scale = max(hi, 0.02)
        norm = np.clip((arr - 0.01) / scale, 0.0, 1.0)
        # Smooth slightly across 2 adjacent frames so mouth flaps look organic
        smoothed = np.convolve(norm, np.array([0.25, 0.55, 0.20], dtype=np.float32), mode="same")
        return [round(float(x), 3) for x in np.clip(smoothed, 0.0, 1.0)]
    except Exception:
        # Lightweight speaking cadence fallback if decode fails
        return [0.55 if (i % 10) < 7 else 0.08 for i in range(n_frames)]
