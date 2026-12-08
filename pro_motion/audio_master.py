"""
Modular Studio Audio Mastering & Procedural SFX Engine for FondPeace Pro Motion.
Produces crisp -15 LUFS stereo audio with dead-air trimming, subtle voice EQ,
timestamp-aligned UI sound effects (whoosh, pop, thud, click), and a subtle
sidechain-ducked harmonic tech pulse bed (100% local, zero copyright risk).
"""

import math
import os
import subprocess
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from config import FFMPEG_PATH, TEMP_DIR, get_silent_subprocess_kwargs

SR = 48000
SFX_CACHE_DIR = Path(__file__).resolve().parent / "sfx_cache"
STUDIO_AUDIO_DIR = Path(__file__).resolve().parent / "assets" / "audio"
STUDIO_SFX_DIR = STUDIO_AUDIO_DIR / "sfx"
STUDIO_BGM_DIR = STUDIO_AUDIO_DIR / "bgm"


def _write_stereo_wav(path: Path, left: np.ndarray, right: Optional[np.ndarray] = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if right is None:
        right = left
    l_clamped = np.clip(left, -0.98, 0.98)
    r_clamped = np.clip(right, -0.98, 0.98)
    interleaved = np.empty((l_clamped.size * 2,), dtype=np.int16)
    interleaved[0::2] = (l_clamped * 32767.0).astype(np.int16)
    interleaved[1::2] = (r_clamped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(interleaved.tobytes())
    return path


def _bandpass_biquad(sig: np.ndarray, center_freqs: np.ndarray, q: float = 2.0) -> np.ndarray:
    """Lightweight time-varying bandpass filter for silky air whooshes."""
    out = np.zeros_like(sig)
    y1 = y2 = x1 = x2 = 0.0
    for i in range(len(sig)):
        w0 = 2.0 * math.pi * float(center_freqs[i]) / SR
        alpha = math.sin(w0) / (2.0 * q)
        cos_w0 = math.cos(w0)
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
        x0 = float(sig[i])
        y0 = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1 = x1, x0
        y2, y1 = y1, y0
        out[i] = y0
    return out


def ensure_sfx_bank() -> Dict[str, Path]:
    """Generates and caches clean 48kHz stereo micro-SFX assets locally."""
    SFX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    bank: Dict[str, Path] = {}

    # 1. Air Whoosh (scene transitions)
    whoosh_p = SFX_CACHE_DIR / "whoosh.wav"
    if not whoosh_p.exists():
        rng = np.random.default_rng(42)
        dur = 0.21
        n = int(SR * dur)
        t = np.linspace(0.0, 1.0, n)
        noise = rng.normal(0.0, 1.0, n)
        freqs = 620.0 + 1650.0 * np.sin(math.pi * t) ** 1.3
        filtered = _bandpass_biquad(noise, freqs, q=1.8)
        env = np.sin(math.pi * t) ** 1.4
        sig = filtered * env
        peak = np.max(np.abs(sig)) or 1.0
        sig = (sig / peak) * 0.68
        pan = np.linspace(0.75, 1.0, n)
        _write_stereo_wav(whoosh_p, sig * pan, sig * pan[::-1])
    bank["whoosh"] = whoosh_p

    # 2. Glass Bubble Pop (cards / checklist items)
    pop_p = SFX_CACHE_DIR / "pop.wav"
    if not pop_p.exists():
        dur = 0.085
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        f_inst = 390.0 * np.power(2.6, t / dur)
        phase = 2.0 * math.pi * np.cumsum(f_inst) / SR
        env = np.exp(-t * 36.0) * (1.0 - np.exp(-t * 450.0))
        sig = (0.78 * np.sin(phase) + 0.22 * np.sin(2.0 * phase)) * env
        sig = (sig / (np.max(np.abs(sig)) or 1.0)) * 0.62
        _write_stereo_wav(pop_p, sig, np.roll(sig, 18))
    bank["pop"] = pop_p

    # 3. 808 Sub-Bass Thud (hook headline / stat slam)
    thud_p = SFX_CACHE_DIR / "thud.wav"
    if not thud_p.exists():
        dur = 0.19
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        f_inst = 42.0 + 98.0 * np.exp(-t * 28.0)
        phase = 2.0 * math.pi * np.cumsum(f_inst) / SR
        env = np.exp(-t * 14.0) * (1.0 - np.exp(-t * 600.0))
        transient = np.exp(-t * 240.0) * np.sin(2.0 * math.pi * 1100.0 * t) * 0.25
        sig = np.tanh((np.sin(phase) * env + transient) * 1.35) * 0.72
        _write_stereo_wav(thud_p, sig, sig)
    bank["thud"] = thud_p

    # 4. Crisp Tactile Click (toggles / badges / crosses)
    click_p = SFX_CACHE_DIR / "click.wav"
    if not click_p.exists():
        dur = 0.045
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        f_inst = 340.0 + 920.0 * np.exp(-t * 95.0)
        phase = 2.0 * math.pi * np.cumsum(f_inst) / SR
        env = np.exp(-t * 85.0) * (1.0 - np.exp(-t * 1200.0))
        sig = np.sin(phase) * env
        sig = (sig / (np.max(np.abs(sig)) or 1.0)) * 0.56
        _write_stereo_wav(click_p, sig, np.roll(sig, 10))
    bank["click"] = click_p

    # 5. Coin / Revenue Chime (business stats, growth numbers, payouts)
    coin_p = SFX_CACHE_DIR / "coin.wav"
    if not coin_p.exists():
        dur = 0.26
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        split = int(n * 0.24)
        f1 = np.where(np.arange(n) < split, 1318.51, 1760.00)  # E6 -> A6 crisp bell
        env = np.exp(-t * 14.0) * (1.0 - np.exp(-t * 650.0))
        sig = (0.72 * np.sin(2.0 * math.pi * np.cumsum(f1) / SR) + 0.28 * np.sin(4.0 * math.pi * np.cumsum(f1) / SR)) * env
        sig = (sig / (np.max(np.abs(sig)) or 1.0)) * 0.58
        _write_stereo_wav(coin_p, sig, np.roll(sig, 24))
    bank["coin"] = coin_p

    # 6. Mechanical Keystroke Trio (terminal / CLI / prompt typing)
    key_p = SFX_CACHE_DIR / "keystroke.wav"
    if not key_p.exists():
        dur = 0.26
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        sig_l = np.zeros(n, dtype=np.float32)
        sig_r = np.zeros(n, dtype=np.float32)
        rng = np.random.default_rng(19)
        for k_i, offset in enumerate((0.0, 0.082, 0.165)):
            m = np.maximum(0.0, t - offset)
            mask = (t >= offset) & (t < offset + 0.045)
            tap = (np.sin(2.0 * math.pi * (420.0 + k_i * 75.0) * m) * 0.5 + rng.normal(0.0, 0.4, n)) * np.exp(-m * 145.0)
            tap *= mask.astype(np.float32)
            sig_l += tap * (0.95 if k_i % 2 == 0 else 0.72)
            sig_r += tap * (0.72 if k_i % 2 == 0 else 0.95)
        peak = max(np.max(np.abs(sig_l)), np.max(np.abs(sig_r)), 1.0)
        _write_stereo_wav(key_p, (sig_l / peak) * 0.55, (sig_r / peak) * 0.55)
    bank["keystroke"] = key_p

    # 7. Cinema Riser Sweep (pre-reveal tension build)
    riser_p = SFX_CACHE_DIR / "riser.wav"
    if not riser_p.exists():
        rng = np.random.default_rng(91)
        dur = 0.42
        n = int(SR * dur)
        t = np.linspace(0.0, 1.0, n)
        noise = rng.normal(0.0, 1.0, n)
        freqs = 380.0 + 2600.0 * (t ** 1.7)
        sw = _bandpass_biquad(noise, freqs, q=2.6)
        env = (t ** 1.8) * np.exp(-(np.maximum(0.0, t - 0.92)) * 22.0)
        sig = sw * env
        peak = np.max(np.abs(sig)) or 1.0
        sig = (sig / peak) * 0.54
        _write_stereo_wav(riser_p, sig, np.roll(sig, 36))
    bank["riser"] = riser_p

    # 8. Sparkle Chime Arpeggio (CTA finale / checklist completed)
    sp_p = SFX_CACHE_DIR / "sparkle.wav"
    if not sp_p.exists():
        dur = 0.34
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        sig = np.zeros(n, dtype=np.float32)
        for n_i, freq in enumerate((1046.50, 1318.51, 1567.98, 2093.00)):
            off = n_i * 0.055
            m = np.maximum(0.0, t - off)
            env = (t >= off).astype(np.float32) * np.exp(-m * 16.0)
            sig += np.sin(2.0 * math.pi * freq * m) * env * 0.32
        sig = (sig / (np.max(np.abs(sig)) or 1.0)) * 0.54
        _write_stereo_wav(sp_p, sig, np.roll(sig, 28))
    bank["sparkle"] = sp_p

    # 9. Lemo-Opuscar Tactile Clack Synth (wooden/plastic card lock snap)
    clack_p = SFX_CACHE_DIR / "clack.wav"
    if not clack_p.exists():
        rng_c = np.random.default_rng(7)
        dur = 0.09
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n)
        noise_tr = rng_c.normal(0.0, 1.0, n) * np.exp(-t * 250.0) * 0.45
        res = (
            0.6 * np.sin(2.0 * math.pi * 1200.0 * t) * np.exp(-t / 0.02)
            + 0.5 * np.sin(2.0 * math.pi * 2300.0 * t) * np.exp(-t / 0.012)
            + 0.5 * np.sin(2.0 * math.pi * 380.0 * t) * np.exp(-t / 0.03)
        )
        sig = noise_tr + res
        sig = (sig / (np.max(np.abs(sig)) or 1.0)) * 0.60
        _write_stereo_wav(clack_p, sig, np.roll(sig, 14))
    bank["clack"] = clack_p

    # Override/extend with real huashu-design ElevenLabs studio MP3 SFX library when bundled
    studio_sfx_aliases = {
        "click": "click.mp3",
        "tap": "tap.mp3",
        "toggle": "toggle.mp3",
        "whoosh": "whoosh.mp3",
        "swipe": "swipe.mp3",
        "thud": "thud.mp3",
        "stamp": "stamp.mp3",
        "reveal": "reveal.mp3",
        "snap": "snap.mp3",
        "flip": "flip.mp3",
        "sparkle": "sparkle.mp3",
        "ai_process": "ai_process.mp3",
        "keystroke": "type_fast.mp3",
        "enter": "enter.mp3",
        "chime": "chime.mp3",
        "pop": "pop.mp3",
        "riser": "riser.mp3",
        "coin": "coin.mp3",
    }
    for key, fname in studio_sfx_aliases.items():
        mp3_p = STUDIO_SFX_DIR / fname
        if mp3_p.exists() and mp3_p.stat().st_size > 1000:
            bank[key] = mp3_p

    return bank


def synthesize_voicestudio_if_available(
    text: str,
    output_mp3: str,
    voice_hint: str = "default",
) -> Optional[str]:
    """
    Optional local VoiceStudio (`debpalash/VoiceStudio`, default http://127.0.0.1:3900)
    speech synthesis bridge. Returns generated file path if a local VoiceStudio daemon is active,
    or None cleanly (<0.5s check) so DeepMind TTS / Edge-TTS handles synthesis effortlessly.
    """
    import json
    import urllib.request

    base_url = os.environ.get("VOICESTUDIO_URL", "http://127.0.0.1:3900").rstrip("/")
    try:
        with urllib.request.urlopen(f"{base_url}/api/health", timeout=0.6) as r:
            if r.status != 200:
                return None
    except Exception:
        return None

    try:
        payload = json.dumps({"text": text, "voice": voice_hint, "format": "wav"}).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/synthesize",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read()
        if not raw or len(raw) < 1000:
            return None
        wav_tmp = Path(output_mp3).with_suffix(".vs_tmp.wav")
        wav_tmp.write_bytes(raw)
        cmd = [
            FFMPEG_PATH, "-y", "-i", str(wav_tmp),
            "-ar", str(SR), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "320k", output_mp3,
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
        wav_tmp.unlink(missing_ok=True)
        return output_mp3 if os.path.exists(output_mp3) else None
    except Exception:
        return None


def synthesize_ambient_pulse_bed(duration_sec: float, out_path: Path, mood: str = "tech") -> Path:
    """
    Synthesizes a warm, non-intrusive stereo lo-fi/tech harmonic pulse bed
    (116 BPM) so short-form voiceovers sound rich and spacious without overpowering speech.
    """
    dur = max(3.0, float(duration_sec) + 1.0)
    n = int(SR * dur)
    t = np.linspace(0.0, dur, n, endpoint=False)

    # Warm minor-9th chord progression (D minor -> Bb maj7 -> F maj7 -> C sus2)
    chords = [
        (146.83, 220.00, 261.63, 329.63),
        (116.54, 174.61, 220.00, 293.66),
        (174.61, 220.00, 261.63, 329.63),
        (130.81, 196.00, 293.66, 329.63),
    ]
    bar_sec = 2.069  # ~116 BPM 4-beat bar
    pad_l = np.zeros(n, dtype=np.float32)
    pad_r = np.zeros(n, dtype=np.float32)

    bar_idx = (t / bar_sec).astype(np.int32) % len(chords)
    bar_pos = np.mod(t, bar_sec) / bar_sec
    bar_env = np.sin(math.pi * np.clip(bar_pos, 0.0, 1.0)) ** 0.35

    for idx, chord in enumerate(chords):
        mask = (bar_idx == idx)
        if not np.any(mask):
            continue
        tm = t[mask]
        chord_l = np.zeros_like(tm)
        chord_r = np.zeros_like(tm)
        for v_i, freq in enumerate(chord):
            detune = 1.0 + (0.0022 if v_i % 2 == 0 else -0.0022)
            chord_l += 0.22 * np.sin(2.0 * math.pi * freq * tm)
            chord_r += 0.22 * np.sin(2.0 * math.pi * freq * detune * tm + 0.4)
        pad_l[mask] = chord_l
        pad_r[mask] = chord_r

    pad_l *= bar_env * 0.42
    pad_r *= bar_env * 0.42

    # Soft muted sub-pulse every beat (0.517s) for forward momentum
    beat_sec = bar_sec / 4.0
    beat_pos = np.mod(t, beat_sec)
    kick_env = np.exp(-beat_pos * 18.0) * (1.0 - np.exp(-beat_pos * 320.0))
    kick_freq = 48.0 + 46.0 * np.exp(-beat_pos * 34.0)
    kick = np.sin(2.0 * math.pi * np.cumsum(kick_freq) / SR) * kick_env * 0.24

    # Soft muted off-beat shaker tick (very subtle high-end rhythm)
    off_pos = np.mod(t + beat_sec * 0.5, beat_sec)
    rng = np.random.default_rng(7)
    tick_noise = rng.normal(0.0, 1.0, n)
    tick = tick_noise * np.exp(-off_pos * 95.0) * 0.032

    left = (pad_l + kick + tick * 0.9) * (0.85 if mood == "editorial" else 1.0)
    right = (pad_r + kick + tick * 1.1) * (0.85 if mood == "editorial" else 1.0)

    # Gentle fade in/out
    fade_in = min(n, int(0.35 * SR))
    fade_out = min(n, int(0.6 * SR))
    left[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    right[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    left[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    right[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    _write_stereo_wav(out_path, left, right)
    return out_path


def trim_voiceover_silence(raw_audio: str, clean_audio: str) -> Tuple[str, float]:
    """
    Removes sluggish leading/trailing silence and tightens over-long internal pauses
    while preserving natural conversational breathing. Returns (path, new_duration).
    """
    af = (
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-40dB,"
        "silenceremove=stop_periods=-1:stop_duration=0.34:stop_threshold=-40dB,"
        "highpass=f=78,"
        "equalizer=f=3200:t=q:w=1.2:g=2.4,"
        "acompressor=threshold=-20dB:ratio=2.2:attack=10:release=120:makeup=1.5,"
        "loudnorm=I=-14.5:TP=-1.0:LRA=8"
    )
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", raw_audio,
        "-af", af,
        "-ar", str(SR),
        "-ac", "2",
        "-c:a", "libmp3lame",
        "-b:a", "320k",
        clean_audio,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
    from mutagen.mp3 import MP3
    dur = float(MP3(clean_audio).info.length)
    return clean_audio, dur


def master_reel_audio(
    voiceover_mp3: str,
    sfx_events: List[Tuple[float, str]],
    output_mp3: str,
    total_duration: float,
    enable_bgm: bool = True,
    enable_sfx: bool = True,
    mood: str = "editorial",
) -> str:
    """
    Mixes mastered voiceover + timestamp-aligned micro-SFX + sidechain-ducked stereo
    ambient beat into a crisp -15 LUFS broadcast-ready stereo track.
    """
    bank = ensure_sfx_bank() if enable_sfx else {}
    bed_path = Path(output_mp3).with_suffix(".bed.wav")

    inputs = ["-i", voiceover_mp3]
    filter_parts = [
        f"[0:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"apad=whole_dur={total_duration + 0.08:.3f},asplit=2[vo_main][vo_sc]"
    ]

    mix_labels = ["[vo_main]"]
    inp_idx = 1

    if enable_bgm:
        studio_bgm_map = {
            "editorial": STUDIO_BGM_DIR / "bgm_edu.mp3",
            "cinematic": STUDIO_BGM_DIR / "bgm_ad.mp3",
            "tech": STUDIO_BGM_DIR / "bgm_tech.mp3",
        }
        chosen_bgm = studio_bgm_map.get(mood, STUDIO_BGM_DIR / "bgm_tech.mp3")
        if chosen_bgm.exists() and chosen_bgm.stat().st_size > 10_000:
            inputs += ["-stream_loop", "-1", "-t", f"{total_duration + 0.5:.3f}", "-i", str(chosen_bgm)]
            bgm_vol = {"editorial": 0.088, "cinematic": 0.096, "tech": 0.10}.get(mood, 0.095)
        else:
            synthesize_ambient_pulse_bed(total_duration + 0.8, bed_path, mood=mood)
            inputs += ["-i", str(bed_path)]
            bgm_vol = {"editorial": 0.14, "cinematic": 0.16, "tech": 0.17}.get(mood, 0.16)

        filter_parts.append(
            f"[{inp_idx}:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"volume={bgm_vol}[bgm_raw]"
        )
        filter_parts.append(
            "[bgm_raw][vo_sc]sidechaincompress=threshold=0.022:ratio=5.0:attack=12:release=250:makeup=1[bgm_ducked]"
        )
        mix_labels.append("[bgm_ducked]")
        inp_idx += 1

    # Add up to 20 crisp timestamped SFX hits (Hypit/Huashu studio density)
    valid_events = [
        (max(0.0, float(ts)), kind)
        for ts, kind in (sfx_events or [])
        if kind in bank and 0.0 <= float(ts) < max(0.5, total_duration - 0.1)
    ][:20]

    if valid_events:
        # Deduplicate SFX closer than 0.22s so transients stay punchy and clean
        dedup_events: List[Tuple[float, str]] = []
        for ts, kind in sorted(valid_events, key=lambda x: x[0]):
            if not dedup_events or (ts - dedup_events[-1][0]) >= 0.22:
                dedup_events.append((ts, kind))

        gain_map = {
            "thud": 0.36,
            "stamp": 0.34,
            "reveal": 0.34,
            "whoosh": 0.32,
            "swipe": 0.32,
            "pop": 0.30,
            "snap": 0.30,
            "flip": 0.30,
            "clack": 0.38,
            "click": 0.28,
            "tap": 0.28,
            "toggle": 0.32,
            "coin": 0.32,
            "chime": 0.32,
            "keystroke": 0.28,
            "enter": 0.30,
            "riser": 0.30,
            "ai_process": 0.28,
            "sparkle": 0.30,
        }
        for ts, kind in dedup_events:
            inputs += ["-i", str(bank[kind])]
            ms = int(round(ts * 1000))
            gain = gain_map.get(kind, 0.30)
            lbl = f"sfx_{inp_idx}"
            filter_parts.append(
                f"[{inp_idx}:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={gain},adelay={ms}|{ms}[{lbl}]"
            )
            mix_labels.append(f"[{lbl}]")
            inp_idx += 1

    if len(mix_labels) == 1:
        filter_parts.append(
            f"{mix_labels[0]}loudnorm=I=-14.5:TP=-1.0:LRA=8.0[a_out]"
        )
    else:
        n_mix = len(mix_labels)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95:attack=4:release=40,"
            f"loudnorm=I=-14.5:TP=-1.0:LRA=8.0[a_out]"
        )

    cmd = [
        FFMPEG_PATH, "-y",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[a_out]",
        "-t", f"{total_duration:.3f}",
        "-ar", str(SR),
        "-ac", "2",
        "-c:a", "libmp3lame",
        "-b:a", "320k",
        output_mp3,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
    finally:
        if bed_path.exists():
            try:
                bed_path.unlink()
            except OSError:
                pass
    return output_mp3
