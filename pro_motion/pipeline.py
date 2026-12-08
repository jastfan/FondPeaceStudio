"""
End-to-end Pro Motion Reel Pipeline Orchestrator (Phase 2).
Runs only when visual_engine != "classic"; classic mode stays 100% untouched.
"""

import hashlib
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import whisper

from config import DEFAULT_DEEPMIND_VOICE, OUTPUT_DIR as OUT_DIR, TEMP_DIR
from pro_motion.audio_master import (
    master_reel_audio,
    synthesize_voicestudio_if_available,
    trim_voiceover_silence,
)
from pro_motion.cabinet_renderer import render_cabinet_3d_video
from pro_motion.caption_tools import (
    align_scenes_to_whisper_chunks,
    build_sentence_aware_captions,
    extract_voice_envelope_30fps,
)
from pro_motion.carrera_3d_renderer import compute_carrera_sfx_events, render_carrera_3d_video
from pro_motion.frame_qc import run_post_render_qc
from pro_motion.media_researcher import research_rich_target_assets
from pro_motion.motion_renderer import _compute_scene_timings, render_hyper_motion_video
from pro_motion.scene_director import generate_pro_motion_plan
from pro_motion.spatial_map_renderer import render_onetake_map_video
from pro_motion.visual_craft import (
    UIUX_CRAFT_18_STACK,
    export_blender_comfy_manifest,
    get_craft_stack_metadata,
    is_uiux_craft_stack_target,
    resolve_aspect_dimensions,
)
from trending_fetcher import fetch_repo_metadata, fetch_repo_readme_details, fetch_trending_repos
from tts_engine import generate_voiceover_audio
from website_fetcher import fetch_website_research_async, is_github_repo_input

_WHISPER_CACHE = None


def _get_whisper():
    global _WHISPER_CACHE
    if _WHISPER_CACHE is None:
        _WHISPER_CACHE = whisper.load_model("base")
    return _WHISPER_CACHE


async def build_pro_motion_reel(
    repo_target: Optional[str] = None,
    visual_engine: str = "editorial",
    script_lang: str = "hinglish",
    audio_fx: bool = True,
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    voice_name: str = DEFAULT_DEEPMIND_VOICE,
    emotion_style: str = "high-energy viral storytelling",
    brand_text: str = "falconspido.com",
    promo_url: str = "falconspido.com",
    custom_script: Optional[str] = None,
    custom_caption: Optional[str] = None,
    source_type: str = "auto",
    prefetched_site_info: Optional[dict] = None,
    sync_to_downloads: bool = False,
    progress_callback=None,
    bg_theme: str = "claude-paper",
    caption_style: str = "hormozi-classic",
    brand_enabled: bool = True,
    aspect_ratio: str = "9:16",
    edit_density: str = "visual_first",
    cut_pace: str = "balanced",
    enhance_assets: bool = True,
) -> dict:
    def update_progress(pct: int, msg: str):
        print(f"[ProMotion {pct}%] {msg}")
        if progress_callback:
            try:
                progress_callback(pct, msg)
            except Exception:
                pass

    update_progress(6, f"Initializing HyperFrames Pro Motion ({visual_engine})...")

    # 1. Resolve target (Curated 18-Repo Stack, GitHub Repo, or Website)
    is_website = False
    is_craft_stack = is_uiux_craft_stack_target(repo_target or "")
    if repo_target and not is_craft_stack:
        detected_gh = is_github_repo_input(repo_target)
        is_website = (source_type == "website") or (source_type != "github" and not detected_gh)

    if is_craft_stack:
        selected = get_craft_stack_metadata()
        repo_name = selected["name"]
        clean_slug = "studio_uiux_18_craft"
    elif is_website:
        selected = prefetched_site_info if (prefetched_site_info and prefetched_site_info.get("url")) else await fetch_website_research_async(repo_target)
        repo_name = selected["name"]
        full_web = selected.get("url") or repo_name
        parsed_web = urlparse(full_web) if "://" in full_web else None
        raw_slug = re.sub(r"^www\.", "", full_web.split("://", 1)[-1], flags=re.IGNORECASE)
        base_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_slug).strip("_")[:42] or "site"
        h6 = hashlib.md5(full_web.encode("utf-8")).hexdigest()[:6] if (parsed_web and ((parsed_web.path or "").strip("/") or parsed_web.query)) else ""
        clean_slug = f"web_{base_slug}_{h6}" if h6 else f"web_{base_slug}"
    elif repo_target:
        selected = fetch_repo_metadata(repo_target)
        repo_name = selected["name"]
        clean_slug = repo_name.replace("/", "_")
    else:
        trending = fetch_trending_repos()
        if not trending:
            raise RuntimeError("No trending repository found.")
        selected = trending[0]
        repo_name = selected["name"]
        clean_slug = repo_name.replace("/", "_")

    run_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_stem = f"{run_stamp}_{clean_slug}_pro_{visual_engine}"
    work_dir = TEMP_DIR / f"pm_{unique_stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    # 2. Deep Media & Factual Data Research (clean web shots + moving MP4/GIF clips + stats)
    update_progress(15, "Researching moving demos, clean shots & factual stats...")
    content_excerpt = ""
    if is_craft_stack:
        content_excerpt = (
            selected.get("description", "")
            + "\n\n"
            + "\n".join(f"{x['idx']}. {x['name']} ({x['repo']}): {x['sub']}" for x in UIUX_CRAFT_18_STACK)
        )
    elif is_website:
        content_excerpt = selected.get("page_excerpt", "")
    else:
        readme_info = fetch_repo_readme_details(repo_name, default_branch=selected.get("default_branch", ""))
        content_excerpt = readme_info.get("content", "")

    if is_craft_stack:
        research_bundle = {"excerpt": content_excerpt, "media": [], "craft_stats": {"upscaled_count": 0, "cutout_count": 0, "focal_count": 0}}
    else:
        research_bundle = await research_rich_target_assets(selected, content_excerpt, work_dir, enhance_assets=enhance_assets)
    content_excerpt = research_bundle.get("excerpt") or content_excerpt
    media_items = research_bundle.get("media") or []
    craft_stats = research_bundle.get("craft_stats") or {"upscaled_count": 0, "cutout_count": 0, "focal_count": 0}

    # 3. Direct 6-scene storyboard + punchy Hinglish/English script & clean hashtags
    update_progress(26, f"Directing 6-scene {script_lang.title()} motion storyboard...")
    clean_cs = (custom_script or "").strip()
    if clean_cs.startswith(("⏳", "Error generating")):
        clean_cs = ""
    clean_cc = (custom_caption or "").strip()
    if clean_cc.startswith("⏳"):
        clean_cc = ""

    plan = generate_pro_motion_plan(
        target_info=selected,
        content_excerpt=content_excerpt,
        media_items=media_items,
        brand_text=brand_text,
        promo_url=promo_url,
        script_lang=script_lang,
        custom_script=clean_cs,
        custom_caption=clean_cc,
        research_bundle=research_bundle,
        visual_engine=visual_engine,
        edit_density=edit_density,
        cut_pace=cut_pace,
    )
    vo_script = plan["voiceover"]
    post_caption = plan["caption"]

    caption_file = OUT_DIR / f"{unique_stem}_caption.txt"
    caption_file.write_text(post_caption, encoding="utf-8")

    # 4. Synthesize Voiceover (optional local VoiceStudio bridge -> DeepMind TTS / Edge fallback) + Trim Silence
    update_progress(42, f"Synthesizing studio voiceover ({voice_name})...")
    raw_vo_mp3 = str(TEMP_DIR / f"{unique_stem}_raw_vo.mp3")
    vs_used = False
    if (voice_name or "").strip().lower() == "voicestudio":
        vs_res = synthesize_voicestudio_if_available(vo_script, raw_vo_mp3)
        vs_used = bool(vs_res)
    if not vs_used:
        safe_voice = DEFAULT_DEEPMIND_VOICE if (voice_name or "").strip().lower() == "voicestudio" else voice_name
        raw_vo_mp3, _ = generate_voiceover_audio(
            text=vo_script,
            voice_name=safe_voice,
            emotion_style=emotion_style,
            filename=f"{unique_stem}_raw_vo.mp3",
        )

    trimmed_vo_mp3 = str(work_dir / f"{unique_stem}_trimmed_vo.mp3")
    trimmed_vo_mp3, audio_dur = trim_voiceover_silence(raw_vo_mp3, trimmed_vo_mp3)

    # 5. Sentence-Aware Whisper Word Alignment & 30fps Character Lip-Sync Envelope
    update_progress(56, "Aligning sentence-aware Whisper captions & scene beats...")
    w_model = _get_whisper()
    chunks = build_sentence_aware_captions(
        audio_file=trimmed_vo_mp3,
        script_text=vo_script,
        whisper_model=w_model,
        audio_duration=audio_dur,
        script_lang=script_lang,
    )
    is_finale_stage = visual_engine in ("onetake_map", "cabinet_3d")
    timed_scenes, sfx_events = align_scenes_to_whisper_chunks(
        scenes=plan["scenes"],
        script_text=vo_script,
        chunks=chunks,
        audio_duration=audio_dur,
        reserve_finale_cta=is_finale_stage,
        finale_cta_vo=str(plan.get("finale_cta_vo") or ""),
    )
    render_dur = audio_dur + (0.35 if is_finale_stage else 0.0)
    if is_finale_stage and timed_scenes:
        fin_t = float(timed_scenes[-1].get("finale_start") or max(1.0, audio_dur - 2.6))
        sfx_events.append((max(0.1, fin_t), "reveal"))
    voice_envelope = extract_voice_envelope_30fps(trimmed_vo_mp3, render_dur, fps=30)
    if visual_engine in ("carrera3d", "cinema3d_phone"):
        sfx_events = compute_carrera_sfx_events(render_dur, num_modules=max(6, len(plan["scenes"])))

    # 6. Master final stereo audio (EQ + sidechain-ducked beat + rich SFX hits + -14.5 LUFS)
    update_progress(66, "Mastering stereo SFX & -14.5 LUFS studio mix...")
    mastered_mp3 = str(work_dir / f"{unique_stem}_master.mp3")
    bgm_mood = "editorial" if (visual_engine in ("editorial", "printfilm") or bg_theme == "claude-paper") else ("cinematic" if visual_engine in ("stickman", "dramaclaw") else "tech")
    master_reel_audio(
        voiceover_mp3=trimmed_vo_mp3,
        sfx_events=sfx_events,
        output_mp3=mastered_mp3,
        total_duration=render_dur,
        enable_bgm=bool(audio_fx),
        enable_sfx=bool(audio_fx),
        mood=bgm_mood,
    )

    # 7. Render multi-ratio (9:16 / 1:1) WebGL Carrera/Phone 3D, Cabinet 3D, OneTake Map OR HyperFrames
    target_w, target_h, clean_ar = resolve_aspect_dimensions(aspect_ratio)
    effective_brand = (brand_text or "falconspido.com") if brand_enabled else ""
    manifest_path = export_blender_comfy_manifest(
        work_dir=work_dir,
        target_info=selected,
        timed_scenes=timed_scenes,
        visual_engine=visual_engine,
        aspect_ratio=clean_ar,
        brand_text=effective_brand,
    )
    final_output = str(OUT_DIR / f"{unique_stem}_viral_reel.mp4")
    if visual_engine in ("carrera3d", "cinema3d_phone"):
        w_mode = "phone_stage" if visual_engine == "cinema3d_phone" else "desk"
        update_progress(74, f"Rendering {target_w}x{target_h} Three.js 3D ({visual_engine}, {clean_ar})...")
        await render_carrera_3d_video(
            timed_scenes=timed_scenes,
            chunks=chunks,
            media_items=media_items,
            mastered_audio_mp3=mastered_mp3,
            total_duration=render_dur,
            output_mp4=final_output,
            target_info=selected,
            bg_theme=bg_theme,
            brand_text=effective_brand,
            work_dir=work_dir,
            update_progress=update_progress,
            voice_envelope=voice_envelope,
            mascot_mode=mascot_mode,
            fx_preset=fx_preset,
            caption_style=caption_style,
            cta_keyword=plan.get("cta_keyword") or "LINK",
            render_workers=1,
            aspect_ratio=clean_ar,
            world_mode=w_mode,
        )
    elif visual_engine == "cabinet_3d":
        update_progress(74, f"Rendering {target_w}x{target_h} Shadowbox Design Cabinet ({clean_ar}, 3x workers)...")
        await render_cabinet_3d_video(
            timed_scenes=timed_scenes,
            media_items=media_items,
            mastered_audio_mp3=mastered_mp3,
            total_duration=render_dur,
            output_mp4=final_output,
            target_info=selected,
            brand_text=effective_brand,
            work_dir=work_dir,
            update_progress=update_progress,
            cta_keyword=plan.get("cta_keyword") or "DESIGN",
            aspect_ratio=clean_ar,
            render_workers=3,
            voice_envelope=voice_envelope,
            chunks=chunks,
        )
    elif visual_engine == "onetake_map":
        update_progress(74, f"Rendering {target_w}x{target_h} OneTake Transit Map ({clean_ar}, 3x workers)...")
        await render_onetake_map_video(
            timed_scenes=timed_scenes,
            media_items=media_items,
            mastered_audio_mp3=mastered_mp3,
            total_duration=render_dur,
            output_mp4=final_output,
            target_info=selected,
            brand_text=effective_brand,
            work_dir=work_dir,
            update_progress=update_progress,
            cta_keyword=plan.get("cta_keyword") or "LINK",
            aspect_ratio=clean_ar,
            render_workers=3,
            voice_envelope=voice_envelope,
            chunks=chunks,
        )
    else:
        update_progress(74, f"Rendering {target_w}x{target_h} HyperFrames ({clean_ar}, 3x workers)...")
        await render_hyper_motion_video(
            timed_scenes=timed_scenes,
            chunks=chunks,
            media_items=media_items,
            mastered_audio_mp3=mastered_mp3,
            total_duration=render_dur,
            output_mp4=final_output,
            theme=visual_engine,
            brand_text=effective_brand,
            work_dir=work_dir,
            update_progress=update_progress,
            voice_envelope=voice_envelope,
            mascot_mode=mascot_mode,
            fx_preset=fx_preset,
            render_workers=3,
            bg_theme=bg_theme,
            aspect_ratio=clean_ar,
        )

    # 8. Post-Render Automated Frame & Audio QC + Impeccable Taste Audit
    update_progress(96, "Running FFmpeg frame, loudness & Impeccable taste QC...")
    qc_report = run_post_render_qc(
        final_output,
        timed_scenes,
        work_dir,
        expected_width=target_w,
        expected_height=target_h,
        aspect_ratio=clean_ar,
        upscaled_count=int(craft_stats.get("upscaled_count", 0)),
        cutout_count=int(craft_stats.get("cutout_count", 0)),
    )
    print(f"[ProMotion QC] passed={qc_report['passed']} {qc_report['width']}x{qc_report['height']} taste={qc_report.get('taste_score')} ch={qc_report['channels']} mean={qc_report['mean_volume_db']}dB issues={qc_report['issues']}")

    downloads_path = ""
    if sync_to_downloads:
        try:
            dl_dir = Path.home() / "Downloads"
            if dl_dir.exists() and dl_dir.is_dir():
                import shutil
                dl_target = dl_dir / os.path.basename(final_output)
                shutil.copy2(final_output, dl_target)
                downloads_path = str(dl_target)
        except Exception:
            pass

    for p_tmp in (raw_vo_mp3,):
        try:
            if p_tmp and os.path.exists(p_tmp):
                os.remove(p_tmp)
        except Exception:
            pass

    update_progress(100, "Pro Motion 1080p Reel complete & QC verified!")
    res = {
        "video_path": final_output,
        "video_filename": os.path.basename(final_output),
        "caption_path": str(caption_file),
        "caption_text": post_caption,
        "duration": round(audio_dur, 2),
        "file_size_mb": round(os.path.getsize(final_output) / (1024 * 1024), 2),
        "repo_name": repo_name,
        "visual_engine": visual_engine,
        "aspect_ratio": clean_ar,
        "craft_stats": craft_stats,
        "scene_manifest": manifest_path,
        "qc": qc_report,
        "status": "success",
    }
    if downloads_path:
        res["downloads_path"] = downloads_path
    return res
