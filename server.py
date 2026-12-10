import os
import re
import sys
import json
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

STATIC_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

from trending_fetcher import fetch_trending_repos, fetch_repo_readme, fetch_repo_metadata, parse_github_url_or_name
from website_fetcher import is_github_repo_input, fetch_website_research_async, normalize_website_url
from multi_source_fetcher import fetch_multi_source_trends, SUPPORTED_SOURCES
from pro_motion.visual_craft import UIUX_CRAFT_18_STACK, get_craft_stack_metadata, is_uiux_craft_stack_target
from pro_motion.news_creator_engine import (
    COPYRIGHT_DISCLAIMER,
    NEWS_CREATOR_THEMES,
    analyze_news_creator_source,
    list_local_candidate_videos,
    render_news_creator_reel,
    resolve_video_path,
)
from script_generator import generate_voiceover_script
from tts_engine import generate_voiceover_audio, get_tts_pool_status
from config import GEMINI_KEYS, DEFAULT_DEEPMIND_VOICE, NORMAL_SCROLL_SPEED_PPS, install_silent_subprocess_hook, get_studio_build_id

# In-memory cache of researched website metadata so lookup -> script avoids duplicate scraping
_WEBSITE_CACHE: Dict[str, dict] = {}

install_silent_subprocess_hook()

app = FastAPI(title="FondPeace Studio — GitTrend Reel Engine", version="3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_studio_cache_headers(request, call_next):
    """Ensure Chrome App Mode, PWAs, and phones always load latest Studio HTML/JS/CSS/SW."""
    response = await call_next(request)
    p = request.url.path
    if p in ("/", "/sw.js", "/manifest.json", "/static/manifest.json", "/showcase", "/caption-showcase", "/caption_showcase.html") or (p.startswith("/static/") and p.endswith((".js", ".css", ".html"))):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        if "etag" in response.headers:
            del response.headers["etag"]
    return response

# In-memory progress tracking
job_progress = {
    "status": "idle",
    "percentage": 0,
    "message": "Ready to generate.",
    "result": None,
    "error": None
}

batch_state = {
    "active": False,
    "status": "idle",
    "total": 0,
    "completed": 0,
    "failed": 0,
    "current_index": -1,
    "current_target": "",
    "stop_requested": False,
    "items": []
}

class ScriptRequest(BaseModel):
    repo_name: str
    script_mode: str = "repo"
    promo_url: str = "falconspido.com"
    brand_text: str = "falconspido.com"
    source_type: Optional[str] = None
    # [PRO_MOTION_HOOK] Optional Pro Motion script controls
    visual_engine: str = "classic"
    script_lang: str = "english"
    edit_density: str = "visual_first"
    cut_pace: str = "balanced"

class StudioRenderSettings(BaseModel):
    voice_name: str = "Puck"
    emotion_style: str = "high-energy viral storytelling"
    scroll_speed: float = NORMAL_SCROLL_SPEED_PPS
    brand_enabled: bool = True
    brand_type: str = "text"
    brand_text: str = "falconspido.com"
    brand_image_url: str = ""
    brand_x: int = 260
    brand_y: int = 6
    brand_scale: float = 1.2
    brand_opacity: float = 0.95
    brand_style: str = "dark-pill"
    brand_font: str = "sans"
    brand_color: str = ""
    script_mode: str = "repo"
    promo_url: str = "falconspido.com"
    sync_to_downloads: bool = False
    bg_theme: str = "claude-paper"
    caption_style: str = "hormozi-classic"
    # [PRO_MOTION_HOOK] Optional modular Pro Motion engine flags
    visual_engine: str = "classic"
    script_lang: str = "english"
    audio_fx: bool = True
    mascot_mode: str = "auto"
    fx_preset: str = "auto"
    aspect_ratio: str = "9:16"
    edit_density: str = "visual_first"
    cut_pace: str = "balanced"
    enhance_assets: bool = True

class RenderRequest(StudioRenderSettings):
    repo_name: str
    custom_script: Optional[str] = None
    custom_caption: Optional[str] = None
    source_type: Optional[str] = None

class BatchTargetItem(BaseModel):
    repo_name: str
    source_type: Optional[str] = None

class BatchRenderRequest(StudioRenderSettings):
    targets: List[BatchTargetItem]

@app.get("/api/status")
async def get_system_status():
    return {
        "status": "online",
        "build_id": get_studio_build_id(),
        "api_keys_loaded": len(GEMINI_KEYS),
        "keys_count": len(GEMINI_KEYS),
        "default_voice": DEFAULT_DEEPMIND_VOICE,
        "default_scroll_speed": NORMAL_SCROLL_SPEED_PPS,
        "output_count": len(list(OUTPUT_DIR.glob("*.mp4"))),
        "tts_status": get_tts_pool_status(),
    }

@app.get("/api/trending")
async def get_trending_repos(refresh: bool = False, source: str = "github"):
    try:
        src = (source or "github").strip().lower()
        if src not in SUPPORTED_SOURCES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported source '{source}'. Must be one of: {', '.join(SUPPORTED_SOURCES)}",
            )

        if src == "github":
            repos = await asyncio.to_thread(fetch_trending_repos, refresh)
        else:
            repos = await asyncio.to_thread(fetch_multi_source_trends, src, refresh)
            # Pre-seed website metadata cache using each item's exact URL so /api/script & render avoid duplicate/blocked scrapes
            for item in repos:
                if item.get("source_type") == "website" and item.get("url"):
                    u_key = item["url"].strip().lower()
                    norm_u = normalize_website_url(item["url"]).lower()
                    _WEBSITE_CACHE[u_key] = item
                    _WEBSITE_CACHE[norm_u] = item

        return {"success": True, "source": src, "count": len(repos), "repos": repos}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class RepoLookupRequest(BaseModel):
    url_or_name: str

@app.get("/api/craft-stack")
async def get_craft_stack():
    return {
        "success": True,
        "target_key": "studio:uiux-18",
        "meta": get_craft_stack_metadata(),
        "repos": UIUX_CRAFT_18_STACK,
    }


@app.post("/api/lookup-repo")
async def lookup_repo(req: RepoLookupRequest):
    try:
        raw = (req.url_or_name or "").strip()
        if is_uiux_craft_stack_target(raw):
            return {"success": True, "repo": get_craft_stack_metadata()}
        if is_github_repo_input(raw):
            repo_data = await asyncio.to_thread(fetch_repo_metadata, raw)
            if not repo_data or not repo_data.get("name"):
                raise HTTPException(status_code=400, detail="Could not parse GitHub repository")
            repo_data["source_type"] = "github"
            return {"success": True, "repo": repo_data}

        site_data = await fetch_website_research_async(raw)
        if not site_data or not site_data.get("url"):
            raise HTTPException(status_code=400, detail="Could not load website URL")
        _WEBSITE_CACHE[site_data["name"].lower()] = site_data
        _WEBSITE_CACHE[site_data["url"].lower()] = site_data
        return {"success": True, "repo": site_data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/script")
async def get_repo_script(req: ScriptRequest):
    try:
        raw_target = (req.repo_name or "").strip()
        if is_uiux_craft_stack_target(raw_target):
            craft_info = get_craft_stack_metadata()
            craft_excerpt = (
                craft_info.get("description", "")
                + "\n\n"
                + "\n".join(f"{x['idx']}. {x['name']} ({x['repo']}): {x['sub']}" for x in UIUX_CRAFT_18_STACK)
            )
            from pro_motion.scene_director import generate_pro_motion_plan
            eng = req.visual_engine if (req.visual_engine and req.visual_engine != "classic") else "cabinet_3d"
            plan = await asyncio.to_thread(
                generate_pro_motion_plan,
                craft_info,
                craft_excerpt,
                [],
                req.brand_text or "falconspido.com",
                req.promo_url or "falconspido.com",
                req.script_lang or "english",
                visual_engine=eng,
                edit_density=req.edit_density or "visual_first",
                cut_pace=req.cut_pace or "balanced",
            )
            return {
                "success": True,
                "repo_name": craft_info.get("name", "studio/uiux-18-craft"),
                "source_type": "github",
                "voiceover_script": plan["voiceover"],
                "post_caption": plan["caption"],
                "scenes": [
                    {
                        "index": i + 1,
                        "headline": str(sc.get("headline") or f"Scene {i+1}"),
                        "sub_text": str(sc.get("sub_text") or ""),
                        "vo_line": str(sc.get("vo_line") or ""),
                    }
                    for i, sc in enumerate(plan.get("scenes") or [])
                ],
            }
        is_web = (req.source_type == "website") or (not is_github_repo_input(raw_target))
        if is_web:
            norm_u = normalize_website_url(raw_target).lower()
            site_info = _WEBSITE_CACHE.get(raw_target.lower()) or _WEBSITE_CACHE.get(norm_u)
            if not site_info:
                site_info = await fetch_website_research_async(raw_target)
                _WEBSITE_CACHE[site_info["name"].lower()] = site_info
                _WEBSITE_CACHE[site_info["url"].lower()] = site_info
            # [PRO_MOTION_HOOK] Use punchy Hinglish/English Pro Motion preview when enabled
            if req.visual_engine and req.visual_engine != "classic":
                from pro_motion.scene_director import generate_pro_motion_plan
                plan = await asyncio.to_thread(
                    generate_pro_motion_plan,
                    site_info,
                    site_info.get("page_excerpt", ""),
                    [],
                    req.brand_text or "falconspido.com",
                    req.promo_url or site_info.get("domain") or "falconspido.com",
                    req.script_lang or "hinglish",
                    visual_engine=req.visual_engine or "editorial",
                    edit_density=req.edit_density or "visual_first",
                    cut_pace=req.cut_pace or "balanced",
                )
                return {
                    "success": True,
                    "repo_name": site_info.get("name", raw_target),
                    "source_type": "website",
                    "voiceover_script": plan["voiceover"],
                    "post_caption": plan["caption"],
                    "scenes": [
                        {
                            "index": i + 1,
                            "headline": str(sc.get("headline") or f"Scene {i+1}"),
                            "sub_text": str(sc.get("sub_text") or ""),
                            "vo_line": str(sc.get("vo_line") or ""),
                        }
                        for i, sc in enumerate(plan.get("scenes") or [])
                    ],
                }
            vo, caption = await asyncio.to_thread(
                generate_voiceover_script,
                site_info,
                site_info.get("page_excerpt", ""),
                script_mode=req.script_mode or "promo",
                promo_url=req.promo_url or site_info.get("domain") or "falconspido.com",
                brand_text=req.brand_text or "falconspido.com",
            )
            return {
                "success": True,
                "repo_name": site_info.get("name", raw_target),
                "source_type": "website",
                "voiceover_script": vo,
                "post_caption": caption
            }

        readme, repo_info = await asyncio.gather(
            asyncio.to_thread(fetch_repo_readme, raw_target),
            asyncio.to_thread(fetch_repo_metadata, raw_target),
        )
        # [PRO_MOTION_HOOK] Use punchy Hinglish/English Pro Motion preview when enabled
        if req.visual_engine and req.visual_engine != "classic":
            from pro_motion.scene_director import generate_pro_motion_plan
            plan = await asyncio.to_thread(
                generate_pro_motion_plan,
                repo_info,
                readme,
                [],
                req.brand_text or "falconspido.com",
                req.promo_url or "falconspido.com",
                req.script_lang or "hinglish",
                visual_engine=req.visual_engine or "editorial",
                edit_density=req.edit_density or "visual_first",
                cut_pace=req.cut_pace or "balanced",
            )
            return {
                "success": True,
                "repo_name": repo_info.get("name", raw_target),
                "source_type": "github",
                "voiceover_script": plan["voiceover"],
                "post_caption": plan["caption"],
                "scenes": [
                    {
                        "index": i + 1,
                        "headline": str(sc.get("headline") or f"Scene {i+1}"),
                        "sub_text": str(sc.get("sub_text") or ""),
                        "vo_line": str(sc.get("vo_line") or ""),
                    }
                    for i, sc in enumerate(plan.get("scenes") or [])
                ],
            }
        vo, caption = await asyncio.to_thread(
            generate_voiceover_script,
            repo_info,
            readme,
            script_mode=req.script_mode or "repo",
            promo_url=req.promo_url or "falconspido.com",
            brand_text=req.brand_text or "falconspido.com",
        )
        return {
            "success": True,
            "repo_name": repo_info.get("name", raw_target),
            "source_type": "github",
            "voiceover_script": vo,
            "post_caption": caption
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class LogoUpload(BaseModel):
    image_base64: str
    filename: Optional[str] = "custom_logo.png"

@app.post("/api/upload-logo")
async def upload_logo(payload: LogoUpload):
    try:
        import base64
        import re
        import time as _time
        data = payload.image_base64
        if "," in data:
            data = data.split(",", 1)[1]
        raw_bytes = base64.b64decode(data)
        base_name = os.path.basename(payload.filename or "custom_logo.png")
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", base_name).strip("_") or "custom_logo.png"
        if "." not in safe_name:
            safe_name += ".png"
        logos_dir = STATIC_DIR / "logos"
        logos_dir.mkdir(parents=True, exist_ok=True)
        unique_name = f"logo_{int(_time.time() * 1000)}_{safe_name}"
        file_path = logos_dir / unique_name
        with open(file_path, "wb") as f:
            f.write(raw_bytes)
        return {"success": True, "url": f"/static/logos/{unique_name}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def _execute_single_render(
    repo_name: str,
    settings: StudioRenderSettings,
    update_cb,
    custom_script: Optional[str] = None,
    custom_caption: Optional[str] = None,
    source_type: Optional[str] = None,
) -> dict:
    """Shared execution helper for both single render and sequential batch render."""
    from build_gittrend_reel import build_instant_gittrend_reel
    target_val = repo_name
    src_type = source_type or ("github" if is_github_repo_input(target_val) else "website")
    cached = None
    if src_type == "website":
        norm_u = normalize_website_url(target_val).lower()
        cached = _WEBSITE_CACHE.get(target_val.lower()) or _WEBSITE_CACHE.get(norm_u)
        if cached and cached.get("url"):
            target_val = cached["url"]
    return asyncio.run(build_instant_gittrend_reel(
        repo_target=target_val,
        voice_name=settings.voice_name,
        emotion_style=settings.emotion_style,
        scroll_speed=settings.scroll_speed,
        brand_enabled=settings.brand_enabled,
        brand_type=settings.brand_type,
        brand_text=settings.brand_text,
        brand_image_url=settings.brand_image_url,
        brand_x=settings.brand_x,
        brand_y=settings.brand_y,
        brand_scale=settings.brand_scale,
        brand_opacity=settings.brand_opacity,
        brand_style=settings.brand_style,
        brand_font=settings.brand_font,
        brand_color=settings.brand_color,
        custom_script=custom_script,
        custom_caption=custom_caption,
        source_type=src_type,
        script_mode=settings.script_mode,
        promo_url=settings.promo_url,
        prefetched_site_info=cached,
        sync_to_downloads=settings.sync_to_downloads,
        bg_theme=settings.bg_theme,
        caption_style=settings.caption_style,
        progress_callback=update_cb,
        # [PRO_MOTION_HOOK]
        visual_engine=settings.visual_engine,
        script_lang=settings.script_lang,
        audio_fx=settings.audio_fx,
        mascot_mode=settings.mascot_mode,
        fx_preset=settings.fx_preset,
        aspect_ratio=settings.aspect_ratio,
        edit_density=settings.edit_density,
        cut_pace=settings.cut_pace,
        enhance_assets=settings.enhance_assets,
    ))


def run_render_task(req: RenderRequest):
    global job_progress
    job_progress["status"] = "rendering"
    job_progress["percentage"] = 5
    job_progress["message"] = "Starting render..."
    job_progress["result"] = None
    job_progress["error"] = None

    def update_cb(pct, msg):
        job_progress["percentage"] = pct
        job_progress["message"] = msg

    try:
        result = _execute_single_render(
            repo_name=req.repo_name,
            settings=req,
            update_cb=update_cb,
            custom_script=req.custom_script,
            custom_caption=req.custom_caption,
            source_type=req.source_type,
        )
        job_progress["status"] = "completed"
        job_progress["percentage"] = 100
        job_progress["message"] = "Reel rendered successfully!"
        job_progress["result"] = result
    except Exception as e:
        job_progress["status"] = "failed"
        job_progress["error"] = str(e)
        job_progress["message"] = f"Render failed: {e}"


def run_batch_render_task(req: BatchRenderRequest):
    global job_progress, batch_state
    items = batch_state["items"]
    total = len(items)
    try:
        for idx, entry in enumerate(items):
            if batch_state["stop_requested"]:
                for rem in items[idx:]:
                    rem["status"] = "cancelled"
                batch_state["status"] = "cancelled"
                break

            batch_state["current_index"] = idx
            batch_state["current_target"] = entry["repo_name"]
            entry["status"] = "rendering"

            job_progress["status"] = "rendering"
            job_progress["percentage"] = 5
            job_progress["message"] = f"[Batch {idx + 1}/{total}] Starting {entry['repo_name']}..."
            job_progress["result"] = None
            job_progress["error"] = None

            def update_cb(pct, msg, _idx=idx, _total=total, _name=entry["repo_name"]):
                job_progress["percentage"] = pct
                job_progress["message"] = f"[Batch {_idx + 1}/{_total} · {_name}] {msg}"

            try:
                res = _execute_single_render(
                    repo_name=entry["repo_name"],
                    settings=req,
                    update_cb=update_cb,
                    source_type=entry.get("source_type"),
                )
                entry["status"] = "completed"
                entry["video_filename"] = res.get("video_filename", "")
                batch_state["completed"] += 1
                job_progress["result"] = res
            except Exception as item_err:
                entry["status"] = "failed"
                entry["error"] = str(item_err)
                batch_state["failed"] += 1
                print(f"[Batch] Item {entry['repo_name']} failed: {item_err}")

        if not batch_state["stop_requested"]:
            batch_state["status"] = "completed"
        job_progress["status"] = "completed" if batch_state["completed"] > 0 else "failed"
        job_progress["percentage"] = 100
        job_progress["message"] = f"Batch finished: {batch_state['completed']}/{total} rendered ({batch_state['failed']} failed)."
        if batch_state["completed"] == 0 and batch_state["failed"] > 0:
            job_progress["error"] = items[0].get("error") or "All batch items failed."
    finally:
        batch_state["active"] = False


@app.post("/api/render")
async def start_render(req: RenderRequest, bg_tasks: BackgroundTasks):
    global job_progress
    if job_progress["status"] == "rendering" or batch_state["active"]:
        return {"success": False, "message": "A render job is already running."}

    # Reset progress state synchronously before background task starts so initial poll never sees stale completed result
    job_progress["status"] = "rendering"
    job_progress["percentage"] = 5
    job_progress["message"] = "Starting render..."
    job_progress["result"] = None
    job_progress["error"] = None

    bg_tasks.add_task(run_render_task, req)
    return {"success": True, "message": "Render task initiated."}

@app.post("/api/batch-render")
async def start_batch_render(req: BatchRenderRequest, bg_tasks: BackgroundTasks):
    global job_progress, batch_state
    if job_progress["status"] == "rendering" or batch_state["active"]:
        return {"success": False, "message": "A render job is already running."}
    clean_targets = [t for t in (req.targets or []) if (t.repo_name or "").strip()]
    if not clean_targets:
        return {"success": False, "message": "Batch queue is empty."}

    batch_state = {
        "active": True,
        "status": "rendering",
        "total": len(clean_targets),
        "completed": 0,
        "failed": 0,
        "current_index": 0,
        "current_target": clean_targets[0].repo_name,
        "stop_requested": False,
        "items": [
            {
                "repo_name": t.repo_name.strip(),
                "source_type": t.source_type,
                "status": "queued",
                "video_filename": "",
                "error": "",
            }
            for t in clean_targets
        ],
    }
    job_progress["status"] = "rendering"
    job_progress["percentage"] = 5
    job_progress["message"] = f"Initiating Batch Queue ({len(clean_targets)} reels)..."
    job_progress["result"] = None
    job_progress["error"] = None

    bg_tasks.add_task(run_batch_render_task, req)
    return {"success": True, "total": len(clean_targets), "message": "Batch queue started."}

@app.get("/api/batch-progress")
async def get_batch_progress():
    return {"batch": batch_state, "job_progress": job_progress}

@app.post("/api/batch-cancel")
async def cancel_batch_render():
    if not batch_state["active"]:
        return {"success": False, "message": "No active batch queue."}
    batch_state["stop_requested"] = True
    return {"success": True, "message": "Cancel requested — remaining queued items will stop after current reel."}

@app.get("/api/progress")
async def get_progress():
    return job_progress

@app.get("/api/videos")
async def list_videos():
    videos = []
    for f in sorted(OUTPUT_DIR.glob("*.mp4"), key=os.path.getmtime, reverse=True):
        cap_name = f.name[:-len("_viral_reel.mp4")] + "_caption.txt" if f.name.endswith("_viral_reel.mp4") else ""
        cap_exists = bool(cap_name and (OUTPUT_DIR / cap_name).exists())
        videos.append({
            "filename": f.name,
            "url": f"/output/{f.name}?t={int(f.stat().st_mtime * 1000)}",
            "size_mb": round(f.stat().st_size / (1024*1024), 2),
            "created": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "has_caption": cap_exists,
            "caption_filename": cap_name if cap_exists else "",
        })
    return {"videos": videos}

@app.get("/api/caption/{filename}")
async def get_video_caption(filename: str):
    safe_name = os.path.basename(filename or "")
    if safe_name != filename or not safe_name.endswith("_caption.txt"):
        raise HTTPException(status_code=400, detail="Invalid caption filename")
    cap_path = (OUTPUT_DIR / safe_name).resolve()
    if cap_path.parent != OUTPUT_DIR.resolve() or not cap_path.exists():
        raise HTTPException(status_code=404, detail="Caption file not found")
    return {"success": True, "filename": safe_name, "caption": cap_path.read_text(encoding="utf-8")}

@app.delete("/api/videos/{filename}")
async def delete_video_asset(filename: str):
    safe_name = os.path.basename(filename or "")
    if safe_name != filename or not safe_name.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Invalid video filename")
    mp4_path = (OUTPUT_DIR / safe_name).resolve()
    if mp4_path.parent != OUTPUT_DIR.resolve() or not mp4_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found")
    mp4_path.unlink()
    if safe_name.endswith("_viral_reel.mp4"):
        cap_name = safe_name[:-len("_viral_reel.mp4")] + "_caption.txt"
        cap_path = (OUTPUT_DIR / cap_name).resolve()
        if cap_path.parent == OUTPUT_DIR.resolve() and cap_path.exists():
            cap_path.unlink()
    return {"success": True, "deleted": safe_name}

import socket

def get_lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

@app.get("/api/network-info")
async def get_network_info():
    ip = get_lan_ip()
    return {
        "local_url": "http://127.0.0.1:8000",
        "lan_url": f"http://{ip}:8000",
        "lan_ip": ip,
        "port": 8000
    }


# ============================================================================
# TAB 3: NEWS & CREATOR COMMENTARY REEL STUDIO (ISOLATED STATE & PIPELINE)
# ============================================================================
NEWS_UPLOADS_DIR = TEMP_DIR / "news_uploads"
NEWS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

news_job_progress: Dict[str, object] = {
    "status": "idle",
    "percentage": 0,
    "message": "Ready.",
    "result": None,
    "error": None,
}


class NewsAnalyzeRequest(BaseModel):
    video_path: str = ""
    topic_text: str = ""
    credit_handle: str = ""
    watermark_text: str = "falconspido.com"
    niche: str = "Startups, Tech & Current Affairs"
    preserve_exact: bool = False


class NewsUrlResearchRequest(BaseModel):
    url_or_repo: str
    video_path: str = ""
    credit_handle: str = ""
    watermark_text: str = "falconspido.com"
    niche: str = "Startups, Tech & Current Affairs"
    preserve_exact: bool = False


class NewsRenderRequest(BaseModel):
    video_path: str
    theme_id: str = "crimson_pulse"
    watermark_text: str = "falconspido.com"
    show_watermark: bool = True
    watermark_pos: str = "top-right"
    watermark_bg_style: str = "theme"
    watermark_logo_url: str = ""
    watermark_x_pct: Optional[float] = None
    watermark_y_pct: Optional[float] = None
    watermark_scale: float = 1.0
    top_banner_text: str = ""
    top_banner_x_pct: Optional[float] = None
    top_banner_y_pct: Optional[float] = None
    kicker_text: str = "TRENDING:"
    kicker_x_pct: Optional[float] = None
    kicker_y_pct: Optional[float] = None
    highlight_headline: str = ""
    highlight_x_pct: Optional[float] = None
    highlight_y_pct: Optional[float] = None
    main_headline: str = ""
    headline_x_pct: Optional[float] = None
    headline_y_pct: Optional[float] = None
    sub_quote: str = ""
    quote_x_pct: Optional[float] = None
    quote_y_pct: Optional[float] = None
    credit_handle: str = ""
    caption_full: str = ""
    inset_image_url: str = ""
    show_inset: bool = True
    inset_shape: str = "circle"
    inset_x_pct: Optional[float] = None
    inset_y_pct: Optional[float] = None
    inset_size_px: int = 356
    arrow_style: str = "arc_45"
    arrow_x_pct: Optional[float] = None
    arrow_y_pct: Optional[float] = None
    arrow_rotate: float = 0.0
    arrow_scale: float = 1.0
    arrow_flip: bool = False
    arrow_curve: float = 0.0
    fit_mode: str = "cover"
    sync_to_downloads: bool = False
    voice_mode: str = "keep_original"
    voice_name: str = "Puck"
    emotion_style: str = "high-energy viral storytelling"
    voiceover_text: str = ""
    scrim_color: str = "black"
    scrim_x_pct: Optional[float] = None
    scrim_y_pct: Optional[float] = None
    scrim_w_pct: float = 100.0
    scrim_h_pct: float = 43.75
    scrim_opacity: float = 1.0


def _is_allowed_local_video(p: Optional[Path]) -> bool:
    if not p or not p.is_file():
        return False
    allowed_roots = [
        (Path.home() / "Downloads").resolve(),
        OUTPUT_DIR.resolve(),
        NEWS_UPLOADS_DIR.resolve(),
    ]
    rp = p.resolve()
    return any(root == rp.parent or root in rp.parents for root in allowed_roots)


@app.get("/api/news-creator/meta")
async def news_creator_meta():
    return {
        "themes": list(NEWS_CREATOR_THEMES.values()),
        "local_videos": list_local_candidate_videos(),
        "default_watermark": "falconspido.com",
        "disclaimer": COPYRIGHT_DISCLAIMER,
    }


@app.post("/api/news-creator/upload-video")
async def news_creator_upload_video(file: UploadFile = File(...)):
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(file.filename or "upload.mp4").name)
    if not safe_name.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
        safe_name += ".mp4"
    dst = NEWS_UPLOADS_DIR / f"{int(datetime.now().timestamp())}_{safe_name}"
    with open(dst, "wb") as out_f:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            out_f.write(chunk)
    return {"success": True, "path": str(dst.resolve()), "name": dst.name}


@app.post("/api/news-creator/upload-inset")
async def news_creator_upload_inset(file: UploadFile = File(...)):
    raw = await file.read(8 * 1024 * 1024)
    ext = Path(file.filename or "inset.jpg").suffix.lower().lstrip(".") or "jpeg"
    mime = (
        "image/svg+xml" if ext == "svg"
        else ("image/png" if ext == "png" else ("image/webp" if ext == "webp" else "image/jpeg"))
    )
    import base64
    return {"success": True, "data_uri": f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"}


@app.get("/api/news-creator/video-stream")
async def news_creator_video_stream(path: str):
    resolved = resolve_video_path(path)
    if not _is_allowed_local_video(resolved):
        raise HTTPException(status_code=404, detail="Video not found in Downloads, Output, or Uploads.")
    return FileResponse(str(resolved), media_type="video/mp4")


@app.post("/api/news-creator/analyze")
async def news_creator_analyze(req: NewsAnalyzeRequest):
    if req.video_path:
        rp = resolve_video_path(req.video_path)
        if not _is_allowed_local_video(rp):
            raise HTTPException(status_code=400, detail="Selected video path is not accessible.")
    try:
        res = await asyncio.to_thread(
            analyze_news_creator_source,
            video_path_str=req.video_path,
            topic_text=req.topic_text,
            credit_handle=req.credit_handle,
            watermark_text=req.watermark_text,
            niche=req.niche,
            preserve_exact=req.preserve_exact,
        )
        return {"success": True, **res}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


def _extract_og_image_from_url(url: str) -> str:
    """Quick best-effort meta og:image / twitter:image lookup for website URLs."""
    try:
        import re
        import urllib.request
        from urllib.parse import urljoin
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            html = resp.read(160_000).decode("utf-8", errors="ignore")
        for pat in (
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
        ):
            m = re.search(pat, html, re.IGNORECASE)
            if m and m.group(1).strip():
                return urljoin(url, m.group(1).strip())
    except Exception:
        pass
    return ""


@app.post("/api/news-creator/research-url")
async def news_creator_research_url(req: NewsUrlResearchRequest):
    raw_target = (req.url_or_repo or "").strip()
    if not raw_target:
        raise HTTPException(status_code=400, detail="Please enter a GitHub repo, website URL, or link.")
    if req.video_path:
        rp = resolve_video_path(req.video_path)
        if not _is_allowed_local_video(rp):
            raise HTTPException(status_code=400, detail="Selected video path is not accessible.")
    try:
        import re
        extra_imgs: List[str] = []
        auto_credit = (req.credit_handle or "").strip()

        if is_uiux_craft_stack_target(raw_target):
            craft_info = get_craft_stack_metadata()
            source_type = "github"
            canonical_target = craft_info.get("name") or "studio/uiux-18-craft"
            craft_lines = "\n".join(
                f"{x['idx']}. {x['name']} ({x['repo']}): {x['sub']}"
                for x in UIUX_CRAFT_18_STACK[:10]
            )
            topic_summary = (
                f"{canonical_target}: {craft_info.get('description', '')}\n\n"
                f"Top Included UI/UX Repos:\n{craft_lines}"
            )
        elif is_github_repo_input(raw_target):
            source_type = "github"
            readme, repo_info = await asyncio.gather(
                asyncio.to_thread(fetch_repo_readme, raw_target),
                asyncio.to_thread(fetch_repo_metadata, raw_target),
            )
            canonical_target = repo_info.get("name") or raw_target
            desc = repo_info.get("description") or ""
            stars = repo_info.get("total_stars") or ""
            forks = repo_info.get("total_forks") or ""
            lang = repo_info.get("language") or ""
            homepage = repo_info.get("homepage") or ""
            repo_url = repo_info.get("url") or f"https://github.com/{canonical_target}"
            avatar = (repo_info.get("avatar_url") or "").strip()
            if avatar.startswith("http"):
                extra_imgs.append(avatar)
            if "/" in canonical_target:
                extra_imgs.append(f"https://opengraph.githubassets.com/1/{canonical_target}")
                if not auto_credit:
                    auto_credit = f"@{canonical_target.split('/')[0]}"

            clean_readme = re.sub(r"<[^>]+>", " ", readme or "")
            clean_readme = re.sub(r"[#*`>\[\]]+", " ", clean_readme)
            clean_readme = re.sub(r"\s+", " ", clean_readme).strip()[:1200]
            stats_line = " | ".join(
                p for p in [
                    f"Stars: {stars}" if stars else "",
                    f"Forks: {forks}" if forks else "",
                    f"Stack: {lang}" if lang else "",
                    f"Live: {homepage}" if homepage else "",
                ] if p
            )
            topic_summary = (
                f"GitHub Repo {canonical_target} ({repo_url}): {desc}\n"
                + (f"{stats_line}\n" if stats_line else "")
                + (f"Key Details: {clean_readme}" if clean_readme else "")
            ).strip()
        else:
            source_type = "website"
            norm_url = normalize_website_url(raw_target)
            site_info = _WEBSITE_CACHE.get(norm_url)
            if not site_info:
                site_info = await fetch_website_research_async(raw_target)
                _WEBSITE_CACHE[norm_url] = site_info
                if site_info.get("url"):
                    _WEBSITE_CACHE[site_info["url"]] = site_info
            canonical_target = site_info.get("url") or norm_url
            title = site_info.get("title") or site_info.get("name") or canonical_target
            domain = site_info.get("domain") or ""
            desc = site_info.get("description") or ""
            excerpt = (site_info.get("page_excerpt") or "").strip()[:1200]
            og_img = await asyncio.to_thread(_extract_og_image_from_url, canonical_target)
            if og_img.startswith("http"):
                extra_imgs.append(og_img)
            if domain:
                extra_imgs.append(f"https://www.google.com/s2/favicons?domain={domain}&sz=256")
                if not auto_credit:
                    auto_credit = domain
            topic_summary = (
                f"{title}" + (f" ({domain})" if domain else "") + (f": {desc}" if desc else "") + "\n"
                + (f"\n{excerpt}" if excerpt else "")
            ).strip()

        res = await asyncio.to_thread(
            analyze_news_creator_source,
            video_path_str=req.video_path,
            topic_text=topic_summary,
            credit_handle=auto_credit,
            watermark_text=req.watermark_text,
            niche=req.niche,
            preserve_exact=req.preserve_exact,
        )
        merged_imgs: List[str] = []
        seen_urls = set()
        for u in [*extra_imgs, *(res.get("suggested_images") or [])]:
            if u and u not in seen_urls:
                seen_urls.add(u)
                merged_imgs.append(u)
            if len(merged_imgs) >= 8:
                break
        res["suggested_images"] = merged_imgs
        if merged_imgs and not res.get("selected_inset"):
            res["selected_inset"] = merged_imgs[0]
        elif extra_imgs and extra_imgs[0]:
            res["selected_inset"] = extra_imgs[0]

        return {
            "success": True,
            "source_type": source_type,
            "repo_name": canonical_target,
            "topic_summary": topic_summary,
            **res,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


async def _run_news_creator_task(req: NewsRenderRequest):
    global news_job_progress
    try:
        def on_prog(pct: int, msg: str):
            news_job_progress["status"] = "rendering"
            news_job_progress["percentage"] = pct
            news_job_progress["message"] = msg

        res = await render_news_creator_reel(req.dict(), progress_callback=on_prog)
        news_job_progress["status"] = "completed"
        news_job_progress["percentage"] = 100
        news_job_progress["message"] = "High-Quality 1080x1920 Creator Reel Ready!"
        news_job_progress["result"] = res
    except Exception as exc:
        news_job_progress["status"] = "failed"
        news_job_progress["error"] = str(exc)
        news_job_progress["message"] = f"Error: {exc}"


@app.post("/api/news-creator/render")
async def news_creator_render(req: NewsRenderRequest, bg_tasks: BackgroundTasks):
    global news_job_progress
    if news_job_progress["status"] == "rendering":
        return {"success": False, "message": "A Creator Reel render is already running."}
    rp = resolve_video_path(req.video_path)
    if not _is_allowed_local_video(rp):
        raise HTTPException(status_code=400, detail="Please choose a valid video from Downloads or upload one.")
    news_job_progress = {
        "status": "rendering",
        "percentage": 5,
        "message": "Starting HD Creator Reel compositor...",
        "result": None,
        "error": None,
    }
    bg_tasks.add_task(_run_news_creator_task, req)
    return {"success": True, "message": "Creator Reel render started."}


@app.get("/api/news-creator/progress")
async def news_creator_progress():
    return news_job_progress

# Root PWA and Static Endpoints
@app.get("/manifest.json", response_class=FileResponse)
async def serve_manifest():
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")

@app.get("/sw.js", response_class=FileResponse)
async def serve_sw():
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript", headers={"Service-Worker-Allowed": "/"})

@app.get("/favicon.ico", response_class=FileResponse)
async def serve_favicon():
    return FileResponse(STATIC_DIR / "icon-192.png", media_type="image/png")

@app.get("/showcase", response_class=FileResponse)
@app.get("/caption-showcase", response_class=FileResponse)
@app.get("/caption_showcase.html", response_class=FileResponse)
async def serve_showcase():
    return FileResponse(STATIC_DIR / "caption_showcase.html")

# Mount static and output folders
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/output", StaticFiles(directory=str(OUTPUT_DIR)), name="output")

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    build_id = get_studio_build_id()
    html_text = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    html_text = (
        html_text
        .replace('href="/static/style.css"', f'href="/static/style.css?v={build_id}"')
        .replace('src="/static/app.js"', f'src="/static/app.js?v={build_id}"')
        .replace('href="/manifest.json"', f'href="/manifest.json?v={build_id}"')
    )
    return HTMLResponse(
        content=html_text,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )

if __name__ == "__main__":
    import uvicorn
    lan_ip = get_lan_ip()
    print("=" * 60)
    print("🚀 FondPeace Studio Server Online (Multi-Device Enabled)")
    print(f"🖥️  Local Machine:  http://127.0.0.1:8000")
    print(f"📱 Phone & LAN:    http://{lan_ip}:8000")
    print("=" * 60)
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)

