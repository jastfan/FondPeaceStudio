import os
import sys
import time
import shutil
import subprocess
import urllib.request
import json
from pathlib import Path

from config import get_silent_subprocess_kwargs, get_studio_build_id

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).resolve().parent
SERVER_URL = "http://127.0.0.1:8000"
APP_DATA_DIR = BASE_DIR / ".app_profile"
APP_DATA_DIR.mkdir(exist_ok=True)


def get_running_server_status():
    try:
        req = urllib.request.Request(f"{SERVER_URL}/api/status", headers={"User-Agent": "FondPeaceApp"})
        with urllib.request.urlopen(req, timeout=1.5) as res:
            if res.status == 200:
                data = json.loads(res.read().decode())
                if data.get("status") == "online":
                    return data
    except Exception:
        pass
    return None


def is_server_online():
    return get_running_server_status() is not None


def _stop_stale_port_8000_server():
    """Stops an outdated server listener on port 8000 so updated Studio code takes effect."""
    try:
        if os.name == 'nt':
            out = subprocess.check_output(
                ["netstat", "-ano"],
                text=True,
                stderr=subprocess.DEVNULL,
                **get_silent_subprocess_kwargs(),
            )
            pids = set()
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[1].endswith(":8000") and parts[3].upper() == "LISTENING":
                    if parts[4].isdigit():
                        pids.add(parts[4])
            for pid in pids:
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    **get_silent_subprocess_kwargs(),
                )
        else:
            subprocess.run(["pkill", "-f", "server.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.8)
    except Exception:
        pass


def purge_stale_app_caches(build_id: str) -> None:
    """Clears Chrome App Mode HTTP & Service Worker caches whenever Studio assets change."""
    marker = APP_DATA_DIR / ".last_build_id"
    prev_id = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
    if prev_id == build_id:
        return

    default_dir = APP_DATA_DIR / "Default"
    stale_dirs = (
        default_dir / "Cache",
        default_dir / "Code Cache",
        default_dir / "Service Worker" / "CacheStorage",
        default_dir / "Service Worker" / "ScriptCache",
    )
    for target in stale_dirs:
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
    try:
        marker.write_text(build_id, encoding="utf-8")
    except OSError:
        pass


def ensure_server_running():
    local_build_id = get_studio_build_id()
    status = get_running_server_status()
    if status:
        running_build_id = str(status.get("build_id") or "")
        if running_build_id == local_build_id:
            print("✅ FondPeace Studio server is already running with latest build on http://127.0.0.1:8000")
            return None
        print(f"🔄 Updating running FondPeace Studio server (running={running_build_id or 'legacy'}, disk={local_build_id})...")
        _stop_stale_port_8000_server()

    print("🚀 Starting FondPeace Studio background engine...")
    server_script = BASE_DIR / "server.py"
    log_file = BASE_DIR / "server.log"
    log_fp = open(log_file, "a", encoding="utf-8")

    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe_to_use = str(pythonw) if pythonw.exists() else sys.executable

    silent_kwargs = get_silent_subprocess_kwargs()

    # Launch detached server process with pythonw + CREATE_NO_WINDOW + DETACHED_PROCESS (zero CMD flash)
    try:
        if os.name == 'nt':
            nt_kwargs = dict(silent_kwargs)
            # 0x00000008 is DETACHED_PROCESS, 0x00000200 is CREATE_NEW_PROCESS_GROUP
            nt_kwargs["creationflags"] = nt_kwargs.get("creationflags", 0) | 0x00000008 | 0x00000200
            proc = subprocess.Popen(
                [exe_to_use, str(server_script)],
                cwd=str(BASE_DIR),
                stdout=log_fp,
                stderr=log_fp,
                close_fds=True,
                **nt_kwargs
            )
        else:
            proc = subprocess.Popen(
                [exe_to_use, str(server_script)],
                cwd=str(BASE_DIR),
                stdout=log_fp,
                stderr=log_fp
            )
    finally:
        log_fp.close()

    # Wait for server to become responsive (Torch/Whisper takes ~8-12s)
    for i in range(60):
        time.sleep(0.5)
        if is_server_online():
            print("✨ FondPeace Studio engine online!")
            return proc

    print("⚠️ Warning: Server startup took longer than expected, opening app window...")
    return proc

def find_app_browser():
    candidates = [
        # Windows Chrome
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        # Windows Edge
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
        # Windows Brave
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        # macOS Chrome / Edge / Brave
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        # Linux
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/brave-browser",
        "/usr/bin/microsoft-edge",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None

def launch_native_app():
    build_id = get_studio_build_id()
    purge_stale_app_caches(build_id)
    ensure_server_running()

    browser = find_app_browser()
    launch_url = f"{SERVER_URL}/?v={build_id}"
    if not browser:
        print("⚠️ Chromium-based browser not found. Opening in default browser...")
        import webbrowser
        webbrowser.open(launch_url)
        return

    print("🎬 Opening FondPeace Studio in standalone native window (No URL / Frameless)...")
    cmd = [
        browser,
        f"--user-data-dir={APP_DATA_DIR}",
        "--disk-cache-size=1",
        "--media-cache-size=1",
        "--no-first-run",
        "--no-default-browser-check",
        f"--app={launch_url}",
        "--window-size=1460,940",
        "--window-position=50,30"
    ]
    subprocess.Popen(cmd)
    print("🎉 FondPeace Studio App launched successfully!")

if __name__ == "__main__":
    launch_native_app()
