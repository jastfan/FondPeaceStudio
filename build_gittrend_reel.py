import os
import re
import sys
import json
import html as html_lib
import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
import imageio_ffmpeg
from mutagen.mp3 import MP3
import whisper
import cv2
from playwright.async_api import async_playwright
import subprocess

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Environment & Paths
ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
ffmpeg_dir = str(Path(ffmpeg_path).parent)
os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

BASE_DIR = Path(r"C:\Users\hp\.gemini\antigravity-ide\scratch\FondPeaceRepos")
OUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"
OUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

_CACHED_WHISPER_MODEL = None

def get_whisper_model():
    global _CACHED_WHISPER_MODEL
    if _CACHED_WHISPER_MODEL is None:
        print("🧠 Pre-loading Whisper AI model into memory...")
        _CACHED_WHISPER_MODEL = whisper.load_model("base")
    return _CACHED_WHISPER_MODEL

from config import (
    DEFAULT_DEEPMIND_VOICE,
    NORMAL_SCROLL_SPEED_PPS,
    INITIAL_HOLD_SEC,
    get_silent_subprocess_kwargs,
    install_silent_subprocess_hook,
)

install_silent_subprocess_hook()
from trending_fetcher import (
    fetch_trending_repos,
    fetch_repo_readme,
    fetch_repo_metadata,
    fetch_repo_readme_details,
)
from website_fetcher import (
    is_github_repo_input,
    fetch_website_research_async,
    normalize_website_url,
    website_display_name,
)
from script_generator import generate_voiceover_script
from tts_engine import generate_voiceover_audio
from asset_normalizer import (
    normalize_github_readme_html,
    enable_markdown_in_html,
    preprocess_readme_source,
    postprocess_readme_html,
)
from caption_aligner import build_grounded_karaoke_chunks

STAGE_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Reel Stage</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 0;
      overflow: hidden;
      background: #070913;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif;
      display: flex;
      justify-content: center;
      align-items: center;
      height: 1280px;
      width: 720px;
    }

    #reel-stage {
      width: 720px;
      height: 1280px;
      background: STAGE_BG_GRADIENT;
      display: flex;
      justify-content: center;
      align-items: center;
      position: relative;
      opacity: 1;
    }

    #mockup-window {
      width: 654px;
      height: 1184px;
      background-color: #0d1117;
      border-radius: 24px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.4);
      border: 1px solid rgba(255, 255, 255, 0.12);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      position: relative;
    }

    /* Chrome Titlebar */
    #chrome-titlebar {
      height: 38px;
      background-color: #161b22;
      display: flex;
      align-items: center;
      padding: 0 12px;
      gap: 8px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    }

    .window-controls .control-dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: #30363d;
    }

    .chrome-tab {
      height: 28px;
      background-color: #0d1117;
      border-radius: 8px 8px 0 0;
      display: flex;
      align-items: center;
      padding: 0 10px;
      gap: 6px;
      font-size: 11px;
      color: #c9d1d9;
      max-width: 230px;
    }

    .tab-title {
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .tab-close {
      color: #8b949e;
      font-size: 14px;
      margin-left: 4px;
    }

    .tab-add {
      color: #8b949e;
      font-size: 16px;
      margin-left: 2px;
    }

    /* Chrome Addressbar */
    #chrome-addressbar {
      height: 44px;
      background-color: #161b22;
      display: flex;
      align-items: center;
      padding: 0 12px;
      gap: 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }

    .nav-btns {
      display: flex;
      gap: 8px;
      color: #8b949e;
      font-size: 13px;
    }

    .url-bar {
      flex: 1;
      height: 30px;
      background-color: #0d1117;
      border-radius: 15px;
      border: 1px solid #30363d;
      display: flex;
      align-items: center;
      padding: 0 10px;
      gap: 8px;
      color: #c9d1d9;
      font-size: 11.5px;
    }

    .url-text {
      flex: 1;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .url-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .btn-install {
      background: #1f6feb;
      color: #ffffff;
      padding: 2px 8px;
      border-radius: 10px;
      font-size: 10px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 4px;
    }

    .action-icon {
      color: #8b949e;
      font-size: 12px;
    }

    .avatar-dot {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: #484f58;
    }

    /* Secondary Tabs */
    #secondary-tabs {
      height: 38px;
      background-color: #0d1117;
      display: flex;
      align-items: center;
      padding: 0 16px;
      gap: 18px;
      border-bottom: 1px solid #21262d;
      font-size: 12px;
      color: #8b949e;
      font-weight: 500;
    }

    .sub-tab.active {
      color: #f0f6fc;
      font-weight: 600;
      border-bottom: 2px solid #f78166;
      padding-bottom: 8px;
      margin-bottom: -8px;
    }

    .sub-tab-menu {
      margin-left: auto;
      font-size: 14px;
      color: #8b949e;
    }

    /* README Viewport */
    #readme-viewport {
      flex: 1;
      overflow-y: scroll;
      scroll-behavior: auto;
      padding: 24px 28px;
      background-color: #0d1117;
      color: #c9d1d9;
    }

    #readme-viewport::-webkit-scrollbar {
      display: none;
    }

    /* GitHub Markdown Dark Styling */
    .markdown-body {
      font-size: 14px;
      line-height: 1.6;
      color: #c9d1d9;
    }
    .markdown-body h1, .markdown-body h2, .markdown-body h3 {
      color: #f0f6fc;
      border-bottom: 1px solid #21262d;
      padding-bottom: 0.3em;
      margin-top: 24px;
      margin-bottom: 16px;
    }
    .markdown-body h1 { font-size: 1.8em; text-align: center; }
    .markdown-body h2 { font-size: 1.4em; }
    .markdown-body h3 { font-size: 1.2em; }
    .markdown-body p { margin-top: 0; margin-bottom: 16px; }
    .markdown-body a { color: #58a6ff; text-decoration: none; }
    .markdown-body a:hover { text-decoration: underline; }
    .markdown-body img { max-width: 100%; border-radius: 6px; }
    .markdown-body pre {
      background-color: #161b22;
      border-radius: 6px;
      padding: 16px;
      overflow: auto;
      font-size: 85%;
      border: 1px solid #30363d;
    }
    .markdown-body code {
      background-color: rgba(110,118,129,0.4);
      padding: 0.2em 0.4em;
      border-radius: 6px;
      font-size: 85%;
    }
    .markdown-body pre code {
      background-color: transparent;
      padding: 0;
    }
    .markdown-body table {
      border-collapse: collapse;
      width: 100%;
      margin-bottom: 16px;
    }
    .markdown-body th, .markdown-body td {
      border: 1px solid #30363d;
      padding: 6px 13px;
    }
    .markdown-body tr:nth-child(2n) {
      background-color: #161b22;
    }
    .markdown-body blockquote {
      margin: 0 0 16px 0;
      padding: 4px 16px;
      color: #8b949e;
      border-left: 0.25em solid #30363d;
    }
    .markdown-body kbd {
      background-color: #161b22;
      border: 1px solid #30363d;
      border-radius: 6px;
      box-shadow: inset 0 -1px 0 #30363d;
      color: #f0f6fc;
      display: inline-block;
      font-size: 11px;
      line-height: 12px;
      padding: 3px 5px;
      vertical-align: middle;
    }
    .markdown-body details {
      background: rgba(22, 27, 34, 0.6);
      border: 1px solid #30363d;
      border-radius: 8px;
      padding: 8px 12px;
      margin-bottom: 14px;
    }
    .markdown-body details summary {
      cursor: pointer;
      font-weight: 600;
      color: #f0f6fc;
    }
    .task-list-item {
      list-style: none;
      margin-left: -18px;
    }
    .task-checkbox {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 15px;
      height: 15px;
      border-radius: 4px;
      border: 1px solid #30363d;
      background: #0d1117;
      font-size: 10px;
      margin-right: 6px;
      vertical-align: middle;
    }
    .task-checkbox.checked {
      background: #238636;
      border-color: #2ea043;
      color: #ffffff;
      font-weight: 700;
    }

    /* GitHub Flavored Markdown Alerts ([!NOTE], [!TIP], [!IMPORTANT], [!WARNING], [!CAUTION]) */
    .markdown-alert {
      padding: 10px 14px;
      margin-bottom: 16px;
      border-left: 4px solid #30363d;
      border-radius: 0 8px 8px 0;
      background: rgba(22, 27, 34, 0.85);
    }
    .markdown-alert-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-weight: 700;
      font-size: 13px;
      margin: 0 0 6px 0 !important;
    }
    .markdown-alert-note { border-left-color: #1f6feb; }
    .markdown-alert-note .markdown-alert-title { color: #58a6ff; }
    .markdown-alert-tip { border-left-color: #238636; }
    .markdown-alert-tip .markdown-alert-title { color: #3fb950; }
    .markdown-alert-important { border-left-color: #8957e5; }
    .markdown-alert-important .markdown-alert-title { color: #a371f7; }
    .markdown-alert-warning { border-left-color: #d29922; }
    .markdown-alert-warning .markdown-alert-title { color: #d29922; }
    .markdown-alert-caution { border-left-color: #da3633; }
    .markdown-alert-caution .markdown-alert-title { color: #f85149; }

    /* Mermaid Diagrams & Syntax Highlighting */
    .mermaid {
      background: #161b22;
      border: 1px solid #30363d;
      border-radius: 10px;
      padding: 12px;
      margin-bottom: 16px;
      text-align: center;
      overflow: hidden;
    }
    .mermaid svg {
      max-width: 100%;
      height: auto;
    }

    /* Hormozi Captions Container (Elevated Social Safe Zone for IG / YT Shorts / FB Reels) */
    #caption-container {
      position: absolute;
      bottom: 350px;
      left: 0;
      right: 0;
      display: flex;
      justify-content: center;
      padding: 0 50px;
      pointer-events: none;
      z-index: 9999;
      transform: translateZ(0);
      will-change: transform;
    }

    #caption-box {
      CAPTION_BOX_CSS
    }

    #caption-text {
      CAPTION_TEXT_CSS
    }

    .hl-yellow {
      CAPTION_HL_CSS
    }
  </style>
  HEAD_EXTRA_ASSETS
</head>
<body>
  <div id="reel-stage">
    <div id="mockup-window">
      <!-- Chrome Title Bar -->
      <div id="chrome-titlebar">
        <div class="window-controls">
          <span class="control-dot"></span>
        </div>
        <div class="chrome-tab">
          <svg class="gh-icon" height="14" viewBox="0 0 16 16" width="14" fill="#8b949e"><path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9 1.09 1.48.42.69 1.54.49 2.05.37.01.68.01 1.25.01 1.44 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"></path></svg>
          <span class="tab-title">GitHub - REPO_NAME</span>
          <span class="tab-close">×</span>
        </div>
        <span class="tab-add">+</span>
      </div>

      <!-- Chrome Address Bar -->
      <div id="chrome-addressbar">
        <div class="nav-btns">
          <span class="nav-arrow">←</span>
          <span class="nav-arrow">→</span>
          <span class="nav-refresh">↻</span>
        </div>
        <div class="url-bar">
          <svg class="lock-icon" height="12" viewBox="0 0 16 16" width="12" fill="#8b949e"><path d="M4 4v2h-.5A1.5 1.5 0 0 0 2 7.5v6A1.5 1.5 0 0 0 3.5 15h9a1.5 1.5 0 0 0 1.5-1.5v-6A1.5 1.5 0 0 0 12.5 6H12V4a4 4 0 0 0-8 0Zm6.5 2H5.5V4a2.5 2.5 0 0 1 5 0v2Z"></path></svg>
          <span class="url-text">REPO_URL</span>
          <div class="url-actions">
            <span class="btn-install">
              <svg height="11" viewBox="0 0 16 16" width="11" fill="currentColor"><path d="M2.75 14A1.75 1.75 0 0 1 1 12.25v-2.5a.75.75 0 0 1 1.5 0v2.5c0 .138.112.25.25.25h10.5a.25.25 0 0 1 .25-.25v-2.5a.75.75 0 0 1 1.5 0v2.5A1.75 1.75 0 0 1 13.25 14Z"></path><path d="M7.25 1.75a.75.75 0 0 1 1.5 0v7.69l2.72-2.72a.75.75 0 1 1 1.06 1.06l-4 4a.75.75 0 0 1-1.06 0l-4-4a.75.75 0 0 1 1.06-1.06l2.72 2.72Z"></path></svg>
              Install
            </span>
            <span class="action-icon">★</span>
            <span class="avatar-dot"></span>
          </div>
        </div>
      </div>

      <!-- Secondary Tab Bar -->
      <div id="secondary-tabs">
        <div class="sub-tab active">README</div>
        <div class="sub-tab">Contributing</div>
        <div class="sub-tab">LICENSE_TAB_LABEL</div>
        <div class="sub-tab">Security</div>
        <div class="sub-tab-menu">☰</div>
      </div>

      <!-- Content Viewport (Starts Directly with README!) -->
      <div id="readme-viewport">
        <div id="readme-content-slot" class="markdown-body">
          README_HTML_CONTENT
        </div>
      </div>
    </div> <!-- /#mockup-window -->

    <!-- Dynamic Hormozi Captions Container (Isolated Composite Overlay) -->
    <div id="caption-container">
      <div id="caption-box">
        <span id="caption-text">START_CAPTION</span>
      </div>
    </div>

    <!-- Calibration Sync Marker: triggers frame-accurate video/audio alignment -->
    <div id="sync-marker" style="position: absolute; top: 0; left: 0; width: 16px; height: 16px; background: transparent; z-index: 99999999;"></div>

    <!-- User Custom Draggable Branding Overlay (Global Canvas Layer) -->
    USER_BRANDING_HTML

  </div> <!-- /#reel-stage -->

  <script>
    window.timelineChunks = CHUNKS_JSON_DATA;
    window.totalAnimTime = TOTAL_ANIM_TIME;
    window.animStartTime = null;
    window.animationActive = false;

    const viewport = document.getElementById('readme-viewport');
    const captionBox = document.getElementById('caption-box');
    const captionText = document.getElementById('caption-text');
    const reelStage = document.getElementById('reel-stage');

    function updateFrame(timestamp) {
      if (!window.animationActive) return;
      if (!window.animStartTime) {
        window.animStartTime = timestamp;
      }
      const rawElapsed = (timestamp - window.animStartTime) / 1000;
      const markerWarmup = 0.32;

      // Hide neon green sync marker right after 320ms warmup so output video starts cleanly with zero green square
      if (rawElapsed >= markerWarmup) {
        const marker = document.getElementById('sync-marker');
        if (marker && marker.style.display !== 'none') {
          marker.style.display = 'none';
        }
      }
      const elapsed = Math.max(0, rawElapsed - markerWarmup);

      // 1. Update Subtitles with high-contrast Hormozi styling & seamless transitions
      let activeChunk = null;
      let lastPastChunk = null;
      for (let i = 0; i < window.timelineChunks.length; i++) {
        const c = window.timelineChunks[i];
        if (elapsed >= c.start && elapsed <= c.end) {
          activeChunk = c;
          break;
        }
        if (elapsed > c.end) {
          lastPastChunk = c;
        }
      }

      if (activeChunk) {
        captionBox.style.opacity = '1';
        captionText.innerHTML = activeChunk.html;
      } else if (lastPastChunk) {
        // Hold last spoken words steadily through pauses and tail frames (never inject hardcoded fallback text)
        captionBox.style.opacity = '1';
        captionText.innerHTML = lastPastChunk.plain || lastPastChunk.html;
      } else if (window.timelineChunks.length > 0 && elapsed < window.timelineChunks[0].start) {
        // Before the first word is spoken, show opening chunk in crisp white
        captionBox.style.opacity = '1';
        captionText.innerHTML = window.timelineChunks[0].plain || window.timelineChunks[0].html;
      } else {
        captionBox.style.opacity = '0.9';
      }

      // 2. Exact rock-solid hold on header & badges, then silky smooth ease-in into steady scroll
      const initialHold = INITIAL_HOLD_SEC; // Pause on header/badges
      const scrollSpeed = SCROLL_SPEED_PPS; // Steady human reading speed
      const maxScroll = viewport.scrollHeight - viewport.clientHeight;

      if (elapsed <= initialHold) {
        viewport.scrollTop = 0;
      } else {
        const scrollTime = elapsed - initialHold;
        const easeInDuration = 0.8; // 0.8s smooth quadratic ease-in acceleration
        let scrollDist;
        if (scrollTime < easeInDuration) {
          const t = scrollTime / easeInDuration;
          scrollDist = (scrollSpeed * easeInDuration * 0.5) * (t * t);
        } else {
          const rampDist = scrollSpeed * easeInDuration * 0.5;
          scrollDist = rampDist + scrollSpeed * (scrollTime - easeInDuration);
        }
        viewport.scrollTop = Math.min(maxScroll, scrollDist);
      }

      if (elapsed < window.totalAnimTime + 0.5) {
        requestAnimationFrame(updateFrame);
      }
    }

    window.runStageEnhancements = async function() {
      try {
        if (window.hljs && typeof window.hljs.highlightAll === 'function') {
          window.hljs.highlightAll();
        }
      } catch (e) {}
      try {
        if (window.mermaid && document.querySelector('.mermaid')) {
          window.mermaid.initialize({ startOnLoad: false, theme: 'dark' });
          await window.mermaid.run({ querySelector: '.mermaid' });
        }
      } catch (e) {}
    };

    window.startStudioAnimation = function() {
      const marker = document.getElementById('sync-marker');
      if (marker) {
        marker.style.display = 'block';
        marker.style.backgroundColor = '#00FF00'; // Neon green [0, 255, 0] trigger
      }
      window.animationActive = true;
      requestAnimationFrame(updateFrame);
    };
  </script>
</body>
</html>
"""

def _finalize_reel_result(
    final_output: str,
    caption_file: Path,
    post_caption: str,
    audio_dur: float,
    scroll_speed: float,
    repo_name: str,
    update_progress,
    sync_to_downloads: bool = False,
) -> dict:
    """Marks progress complete, optionally syncs to Downloads, and returns the API result payload."""
    downloads_path = ""
    if sync_to_downloads:
        try:
            dl_dir = Path.home() / "Downloads"
            if dl_dir.exists() and dl_dir.is_dir():
                import shutil
                dl_target = dl_dir / os.path.basename(final_output)
                shutil.copy2(final_output, dl_target)
                downloads_path = str(dl_target)
                print(f"📥 Synced copy to Downloads: {downloads_path}")
        except Exception as dl_err:
            print(f"[Warning] Downloads sync skipped: {dl_err}")

    update_progress(100, "Reel generation complete! Ready to post.")
    print("\n" + "=" * 65)
    print("🎉 SUCCESS! FONDPEACE VIRAL REEL IS READY TO POST!")
    print(f"📹 Final Reel Video: {final_output}")
    print(f"📄 Caption: {caption_file}")
    print(f"📦 File Size: {os.path.getsize(final_output) / (1024*1024):.2f} MB")
    print(f"⏱️ Duration: {audio_dur:.2f}s (Audio & Video 100% Matched)")
    print(f"📜 Scroll Speed: {scroll_speed} px/s (Calm & Readable)")
    print("=" * 65)
    res = {
        "video_path": final_output,
        "video_filename": os.path.basename(final_output),
        "caption_path": str(caption_file),
        "caption_text": post_caption,
        "duration": round(audio_dur, 2),
        "file_size_mb": round(os.path.getsize(final_output) / (1024*1024), 2),
        "repo_name": repo_name,
        "status": "success",
    }
    if downloads_path:
        res["downloads_path"] = downloads_path
    return res


STAGE_BG_SPECS = {
    "claude-paper": "radial-gradient(circle at 50% 24%, #FFFDF8 0%, #F5F0E5 58%, #EAE1CF 100%)",
    "studio-walnut": "radial-gradient(circle at 50% 30%, #4A3020 0%, #2C1A10 56%, #140B06 100%)",
    "pastel-aurora": "linear-gradient(135deg, #a1c4fd 0%, #c2e9fb 25%, #fbc2eb 70%, #fad0c4 100%)",
    "midnight-oled": "radial-gradient(circle at 30% 20%, #1e293b 0%, #090d16 55%, #020617 100%)",
    "cyber-purple": "linear-gradient(135deg, #0f172a 0%, #312e81 45%, #581c87 80%, #0f172a 100%)",
    "sunset-fire": "linear-gradient(135deg, #f97316 0%, #ef4444 45%, #ec4899 85%, #8b5cf6 100%)",
    "emerald-tech": "linear-gradient(135deg, #064e3b 0%, #0f766e 45%, #0284c7 85%, #0f172a 100%)",
}

CAPTION_STYLE_SPECS = {
    "hormozi-classic": {
        "box_css": "background: rgba(15, 15, 15, 0.94); border-radius: 10px; padding: 8px 22px; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.65); border: 1px solid rgba(255, 255, 255, 0.12); max-width: 580px; text-align: center;",
        "text_css": "font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; font-weight: 900; font-size: 26px; letter-spacing: 1px; color: #ffffff; text-transform: uppercase; line-height: 1.32;",
        "hl_color": "#ffe600",
    },
    "capcut-yellow-block": {
        "box_css": "background: transparent; border-radius: 0; padding: 8px 16px; box-shadow: none; border: none; max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Arial Black', 'Segoe UI Black', Impact, sans-serif; font-weight: 900; font-size: 27px; letter-spacing: 0.9px; color: #ffffff; text-transform: uppercase; line-height: 1.42; text-shadow: 0 3px 10px rgba(0,0,0,0.98), -2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 2px 2px 0 #000;",
        "hl_color": "#090d16",
        "hl_css": "color: #090d16 !important; background: #ffe600; border-radius: 8px; padding: 1px 10px; text-shadow: none !important; box-shadow: 0 4px 14px rgba(255, 230, 0, 0.55); display: inline-block;",
    },
    "capcut-green-slam": {
        "box_css": "background: rgba(9, 13, 22, 0.92); border-radius: 12px; padding: 9px 22px; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.72), 0 0 18px rgba(16, 185, 129, 0.25); border: 1.5px solid rgba(52, 211, 153, 0.55); max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Bahnschrift', 'Arial Black', 'Segoe UI', sans-serif; font-weight: 900; font-size: 27px; letter-spacing: 1.2px; color: #f8fafc; text-transform: uppercase; line-height: 1.32; text-shadow: 0 2px 8px rgba(0,0,0,0.9);",
        "hl_color": "#22ff88",
        "hl_css": "color: #22ff88 !important; text-shadow: 0 0 16px rgba(34, 255, 136, 0.6), 0 2px 4px rgba(0,0,0,0.95);",
    },
    "neon-cyan": {
        "box_css": "background: rgba(7, 12, 24, 0.94); border-radius: 10px; padding: 8px 22px; box-shadow: 0 0 22px rgba(56, 189, 248, 0.35), 0 10px 30px rgba(0, 0, 0, 0.7); border: 1.5px solid rgba(56, 189, 248, 0.55); max-width: 580px; text-align: center;",
        "text_css": "font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; font-weight: 900; font-size: 26px; letter-spacing: 1px; color: #f8fafc; text-transform: uppercase; line-height: 1.32;",
        "hl_color": "#38bdf8",
        "hl_css": "color: #38bdf8 !important; text-shadow: 0 0 14px rgba(56, 189, 248, 0.65);",
    },
    "minimal-stroke": {
        "box_css": "background: transparent; border-radius: 0; padding: 6px 14px; box-shadow: none; border: none; max-width: 580px; text-align: center;",
        "text_css": "font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; font-weight: 900; font-size: 28px; letter-spacing: 1.1px; color: #ffffff; text-transform: uppercase; line-height: 1.32; text-shadow: 0 3px 10px rgba(0,0,0,0.98), -2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 2px 2px 0 #000;",
        "hl_color": "#ffe600",
    },
    "clean-white": {
        "box_css": "background: rgba(255, 255, 255, 0.96); border-radius: 10px; padding: 8px 22px; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45); border: 1px solid rgba(15, 23, 42, 0.15); max-width: 580px; text-align: center;",
        "text_css": "font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; font-weight: 900; font-size: 26px; letter-spacing: 1px; color: #0f172a; text-transform: uppercase; line-height: 1.32;",
        "hl_color": "#4f46e5",
    },
    "capcut-bold-italic": {
        "box_css": "background: transparent; border-radius: 0; padding: 8px 16px; box-shadow: none; border: none; max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Segoe UI Black Italic', 'Arial Black', Impact, sans-serif; font-weight: 900; font-style: italic; font-size: 28px; letter-spacing: 0.8px; color: #ffffff; text-transform: uppercase; line-height: 1.34; text-shadow: 3px 3px 0 #000000, -2px -2px 0 #000000, 2px -2px 0 #000000, -2px 2px 0 #000000, 0 5px 14px rgba(0,0,0,0.95);",
        "hl_color": "#ff9e00",
        "hl_css": "color: #ffbe0b !important; text-shadow: 3px 3px 0 #000000, 0 0 14px rgba(255, 190, 11, 0.5);",
    },
    "capcut-comic-pop": {
        "box_css": "background: #18181b; border-radius: 14px; padding: 8px 22px; box-shadow: 0 5px 0 #000000, 0 12px 24px rgba(0,0,0,0.65); border: 2.5px solid #facc15; max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Comic Sans MS', 'Bahnschrift', 'Arial Black', sans-serif; font-weight: 900; font-size: 25px; letter-spacing: 0.8px; color: #fafafa; text-transform: uppercase; line-height: 1.32; text-shadow: 0 2px 0 #000000;",
        "hl_color": "#ff4d8d",
        "hl_css": "color: #ff4d8d !important; text-shadow: 0 2px 0 #000000, 0 0 12px rgba(255, 77, 141, 0.45);",
    },
    "capcut-pastel-glass": {
        "box_css": "background: rgba(15, 23, 42, 0.62); backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); border-radius: 16px; padding: 9px 24px; box-shadow: 0 8px 26px rgba(0, 0, 0, 0.45); border: 1.5px solid rgba(255, 255, 255, 0.28); max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Bahnschrift', 'Segoe UI', Roboto, sans-serif; font-weight: 800; font-size: 25px; letter-spacing: 0.6px; color: #f1f5f9; text-transform: none; line-height: 1.35;",
        "hl_color": "#5eead4",
        "hl_css": "color: #5eead4 !important; text-shadow: 0 0 12px rgba(94, 234, 212, 0.5);",
    },
    "capcut-cyber-terminal": {
        "box_css": "background: rgba(5, 11, 16, 0.94); border-radius: 8px; padding: 8px 20px; box-shadow: 0 0 20px rgba(34, 197, 94, 0.28), 0 10px 26px rgba(0, 0, 0, 0.78); border: 1.5px solid rgba(34, 197, 94, 0.72); max-width: 580px; text-align: center;",
        "text_css": "font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace; font-weight: 800; font-size: 24px; letter-spacing: 0.7px; color: #e2e8f0; text-transform: uppercase; line-height: 1.4;",
        "hl_color": "#4ade80",
        "hl_css": "color: #86efac !important; background: rgba(34, 197, 94, 0.22); border-bottom: 3px solid #4ade80; border-radius: 5px; padding: 1px 8px; display: inline-block;",
    },
}


def _get_stage_bg_css(bg_theme: str) -> str:
    return STAGE_BG_SPECS.get((bg_theme or "claude-paper").strip().lower(), STAGE_BG_SPECS["claude-paper"])


def _get_caption_theme_css(caption_style: str) -> dict:
    spec = CAPTION_STYLE_SPECS.get((caption_style or "hormozi-classic").strip().lower(), CAPTION_STYLE_SPECS["hormozi-classic"])
    resolved = dict(spec)
    resolved.setdefault("hl_css", f"color: {spec['hl_color']} !important;")
    return resolved


BRAND_FONT_SPECS = {
    "sans": ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif", 800, 0.4, "none"),
    "mono": ("'Cascadia Mono', Consolas, 'Courier New', monospace", 700, 0.3, "none"),
    "caps": ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif", 900, 1.15, "uppercase"),
    "serif": ("Georgia, 'Times New Roman', serif", 700, 0.35, "none"),
}

BRAND_STYLE_SPECS = {
    "dark-pill": {
        "bg": "rgba(13, 17, 23, 0.95)",
        "border": "rgba(255, 255, 255, 0.22)",
        "color": "#ffffff",
        "shadow": "0 8px 24px rgba(0,0,0,0.6)",
        "blur": "blur(8px)",
        "radius_mult": 20.0,
        "icon": "dot",
        "icon_color": "#58a6ff",
    },
    "verified-tick": {
        "bg": "rgba(15, 23, 42, 0.96)",
        "border": "rgba(56, 189, 248, 0.48)",
        "color": "#f8fafc",
        "shadow": "0 8px 24px rgba(14,165,233,0.28)",
        "blur": "blur(10px)",
        "radius_mult": 20.0,
        "icon": "verified",
        "icon_color": "#38bdf8",
    },
    "web-globe": {
        "bg": "rgba(8, 25, 38, 0.95)",
        "border": "rgba(45, 212, 191, 0.48)",
        "color": "#ecfeff",
        "shadow": "0 8px 24px rgba(20,184,166,0.28)",
        "blur": "blur(10px)",
        "radius_mult": 20.0,
        "icon": "globe",
        "icon_color": "#2dd4bf",
    },
    "gold-vip": {
        "bg": "linear-gradient(135deg, rgba(28, 22, 12, 0.96), rgba(45, 34, 14, 0.96))",
        "border": "rgba(251, 191, 36, 0.68)",
        "color": "#fde68a",
        "shadow": "0 8px 24px rgba(245,158,11,0.3)",
        "blur": "blur(10px)",
        "radius_mult": 20.0,
        "icon": "sparkle",
        "icon_color": "#fbbf24",
    },
    "cyber-neon": {
        "bg": "rgba(7, 10, 20, 0.96)",
        "border": "rgba(34, 211, 238, 0.85)",
        "color": "#e0f2fe",
        "shadow": "0 0 18px rgba(34,211,238,0.45), 0 0 28px rgba(168,85,247,0.35), 0 8px 20px rgba(0,0,0,0.6)",
        "blur": "blur(8px)",
        "radius_mult": 8.0,
        "icon": "bar",
        "icon_color": "#22d3ee",
    },
    "terminal-dev": {
        "bg": "rgba(13, 17, 23, 0.97)",
        "border": "rgba(34, 197, 94, 0.58)",
        "color": "#dcfce7",
        "shadow": "0 8px 22px rgba(22,163,74,0.25)",
        "blur": "blur(6px)",
        "radius_mult": 6.0,
        "icon": "prompt",
        "icon_color": "#4ade80",
    },
    "live-creator": {
        "bg": "rgba(20, 12, 18, 0.96)",
        "border": "rgba(244, 63, 94, 0.68)",
        "color": "#ffffff",
        "shadow": "0 8px 24px rgba(244,63,94,0.3)",
        "blur": "blur(8px)",
        "radius_mult": 20.0,
        "icon": "dot",
        "icon_color": "#f43f5e",
    },
    "frosted-glass": {
        "bg": "rgba(255, 255, 255, 0.9)",
        "border": "rgba(255, 255, 255, 0.95)",
        "color": "#0f172a",
        "shadow": "0 8px 24px rgba(0,0,0,0.35)",
        "blur": "blur(14px)",
        "radius_mult": 20.0,
        "icon": "dot",
        "icon_color": "#4f46e5",
    },
    "gradient-pill": {
        "bg": "linear-gradient(135deg, rgba(79, 70, 229, 0.96), rgba(168, 85, 247, 0.96))",
        "border": "rgba(255, 255, 255, 0.36)",
        "color": "#ffffff",
        "shadow": "0 8px 24px rgba(79,70,229,0.5)",
        "blur": "blur(8px)",
        "radius_mult": 20.0,
        "icon": "dot",
        "icon_color": "#38bdf8",
    },
    "minimal-text": {
        "bg": "transparent",
        "border": "transparent",
        "color": "#ffffff",
        "shadow": "none",
        "blur": "none",
        "radius_mult": 4.0,
        "icon": "none",
        "icon_color": "#ffffff",
        "text_shadow": "0 2px 12px rgba(0,0,0,0.9), 0 0 4px rgba(0,0,0,0.95)",
    },
}


def _brand_icon_html(icon_kind: str, color: str, s: float) -> str:
    """Renders crisp scaled inline icon HTML for the selected branding badge design."""
    if icon_kind == "none":
        return ""
    sz = round(14 * s, 2)
    if icon_kind == "verified":
        return f'<svg width="{sz}" height="{sz}" viewBox="0 0 24 24" fill="{color}" style="flex-shrink:0;display:block;"><path d="M22.5 12.5c0-1.58-.875-2.95-2.148-3.6.154-.435.238-.905.238-1.4 0-2.21-1.71-3.998-3.818-3.998-.47 0-.92.084-1.336.25C14.818 2.415 13.51 1.5 12 1.5s-2.816.917-3.437 2.25c-.415-.165-.866-.25-1.336-.25-2.11 0-3.818 1.79-3.818 4 0 .494.083.964.237 1.4-1.272.65-2.147 2.018-2.147 3.6 0 1.495.782 2.798 1.942 3.486-.02.17-.032.34-.032.514 0 2.21 1.708 4 3.818 4 .47 0 .92-.086 1.335-.25.62 1.334 1.926 2.25 3.437 2.25 1.512 0 2.818-.916 3.437-2.25.415.163.865.248 1.336.248 2.11 0 3.818-1.79 3.818-4 0-.174-.012-.344-.033-.513 1.158-.687 1.943-1.99 1.943-3.484Zm-6.616-3.334-4.334 6.5a.749.749 0 0 1-1.041.208l-.115-.094-2.415-2.415a.749.749 0 1 1 1.06-1.06l1.77 1.767 3.825-5.74a.75.75 0 0 1 1.25.833Z"/></svg>'
    if icon_kind == "globe":
        return f'<svg width="{sz}" height="{sz}" viewBox="0 0 16 16" fill="{color}" style="flex-shrink:0;display:block;"><path d="M8 0a8 8 0 1 0 0 16A8 8 0 0 0 8 0ZM1.5 8a6.5 6.5 0 0 1 4.11-6.04A11.4 11.4 0 0 0 4.35 7.25H1.54A6.5 6.5 0 0 1 1.5 8Zm.04 1.5h2.81c.18 1.98.68 3.84 1.26 5.29A6.51 6.51 0 0 1 1.54 9.5Zm4.32-1.5c.03-2.25.55-4.38 1.39-5.87.25.03.5.04.75.04s.5-.01.75-.04c.84 1.49 1.36 3.62 1.39 5.87H5.86Zm0 1.5h4.28c-.17 2.02-.69 3.83-1.45 5.13-.45.09-.93.09-1.38 0-.76-1.3-1.28-3.11-1.45-5.13Zm4.53-7.54A6.5 6.5 0 0 1 14.46 7.25h-2.81a11.4 11.4 0 0 0-1.26-5.29Zm1.26 6.79h2.81a6.51 6.51 0 0 1-4.07 5.29c.58-1.45 1.08-3.31 1.26-5.29Z"/></svg>'
    if icon_kind == "sparkle":
        return f'<svg width="{sz}" height="{sz}" viewBox="0 0 24 24" fill="{color}" style="flex-shrink:0;display:block;"><path d="M12 2l2.6 6.8L22 11.5l-6.4 3.4L17 22l-5-4.1L7 22l1.4-7.1L2 11.5l7.4-2.7L12 2z"/></svg>'
    if icon_kind == "bar":
        bw_bar = round(3.2 * s, 2)
        bh_bar = round(14 * s, 2)
        return f'<span style="display:inline-block;width:{bw_bar}px;height:{bh_bar}px;border-radius:2px;background:{color};box-shadow:0 0 8px {color};flex-shrink:0;"></span>'
    if icon_kind == "prompt":
        pfs = round(14 * s, 2)
        return f'<span style="color:{color};font-family:monospace;font-weight:900;font-size:{pfs}px;line-height:1;flex-shrink:0;">&gt;_</span>'
    dot = round(8 * s, 2)
    return f'<span style="display:inline-block;width:{dot}px;height:{dot}px;border-radius:50%;background:{color};box-shadow:0 0 8px {color};flex-shrink:0;"></span>'


def _resolve_brand_logo_src(brand_image_url: str) -> str:
    """Resolves /static/... logo path to base64 data URI for file:// headless stage rendering."""
    if not brand_image_url:
        return ""
    if brand_image_url.startswith("/static/"):
        local_img_path = (BASE_DIR / "static") / brand_image_url.replace("/static/", "", 1)
        if local_img_path.exists():
            import base64
            with open(local_img_path, "rb") as f:
                b64_data = base64.b64encode(f.read()).decode("ascii")
            ext = local_img_path.suffix.lstrip(".").lower() or "png"
            if ext == "jpg":
                ext = "jpeg"
            return f"data:image/{ext};base64,{b64_data}"
    return brand_image_url


def _build_branding_html(
    brand_enabled: bool,
    brand_type: str,
    brand_text: str,
    brand_image_url: str,
    brand_x: int,
    brand_y: int,
    brand_scale: float = 1.2,
    brand_opacity: float = 0.95,
    brand_style: str = "dark-pill",
    brand_font: str = "sans",
    brand_color: str = "",
) -> str:
    """Builds the draggable & resizable branding overlay HTML (exact 2:1 parity with 360x640 preview)."""
    if not brand_enabled:
        return ""
    import html as html_lib

    s = max(0.5, min(2.5, float(brand_scale or 1.2)))
    op = max(0.2, min(1.0, float(brand_opacity if brand_opacity is not None else 0.95)))
    bx = max(0, min(700, int(brand_x)))
    by = max(0, min(1240, int(brand_y)))

    font_key = (brand_font or "sans").strip().lower()
    font_stack, font_wt, ls_mult, text_tf = BRAND_FONT_SPECS.get(font_key, BRAND_FONT_SPECS["sans"])
    resolved_img_src = _resolve_brand_logo_src(brand_image_url)

    if brand_type == "image" and resolved_img_src:
        img_h = round(44 * s, 2)
        img_rad = round(8 * s, 2)
        img_bw = round(1 * s, 2)
        return f"""
        <div id="user-branding" style="box-sizing: border-box; position: absolute; left: {bx}px; top: {by}px; opacity: {op:.2f}; z-index: 99999; pointer-events: none; white-space: nowrap; font-family: {font_stack};">
          <img src="{html_lib.escape(resolved_img_src, quote=True)}" style="box-sizing: border-box; display: block; height: {img_h}px; border-radius: {img_rad}px; box-shadow: 0 8px 24px rgba(0,0,0,0.6); object-fit: contain; border: {img_bw}px solid rgba(255,255,255,0.2);">
        </div>
        """

    style_key = (brand_style or "dark-pill").strip().lower()
    if style_key == "light-pill":
        style_key = "frosted-glass"
    spec = BRAND_STYLE_SPECS.get(style_key, BRAND_STYLE_SPECS["dark-pill"])

    custom_col = (brand_color or "").strip()
    text_color = custom_col if re.match(r"^#[0-9a-fA-F]{3,8}$", custom_col) else spec["color"]

    safe_brand_text = html_lib.escape((brand_text or "falconspido.com").strip() or "falconspido.com")
    fs = round(15 * s, 2)
    py = round(6 * s, 2)
    px = round(14 * s, 2)
    rad = round(spec["radius_mult"] * s, 2)
    gap = round(7 * s, 2)
    bw = round(1.5 * s, 2)
    ls = round(ls_mult * s, 2)
    text_sh = spec.get("text_shadow", "none")

    if brand_type == "logo-text" and resolved_img_src:
        icon_h = round(18 * s, 2)
        icon_rad = round(4 * s, 2)
        left_html = f'<img src="{html_lib.escape(resolved_img_src, quote=True)}" style="display:block;height:{icon_h}px;width:auto;border-radius:{icon_rad}px;object-fit:contain;flex-shrink:0;">'
    else:
        left_html = _brand_icon_html(spec["icon"], spec["icon_color"], s)

    return f"""
    <div id="user-branding" style="box-sizing: border-box; position: absolute; left: {bx}px; top: {by}px; opacity: {op:.2f}; z-index: 99999; background: {spec['bg']}; border: {bw}px solid {spec['border']}; color: {text_color}; box-shadow: {spec['shadow']}; backdrop-filter: {spec['blur']}; text-shadow: {text_sh}; border-radius: {rad}px; padding: {py}px {px}px; display: inline-flex; align-items: center; gap: {gap}px; font-family: {font_stack}; font-weight: {font_wt}; font-size: {fs}px; line-height: 1.2; letter-spacing: {ls}px; text-transform: {text_tf}; white-space: nowrap; pointer-events: none;">
      {left_html}
      <span>{safe_brand_text}</span>
    </div>
    """


_CTA_STOP_WORDS = frozenset({
    "below", "now", "here", "for", "the", "this", "that", "with", "your", "and", "get", "in",
    "a", "an", "my", "our", "how", "why", "what", "when", "new", "meet", "free", "best", "top",
    "using", "ultimate", "complete", "guide", "handbook", "intro", "live", "web",
})


def _derive_comment_cta_keyword(post_caption: str = "", vo_script: str = "", target_name: str = "") -> str:
    """Extracts the comment CTA keyword from caption/script or target name for the locked URL bar."""
    for txt in (post_caption or "", vo_script or ""):
        m = re.search(r'(?i)\bcomment\s+["\']?([A-Za-z0-9_-]{2,18})["\']?', txt)
        if m and m.group(1).lower() not in _CTA_STOP_WORDS:
            return m.group(1).upper()
    tail = (target_name or "").rstrip("/").split("/")[-1].strip()
    words = re.sub(r"[^A-Za-z0-9]+", " ", tail).strip().split()
    for w in words:
        if 2 <= len(w) <= 14 and w.lower() not in _CTA_STOP_WORDS:
            return w.upper()
    return "LINK"


def _extract_brand_text_from_html(branding_html: str) -> str:
    """Recovers plain brand label from rendered branding badge HTML safely."""
    m = re.search(r"<span>(.*?)</span>", branding_html or "", flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return "falconspido.com"
    txt = html_lib.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    return txt or "falconspido.com"


def _build_masked_chrome_cta(cta_keyword: str = "", brand_text: str = "falconspido.com") -> str:
    """Formats a reach-boosting locked address bar CTA without exposing target URLs."""
    brand = re.sub(r"^https?://", "", (brand_text or "falconspido.com").strip(), flags=re.IGNORECASE).rstrip("/") or "falconspido.com"
    kw = (cta_keyword or "").strip().upper()
    if kw:
        return f'Comment "{kw}" for link  ·  {brand}'
    return f"Link Locked · Comment below  ·  {brand}"


def _build_clean_chrome_tab_title(name_or_title: str, is_website: bool = False) -> str:
    """Builds a clean browser tab title stripped of URLs and owner/repo handles."""
    raw = re.sub(r"^https?://", "", (name_or_title or "").strip(), flags=re.IGNORECASE).rstrip("/")
    raw = re.sub(r"\s*[·|]\s*Hugging Face(?:\s+Space\s+by\s+[\w.-]+)?\s*$", "", raw, flags=re.IGNORECASE).strip()
    if "/" in raw and " " not in raw.split("/", 1)[0]:
        raw = raw.split("/")[-1].strip()
    clean = raw or ("Featured Live Tool" if is_website else "Trending Repository")
    return clean[:38]


async def _goto_with_hf_space_unwrap(web_page, site_url: str):
    """Loads site_url and navigates inside Hugging Face Space .hf.space iframe when embedded."""
    await web_page.goto(site_url, wait_until="domcontentloaded", timeout=40000)
    low_url = (site_url or "").lower()
    check_iframe = "huggingface.co/spaces/" in low_url
    if not check_iframe:
        await asyncio.sleep(1.2)
        try:
            span = await web_page.evaluate(
                "() => Math.max(document.documentElement.scrollHeight || 0, document.body ? document.body.scrollHeight : 0) - window.innerHeight"
            )
            check_iframe = span < 120
        except Exception:
            check_iframe = False

    if not check_iframe:
        return site_url

    # Poll briefly for embedded .hf.space iframe attachment
    hf_src = None
    for _ in range(12):
        try:
            hf_src = await web_page.evaluate("""() => {
                const frames = Array.from(document.querySelectorAll('iframe'));
                for (const f of frames) {
                    const src = (f.getAttribute('src') || f.src || '').trim();
                    if (!src || src.includes('stripe.com') || src.includes('about:blank')) continue;
                    if (src.includes('.hf.space')) return src;
                    const r = f.getBoundingClientRect();
                    if (r.height >= 360 && /^https?:\\/\\//i.test(src)) return src;
                }
                return null;
            }""")
        except Exception:
            hf_src = None
        if hf_src:
            break
        await asyncio.sleep(0.45)

    if hf_src:
        print(f"[Web Reel] Unwrapping embedded Space iframe -> {hf_src[:85]}")
        await web_page.goto(hf_src, wait_until="domcontentloaded", timeout=40000)
        await asyncio.sleep(2.2)
        return hf_src
    return site_url


async def _render_live_website_reel(
    site_info: dict,
    audio_file: str,
    audio_dur: float,
    chunks: list,
    scroll_speed: float,
    branding_html: str,
    clean_slug: str,
    final_output: str,
    update_progress,
    bg_theme: str = "claude-paper",
    caption_style: str = "hormozi-classic",
) -> None:
    """
    Loads any non-GitHub website URL in headless Chromium until network, fonts,
    images, videos, and lazy-loaded sections finish loading, records real smooth
    scrolling, and composites it cleanly inside the 9:16 Chrome mockup frame with
    synchronized Hormozi captions and custom branding.
    """
    site_url = site_info.get("url") or normalize_website_url(site_info.get("name", ""))
    display_name = site_info.get("name") or website_display_name(site_url)
    page_title = site_info.get("title") or display_name

    rec_dir = TEMP_DIR / "website_recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)
    for old in rec_dir.glob("*"):
        try:
            old.unlink()
        except Exception:
            pass

    cap_dir = TEMP_DIR / "website_captions"
    cap_dir.mkdir(parents=True, exist_ok=True)
    for old in cap_dir.glob("*"):
        try:
            old.unlink()
        except Exception:
            pass

    update_progress(75, f"Loading full live website ({display_name}) & waiting for all media...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )

        # 1. Capture live scrolling website interior (654x1064 exact viewport size)
        web_ctx = await browser.new_context(
            viewport={"width": 654, "height": 1064},
            device_scale_factor=1,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            record_video_dir=str(rec_dir),
            record_video_size={"width": 654, "height": 1064},
        )
        web_page = await web_ctx.new_page()
        web_page.set_default_timeout(45000)

        try:
            site_url = await _goto_with_hf_space_unwrap(web_page, site_url)
        except Exception as e:
            print(f"[Website Stage] Warning during initial goto: {e}")

        try:
            await web_page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass

        # Pre-warm lazy images, trigger media/fonts, gently hide blocking cookie banners, then settle at y=0
        await web_page.evaluate("""() => new Promise(resolve => {
            const done = () => resolve();
            setTimeout(done, 5500);
            (async () => {
                try {
                    const style = document.createElement('style');
                    style.textContent = '[id*="cookie-consent"], [class*="cookie-banner"], #onetrust-banner-sdk, .fc-consent-root { display: none !important; } * { scroll-behavior: auto !important; scrollbar-width: none !important; } ::-webkit-scrollbar { display: none !important; }';
                    document.head.appendChild(style);
                    if (document.fonts && document.fonts.ready) await document.fonts.ready;

                    const docEl = document.scrollingElement || document.documentElement || document.body;
                    let preTarget = window;
                    let preIsWin = true;
                    (() => {
                        window.__FP_START_Y = 0;
                        const host = (location.hostname || '').toLowerCase();
                        let styleEl = document.getElementById('__fp-clean-css');
                        if (!styleEl) {
                            styleEl = document.createElement('style');
                            styleEl.id = '__fp-clean-css';
                            if (host.endsWith('huggingface.co')) {
                                styleEl.textContent = `
                                    header, nav[aria-label*="Main" i], [class*="cookie" i], #onetrust-banner-sdk { display: none !important; }
                                    a[href*="/join"][class*="btn" i] { display: none !important; }
                                `;
                            } else {
                                styleEl.textContent = `
                                    #onetrust-banner-sdk, .cc-window, [id*="cookie-banner" i], [class*="cookie-banner" i] { display: none !important; }
                                `;
                            }
                            (document.head || document.documentElement).appendChild(styleEl);
                        }
                        if (host.endsWith('huggingface.co') && !location.pathname.startsWith('/spaces/')) {
                            const card = document.querySelector('.model-card-content, #model-card-content');
                            if (card) {
                                const top = card.getBoundingClientRect().top + window.scrollY;
                                if (top > 300) {
                                    window.__FP_START_Y = Math.max(0, Math.floor(top - 24));
                                }
                            }
                        }
                    })();
                    let maxH = Math.max(docEl.scrollHeight || 0, document.body ? document.body.scrollHeight : 0);
                    if ((maxH - window.innerHeight) < 120) {
                        let bestSpan = 40;
                        document.querySelectorAll('main, #root, #app, #__next, div, section').forEach(el => {
                            const cs = getComputedStyle(el);
                            const span = el.scrollHeight - el.clientHeight;
                            if (/(auto|scroll)/.test(cs.overflowY) && span > bestSpan && el.clientHeight > 300) {
                                preTarget = el;
                                preIsWin = false;
                                bestSpan = span;
                                maxH = el.scrollHeight;
                            }
                        });
                    }
                    for (const frac of [0.25, 0.55, 0.85, 0]) {
                        const pos = Math.floor(maxH * frac);
                        if (preIsWin) window.scrollTo(0, pos);
                        else preTarget.scrollTop = pos;
                        await new Promise(r => setTimeout(r, 260));
                    }

                    const imgs = Array.from(document.querySelectorAll('img')).slice(0, 40);
                    await Promise.all(imgs.map(img => img.complete ? (img.decode ? img.decode().catch(() => {}) : Promise.resolve()) : new Promise(r => {
                        img.onload = img.onerror = r;
                        setTimeout(r, 2000);
                    })));
                    const vids = Array.from(document.querySelectorAll('video')).slice(0, 10);
                    await Promise.all(vids.map(v => {
                        try { v.muted = true; v.play().catch(() => {}); } catch (e) {}
                        if (v.readyState >= 2) return Promise.resolve();
                        return new Promise(r => {
                            v.addEventListener('loadeddata', r, { once: true });
                            v.addEventListener('error', r, { once: true });
                            setTimeout(r, 2000);
                        });
                    }));
                } catch (e) {}
                setTimeout(done, 500);
            })();
        })""")

        await web_page.wait_for_timeout(450)
        update_progress(82, "Recording smooth live website walkthrough...")

        # Inject 24x24 neon green sync marker for 0.32s warmup BEFORE hold/scroll starts
        await web_page.evaluate(
            """([holdSec, speedPps, totalDur]) => {
                const docEl = document.scrollingElement || document.documentElement || document.body;
                let scrollTarget = window;
                let useWin = true;
                if ((docEl.scrollHeight - window.innerHeight) < 120) {
                    let best = null;
                    let bestSpan = 40;
                    document.querySelectorAll('main, #root, #app, #__next, div, section').forEach(el => {
                        const cs = getComputedStyle(el);
                        const canScroll = /(auto|scroll)/.test(cs.overflowY);
                        const span = el.scrollHeight - el.clientHeight;
                        if (canScroll && span > bestSpan && el.clientHeight > 300) {
                            best = el;
                            bestSpan = span;
                        }
                    });
                    if (best) {
                        scrollTarget = best;
                        useWin = false;
                    }
                }

                const marker = document.createElement('div');
                marker.id = 'fp-web-sync';
                marker.style.cssText = 'position:fixed;top:0;left:0;width:24px;height:24px;background:#00FF00;z-index:2147483647;pointer-events:none;';
                document.body.appendChild(marker);

                const markerWarmup = 0.32;
                let startTs = null;
                function step(ts) {
                    if (!startTs) startTs = ts;
                    const rawElapsed = (ts - startTs) / 1000;
                    if (rawElapsed >= markerWarmup && marker.parentNode) {
                        marker.remove();
                    }
                    const elapsed = Math.max(0, rawElapsed - markerWarmup);
                    if (elapsed <= holdSec) {
                        if (useWin) window.scrollTo(0, 0);
                        else scrollTarget.scrollTop = 0;
                        if (scrollTarget === window && (window.__FP_START_Y || 0) > 0) {
                            window.scrollTo(0, window.__FP_START_Y);
                        }
                    } else {
                        const st = elapsed - holdSec;
                        const easeDur = 0.8;
                        let dist = 0;
                        if (st < easeDur) {
                            const t = st / easeDur;
                            dist = (speedPps * easeDur * 0.5) * (t * t);
                        } else {
                            dist = (speedPps * easeDur * 0.5) + speedPps * (st - easeDur);
                        }
                        if (useWin) {
                            const startY = window.__FP_START_Y || 0;
                            const maxS = Math.max(0, (docEl.scrollHeight || 0) - window.innerHeight);
                            window.scrollTo(0, Math.min(maxS, startY + dist));
                        } else {
                            const maxS = Math.max(0, scrollTarget.scrollHeight - scrollTarget.clientHeight);
                            scrollTarget.scrollTop = Math.min(maxS, dist);
                        }
                    }
                    if (elapsed < totalDur + 0.9) {
                        requestAnimationFrame(step);
                    }
                }
                requestAnimationFrame(step);
            }""",
            [INITIAL_HOLD_SEC, scroll_speed, audio_dur],
        )

        await web_page.wait_for_timeout(int((audio_dur + 1.6) * 1000))
        web_video_obj = web_page.video
        await web_ctx.close()
        raw_web_video = await web_video_obj.path()

        # 2. Render transparent 720x1280 Chrome Bezel + Draggable Branding PNG
        import html as html_lib
        bg_css = _get_stage_bg_css(bg_theme)
        cap_theme = _get_caption_theme_css(caption_style)
        bezel_ctx = await browser.new_context(viewport={"width": 720, "height": 1280}, device_scale_factor=1)
        bezel_page = await bezel_ctx.new_page()
        bezel_html = (
            STAGE_HTML_TEMPLATE
            .replace("STAGE_BG_GRADIENT", bg_css)
            .replace("CAPTION_BOX_CSS", cap_theme["box_css"])
            .replace("CAPTION_TEXT_CSS", cap_theme["text_css"])
            .replace("CAPTION_HL_CSS", cap_theme["hl_css"])
            .replace("HEAD_EXTRA_ASSETS", "")
            .replace("LICENSE_TAB_LABEL", "Overview")
            .replace("GitHub - REPO_NAME", html_lib.escape(_build_clean_chrome_tab_title(page_title or display_name, is_website=True)))
            .replace("REPO_NAME", html_lib.escape(_build_clean_chrome_tab_title(page_title or display_name, is_website=True)))
            .replace("REPO_URL", html_lib.escape(_build_masked_chrome_cta(
                cta_keyword=_derive_comment_cta_keyword(target_name=display_name),
                brand_text=_extract_brand_text_from_html(branding_html),
            )))
            .replace("USER_BRANDING_HTML", "")
            .replace("START_CAPTION", "")
            .replace("CHUNKS_JSON_DATA", "[]")
            .replace("TOTAL_ANIM_TIME", "1")
            .replace("INITIAL_HOLD_SEC", "1")
            .replace("SCROLL_SPEED_PPS", "0")
            .replace("README_HTML_CONTENT", "")
        )
        await bezel_page.set_content(bezel_html, wait_until="domcontentloaded")
        vp_rect = await bezel_page.evaluate(
            """([brandHtml, tabTitle, addrUrl]) => {
                document.documentElement.style.background = 'transparent';
                document.body.style.background = 'transparent';
                const cap = document.getElementById('caption-container');
                if (cap) cap.style.display = 'none';
                const m = document.getElementById('sync-marker');
                if (m) m.style.display = 'none';

                // Update Chrome browser chrome safely via DOM (never corrupt CSS #readme-viewport)
                const tabEl = document.querySelector('#chrome-titlebar .tab-title');
                if (tabEl) tabEl.textContent = tabTitle;
                const ghIcon = document.querySelector('#chrome-titlebar .gh-icon');
                if (ghIcon) {
                    ghIcon.outerHTML = '<svg class="gh-icon" height="14" viewBox="0 0 16 16" width="14" fill="#58a6ff"><path d="M8 0a8 8 0 1 0 0 16A8 8 0 0 0 8 0ZM1.5 8a6.5 6.5 0 0 1 4.11-6.04A11.4 11.4 0 0 0 4.35 7.25H1.54A6.5 6.5 0 0 1 1.5 8Zm.04 1.5h2.81c.18 1.98.68 3.84 1.26 5.29A6.51 6.51 0 0 1 1.54 9.5Zm4.32-1.5c.03-2.25.55-4.38 1.39-5.87.25.03.5.04.75.04s.5-.01.75-.04c.84 1.49 1.36 3.62 1.39 5.87H5.86Zm0 1.5h4.28c-.17 2.02-.69 3.83-1.45 5.13-.45.09-.93.09-1.38 0-.76-1.3-1.28-3.11-1.45-5.13Zm4.53-7.54A6.5 6.5 0 0 1 14.46 7.25h-2.81a11.4 11.4 0 0 0-1.26-5.29Zm1.26 6.79h2.81a6.51 6.51 0 0 1-4.07 5.29c.58-1.45 1.08-3.31 1.26-5.29Z"/></svg>';
                }
                const urlEl = document.querySelector('#chrome-addressbar .url-text');
                if (urlEl) urlEl.textContent = addrUrl;
                const installBtn = document.querySelector('#chrome-addressbar .btn-install');
                if (installBtn) installBtn.style.display = 'none';
                const subBar = document.getElementById('secondary-tabs');
                if (subBar) subBar.style.display = 'none';
                const vp = document.getElementById('readme-viewport');
                if (vp) {
                    vp.style.flex = '1';
                    vp.style.height = 'auto';
                }
                const stage = document.getElementById('reel-stage');
                const r = vp.getBoundingClientRect();
                const x1 = Math.round(r.left);
                const y1 = Math.round(r.top);
                const x2 = Math.round(r.right);
                const y2 = Math.round(r.bottom);
                const rad = 24;
                // Alpha evenodd SVG mask guarantees true alpha=0 inside the rounded viewport hole
                const outer = 'M 0 0 H 720 V 1280 H 0 Z';
                const inner = `M ${x1} ${y1} H ${x2} V ${y2 - rad} A ${rad} ${rad} 0 0 1 ${x2 - rad} ${y2} H ${x1 + rad} A ${rad} ${rad} 0 0 1 ${x1} ${y2 - rad} Z`;
                const svgMask = `<svg xmlns="http://www.w3.org/2000/svg" width="720" height="1280"><path fill="white" fill-rule="evenodd" d="${outer} ${inner}"/></svg>`;
                const maskUrl = 'url("data:image/svg+xml;utf8,' + encodeURIComponent(svgMask) + '")';
                stage.style.webkitMaskImage = maskUrl;
                stage.style.maskImage = maskUrl;

                if (brandHtml && brandHtml.trim()) {
                    const wrap = document.createElement('div');
                    wrap.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:999999;';
                    wrap.innerHTML = brandHtml;
                    document.body.appendChild(wrap);
                }
                return { x: x1, y: y1, w: Math.round(r.width), h: Math.round(r.height) };
            }""",
            [
                branding_html,
                _build_clean_chrome_tab_title(page_title or display_name, is_website=True),
                _build_masked_chrome_cta(
                    cta_keyword=_derive_comment_cta_keyword(target_name=display_name),
                    brand_text=_extract_brand_text_from_html(branding_html),
                ),
            ],
        )
        bezel_png = str(cap_dir / "bezel.png")
        await bezel_page.screenshot(path=bezel_png, omit_background=True)
        await bezel_ctx.close()

        # 3. Render Hormozi Caption strip PNGs (720x180 transparent, matching exact stage CSS)
        cap_ctx = await browser.new_context(viewport={"width": 720, "height": 180}, device_scale_factor=1)
        cap_page = await cap_ctx.new_page()
        await cap_page.set_content(
            f"""<!DOCTYPE html><html><head><style>
              * {{ box-sizing: border-box; }}
              html, body {{ margin:0; padding:0; width:720px; height:180px; background:transparent; overflow:hidden; }}
              #caption-container {{ position:absolute; bottom:0; left:0; right:0; display:flex; justify-content:center; padding:0 50px 8px 50px; }}
              #caption-box {{ {cap_theme['box_css']} }}
              #caption-text {{ {cap_theme['text_css']} }}
              .hl-yellow {{ {cap_theme['hl_css']} }}
            </style></head><body>
              <div id="caption-container"><div id="caption-box"><span id="caption-text"></span></div></div>
            </body></html>""",
            wait_until="domcontentloaded",
        )

        rendered_caps = {}

        async def _get_cap_png(inner_html: str) -> str:
            if inner_html in rendered_caps:
                return rendered_caps[inner_html]
            idx = len(rendered_caps)
            png_path = str(cap_dir / f"cap_{idx}.png")
            await cap_page.evaluate("(h) => { document.getElementById('caption-text').innerHTML = h; }", inner_html)
            await cap_page.screenshot(path=png_path, omit_background=True)
            rendered_caps[inner_html] = png_path
            return png_path

        timeline_entries = []
        cur_t = 0.0
        if chunks:
            if chunks[0]["start"] > 0.03:
                opening_png = await _get_cap_png(chunks[0].get("plain") or chunks[0]["html"])
                timeline_entries.append((opening_png, float(chunks[0]["start"])))
                cur_t = float(chunks[0]["start"])
            for i, c in enumerate(chunks):
                s_t = max(cur_t, float(c["start"]))
                if s_t - cur_t > 0.02 and i > 0:
                    gap_png = await _get_cap_png(chunks[i - 1].get("plain") or chunks[i - 1]["html"])
                    timeline_entries.append((gap_png, s_t - cur_t))
                e_t = max(s_t + 0.03, float(c["end"]))
                act_png = await _get_cap_png(c["html"])
                timeline_entries.append((act_png, e_t - s_t))
                cur_t = e_t
            tail_rem = (audio_dur + 0.6) - cur_t
            if tail_rem > 0.03:
                tail_png = await _get_cap_png(chunks[-1].get("plain") or chunks[-1]["html"])
                timeline_entries.append((tail_png, tail_rem))
        else:
            blank_png = await _get_cap_png(page_title[:24].upper())
            timeline_entries.append((blank_png, audio_dur + 0.6))

        await cap_ctx.close()
        await browser.close()

    # 4. Detect green sync trigger in recorded website video and lock onto the first clean frame right AFTER it clears
    cap_cv = cv2.VideoCapture(raw_web_video)
    fps = cap_cv.get(cv2.CAP_PROP_FPS) or 25.0
    sync_frame = 0
    frame_idx = 0
    first_valid = None
    green_start = None
    while cap_cv.isOpened() and frame_idx < 900:
        ret, frame = cap_cv.read()
        if not ret:
            break
        m = frame.mean()
        if first_valid is None and 5.0 < m < 252.0:
            first_valid = frame_idx
        crop = frame[4:18, 4:18]
        b_mean = float(crop[:, :, 0].mean())
        g_mean = float(crop[:, :, 1].mean())
        r_mean = float(crop[:, :, 2].mean())
        is_green = (g_mean > 170 and b_mean < 80 and r_mean < 80)
        if green_start is None:
            if is_green:
                green_start = frame_idx
                print(f"🎯 Website green sync detected at frame #{green_start} (B:{b_mean:.0f}, G:{g_mean:.0f}, R:{r_mean:.0f})")
        else:
            if not is_green or (frame_idx - green_start) >= 25:
                sync_frame = frame_idx
                print(f"🎯 Clean post-marker sync locked at frame #{sync_frame} (zero green square in output)!")
                break
        frame_idx += 1
    cap_cv.release()

    if sync_frame == 0:
        if green_start is not None:
            sync_frame = green_start + 9
        elif first_valid is not None:
            sync_frame = first_valid
            print(f"⚠️ Website marker fallback: frame #{sync_frame}")

    # 5. Write FFmpeg concat demuxer for exact caption timing
    concat_file = str(cap_dir / "captions_concat.txt")
    with open(concat_file, "w", encoding="utf-8") as cf:
        cf.write("ffconcat version 1.0\n")
        for p_img, dur in timeline_entries:
            safe_p = p_img.replace("\\", "/")
            cf.write(f"file '{safe_p}'\nduration {max(0.03, dur):.4f}\n")
        last_p = timeline_entries[-1][0].replace("\\", "/")
        cf.write(f"file '{last_p}'\n")

    # 6. Composite [background] -> [website stream] -> [bezel+brand] -> [captions] + lossless 320k audio
    update_progress(92, "Compositing live website frame, captions & studio audio...")
    trim_f = f"trim=start_frame={sync_frame},setpts=PTS-STARTPTS," if sync_frame > 0 else ""
    vx, vy, vw, vh = vp_rect["x"], vp_rect["y"], vp_rect["w"], vp_rect["h"]
    if vw <= 0 or vh <= 0:
        vx, vy, vw, vh = 34, 169, 652, 1062
    cap_y = 1280 - 350 - 180 + 8  # matches #caption-container bottom: 350px
    bg_dur = audio_dur + 1.5

    filter_complex = (
        f"[0:v]{trim_f}fps=30,scale={vw}:{vh}:force_original_aspect_ratio=increase,crop={vw}:{vh}[web];"
        f"color=c=#0d1117:s=720x1280:r=30:d={bg_dur:.2f}[bg];"
        f"[bg][web]overlay=x={vx}:y={vy}:eof_action=repeat[with_web];"
        f"[with_web][1:v]overlay=0:0[framed];"
        f"[framed][2:v]overlay=0:{cap_y}:eof_action=pass,fps=30,format=yuv420p[outv]"
    )
    cmd = [
        ffmpeg_path,
        "-y",
        "-i", raw_web_video,
        "-i", bezel_png,
        "-f", "concat",
        "-safe", "0",
        "-i", concat_file,
        "-i", audio_file,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "3:a",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-colorspace", "bt709",
        "-color_range", "tv",
        "-c:a", "aac",
        "-b:a", "320k",
        "-ar", "48000",
        "-t", f"{audio_dur:.2f}",
        "-movflags", "+faststart",
        final_output,
    ]
    subprocess.run(cmd, check=True, **get_silent_subprocess_kwargs())


async def build_instant_gittrend_reel(
    repo_target: str = None, 
    rank_target: int = 1,
    voice_name: str = DEFAULT_DEEPMIND_VOICE,
    emotion_style: str = "high-energy viral storytelling",
    scroll_speed: float = NORMAL_SCROLL_SPEED_PPS,
    brand_enabled: bool = True,
    brand_type: str = "text",
    brand_text: str = "falconspido.com",
    brand_image_url: str = "",
    brand_x: int = 260,
    brand_y: int = 6,
    brand_scale: float = 1.2,
    brand_opacity: float = 0.95,
    brand_style: str = "dark-pill",
    brand_font: str = "sans",
    brand_color: str = "",
    custom_script: str = None,
    custom_caption: str = None,
    source_type: str = "auto",
    script_mode: str = "repo",
    promo_url: str = "falconspido.com",
    prefetched_site_info: dict = None,
    sync_to_downloads: bool = False,
    bg_theme: str = "claude-paper",
    caption_style: str = "hormozi-classic",
    progress_callback = None,
    # [PRO_MOTION_HOOK] Optional modular Pro Motion params (default classic = zero behavior change)
    visual_engine: str = "classic",
    script_lang: str = "english",
    audio_fx: bool = True,
    mascot_mode: str = "auto",
    fx_preset: str = "auto",
    aspect_ratio: str = "9:16",
    edit_density: str = "visual_first",
    cut_pace: str = "balanced",
    enhance_assets: bool = True,
):
    def update_progress(pct: int, msg: str):
        print(f"[{pct}%] {msg}")
        if progress_callback:
            try: progress_callback(pct, msg)
            except: pass

    # [PRO_MOTION_HOOK] Delegate only when Pro Motion theme selected
    if visual_engine and visual_engine != "classic":
        from pro_motion.pipeline import build_pro_motion_reel
        return await build_pro_motion_reel(
            repo_target=repo_target,
            visual_engine=visual_engine,
            script_lang=script_lang,
            audio_fx=audio_fx,
            mascot_mode=mascot_mode,
            fx_preset=fx_preset,
            voice_name=voice_name,
            emotion_style=(
                "natural Indian Hinglish storytelling"
                if script_lang == "hinglish"
                else emotion_style
            ),
            brand_text=brand_text,
            promo_url=promo_url,
            custom_script=custom_script,
            custom_caption=custom_caption,
            source_type=source_type,
            prefetched_site_info=prefetched_site_info,
            sync_to_downloads=sync_to_downloads,
            progress_callback=progress_callback,
            bg_theme=bg_theme,
            caption_style=caption_style,
            brand_enabled=brand_enabled,
            aspect_ratio=aspect_ratio,
            edit_density=edit_density,
            cut_pace=cut_pace,
            enhance_assets=enhance_assets,
        )

    update_progress(5, "Initializing FondPeace Reel Engine...")
    print("=" * 65)
    print("🚀 FondPeaceRepos — Autonomous Viral Reel Engine (v3 Studio)")
    print("=" * 65)

    # Step 1: Target Discovery (supports GitHub Repo OR Any Website URL)
    is_website = False
    if repo_target:
        detected_gh = is_github_repo_input(repo_target)
        is_website = (source_type == "website") or (source_type != "github" and not detected_gh)

    selected_repo = None
    if is_website:
        if prefetched_site_info and prefetched_site_info.get("url"):
            update_progress(10, f"Using researched website: {prefetched_site_info.get('name', repo_target)}")
            selected_repo = prefetched_site_info
        else:
            update_progress(10, f"Researching live website: {repo_target}")
            selected_repo = await fetch_website_research_async(repo_target)
        repo_name = selected_repo["name"]
        full_web_url = selected_repo.get("url") or repo_name
        parsed_web = urlparse(full_web_url) if "://" in full_web_url else None
        raw_slug_src = re.sub(r"^www\.", "", full_web_url.split("://", 1)[-1], flags=re.IGNORECASE)
        base_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_slug_src).strip("_")[:45] or "site"
        if parsed_web and ((parsed_web.path or "").strip("/") or parsed_web.query):
            import hashlib
            h6 = hashlib.md5(full_web_url.encode("utf-8")).hexdigest()[:6]
            clean_slug = f"web_{base_slug}_{h6}"
        else:
            clean_slug = f"web_{base_slug}"
    elif repo_target:
        update_progress(10, f"Loading target repository: {repo_target}")
        selected_repo = fetch_repo_metadata(repo_target)
        repo_name = selected_repo["name"]
        clean_slug = repo_name.replace("/", "_")
    else:
        update_progress(10, "Scanning jastfan/github-trending for today's breakout repositories...")
        trending_list = fetch_trending_repos()
        if not trending_list:
            raise RuntimeError("Failed to fetch trending repositories.")
            
        print(f"✅ Discovered {len(trending_list)} trending projects.")
        for r in trending_list[:3]:
            print(f"   #{r['rank']}: {r['name']} ({r['language']}) - {r['stars_today']} stars today")
            
        idx = max(0, min(rank_target - 1, len(trending_list) - 1))
        selected_repo = trending_list[idx]
        repo_name = selected_repo["name"]
        clean_slug = repo_name.replace("/", "_")

    run_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_stem = f"{run_stamp}_{clean_slug}"
    suffix_idx = 2
    while (OUT_DIR / f"{unique_stem}_viral_reel.mp4").exists():
        unique_stem = f"{run_stamp}_{clean_slug}_v{suffix_idx}"
        suffix_idx += 1

    print(f"\n🎯 Selected Target ({'Website' if is_website else 'GitHub'}): {repo_name}")
    print(f"   URL: {selected_repo['url']}")

    # Step 2: Documentation / Webpage Research & Script Generation
    readme_text = ""
    readme_path = "README.md"
    readme_branch = selected_repo.get("default_branch") or "HEAD"
    if is_website:
        readme_text = selected_repo.get("page_excerpt", "")
    else:
        readme_info = fetch_repo_readme_details(repo_name, default_branch=selected_repo.get("default_branch", ""))
        readme_text = readme_info.get("content", "")
        readme_path = readme_info.get("path", "README.md")
        readme_branch = readme_info.get("branch") or selected_repo.get("default_branch") or "HEAD"

    def _clean_user_field(val: Optional[str]) -> str:
        txt = (val or "").strip()
        if not txt or txt.startswith("⏳") or txt.startswith("Error generating"):
            return ""
        return txt

    clean_custom_script = _clean_user_field(custom_script)
    clean_custom_caption = _clean_user_field(custom_caption)
    if clean_custom_script:
        update_progress(20, "Using custom user-refined voiceover script...")
        vo_script = clean_custom_script
        if clean_custom_caption:
            post_caption = clean_custom_caption
        else:
            _, post_caption = generate_voiceover_script(
                selected_repo,
                readme_text,
                script_mode=script_mode,
                promo_url=promo_url,
                brand_text=brand_text,
            )
    else:
        update_progress(20, "Researching content & generating high-retention AI script...")
        vo_script, post_caption = generate_voiceover_script(
            selected_repo,
            readme_text,
            script_mode=script_mode,
            promo_url=promo_url,
            brand_text=brand_text,
        )

    caption_file = OUT_DIR / f"{unique_stem}_caption.txt"
    with open(caption_file, "w", encoding="utf-8") as f:
        f.write(post_caption)
    print(f"💾 Saved full social media caption to: {caption_file}")

    # Step 3: Studio Voice Synthesis (DeepMind with 3-key failover + chunking)
    update_progress(40, f"Synthesizing studio voiceover with Google DeepMind ({voice_name})...")
    audio_file, audio_dur = generate_voiceover_audio(
        text=vo_script,
        voice_name=voice_name,
        emotion_style=emotion_style,
        filename=f"{unique_stem}_voiceover.mp3"
    )
    print(f"✅ Voiceover audio ready ({audio_dur:.2f} seconds).")

    # Step 4: Grounded Whisper Word-Timestamp Alignment for Accurate Hormozi Captions
    update_progress(60, "Aligning synchronized Hormozi captions via Whisper word timestamps...")
    w_model = get_whisper_model()
    chunks = build_grounded_karaoke_chunks(
        audio_file=audio_file,
        script_text=vo_script,
        whisper_model=w_model,
        audio_duration=audio_dur,
    )
    print(f"✅ Created {len(chunks)} grounded word-level caption chunks.")

    branding_html = _build_branding_html(
        brand_enabled=brand_enabled,
        brand_type=brand_type,
        brand_text=brand_text,
        brand_image_url=brand_image_url,
        brand_x=brand_x,
        brand_y=brand_y,
        brand_scale=brand_scale,
        brand_opacity=brand_opacity,
        brand_style=brand_style,
        brand_font=brand_font,
        brand_color=brand_color,
    )
    final_output = str(OUT_DIR / f"{unique_stem}_viral_reel.mp4")

    if is_website:
        try:
            await _render_live_website_reel(
                site_info=selected_repo,
                audio_file=audio_file,
                audio_dur=audio_dur,
                chunks=chunks,
                scroll_speed=scroll_speed,
                branding_html=branding_html,
                clean_slug=clean_slug,
                final_output=final_output,
                update_progress=update_progress,
                bg_theme=bg_theme,
                caption_style=caption_style,
            )
            return _finalize_reel_result(
                final_output=final_output,
                caption_file=caption_file,
                post_caption=post_caption,
                audio_dur=audio_dur,
                scroll_speed=scroll_speed,
                repo_name=repo_name,
                update_progress=update_progress,
                sync_to_downloads=sync_to_downloads,
            )
        finally:
            try:
                if audio_file and os.path.exists(audio_file):
                    os.remove(audio_file)
            except Exception:
                pass

    # Step 5: Convert README markdown to high-fidelity HTML & normalize assets
    update_progress(70, "Converting README markdown to high-fidelity HTML and normalizing graphics...")
    if not readme_text:
        readme_info = fetch_repo_readme_details(repo_name, default_branch=selected_repo.get("default_branch", ""))
        readme_text = readme_info.get("content", "")
        readme_path = readme_info.get("path", "README.md")
        readme_branch = readme_info.get("branch") or selected_repo.get("default_branch") or "HEAD"
    
    import markdown
    if readme_text:
        prep_readme = preprocess_readme_source(readme_text, readme_path=readme_path)
        readme_html = markdown.markdown(
            prep_readme, 
            extensions=['fenced_code', 'tables', 'extra', 'md_in_html']
        )
        readme_html = postprocess_readme_html(readme_html)
    else:
        readme_html = f"<p>Explore full documentation and source code for <strong>{repo_name}</strong> on GitHub.</p>"

    # Rewrite relative paths (including docs/README.md subdirs, srcset, <picture>, <video>) to raw CDN
    normalized_readme_html = normalize_github_readme_html(
        readme_html,
        repo_name,
        readme_path=readme_path,
        default_branch=readme_branch,
    )

    total_anim_time = audio_dur
    start_caption = chunks[0]['html'] if chunks else 'NEW BREAKOUT REPO'

    head_extra_parts = []
    if "<pre><code" in normalized_readme_html.lower():
        head_extra_parts.append(
            '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github-dark.min.css">'
            '<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>'
        )
    if 'class="mermaid"' in normalized_readme_html.lower():
        head_extra_parts.append(
            '<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>'
        )
    head_extra_assets = "\n  ".join(head_extra_parts)
    import html as html_lib
    lic_name = str(selected_repo.get("license") or "").strip()
    license_tab_label = f"{lic_name} license" if lic_name and "license" not in lic_name.lower() else (lic_name or "License")

    bg_css = _get_stage_bg_css(bg_theme)
    cap_theme = _get_caption_theme_css(caption_style)
    stage_html_content = (
        STAGE_HTML_TEMPLATE
        .replace("STAGE_BG_GRADIENT", bg_css)
        .replace("CAPTION_BOX_CSS", cap_theme["box_css"])
        .replace("CAPTION_TEXT_CSS", cap_theme["text_css"])
        .replace("CAPTION_HL_CSS", cap_theme["hl_css"])
        .replace("HEAD_EXTRA_ASSETS", head_extra_assets)
        .replace("LICENSE_TAB_LABEL", html_lib.escape(license_tab_label))
        .replace("GitHub - REPO_NAME", html_lib.escape(_build_clean_chrome_tab_title(repo_name, is_website=False)))
        .replace("REPO_NAME", html_lib.escape(_build_clean_chrome_tab_title(repo_name, is_website=False)))
        .replace("REPO_URL", html_lib.escape(_build_masked_chrome_cta(
            cta_keyword=_derive_comment_cta_keyword(post_caption=post_caption, vo_script=vo_script, target_name=repo_name),
            brand_text=brand_text,
        )))
        .replace("USER_BRANDING_HTML", branding_html)
        .replace("START_CAPTION", start_caption)
        .replace("CHUNKS_JSON_DATA", json.dumps(chunks))
        .replace("TOTAL_ANIM_TIME", str(total_anim_time))
        .replace("INITIAL_HOLD_SEC", str(INITIAL_HOLD_SEC))
        .replace("SCROLL_SPEED_PPS", str(scroll_speed))
        .replace("README_HTML_CONTENT", normalized_readme_html)
    )
    
    stage_html_file = TEMP_DIR / f"{unique_stem}_stage.html"
    with open(stage_html_file, "w", encoding="utf-8") as f:
        f.write(stage_html_content)

    rec_dir = TEMP_DIR / "instant_recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)
    for old in rec_dir.glob("*.webm"):
        try: old.unlink()
        except: pass

    update_progress(80, "Preloading images & recording 9:16 mobile canvas...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled", 
                "--no-sandbox",
                "--background-color=#070913"
            ]
        )
        context = await browser.new_context(
            viewport={'width': 720, 'height': 1280},
            device_scale_factor=1,
            color_scheme="dark",
            record_video_dir=str(rec_dir),
            record_video_size={'width': 720, 'height': 1280}
        )
        page = await context.new_page()
        page.set_default_timeout(60000)
        page.set_default_navigation_timeout(60000)
        
        # Load local stage with domcontentloaded (eliminates external asset hang and 30000ms timeout)
        stage_url = stage_html_file.as_uri()
        await page.goto(stage_url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_selector("#mockup-window", timeout=15000)
        await page.wait_for_selector("#readme-content-slot", timeout=15000)
        
        # Comprehensive preloading check: fonts, images/<picture>, <video>, Highlight.js & Mermaid diagrams
        try:
            await page.evaluate("""() => {
                return new Promise((resolve) => {
                    const checkAssets = async () => {
                        try {
                            if (typeof window.runStageEnhancements === 'function') {
                                await Promise.race([
                                    window.runStageEnhancements(),
                                    new Promise(r => setTimeout(r, 2500))
                                ]);
                            }
                            if (document.fonts && document.fonts.ready) {
                                await document.fonts.ready;
                            }
                            const images = Array.from(document.querySelectorAll('#readme-viewport img'));
                            const imagePromises = images.map(img => {
                                if (img.complete) {
                                    return typeof img.decode === 'function' ? img.decode().catch(() => {}) : Promise.resolve();
                                }
                                return new Promise(r => { 
                                    img.onload = img.onerror = r; 
                                    setTimeout(r, 2200);
                                });
                            });
                            const videos = Array.from(document.querySelectorAll('#readme-viewport video'));
                            const videoPromises = videos.map(v => {
                                try { v.muted = true; v.play().catch(() => {}); } catch (e) {}
                                if (v.readyState >= 2) return Promise.resolve();
                                return new Promise(r => {
                                    v.addEventListener('loadeddata', r, { once: true });
                                    v.addEventListener('error', r, { once: true });
                                    setTimeout(r, 2200);
                                });
                            });
                            await Promise.all([...imagePromises, ...videoPromises]);
                        } catch (e) {}
                        resolve();
                    };
                    checkAssets();
                    setTimeout(resolve, 4000);
                });
            }""")
        except Exception:
            pass

        # Brief pause to ensure all layout paints are 100% settled before starting recording timeline
        await page.wait_for_timeout(350)

        # Start animation at exact t=0 with neon green marker trigger
        await page.evaluate("window.startStudioAnimation()")
            
        print(f"🎬 Recording animation at calm human scroll velocity ({scroll_speed} px/s)...")
        # Include 0.32s marker warmup + tail buffer so video never runs out of frames
        await page.wait_for_timeout(int((audio_dur + 1.6) * 1000))
        
        video_obj = page.video
        await context.close()
        await browser.close()
        
        raw_video = await video_obj.path()

    # Step 6: Frame-Accurate Sync Detection & Lossless Audio Muxing
    update_progress(90, "Synchronizing video timeline & muxing lossless audio track...")
    print("\n🔍 Analyzing recorded video for exact animation start...")
    cap = cv2.VideoCapture(raw_video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    sync_frame = 0
    frame_idx = 0
    first_rendered_frame = None
    green_start = None
    
    # Locate the green marker, then lock on the VERY FIRST clean frame right AFTER it clears (zero green square in output)
    while cap.isOpened() and frame_idx < 750:
        ret, frame = cap.read()
        if not ret:
            break
        m = frame.mean()
        # Discard blank white frames or dead black frames
        if m > 215.0 or m < 15.0:
            frame_idx += 1
            continue
            
        if first_rendered_frame is None and 25.0 < m < 210.0:
            first_rendered_frame = frame_idx
            
        marker_crop = frame[2:14, 2:14]
        b_mean = float(marker_crop[:, :, 0].mean())
        g_mean = float(marker_crop[:, :, 1].mean())
        r_mean = float(marker_crop[:, :, 2].mean())
        is_green = (g_mean > 150 and b_mean < 95 and r_mean < 95)

        if green_start is None:
            if is_green:
                green_start = frame_idx
                print(f"🎯 Neon green trigger detected at frame #{green_start} (B:{b_mean:.0f}, G:{g_mean:.0f}, R:{r_mean:.0f})")
        else:
            if not is_green or (frame_idx - green_start) >= 25:
                sync_frame = frame_idx
                print(f"🎯 Clean post-marker sync locked at frame #{sync_frame} (zero green square in output)!")
                break
            
        frame_idx += 1
    cap.release()

    if sync_frame == 0:
        if green_start is not None:
            sync_frame = green_start + 9
        elif first_rendered_frame is not None:
            sync_frame = first_rendered_frame
            print(f"⚠️ Marker fallback: Selected first valid rendered frame #{sync_frame}.")

    start_sec = sync_frame / fps if sync_frame > 0 else 0.0
    print(f"🎯 Sync point locked at frame #{sync_frame} ({start_sec:.3f}s, {fps:.1f} fps). Zero dead/white frames!")

    # Video filters: trim leading dead frames, ensure constant 30fps (CFR) for flawless playback
    vf_chain = []
    if sync_frame > 0:
        vf_chain.append(f"trim=start_frame={sync_frame},setpts=PTS-STARTPTS")
    vf_chain.append("fps=30")
    
    # Broadcast-standard MP4 encode: Constant 30fps, BT.709 color space, faststart
    cmd = [
        ffmpeg_path,
        "-y",
        "-i", raw_video,
        "-i", audio_file,
        "-vf", ",".join(vf_chain),
        "-c:v", "libx264",
        "-preset", "veryfast",   # 3x faster render while maintaining pristine visual quality
        "-crf", "16",           # Ultra-crisp near-lossless clarity
        "-pix_fmt", "yuv420p",
        # Explicit BT.709 color tags ensure video is crisp, properly lit, and never dark/murky on Windows/socials
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-colorspace", "bt709",
        "-color_range", "tv",
        "-c:a", "aac",
        "-b:a", "320k",         # Studio-grade 320kbps audio
        "-ar", "48000",         # 48kHz audio sampling
        "-t", f"{audio_dur:.2f}",
        "-movflags", "+faststart",
        final_output
    ]
    
    try:
        subprocess.run(cmd, check=True, **get_silent_subprocess_kwargs())
        return _finalize_reel_result(
            final_output=final_output,
            caption_file=caption_file,
            post_caption=post_caption,
            audio_dur=audio_dur,
            scroll_speed=scroll_speed,
            repo_name=repo_name,
            update_progress=update_progress,
            sync_to_downloads=sync_to_downloads,
        )
    finally:
        for tmp_p in (stage_html_file, audio_file):
            try:
                if tmp_p and os.path.exists(tmp_p):
                    os.remove(tmp_p)
            except Exception:
                pass

if __name__ == "__main__":
    asyncio.run(build_instant_gittrend_reel())
