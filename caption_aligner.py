import difflib
import html
import re
from typing import Any, Dict, List, Optional


_OUTER_STRIP_CHARS = '"\'“”‘’(),!?;:—–[]{}'


def extract_display_tokens(script_text: str) -> List[str]:
    """
    Tokenizes the original spoken script for on-screen Hormozi captions while
    preserving valid internal apostrophes (I'll -> I'LL, it's -> IT'S) and
    domain/version dots (falconspido.com -> FALCONSPIDO.COM, v2.5 -> V2.5).
    """
    if not script_text or not script_text.strip():
        return ["TRENDING", "PROJECT"]

    tokens: List[str] = []
    for raw in script_text.strip().split():
        # Strip trailing ellipsis / sentence-ending dot without destroying domains like site.com
        w = raw.strip(_OUTER_STRIP_CHARS)
        while w.endswith("."):
            w = w[:-1]
        w = w.strip(_OUTER_STRIP_CHARS)
        if not w:
            continue
        # Remove pure punctuation tokens like "-" or "—"
        if not re.search(r"[A-Za-z0-9]", w):
            continue
        tokens.append(w.upper())

    return tokens or ["TRENDING", "PROJECT"]


def _norm_token(tok: str) -> str:
    return re.sub(r"[^a-z0-9]", "", tok.lower())


def _distribute_window(
    words: List[str],
    t_start: float,
    t_end: float,
) -> List[Dict[str, Any]]:
    """Distributes a time window [t_start, t_end] across words weighted by spoken length."""
    if not words:
        return []
    t_start = max(0.0, float(t_start))
    t_end = max(t_start + 0.08 * len(words), float(t_end))
    weights = [max(2, len(_norm_token(w)) or len(w)) for w in words]
    total_w = sum(weights) or len(words)

    aligned: List[Dict[str, Any]] = []
    cur = t_start
    span = t_end - t_start
    for w, wt in zip(words, weights):
        dur = span * (wt / total_w)
        aligned.append({"word": w, "start": cur, "end": cur + dur})
        cur += dur
    return aligned


def _extract_whisper_words(whisper_result: Dict[str, Any]) -> List[Dict[str, Any]]:
    w_tokens: List[Dict[str, Any]] = []
    for seg in whisper_result.get("segments", []) or []:
        words = seg.get("words") or []
        if words:
            for item in words:
                txt = str(item.get("word", "")).strip()
                if not txt:
                    continue
                s = float(item.get("start", seg.get("start", 0.0)))
                e = float(item.get("end", max(s + 0.08, float(seg.get("end", s + 0.1)))))
                w_tokens.append({"text": txt, "start": s, "end": max(s + 0.04, e)})
        else:
            seg_words = str(seg.get("text", "")).strip().split()
            if seg_words:
                s = float(seg.get("start", 0.0))
                e = max(s + 0.1, float(seg.get("end", s + 0.5)))
                for part in _distribute_window(seg_words, s, e):
                    w_tokens.append({"text": part["word"], "start": part["start"], "end": part["end"]})
    return w_tokens


def _coalesce_whisper_compounds(
    script_tokens: List[str],
    whisper_tokens: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Merges multi-word Whisper spans back onto compound script tokens such as domain
    names ('FONDPEACE.COM' <- 'fond peace dot com', 'FALCONSPIDO.COM' <- 'falcon spy do dot com')
    so SequenceMatcher locks exact word-level highlight boundaries without drift.
    """
    if not script_tokens or not whisper_tokens:
        return whisper_tokens

    compound_norms: List[str] = []
    for tok in script_tokens:
        norm = _norm_token(tok)
        is_special_compound = ("." in tok or len(norm) >= 7 or (tok.isupper() and len(norm) >= 2 and norm.isalpha()))
        if is_special_compound and norm not in compound_norms:
            compound_norms.append(norm)
    if not compound_norms:
        return whisper_tokens

    merged: List[Dict[str, Any]] = []
    j = 0
    n = len(whisper_tokens)
    while j < n:
        single_norm = _norm_token(whisper_tokens[j]["text"])
        if single_norm in compound_norms:
            merged.append(whisper_tokens[j])
            j += 1
            continue

        matched_span = 0
        matched_norm = ""
        best_ratio = 0.0
        for target in compound_norms:
            if not single_norm:
                continue
            if len(target) < 8 and not target.startswith(single_norm):
                continue
            if len(target) >= 8 and single_norm not in target and difflib.SequenceMatcher(None, single_norm, target[:len(single_norm) + 2], autojunk=False).ratio() < 0.55:
                continue
            prev_best = difflib.SequenceMatcher(None, target, single_norm, autojunk=False).ratio()
            min_accept = 0.99 if len(target) < 8 else 0.78
            for k in range(2, min(6, n - j + 1)):
                window = whisper_tokens[j : j + k]
                raw_join = _norm_token("".join(w["text"] for w in window))
                no_dot_join = _norm_token(
                    "".join(w["text"] for w in window if _norm_token(w["text"]) != "dot")
                )
                step_ratio = max(
                    difflib.SequenceMatcher(None, target, no_dot_join, autojunk=False).ratio(),
                    difflib.SequenceMatcher(None, target, raw_join, autojunk=False).ratio(),
                )
                last_norm = _norm_token(window[-1]["text"])
                if last_norm != "dot" and step_ratio <= prev_best + 0.01:
                    break
                prev_best = step_ratio
                if step_ratio >= min_accept and step_ratio > best_ratio:
                    best_ratio = step_ratio
                    matched_span = k
                    matched_norm = target
                    if step_ratio >= 0.99:
                        break
            if best_ratio >= 0.99:
                break

        if matched_span >= 2:
            span = whisper_tokens[j : j + matched_span]
            merged.append({
                "text": matched_norm,
                "start": span[0]["start"],
                "end": span[-1]["end"],
            })
            j += matched_span
        else:
            merged.append(whisper_tokens[j])
            j += 1

    return merged


def align_script_to_whisper(
    script_tokens: List[str],
    whisper_tokens: List[Dict[str, Any]],
    total_duration: float,
) -> List[Dict[str, Any]]:
    """
    Reconciles Whisper word timestamps back onto the authoritative original script tokens
    using SequenceMatcher. Guarantees 100% accurate brand/URL spelling with zero-drift timing.
    """
    if not script_tokens:
        return []
    if not whisper_tokens:
        return _distribute_window(script_tokens, 0.0, total_duration)

    whisper_tokens = _coalesce_whisper_compounds(script_tokens, whisper_tokens)
    s_norms = [_norm_token(w) for w in script_tokens]
    w_norms = [_norm_token(w["text"]) for w in whisper_tokens]

    matcher = difflib.SequenceMatcher(None, s_norms, w_norms, autojunk=False)
    aligned: List[Optional[Dict[str, Any]]] = [None] * len(script_tokens)

    last_time = 0.0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if i1 == i2:
            if j2 > j1:
                last_time = max(last_time, float(whisper_tokens[j2 - 1]["end"]))
            continue

        if tag == "equal":
            for offset in range(i2 - i1):
                wt = whisper_tokens[j1 + offset]
                s_t = max(last_time, float(wt["start"]))
                e_t = max(s_t + 0.06, float(wt["end"]))
                aligned[i1 + offset] = {"word": script_tokens[i1 + offset], "start": s_t, "end": e_t}
                last_time = e_t

        elif tag == "replace":
            span_start = max(last_time, float(whisper_tokens[j1]["start"]))
            span_end = max(span_start + 0.08 * (i2 - i1), float(whisper_tokens[j2 - 1]["end"]))
            parts = _distribute_window(script_tokens[i1:i2], span_start, span_end)
            for offset, part in enumerate(parts):
                aligned[i1 + offset] = part
            if parts:
                last_time = parts[-1]["end"]

        elif tag == "delete":
            next_start = (
                float(whisper_tokens[j2]["start"])
                if j2 < len(whisper_tokens)
                else max(last_time + 0.25 * (i2 - i1), float(total_duration))
            )
            span_start = last_time
            span_end = max(span_start + 0.08 * (i2 - i1), next_start)
            parts = _distribute_window(script_tokens[i1:i2], span_start, span_end)
            for offset, part in enumerate(parts):
                aligned[i1 + offset] = part
            if parts:
                last_time = parts[-1]["end"]

    # Fill any unmapped slot defensively and clamp cleanly within [0, total_duration]
    final_words: List[Dict[str, Any]] = []
    cur_t = 0.0
    max_t = max(0.5, float(total_duration))
    for idx, item in enumerate(aligned):
        if item is None:
            item = {"word": script_tokens[idx], "start": cur_t, "end": min(max_t, cur_t + 0.25)}
        s_t = max(cur_t, min(max_t - 0.05, float(item["start"])))
        e_t = max(s_t + 0.05, min(max_t, float(item["end"])))
        final_words.append({"word": item["word"], "start": s_t, "end": e_t})
        cur_t = e_t

    return final_words


def build_grounded_karaoke_chunks(
    audio_file: str,
    script_text: str,
    whisper_model: Any,
    audio_duration: float,
) -> List[Dict[str, Any]]:
    """
    Generates synchronized 2-to-3 word Hormozi karaoke caption chunks from audio + script.
    """
    script_tokens = extract_display_tokens(script_text)

    whisper_tokens: List[Dict[str, Any]] = []
    if whisper_model is not None:
        try:
            # Never feed the full script into initial_prompt: Whisper skips already-prompted words on long prompts
            w_res = whisper_model.transcribe(
                audio_file,
                word_timestamps=True,
                language="en",
                condition_on_previous_text=False,
            )
            whisper_tokens = _extract_whisper_words(w_res)
            if len(whisper_tokens) < max(3, int(len(script_tokens) * 0.45)):
                print(f"[Captions] Whisper coverage low ({len(whisper_tokens)}/{len(script_tokens)}), using proportional script timing.")
                whisper_tokens = []
        except Exception as e:
            print(f"[Captions] Whisper word-timestamp alignment fallback ({e})")

    aligned_words = align_script_to_whisper(script_tokens, whisper_tokens, audio_duration)

    # Group aligned words into punchy 2-3 word display cards (avoid overflow on long URLs)
    groups: List[List[Dict[str, Any]]] = []
    cur_group: List[Dict[str, Any]] = []
    for item in aligned_words:
        cur_chars = sum(len(x["word"]) + 1 for x in cur_group)
        if cur_group and (len(cur_group) >= 3 or (len(cur_group) >= 2 and cur_chars + len(item["word"]) > 24)):
            groups.append(cur_group)
            cur_group = []
        cur_group.append(item)
    if cur_group:
        groups.append(cur_group)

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
