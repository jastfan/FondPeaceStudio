import os
import json
import subprocess
from pathlib import Path
import imageio_ffmpeg

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()

_SILENT_HOOK_INSTALLED = False

def get_silent_subprocess_kwargs() -> dict:
    """Returns Windows flags to prevent flashing CMD console windows for headless subprocesses."""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        "startupinfo": si,
    }

def install_silent_subprocess_hook() -> None:
    """
    Ensures third-party libraries (e.g. Whisper's internal ffmpeg calls or Playwright Node driver)
    never spawn flashing black CMD console windows when executed from pythonw.exe on Windows.
    """
    global _SILENT_HOOK_INSTALLED
    if os.name != "nt" or _SILENT_HOOK_INSTALLED:
        return
    _SILENT_HOOK_INSTALLED = True

    orig_init = subprocess.Popen.__init__
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    create_new_console = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    detached_process = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)

    def _silent_popen_init(self, args, *pargs, **kwargs):
        flags = kwargs.get("creationflags", 0) or 0
        # Leave interactive GUI browsers or explicit CREATE_NEW_CONSOLE callers untouched
        first_arg = ""
        if isinstance(args, (list, tuple)) and args:
            first_arg = str(args[0]).lower()
        elif isinstance(args, str):
            first_arg = args.lower()

        is_gui_browser = any(b in first_arg for b in ("chrome.exe", "msedge.exe", "brave.exe")) and "--headless" not in str(args).lower()
        if not is_gui_browser and not (flags & (create_new_console | detached_process | create_no_window)):
            kwargs["creationflags"] = flags | create_no_window
            if kwargs.get("startupinfo") is None:
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                kwargs["startupinfo"] = si
        return orig_init(self, args, *pargs, **kwargs)

    subprocess.Popen.__init__ = _silent_popen_init

# Trending Registry URL
TRENDING_README_URL = "https://raw.githubusercontent.com/jastfan/github-trending/main/README.md"

# Auto-load local .env (ignored by git) without external dependencies
_DOTENV_PATH = BASE_DIR / ".env"
if _DOTENV_PATH.exists():
    try:
        for _raw in _DOTENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            _line = _raw.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _v = _line.split("=", 1)
            _k = _k.strip()
            _v = _v.strip().strip('"').strip("'")
            if _k and _k not in os.environ:
                os.environ[_k] = _v
    except Exception:
        pass

# Optional external JSON key file path (set CAPCUT_CONFIG_PATH in .env if needed)
_capcut_env = os.getenv("CAPCUT_CONFIG_PATH", "").strip()
CAPCUT_CONFIG_PATH = Path(_capcut_env) if _capcut_env else (Path.home() / ".gemini" / "antigravity" / "scratch" / "capcut-video-studio" / "config.json")
GEMINI_KEYS = []

if CAPCUT_CONFIG_PATH.exists():
    try:
        with open(CAPCUT_CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            for k, val in cfg.items():
                if "gemini_api_key" in k.lower():
                    clean_val = str(val).strip()
                    if clean_val and clean_val not in GEMINI_KEYS:
                        GEMINI_KEYS.append(clean_val)
    except Exception as e:
        print(f"[Warning] Could not load capcut config: {e}")

# Also check environment variables (dynamically load any GEMINI_API_KEY_*)
for env_k, env_v in os.environ.items():
    if "gemini_api_key" in env_k.lower():
        val = env_v.strip()
        if val and val not in GEMINI_KEYS:
            GEMINI_KEYS.append(val)

# Default Voice settings
DEFAULT_DEEPMIND_VOICE = "Puck"  # Clean, natural engaging creator voice
FALLBACK_EDGE_VOICE = "en-US-BrianMultilingualNeural"

# Video dimensions (9:16 vertical Reel standard)
VIDEO_WIDTH = 720
VIDEO_HEIGHT = 1280

# Comfortable human reading scroll speed (pixels per second)
NORMAL_SCROLL_SPEED_PPS = 28.0
INITIAL_HOLD_SEC = 2.8


def get_studio_build_id() -> str:
    """Returns a deterministic build stamp from the latest mtime of core Studio & Pro Motion files."""
    tracked = [
        BASE_DIR / "server.py",
        BASE_DIR / "main.py",
        BASE_DIR / "launch_app.py",
        BASE_DIR / "build_gittrend_reel.py",
        BASE_DIR / "tts_engine.py",
        BASE_DIR / "script_generator.py",
        BASE_DIR / "static" / "index.html",
        BASE_DIR / "static" / "app.js",
        BASE_DIR / "static" / "style.css",
        BASE_DIR / "static" / "sw.js",
    ]
    pm_dir = BASE_DIR / "pro_motion"
    if pm_dir.exists():
        tracked.extend(sorted(pm_dir.glob("*.py")))
    latest_ns = 0
    for p in tracked:
        try:
            st = p.stat()
            if st.st_mtime_ns > latest_ns:
                latest_ns = st.st_mtime_ns
        except OSError:
            continue
    return str(latest_ns // 1_000_000_000 or 1)
