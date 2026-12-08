"""
Smart Media Researcher & Moving Demo Catcher for FalconSpido Pro Motion.
Researches BOTH visual assets (clean hero photos, diagrams, GIFs, MP4/WebM demo clips,
clean authwall-free site captures) AND grounded factual data points (stars, tech stack,
CLI quickstart, metrics/numbers), then maps WHEN & WHERE each asset belongs in the reel.
"""

import base64
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.async_api import async_playwright

from config import FFMPEG_PATH, get_silent_subprocess_kwargs
from website_fetcher import normalize_website_url, website_display_name

_BADGE_FILTERS = (
    "shields.io",
    "badgen.net",
    "badge.fury.io",
    "travis-ci.",
    "codecov.io",
    "coveralls.io",
    "pepy.tech",
    "actions/workflows",
    "img.shields.",
    "star-history",
    "visitor-badge",
    "hits.seeyoufarm",
    "opencollective.com",
    "circleci.com",
)

_BADGE_KEYWORDS = (
    "badge",
    "license",
    "build",
    "status",
    "stars",
    "forks",
    "coverage",
    "sponsor",
    "discord",
    "ci/cd",
)


def is_clean_media_url(url: str, alt: str = "") -> bool:
    u = (url or "").strip().lower()
    a = (alt or "").strip().lower()
    if not u.startswith(("http://", "https://")):
        return False
    if any(b in u for b in _BADGE_FILTERS):
        return False
    if u.endswith(".svg") and any(k in u or k in a for k in _BADGE_KEYWORDS):
        return False
    if any(dim in u for dim in ("size=16", "size=20", "size=24", "height=16", "height=20")):
        return False
    return True


def _resolve_repo_url(raw_url: str, base_raw_url: str) -> str:
    u = (raw_url or "").strip().split()[0]
    if not u or u.startswith("data:"):
        return ""
    if u.startswith(("http://", "https://")):
        if "github.com/" in u and "/blob/" in u:
            return u.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
        return u
    if not base_raw_url:
        return ""
    return urllib.parse.urljoin(base_raw_url, u.lstrip("./").lstrip("/"))


def _http_fetch_bytes(url: str, max_bytes: int = 12_000_000, timeout: int = 9, method: str = "GET") -> Tuple[int, bytes, Dict[str, str]]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/png,image/jpeg,image/gif,video/mp4,video/webm,*/*;q=0.8",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            if method == "HEAD":
                return resp.status, b"", hdrs
            data = resp.read(max_bytes + 1)
            if len(data) > max_bytes:
                return 413, b"", hdrs
            return resp.status, data, hdrs
    except Exception:
        return 500, b"", {}


def _bytes_to_image_data_uri(raw: bytes, ctype: str = "") -> str:
    if not raw or len(raw) < 1600:
        return ""
    ct = (ctype or "").lower()
    if "svg" in ct or "html" in ct:
        return ""
    mime = "image/jpeg"
    if "png" in ct or raw[:4] == b"\x89PNG":
        mime = "image/png"
    elif "webp" in ct or raw[8:12] == b"WEBP":
        mime = "image/webp"
    elif "gif" in ct or raw[:3] == b"GIF":
        mime = "image/gif"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _extract_animated_frames_from_media(
    media_bytes: bytes,
    ext: str,
    work_dir: Path,
    tag: str,
    max_frames: int = 72,
    fps_extract: int = 12,
) -> List[str]:
    """
    Converts a discovered .mp4/.webm/.mov/.gif demo clip into a lightweight deterministic
    frame sequence (data URIs) so Playwright renders REAL moving demo footage frame-by-frame
    with zero buffering stalls inside `media_showcase`.
    """
    import subprocess

    frames_dir = work_dir / f"demo_frames_{tag}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    src_file = frames_dir / f"source.{ext.lstrip('.')}"
    src_file.write_bytes(media_bytes)

    out_pattern = str(frames_dir / "f_%04d.jpg")
    max_sec = max_frames / float(fps_extract)
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(src_file),
        "-t", f"{max_sec:.2f}",
        "-vf", f"fps={fps_extract},scale='min(680,iw)':-2:flags=lanczos",
        "-frames:v", str(max_frames),
        "-q:v", "4",
        out_pattern,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_silent_subprocess_kwargs())
    except Exception:
        return []
    finally:
        try:
            src_file.unlink()
        except OSError:
            pass

    uris: List[str] = []
    for jpg in sorted(frames_dir.glob("f_*.jpg")):
        raw = jpg.read_bytes()
        if raw:
            uris.append("data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii"))
    return uris


def _classify_asset(url: str, alt: str, is_video: bool = False) -> Tuple[str, int]:
    text = f"{url} {alt}".lower()
    if is_video or any(u in text for u in (".mp4", ".webm", ".mov", ".m4v")):
        return "moving_demo", 96
    if ".gif" in url.lower() or any(k in text for k in ("demo", "screencast", "walkthrough", "preview", "recording")):
        return "moving_demo", 90
    if any(k in text for k in ("architecture", "diagram", "pipeline", "workflow", "benchmark", "comparison", "chart")):
        return "architecture", 88
    if "opengraph.githubassets.com" in text or "hero" in text or "banner" in text:
        return "hero_banner", 92
    if "avatars.githubusercontent.com" in text or "logo" in text:
        return "logo", 78
    return "screenshot", 82


def _extract_factual_numbers(text: str) -> List[str]:
    """Pulls concrete verifiable stats/numbers from README or webpage text for storyboard grounding."""
    if not text:
        return []
    found: List[str] = []
    patterns = [
        r"(?:₹|\$|rs\.?\s*)\s?\d[\d,]*(?:\.\d+)?\s*(?:crore|cr|lakh|lakhs|k|m|b|million|billion)?",
        r"\b\d+(?:\.\d+)?\s*(?:%|x\s*faster|x\b|ms\b|fps\b|outlets?|stars?|users?|languages?|tools?)",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            val = re.sub(r"\s+", " ", m.group(0)).strip()
            if val and val.lower() not in [f.lower() for f in found] and len(val) <= 24:
                found.append(val)
            if len(found) >= 6:
                return found
    return found


def _extract_cli_command(text: str, repo_name: str = "") -> str:
    if not text:
        return f"git clone https://github.com/{repo_name}.git" if repo_name else ""
    for m in re.finditer(r"(?:pip install|npm install|npx|uv add|brew install|docker run|git clone)\s+[^\n`\"']{3,64}", text, re.IGNORECASE):
        cmd = m.group(0).strip()
        if len(cmd) <= 68:
            return cmd
    return f"git clone https://github.com/{repo_name}.git" if repo_name else ""


async def research_rich_target_assets(
    target_info: Dict[str, Any],
    content_excerpt: str,
    work_dir: Path,
    enhance_assets: bool = True,
) -> Dict[str, Any]:
    """
    Deeply researches both media assets (static + real moving MP4/GIF clips + clean web shots)
    and grounded factual data points (stats, quickstart commands, logo, media role assignments).
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    is_web = target_info.get("source_type") == "website"
    media_items: List[Dict[str, Any]] = []
    logo_uri = ""
    updated_excerpt = content_excerpt or target_info.get("page_excerpt", "")

    if is_web:
        url = target_info.get("url") or normalize_website_url(target_info.get("name", ""))
        shot_hero = work_dir / "clean_web_hero.jpg"
        shot_mid = work_dir / "clean_web_mid.jpg"
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
                )
                ctx = await browser.new_context(
                    viewport={"width": 1080, "height": 1350},
                    device_scale_factor=1,
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                )
                page = await ctx.new_page()
                page.set_default_timeout(25000)
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=22000)
                    await page.wait_for_load_state("networkidle", timeout=4500)
                except Exception:
                    pass
                await page.wait_for_timeout(850)

                extracted = await page.evaluate("""() => {
                    const killSelectors = [
                        '[role="dialog"]', '[aria-modal="true"]', '.modal__overlay',
                        '.contextual-sign-in-modal', '.artdeco-modal-overlay',
                        '[class*="sign-in-modal" i]', '[class*="authwall" i]',
                        '[class*="login-modal" i]', '[class*="cookie" i]',
                        '#onetrust-banner-sdk', '.fc-consent-root', '.cc-window',
                        '[data-testid="sheetDialog"]', '[data-testid="Mask"]',
                        '.paywall', '[class*="paywall" i]', '.backdrop'
                    ];
                    killSelectors.forEach(sel => {
                        document.querySelectorAll(sel).forEach(el => {
                            try { el.remove(); } catch (e) {}
                        });
                    });
                    document.querySelectorAll('div, section, aside').forEach(el => {
                        const cs = getComputedStyle(el);
                        if ((cs.position === 'fixed' || cs.position === 'sticky') && el.offsetHeight > window.innerHeight * 0.42 && el.offsetWidth > window.innerWidth * 0.42) {
                            const txt = (el.innerText || '').toLowerCase();
                            if (txt.includes('sign in') || txt.includes('log in') || txt.includes('join now') || txt.includes('continue with google') || txt.includes('cookie')) {
                                el.remove();
                            }
                        }
                        if (cs.filter && cs.filter.includes('blur')) el.style.filter = 'none';
                    });
                    document.documentElement.style.overflow = 'auto';
                    document.body.style.overflow = 'auto';
                    document.body.style.filter = 'none';

                    const imgs = [];
                    document.querySelectorAll('img').forEach(img => {
                        const src = img.currentSrc || img.src || '';
                        const r = img.getBoundingClientRect();
                        if (src.startsWith('http') && r.width >= 200 && r.height >= 120) {
                            imgs.push({ url: src, alt: (img.alt || '').trim(), area: r.width * r.height });
                        }
                    });
                    imgs.sort((a, b) => b.area - a.area);
                    const videos = [];
                    document.querySelectorAll('video, video source').forEach(v => {
                        const src = v.currentSrc || v.src || '';
                        if (src.startsWith('http')) videos.push(src);
                    });
                    const icon = document.querySelector('link[rel*="icon"]')?.href || '';
                    const ogImg = document.querySelector('meta[property="og:image"]')?.content || '';
                    const text = Array.from(document.querySelectorAll('h1, h2, h3, p, article, blockquote, li'))
                        .map(e => (e.innerText || '').trim())
                        .filter(t => t.length >= 18 && !t.toLowerCase().includes('sign in to view'))
                        .slice(0, 18)
                        .join('\\n');
                    return { imgs: imgs.slice(0, 5), videos: videos.slice(0, 2), ogImg, icon, text };
                }""")

                await page.screenshot(path=str(shot_hero), type="jpeg", quality=88)
                try:
                    await page.evaluate("window.scrollBy(0, 680)")
                    await page.wait_for_timeout(350)
                    await page.screenshot(path=str(shot_mid), type="jpeg", quality=86)
                except Exception:
                    pass
                await ctx.close()
                await browser.close()

                if extracted.get("text") and len(extracted["text"]) > len(updated_excerpt):
                    updated_excerpt = extracted["text"][:3600]

                if extracted.get("icon"):
                    st_i, raw_i, ct_i = _http_fetch_bytes(extracted["icon"], max_bytes=350_000, timeout=4)
                    if st_i == 200:
                        logo_uri = _bytes_to_image_data_uri(raw_i, ct_i.get("content-type", ""))

                seen_u = set()
                for v_url in (extracted.get("videos") or []):
                    if v_url in seen_u:
                        continue
                    seen_u.add(v_url)
                    st_v, raw_v, _ = _http_fetch_bytes(v_url, max_bytes=16_000_000, timeout=10)
                    if st_v == 200 and raw_v:
                        ext = "webm" if ".webm" in v_url.lower() else "mp4"
                        f_uris = _extract_animated_frames_from_media(raw_v, ext, work_dir, tag=f"web_{len(media_items)}")
                        if len(f_uris) >= 4:
                            media_items.append({
                                "data_uri": f_uris[0],
                                "frames": f_uris,
                                "is_animated": True,
                                "role": "moving_demo",
                                "score": 97,
                                "label": f"{website_display_name(url)[:24]} Live Clip",
                            })
                            break

                for item in (extracted.get("imgs") or []):
                    u = item.get("url", "")
                    if u in seen_u or not is_clean_media_url(u, item.get("alt", "")):
                        continue
                    seen_u.add(u)
                    st_m, raw_m, ct_m = _http_fetch_bytes(u, max_bytes=3_500_000, timeout=7)
                    if st_m != 200 or not raw_m:
                        continue
                    d_uri = _bytes_to_image_data_uri(raw_m, ct_m.get("content-type", ""))
                    if d_uri:
                        role, sc = _classify_asset(u, item.get("alt", ""))
                        media_items.append({
                            "data_uri": d_uri,
                            "frames": [],
                            "is_animated": False,
                            "role": "proof_photo" if role == "screenshot" else role,
                            "score": sc + 6,
                            "label": (item.get("alt") or target_info.get("title") or "Featured Visual")[:40],
                        })
                    if len(media_items) >= 3:
                        break

                if extracted.get("ogImg") and len(media_items) < 2 and extracted["ogImg"] not in seen_u:
                    st_o, raw_o, ct_o = _http_fetch_bytes(extracted["ogImg"], max_bytes=3_000_000, timeout=6)
                    if st_o == 200:
                        og_uri = _bytes_to_image_data_uri(raw_o, ct_o.get("content-type", ""))
                        if og_uri:
                            media_items.append({
                                "data_uri": og_uri,
                                "frames": [],
                                "is_animated": False,
                                "role": "hero_banner",
                                "score": 88,
                                "label": (target_info.get("title") or website_display_name(url))[:38],
                            })

                for shot_p, lbl, sc in [(shot_hero, website_display_name(url)[:34], 86), (shot_mid, "Key Section View", 78)]:
                    if shot_p.exists() and len(media_items) < 3:
                        raw_s = shot_p.read_bytes()
                        if raw_s:
                            media_items.append({
                                "data_uri": "data:image/jpeg;base64," + base64.b64encode(raw_s).decode("ascii"),
                                "frames": [],
                                "is_animated": False,
                                "role": "page_capture",
                                "score": sc,
                                "label": lbl,
                            })
        except Exception as e:
            print(f"[ProMotion Research] Website rich research fallback: {e}")

    else:
        repo_name = (target_info.get("name") or "").strip()
        owner = repo_name.split("/")[0] if "/" in repo_name else ""
        branch = target_info.get("default_branch") or "main"
        base_raw = f"https://raw.githubusercontent.com/{repo_name}/{branch}/" if repo_name else ""

        if owner:
            st_a, raw_a, ct_a = _http_fetch_bytes(f"https://avatars.githubusercontent.com/{owner}?s=160", max_bytes=300_000, timeout=5)
            if st_a == 200:
                logo_uri = _bytes_to_image_data_uri(raw_a, ct_a.get("content-type", ""))

        video_cands: List[Tuple[str, str]] = []
        image_cands: List[Tuple[str, str]] = []
        if updated_excerpt:
            for m in re.finditer(r'https?://[^\s"\'<>)]+\.(?:mp4|webm|mov|m4v)', updated_excerpt, re.IGNORECASE):
                video_cands.append((m.group(0), "Live Demo Video"))
            for m in re.finditer(r'<(?:video|source)[^>]+src=["\']([^"\']+)["\']', updated_excerpt, re.IGNORECASE):
                video_cands.append((m.group(1), "Demo Video"))
            for m in re.finditer(r"https?://github\.com/(?:user-attachments/assets|assets/[^\s\"'<>)]+)/[a-zA-Z0-9\-]+", updated_excerpt):
                ua = m.group(0)
                st_h, _, hdrs = _http_fetch_bytes(ua, timeout=4, method="HEAD")
                if st_h == 200 and "video" in hdrs.get("content-type", ""):
                    video_cands.append((ua, "GitHub Demo Recording"))
                elif st_h == 200:
                    image_cands.append((ua, "Attached Preview"))
            for m in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)", updated_excerpt):
                alt, raw_u = m.group(1), m.group(2)
                if raw_u.lower().endswith((".mp4", ".webm", ".mov")):
                    video_cands.append((raw_u, alt or "Demo Clip"))
                else:
                    image_cands.append((raw_u, alt or "Feature Preview"))
            for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\'][^>]*>', updated_excerpt, re.IGNORECASE):
                alt_m = re.search(r'alt=["\']([^"\']*)["\']', m.group(0), re.IGNORECASE)
                image_cands.append((m.group(1), alt_m.group(1) if alt_m else "Preview"))

        # Check homepage OG hero + repo tree if needed (inspired by RepoMediaCatcher)
        if repo_name and len(image_cands) < 3:
            st_t, tree_raw, _ = _http_fetch_bytes(f"https://api.github.com/repos/{repo_name}/git/trees/{branch}?recursive=1", max_bytes=1_500_000, timeout=4)
            if st_t == 200 and tree_raw:
                try:
                    tjson = json.loads(tree_raw.decode("utf-8", "ignore"))
                    for it in (tjson.get("tree") or [])[:450]:
                        pth = (it.get("path") or "").lower()
                        if any(k in pth for k in ("badge", "icon-16", "favicon", "node_modules")):
                            continue
                        if pth.endswith((".mp4", ".webm", ".mov")):
                            video_cands.append((it.get("path", ""), Path(pth).stem.replace("_", " ").title()))
                        elif pth.endswith((".gif", ".png", ".jpg", ".jpeg", ".webp")) and any(d in pth for d in ("demo", "asset", "screenshot", "preview", "doc", "media", "image", "img", "public")):
                            image_cands.append((it.get("path", ""), Path(pth).stem.replace("_", " ").title()))
                except Exception:
                    pass

        seen_v = set()
        for raw_v, lbl in video_cands:
            rv = _resolve_repo_url(raw_v, base_raw)
            if not rv or rv in seen_v:
                continue
            seen_v.add(rv)
            st_v, raw_bytes, hdrs = _http_fetch_bytes(rv, max_bytes=16_000_000, timeout=11)
            if st_v == 200 and raw_bytes:
                ext = "webm" if ".webm" in rv.lower() or "webm" in hdrs.get("content-type", "") else "mp4"
                f_uris = _extract_animated_frames_from_media(raw_bytes, ext, work_dir, tag=f"ghv_{len(media_items)}")
                if len(f_uris) >= 4:
                    media_items.append({
                        "data_uri": f_uris[0],
                        "frames": f_uris,
                        "is_animated": True,
                        "role": "moving_demo",
                        "score": 98,
                        "label": (lbl or "Live Video Demo")[:38],
                    })
                    break

        seen_i = set()
        for raw_u, alt in image_cands:
            ru = _resolve_repo_url(raw_u, base_raw)
            if not ru or ru in seen_i or not is_clean_media_url(ru, alt):
                continue
            seen_i.add(ru)
            st_i, raw_bytes, hdrs = _http_fetch_bytes(ru, max_bytes=12_000_000, timeout=10)
            if st_i != 200 or not raw_bytes:
                continue
            ctype = (hdrs.get("content-type") or "").lower()
            is_gif = ".gif" in ru.lower() or "gif" in ctype
            if is_gif and not any(m.get("is_animated") for m in media_items):
                f_uris = _extract_animated_frames_from_media(raw_bytes, "gif", work_dir, tag=f"gif_{len(media_items)}")
                if len(f_uris) >= 3:
                    media_items.append({
                        "data_uri": f_uris[0],
                        "frames": f_uris,
                        "is_animated": True,
                        "role": "moving_demo",
                        "score": 92,
                        "label": (alt or "Animated Demo")[:38],
                    })
                    continue

            d_uri = _bytes_to_image_data_uri(raw_bytes, ctype)
            if d_uri:
                role, sc = _classify_asset(ru, alt)
                media_items.append({
                    "data_uri": d_uri,
                    "frames": [],
                    "is_animated": False,
                    "role": role,
                    "score": sc,
                    "label": (alt or "Feature Preview")[:38],
                })
            if len(media_items) >= 3:
                break

        if repo_name and len(media_items) < 2:
            og_u = f"https://opengraph.githubassets.com/1/{repo_name}"
            st_o, raw_o, ct_o = _http_fetch_bytes(og_u, max_bytes=2_500_000, timeout=6)
            if st_o == 200:
                og_uri = _bytes_to_image_data_uri(raw_o, ct_o.get("content-type", ""))
                if og_uri:
                    media_items.append({
                        "data_uri": og_uri,
                        "frames": [],
                        "is_animated": False,
                        "role": "hero_banner",
                        "score": 81,
                        "label": repo_name[:38],
                    })

        # Ensure 2-3 clean live screenshots for 3D Carousel / Exploder / Zoom Tour
        if repo_name and len(media_items) < 3:
            hp_url = str(target_info.get("homepage") or "").strip()
            capture_url = hp_url if (hp_url.startswith("http") and not any(x in hp_url.lower() for x in ("twitter.com", "x.com", "discord", "youtube.com", "t.me"))) else f"https://github.com/{repo_name}"
            gh_shot_1 = work_dir / "clean_repo_live_1.jpg"
            gh_shot_2 = work_dir / "clean_repo_live_2.jpg"
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(
                        headless=True,
                        args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
                    )
                    ctx = await browser.new_context(
                        viewport={"width": 1080, "height": 1160},
                        device_scale_factor=1,
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    )
                    page = await ctx.new_page()
                    page.set_default_timeout(16000)
                    try:
                        await page.goto(capture_url, wait_until="domcontentloaded", timeout=14000)
                        await page.wait_for_load_state("networkidle", timeout=3500)
                    except Exception:
                        pass
                    await page.wait_for_timeout(950)
                    await page.evaluate("""() => {
                        document.querySelectorAll('[role="dialog"], .cookie-banner, #onetrust-banner-sdk').forEach(e => {
                            try { e.remove(); } catch (_) {}
                        });
                    }""")
                    await page.screenshot(path=str(gh_shot_1), type="jpeg", quality=88)
                    if len(media_items) < 3:
                        try:
                            scrolled = await page.evaluate("""() => {
                                const before = window.scrollY;
                                window.scrollBy(0, 680);
                                if (window.scrollY > before + 40) return true;
                                const sc = Array.from(document.querySelectorAll('div, main, section, iframe'))
                                  .find(el => el.scrollHeight > el.clientHeight + 200);
                                if (sc) { sc.scrollTop += 680; return sc.scrollTop > 40; }
                                return false;
                            }""")
                            if not scrolled:
                                sub_href = await page.evaluate("""() => {
                                    const a = Array.from(document.querySelectorAll('a[href]')).find(x =>
                                        /examples|demo|showcase|docs|features/i.test((x.textContent || '') + ' ' + (x.getAttribute('href') || ''))
                                    );
                                    return a ? a.href : '';
                                }""")
                                if sub_href and sub_href.startswith("http") and sub_href != capture_url:
                                    try:
                                        await page.goto(sub_href, wait_until="domcontentloaded", timeout=11000)
                                        await page.wait_for_load_state("networkidle", timeout=3000)
                                    except Exception:
                                        pass
                            await page.wait_for_timeout(800)
                            await page.screenshot(path=str(gh_shot_2), type="jpeg", quality=86)
                        except Exception:
                            pass
                    await ctx.close()
                    await browser.close()
                for s_path, s_lbl, s_score in [
                    (gh_shot_1, f"{repo_name.split('/')[-1]} Live UI", 91),
                    (gh_shot_2, "Live Demos & Examples", 87),
                ]:
                    if s_path.exists() and len(media_items) < 3:
                        raw_s = s_path.read_bytes()
                        if raw_s:
                            media_items.append({
                                "data_uri": "data:image/jpeg;base64," + base64.b64encode(raw_s).decode("ascii"),
                                "frames": [],
                                "is_animated": False,
                                "role": "page_capture",
                                "score": s_score,
                                "label": s_lbl[:38],
                            })
            except Exception:
                pass

    media_items.sort(key=lambda m: m.get("score", 0), reverse=True)
    media_items = media_items[:3]

    craft_stats = {"upscaled_count": 0, "cutout_count": 0, "focal_count": 0}
    if enhance_assets and media_items:
        from pro_motion.visual_craft import extract_subject_cutout_and_focal_crop, upscale_and_sharpen_asset

        enhanced_list: List[Dict[str, Any]] = []
        extra_focal: List[Dict[str, Any]] = []
        for idx, m in enumerate(media_items):
            item = dict(m)
            base_uri = str(item.get("data_uri") or "")
            if base_uri and not item.get("is_animated"):
                up_uri, up_info = upscale_and_sharpen_asset(base_uri, min_width=1280)
                if up_uri:
                    item["data_uri"] = up_uri
                    if up_info.get("upscaled"):
                        craft_stats["upscaled_count"] += 1
                cut_res = extract_subject_cutout_and_focal_crop(item["data_uri"])
                if cut_res.get("cutout_uri"):
                    item["cutout_uri"] = cut_res["cutout_uri"]
                    craft_stats["cutout_count"] += 1
                if cut_res.get("focal_uri"):
                    item["focal_uri"] = cut_res["focal_uri"]
                    craft_stats["focal_count"] += 1
                    if idx == 0:
                        extra_focal.append({
                            "data_uri": cut_res["focal_uri"],
                            "cutout_uri": cut_res.get("cutout_uri", ""),
                            "focal_uri": cut_res["focal_uri"],
                            "frames": [],
                            "is_animated": False,
                            "role": "focal_zoom",
                            "score": 85,
                            "label": f"{(item.get('label') or 'UI')[:24]} Close-Up",
                        })
            elif base_uri and item.get("frames"):
                # Sharpen hero thumbnail for animated clips
                up_uri, up_info = upscale_and_sharpen_asset(base_uri, min_width=1080)
                if up_uri:
                    item["data_uri"] = up_uri
                    if up_info.get("upscaled"):
                        craft_stats["upscaled_count"] += 1
            enhanced_list.append(item)
        media_items = (enhanced_list + extra_focal)[:4]

    facts_numbers = _extract_factual_numbers((target_info.get("description") or "") + "\n" + updated_excerpt[:2400])
    cli_cmd = "" if is_web else _extract_cli_command(updated_excerpt, target_info.get("name", ""))

    # Map clear media slot guidance ("when and where media is needed")
    media_slots_summary: List[str] = []
    for idx, m in enumerate(media_items[:4]):
        kind = "MOVING VIDEO/GIF DEMO" if m.get("is_animated") else m.get("role", "image").upper()
        media_slots_summary.append(f"media_index={idx}: [{kind}] '{m.get('label', 'Visual')}'")

    return {
        "media": media_items[:4],
        "logo_uri": logo_uri,
        "excerpt": updated_excerpt,
        "facts_numbers": facts_numbers,
        "cli_command": cli_cmd,
        "media_slots_summary": media_slots_summary,
        "craft_stats": craft_stats,
    }
