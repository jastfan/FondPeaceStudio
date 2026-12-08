"""
Modular AI Scene Director & Clean Media Catcher for FondPeace Pro Motion.
Turns any GitHub repo or Website/Article URL into:
  1. High-retention 80-98 word voiceover script (English or Hinglish)
  2. Clean topic-matched social caption + focused hashtags (zero broken slugs)
  3. 6-to-8 dynamic visual scenes (hook_hero, checklist_stack, bento_metrics,
     media_showcase, workflow_terminal, cta_closer) synced to Whisper chunks
  4. Authwall-free clean screenshots & hero media assets (no LinkedIn login popups)
"""

import base64
import html as html_lib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from playwright.async_api import async_playwright

from config import GEMINI_KEYS, TEMP_DIR
from script_generator import (
    CANDIDATE_MODELS,
    _clean_promo_domain,
    _ensure_brand_voiceover_cta,
    _resolve_brand_site,
    clean_gemini_markdown,
    clean_social_media_caption,
)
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
)


def _is_clean_media_url(url: str) -> bool:
    u = (url or "").strip().lower()
    if not u.startswith(("http://", "https://")):
        return False
    if any(b in u for b in _BADGE_FILTERS):
        return False
    if u.endswith(".svg") and any(k in u for k in ("badge", "license", "build", "status", "stars", "icon")):
        return False
    return True


def _download_image_as_data_uri(url: str, max_bytes: int = 2_500_000) -> str:
    """Downloads an image to a base64 data URI so offline Chromium renders 100% deterministically."""
    if not _is_clean_media_url(url):
        return ""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
                "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "svg" in ctype or "html" in ctype:
                return ""
            raw = resp.read(max_bytes + 1)
            if not raw or len(raw) > max_bytes or len(raw) < 1500:
                return ""
            mime = "image/jpeg"
            if "png" in ctype:
                mime = "image/png"
            elif "webp" in ctype:
                mime = "image/webp"
            elif "gif" in ctype:
                mime = "image/gif"
            b64 = base64.b64encode(raw).decode("ascii")
            return f"data:{mime};base64,{b64}"
    except Exception:
        return ""


def _file_to_data_uri(path: Path) -> str:
    if not path.exists():
        return ""
    raw = path.read_bytes()
    ext = path.suffix.lstrip(".").lower() or "png"
    if ext == "jpg":
        ext = "jpeg"
    return f"data:image/{ext};base64,{base64.b64encode(raw).decode('ascii')}"


def extract_github_clean_media(repo_info: Dict[str, Any], readme_text: str) -> List[Dict[str, str]]:
    """Extracts crisp non-badge hero/architecture/screenshot images from a GitHub repo."""
    repo_name = (repo_info.get("name") or "").strip()
    branch = repo_info.get("default_branch") or "main"
    base_raw = f"https://raw.githubusercontent.com/{repo_name}/{branch}/" if repo_name else ""

    candidates: List[Tuple[str, str]] = []
    if readme_text:
        for m in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)", readme_text):
            alt, raw_u = m.group(1), m.group(2)
            candidates.append((raw_u, alt or "Preview"))
        for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\'][^>]*>', readme_text, re.IGNORECASE):
            raw_u = m.group(1)
            alt_m = re.search(r'alt=["\']([^"\']*)["\']', m.group(0), re.IGNORECASE)
            candidates.append((raw_u, alt_m.group(1) if alt_m else "Preview"))

    resolved: List[Dict[str, str]] = []
    seen = set()
    for raw_u, alt in candidates:
        u = raw_u.strip()
        if not u or u.startswith("data:"):
            continue
        if not u.startswith(("http://", "https://")) and base_raw:
            u = urllib.parse.urljoin(base_raw, u.lstrip("./"))
        elif "github.com/" in u and "/blob/" in u:
            u = u.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
        if u in seen or not _is_clean_media_url(u):
            continue
        seen.add(u)
        data_uri = _download_image_as_data_uri(u)
        if data_uri:
            resolved.append({"data_uri": data_uri, "label": (alt or "Live Preview")[:42]})
        if len(resolved) >= 3:
            break

    # Always include crisp GitHub OpenGraph social card if fewer than 2 images found
    if repo_name and len(resolved) < 2:
        og_u = f"https://opengraph.githubassets.com/1/{repo_name}"
        og_uri = _download_image_as_data_uri(og_u)
        if og_uri:
            resolved.insert(0, {"data_uri": og_uri, "label": repo_name})

    return resolved


async def capture_clean_website_assets(
    site_info: Dict[str, Any],
    work_dir: Path,
) -> Dict[str, Any]:
    """
    Loads a website URL cleanly WITHOUT LinkedIn/X/Medium login popups, cookie banners,
    or paywall blurs, capturing clean high-res screenshots and extracting real article photos.
    """
    url = site_info.get("url") or normalize_website_url(site_info.get("name", ""))
    work_dir.mkdir(parents=True, exist_ok=True)
    result: Dict[str, Any] = {
        "title": site_info.get("title") or site_info.get("name") or "",
        "description": site_info.get("description") or "",
        "excerpt": site_info.get("page_excerpt") or "",
        "media": [],
    }

    shot_path = work_dir / "clean_web_hero.jpg"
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
                await page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass
            await page.wait_for_timeout(900)

            # Aggressively strip login walls, modals, cookie popups, and blurs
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
                // Remove fixed/sticky full-screen overlays blocking text
                document.querySelectorAll('div, section, aside').forEach(el => {
                    const cs = getComputedStyle(el);
                    if ((cs.position === 'fixed' || cs.position === 'sticky') && el.offsetHeight > window.innerHeight * 0.45 && el.offsetWidth > window.innerWidth * 0.45) {
                        const txt = (el.innerText || '').toLowerCase();
                        if (txt.includes('sign in') || txt.includes('log in') || txt.includes('join now') || txt.includes('continue with google') || txt.includes('cookie')) {
                            el.remove();
                        }
                    }
                    if (cs.filter && cs.filter.includes('blur')) {
                        el.style.filter = 'none';
                    }
                });
                document.documentElement.style.overflow = 'auto';
                document.body.style.overflow = 'auto';
                document.body.style.filter = 'none';

                const imgs = [];
                document.querySelectorAll('img').forEach(img => {
                    const src = img.currentSrc || img.src || '';
                    const r = img.getBoundingClientRect();
                    if (src.startsWith('http') && r.width >= 220 && r.height >= 140) {
                        imgs.push({ url: src, alt: (img.alt || '').trim() });
                    }
                });
                const ogImg = document.querySelector('meta[property="og:image"]')?.content || '';
                const text = Array.from(document.querySelectorAll('h1, h2, p, article, blockquote'))
                    .map(e => (e.innerText || '').trim())
                    .filter(t => t.length >= 20 && !t.toLowerCase().includes('sign in to view'))
                    .slice(0, 14)
                    .join('\\n');
                return { imgs: imgs.slice(0, 4), ogImg, text };
            }""")

            await page.screenshot(path=str(shot_path), type="jpeg", quality=88)
            await ctx.close()
            await browser.close()

            if extracted.get("text") and len(extracted["text"]) > len(result["excerpt"]):
                result["excerpt"] = extracted["text"][:3200]

            # Download extracted clean article photos first
            seen_u = set()
            for item in (extracted.get("imgs") or []):
                u = item.get("url", "")
                if u in seen_u or not _is_clean_media_url(u):
                    continue
                seen_u.add(u)
                d_uri = _download_image_as_data_uri(u)
                if d_uri:
                    result["media"].append({"data_uri": d_uri, "label": (item.get("alt") or result["title"] or "Featured")[:42]})
                if len(result["media"]) >= 2:
                    break

            if extracted.get("ogImg") and len(result["media"]) < 2 and extracted["ogImg"] not in seen_u:
                og_uri = _download_image_as_data_uri(extracted["ogImg"])
                if og_uri:
                    result["media"].append({"data_uri": og_uri, "label": (result["title"] or "Preview")[:42]})

            if shot_path.exists() and len(result["media"]) < 2:
                result["media"].append({
                    "data_uri": _file_to_data_uri(shot_path),
                    "label": website_display_name(url)[:40],
                })
    except Exception as e:
        print(f"[ProMotion Media] Clean web capture fallback: {e}")

    return result


def build_clean_focused_hashtags(
    short_name: str,
    topic_tags: List[str],
    brand_tag: str,
    is_website: bool = False,
) -> List[str]:
    """
    Produces 6-8 clean, non-spammy, topic-accurate hashtags (max 22 chars each)
    — eliminates broken 70-char URL-title hashtags and irrelevant keyword spam.
    """
    ordered: List[str] = []

    def _push(raw: str) -> None:
        cleaned = "#" + re.sub(r"[^a-z0-9]", "", (raw or "").lstrip("#").lower())
        if 3 <= len(cleaned) <= 22 and cleaned not in ordered:
            ordered.append(cleaned)

    if brand_tag:
        _push(brand_tag)

    # Short clean project slug (first 2 short words max, <= 18 chars)
    words = [w for w in re.split(r"[^a-zA-Z0-9]+", short_name or "") if len(w) >= 2]
    if words:
        slug = "".join(words[:2])[:18]
        _push(slug)

    for t in topic_tags or []:
        _push(t)

    defaults = (
        ["#business", "#startupindia", "#casestudy", "#entrepreneur", "#growth", "#reels"]
        if is_website
        else ["#github", "#opensource", "#aitools", "#coding", "#developers", "#techreels"]
    )
    for d in defaults:
        if len(ordered) >= 8:
            break
        _push(d)
    return ordered[:8]


def _derive_clean_keyword(short_name: str, target_url: str = "") -> str:
    """Picks a crisp 1-word Comment trigger from project name (never random author names like ANIKET)."""
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", short_name or "") if len(p) >= 3]
    stop = {"the", "and", "for", "with", "from", "how", "why", "what", "posts", "linkedin", "com", "www", "http", "https"}
    for p in parts:
        if p.lower() not in stop and len(p) <= 12:
            return p.upper()
    return "TOOL"


def _default_storyboard_fallback(
    target_info: Dict[str, Any],
    media_items: List[Dict[str, Any]],
    cta_kw: str,
    site_label: str,
    script_lang: str,
    facts_numbers: Optional[List[str]] = None,
    cli_command: str = "",
    visual_engine: str = "editorial",
) -> Dict[str, Any]:
    """High-craft deterministic storyboard fallback when Gemini API rate-limits."""
    is_web = target_info.get("source_type") == "website"
    raw_name = target_info.get("title") or target_info.get("name") or "Featured Tool"
    short_title = re.sub(r"\s*[|·\-–].*$", "", raw_name).strip()[:36] or "Featured Project"
    if "/" in short_title and not is_web:
        short_title = short_title.split("/")[-1]
    desc = (target_info.get("description") or "Automates your workflow with modern engineering.").strip()
    stars_today = (target_info.get("stars_today") or "").strip()
    total_stars = (target_info.get("total_stars") or "").strip()
    lang = (target_info.get("language") or ("Web" if is_web else "Code")).strip()
    has_media = len(media_items) > 0
    f0 = (facts_numbers[0] if facts_numbers else (total_stars or "10x Faster"))[:18]

    if script_lang == "hinglish":
        vo = (
            f"Aaj bhi log purane manual tareeke se time waste kar rahe hain, jabki {short_title} game change kar raha hai. "
            f"{desc[:110].rstrip('.')}! "
            f"Isme aapko milta hai fast execution, clean automation aur zero extra friction — bina kisi mehenge software ke. "
            f"Chahe aap builder ho ya creator, ye aapke ghanto ke kaam ko minutes mein khatam kar deta hai. "
            f"Comment karo {cta_kw} direct link ke liye, aur daily tools ke liye {site_label} check karo!"
        )
    else:
        vo = (
            f"Stop doing this the slow manual way when {short_title} changes the workflow completely. "
            f"{desc[:110].rstrip('.')}! "
            f"Instead of juggling complex setups, you get fast execution, modular workflows, and reliable output in seconds. "
            f"Developers and creators are already adopting it fast because it cuts hours of repetitive friction down to one clean step. "
            f"Comment {cta_kw} for the direct link, and visit {site_label} for more!"
        )

    if visual_engine == "cabinet_3d" and target_info.get("craft_pack") == "uiux-18":
        if script_lang == "hinglish":
            cab_scenes = [
                {
                    "type": "hook_hero", "headline": "UI UX Pro Max", "sub_text": "Taste Skill & Meng To",
                    "vo_line": "UI UX Pro Max, Taste Skill aur Meng To milkar aapke agent ko real studio design taste dete hain.",
                },
                {
                    "type": "node_architecture_flow", "headline": "unslop & Penpot", "sub_text": "Open Design & prototypes",
                    "vo_line": "Unslop generic screens ko human banata hai, jabki Open Design aur Penpot fast prototypes ready karte hain.",
                },
                {
                    "type": "takram_radial_infographic", "headline": "Excalidraw & shadcn", "sub_text": "Radix UI clean blocks",
                    "vo_line": "Excalidraw seconds mein wireframes draw karta hai, aur shadcn UI plus Radix crisp modular components dete hain.",
                },
                {
                    "type": "deck_deal_grid", "headline": "Tailwind, Lucide & Magic", "sub_text": "Icons & shimmer UI",
                    "vo_line": "Tailwind CSS layout scale karta hai, Lucide vector icons aur Magic UI smooth shimmer interactions laate hain.",
                },
                {
                    "type": "workflow_terminal", "headline": "Floating, Sonner & cmdk", "sub_text": "Tooltips, toasts & command menu",
                    "vo_line": "Floating UI smart tooltips anchor karta hai, Sonner sleek toasts aur cmdk instant Command K add karta hai.",
                },
                {
                    "type": "animated_chart_race", "headline": "dnd kit, Recharts, Storybook", "sub_text": "Idea -> sketch -> build -> ship",
                    "vo_line": "End mein dnd kit drag interactions, clickable Recharts aur Storybook har UI state ship karte hain.",
                },
            ]
        else:
            cab_scenes = [
                {
                    "type": "hook_hero", "headline": "UI UX Pro Max", "sub_text": "Taste Skill & Meng To",
                    "vo_line": "Give your AI agent studio-level taste right away with UI UX Pro Max, Taste Skill, and Meng To.",
                },
                {
                    "type": "node_architecture_flow", "headline": "unslop & Penpot", "sub_text": "Open Design & prototyping",
                    "vo_line": "Redesign generic screens using unslop, Open Design studio, and collaborative open-source prototypes in Penpot.",
                },
                {
                    "type": "takram_radial_infographic", "headline": "Excalidraw & shadcn", "sub_text": "Radix UI components",
                    "vo_line": "Sketch clear architecture in Excalidraw, then assemble accessible components you fully own with shadcn UI and Radix.",
                },
                {
                    "type": "deck_deal_grid", "headline": "Tailwind, Lucide & Magic", "sub_text": "Layout, icons & animation",
                    "vo_line": "Craft responsive layouts with Tailwind CSS, crisp matching Lucide icons, and smooth Magic UI motion pieces.",
                },
                {
                    "type": "workflow_terminal", "headline": "Floating, Sonner & cmdk", "sub_text": "Tooltips, toasts & Cmd-K",
                    "vo_line": "Anchor dynamic tooltips with Floating UI, trigger Sonner toast popups, and wire fast Command-K palettes with cmdk.",
                },
                {
                    "type": "animated_chart_race", "headline": "dnd kit, Recharts, Storybook", "sub_text": "Idea -> sketch -> build -> ship",
                    "vo_line": "Complete your product using dnd kit drag interactions, clickable Recharts analytics, and verified states in Storybook.",
                },
            ]
        finale_cta = (
            f"Saare 18 repo links ke liye comment karo {cta_kw} aur {site_label} dekho!"
            if script_lang == "hinglish"
            else f"Comment {cta_kw} for all 18 repo links, and visit {site_label}!"
        )
        cab_vo = " ".join([s["vo_line"] for s in cab_scenes] + [finale_cta])
        return {
            "voiceover": cab_vo,
            "finale_cta_vo": finale_cta,
            "caption": (
                f"🪵 18 Free GitHub Repos That Make AI Apps Look Studio-Built\n\n"
                f"Idea → sketch → build → polish → ship.\n\n"
                f"• 🎨 Skills & Wireframes: UI UX Pro Max, Taste Skill, Meng To, unslop, Open Design, Penpot, Excalidraw\n"
                f"• 🧩 UI & Icons: shadcn/ui, Radix UI, Tailwind CSS, Lucide, Magic UI\n"
                f"• ⚡ Motion, Toasts & Charts: Floating UI, Sonner, cmdk, dnd kit, Recharts, Storybook\n\n"
                f"💬 Comment \"{cta_kw}\" below for all 18 direct GitHub links!\n"
                f"🌐 Daily curated dev stacks: https://{site_label}\n\n"
                f"#uiux #github #webdev #shadcn #tailwindcss #frontend #designsystems"
            ),
            "caption_title": "18 GitHub Repos That Make AI Apps Look Studio-Built",
            "caption_summary": "Turn any coding agent into a full UI/UX design & component studio — skills, wireframes, shadcn/ui, motion, toasts & charts.",
            "caption_bullets": [
                "Design Skills: UI UX Pro Max, Taste Skill, Meng To, unslop",
                "Wireframes & Core UI: Penpot, Excalidraw, shadcn/ui, Radix, Tailwind, Lucide",
                "Polish & Charts: Magic UI, Floating UI, Sonner, cmdk, dnd kit, Recharts, Storybook",
            ],
            "topic_hashtags": ["#uiux", "#github", "#shadcn", "#webdev"],
            "cta_keyword": cta_kw,
            "topic_kind": "tech",
            "scenes": cab_scenes,
        }

    if visual_engine in ("onetake_map", "cabinet_3d"):
        star_txt = total_stars or f0
        cmd_clean = (cli_command or f"npx {short_title.lower()}").strip()
        if script_lang == "hinglish":
            ot_scenes = [
                {
                    "type": "hook_hero", "headline": short_title[:22], "sub_text": desc[:48] or "Modern workflow engine",
                    "vo_line": f"Purane slow setups chhodo! {short_title} aapko deta hai clean production flow.",
                },
                {
                    "type": "node_architecture_flow", "headline": "Core Stack", "sub_text": f"{lang} modular pipeline",
                    "vo_line": f"Iska {lang} architecture geometry, layers aur fast execution sab handle karta hai.",
                },
                {
                    "type": "takram_radial_infographic", "headline": star_txt, "hero_stat": star_txt,
                    "sub_text": f"{star_txt} developers scaling fast",
                    "vo_line": f"{star_txt} se zyada developers aur stars ke saath yeh industry favorite ban chuka hai.",
                },
                {
                    "type": "media_tour_zoom" if has_media else "deck_deal_grid", "headline": "Live Showcase",
                    "sub_text": media_items[0].get("label", "Real projects in action")[:42] if has_media else "Real live examples ready",
                    "media_index": 0,
                    "vo_line": f"Screen par live examples dekho jahan shaders, UI aur interactive scenes smooth chalte hain.",
                },
                {
                    "type": "workflow_terminal", "headline": "Quick Start", "input_text": cmd_clean[:32],
                    "sub_text": f"One step: {cmd_clean[:28]}",
                    "vo_line": f"Bas ek command run karo aur kuch hi seconds mein apna live project start karo.",
                },
                {
                    "type": "deck_deal_grid", "headline": "Live Presets", "sub_text": f"60fps modes on {site_label}",
                    "vo_line": f"Lighting aur showcase modes ko live switch karke instant smooth preview dekho.",
                },
            ]
        else:
            ot_scenes = [
                {
                    "type": "hook_hero", "headline": short_title[:22], "sub_text": desc[:48] or "Modern workflow engine",
                    "vo_line": f"Stop building from scratch! {short_title} ships fast production results straight out of the box.",
                },
                {
                    "type": "node_architecture_flow", "headline": "Core Architecture", "sub_text": f"{lang} modular runtime",
                    "vo_line": f"Inside the core stack, {lang} layers keep rendering and execution fast and modular.",
                },
                {
                    "type": "takram_radial_infographic", "headline": star_txt, "hero_stat": star_txt,
                    "sub_text": f"{star_txt} GitHub adoption",
                    "vo_line": f"Backed by {star_txt} stars on GitHub, builders rely on it every single day.",
                },
                {
                    "type": "media_tour_zoom" if has_media else "deck_deal_grid", "headline": "Live Examples",
                    "sub_text": media_items[0].get("label", "Production projects live")[:42] if has_media else "Interactive scenes ready",
                    "media_index": 0,
                    "vo_line": f"Look at the live showcase bringing real interactive visuals and rich experiences to life.",
                },
                {
                    "type": "workflow_terminal", "headline": "Quick Start", "input_text": cmd_clean[:32],
                    "sub_text": f"Run {cmd_clean[:32]}",
                    "vo_line": f"One quick command installs everything so your next build starts running in seconds.",
                },
                {
                    "type": "deck_deal_grid", "headline": "Interactive Modes", "sub_text": f"Switch live presets at {site_label}",
                    "vo_line": "Toggle styles and live shaders dynamically right inside your browser canvas.",
                },
            ]
        finale_cta = (
            f"Direct link ke liye comment karo {cta_kw} aur {site_label} check karo!"
            if script_lang == "hinglish"
            else f"Comment {cta_kw} for the direct link, and visit {site_label}!"
        )
        ot_vo = " ".join([s["vo_line"] for s in ot_scenes] + [finale_cta])
        return {
            "voiceover": ot_vo,
            "finale_cta_vo": finale_cta,
            "caption": (
                f"🚀 {short_title}: Complete Breakdown\n\n"
                f"{desc}\n\n"
                f"• ⚡ {star_txt} adoption & {lang} runtime\n"
                f"• 🔥 Ready in one quick command\n\n"
                f"💬 Comment \"{cta_kw}\" below and I'll send the direct link!\n"
                f"🌐 Daily tools & breakdowns: https://{site_label}\n\n"
                f"{' '.join(build_clean_focused_hashtags(short_title, [], '#' + site_label.split('.')[0], is_website=is_web))}"
            ),
            "cta_keyword": cta_kw,
            "topic_kind": "business" if is_web else "tech",
            "scenes": ot_scenes,
        }

    if visual_engine in ("carrera3d", "cinema3d_phone"):
        return {
            "voiceover": vo,
            "caption": (
                f"🚀 {short_title}: Faster Workflow Breakdown\n\n"
                f"{desc}\n\n"
                f"• ⚡ Clean 3D visual breakdown & live proof\n"
                f"• 🔥 Built for builders, creators & fast movers\n\n"
                f"💬 Comment \"{cta_kw}\" below and I'll send the direct link!\n"
                f"🌐 Daily tools & breakdowns: https://{site_label}\n\n"
                f"{' '.join(build_clean_focused_hashtags(short_title, [], '#' + site_label.split('.')[0], is_website=is_web))}"
            ),
            "cta_keyword": cta_kw,
            "topic_kind": "business" if is_web else "tech",
            "scenes": [
                {
                    "type": "hook_hero",
                    "widget": "crt_hero",
                    "headline": short_title[:22],
                    "accent": "Core Engine",
                    "card_title": short_title[:18],
                    "sub_text": desc[:34] or "Autonomous workflow engine",
                    "hero_stat": total_stars or "LIVE",
                    "transition": "zoom_punch", "camera": "push_in", "mood": "hook",
                },
                {
                    "type": "takram_radial_infographic",
                    "widget": "atom_counter",
                    "headline": f0,
                    "accent": "Verified Reach",
                    "card_title": "Traction & Scale",
                    "sub_text": stars_today or f"Trusted by {lang} devs",
                    "hero_stat": f0,
                    "transition": "whip_left", "camera": "pan_drift", "mood": "chart",
                },
                {
                    "type": "media_tour_zoom",
                    "widget": "sharp_4x_lens",
                    "headline": "Crystal Clarity",
                    "accent": "Zero Friction",
                    "card_title": "4x Sharper Setup",
                    "sub_text": "Replaces slow tab switching",
                    "hero_stat": "4x",
                    "transition": "zoom_punch", "camera": "push_in", "mood": "point",
                },
                {
                    "type": "node_architecture_flow",
                    "widget": "live_media" if has_media else "node_pipeline",
                    "headline": "Live Pipeline",
                    "accent": "In Action",
                    "card_title": media_items[0].get("label", "Live Demo")[:18] if has_media else "Smart Pipeline",
                    "sub_text": "Prompt -> Execute -> Done",
                    "hero_stat": "AUTO",
                    "transition": "flash_cut", "camera": "pan_drift", "mood": "explain",
                },
                {
                    "type": "code_diff_studio",
                    "widget": "morph_3d_badge" if visual_engine == "carrera3d" else "ai_to_clean_ui",
                    "headline": "Pure Output",
                    "accent": "No Bloat",
                    "card_title": "Zero AI Slop",
                    "sub_text": cli_command[:28] or "Clean modular architecture",
                    "hero_stat": "READY",
                    "transition": "blur_dissolve", "camera": "push_in", "mood": "type",
                },
                {
                    "type": "cta_closer",
                    "widget": "mp4_wave",
                    "headline": f"Comment {cta_kw}",
                    "accent": "Get Direct Link",
                    "card_title": f"Comment {cta_kw}",
                    "sub_text": f"Full stack at {site_label}",
                    "hero_stat": cta_kw,
                    "transition": "zoom_punch", "camera": "push_in", "mood": "win",
                },
            ],
        }
    elif visual_engine == "printfilm":
        scenes = [
            {
                "type": "ink_underline_opener",
                "badge": "EDITORIAL REPORT",
                "headline": short_title[:24],
                "accent": "changes everything",
                "card_title": short_title[:20],
                "card_mode": "VERIFIED",
                "sub_text": desc[:48],
                "notes": [
                    {"title": "Legacy Steps", "sub": "Slow manual grind"},
                    {"title": short_title[:16], "sub": "Broadsheet Clean"},
                ],
                "transition": "zoom_punch", "camera": "push_in", "mood": "hook",
            },
            {
                "type": "takram_radial_infographic",
                "headline": "Real velocity" if script_lang == "english" else "Asli speed",
                "accent": "in production",
                "hero_stat": f0,
                "hero_label": "BENCHMARK REACH",
                "sub_text": "Verified repository momentum",
                "from_label": "Manual Work",
                "to_label": f"{short_title[:14]} Ready",
                "transition": "whip_left", "camera": "pan_drift", "mood": "chart",
                "topic_kind": "business" if is_web else "tech",
            },
            {
                "type": "deck_deal_grid",
                "headline": "Three pillars",
                "accent": "inside",
                "stamp_text": "VERIFIED",
                "transition": "flash_cut", "camera": "pan_drift", "mood": "explain",
                "items": [
                    {"num": "1", "title": "Direct Ingestion", "sub": "Reads structure cleanly"},
                    {"num": "2", "title": f"{lang} Runtime", "sub": "Modular automation"},
                    {"num": "3", "title": f0, "sub": "Studio output"},
                ],
            },
        ]
    elif visual_engine == "dramaclaw":
        scenes = [
            {
                "type": "comic_story_panels",
                "headline": "Everyone hates" if script_lang == "english" else "Yahi sabse",
                "accent": "slow tabs" if script_lang == "english" else "badi problem thi",
                "transition": "flash_cut", "camera": "shake_hit", "mood": "shock",
                "panels": [
                    {"title": "Old Pain", "sub": "Hours of manual tabs", "sfx": "UGHH!"},
                    {"title": "Discovery", "sub": f"{short_title[:12]} drops in", "sfx": "WHAT?!"},
                    {"title": "Win", "sub": "Automated in 1 click", "sfx": "BOOM!"},
                ],
            },
            {
                "type": "whiteboard_desk_story",
                "badge": "DRAMA TURNAROUND",
                "headline": "Chaos to",
                "accent": "instant flow",
                "old_label": "Stacked manual bottlenecks",
                "new_label": f"{short_title[:16]} handles it cleanly",
                "transition": "zoom_punch", "camera": "push_in", "mood": "shock",
            },
            {
                "type": "ai_chat_demo",
                "headline": "Watch one prompt",
                "accent": "solve it",
                "notif_title": f"{short_title[:14]} Complete",
                "notif_sub": f"Finished in seconds ({f0})",
                "prompt_text": f"Run {short_title[:16]} automatically...",
                "reply_text": "Pipeline executed cleanly with zero manual steps.",
                "reply_chips": ["Fast", "Clean", "Verified"],
                "transition": "whip_left", "camera": "pan_drift", "mood": "explain",
            },
        ]
    elif visual_engine == "aseprite_retro":
        scenes = [
            {
                "type": "workflow_terminal",
                "headline": f"Boot {short_title[:14]}",
                "accent": "in terminal",
                "cmd": cli_command or f"npx {short_title.lower().replace(' ', '-')}",
                "status_ok": f"{f0} · ZERO BLOAT",
                "transition": "flash_cut", "camera": "push_in", "mood": "type",
            },
            {
                "type": "code_diff_studio",
                "headline": "Clean code upgrade",
                "accent": "diff view",
                "filename": "pipeline.config",
                "old_lines": ["- manual repetitive workflow", "- slow multi-tab bottlenecks"],
                "new_lines": [f"+ {short_title[:20]} automated", f"+ verified {f0} speed gain"],
                "transition": "blur_dissolve", "camera": "pan_drift", "mood": "type",
            },
            {
                "type": "node_architecture_flow",
                "headline": "Pixel OS flow",
                "accent": "step by step",
                "nodes": [
                    {"icon": "eye", "title": "Read Context", "sub": "Structured input"},
                    {"icon": "cpu", "title": f"{lang} Core", "sub": "Fast execution"},
                    {"icon": "rocket", "title": "Export Clean", "sub": "Zero bloat"},
                ],
                "transition": "whip_left", "camera": "pan_drift", "mood": "point",
            },
        ]
    elif visual_engine == "stickman":
        scenes: List[Dict[str, Any]] = [
            {
                "type": "whiteboard_desk_story",
                "badge": "REAL WORKFLOW" if is_web else f"{lang.upper()} UPGRADE",
                "headline": "Stop grinding" if script_lang == "english" else "Purana bojh",
                "accent": "like before" if script_lang == "english" else "chhod do",
                "old_label": "Manual repetitive steps",
                "new_label": f"{short_title[:16]} automates it",
                "transition": "zoom_punch",
                "camera": "push_in",
                "mood": "shock",
            },
            {
                "type": "ink_underline_opener",
                "badge": "BIG SHIFT",
                "headline": short_title[:24],
                "accent": "changes everything",
                "card_title": short_title[:22],
                "card_mode": "1-CLICK LIVE",
                "sub_text": desc[:48],
                "notes": [
                    {"title": "Manual Way", "sub": "Hours lost daily"},
                    {"title": short_title[:18], "sub": "Runs in seconds"},
                ],
                "transition": "whip_left",
                "camera": "pan_drift",
                "mood": "hook",
            },
            {
                "type": "comic_story_panels",
                "headline": "Creator vs" if script_lang == "english" else "Dekho asli",
                "accent": "smart automation" if script_lang == "english" else "magic",
                "transition": "flash_cut",
                "camera": "shake_hit",
                "mood": "shock",
                "panels": [
                    {"title": "Before", "sub": "Complex manual tabs", "sfx": "UGHH!"},
                    {"title": "Your Side", "sub": "One prompt or click", "sfx": "NO WAY!"},
                    {"title": f"{short_title[:12]}", "sub": "Delivers clean result", "sfx": "DONE!"},
                ],
            },
        ]
    elif visual_engine == "carousel3d":
        scenes = [
            {
                "type": "ink_underline_opener",
                "badge": "3D STUDIO TOUR",
                "headline": short_title[:24],
                "accent": "replaces bloat" if script_lang == "english" else "ab fast hai",
                "card_title": short_title[:22],
                "card_mode": "VERIFIED",
                "sub_text": desc[:48],
                "transition": "zoom_punch",
                "camera": "push_in",
                "mood": "hook",
            },
            {
                "type": "cuboid_turn_3d",
                "headline": "3 sides of" if script_lang == "english" else "Teen angles",
                "accent": "this workflow" if script_lang == "english" else "ek screen mein",
                "transition": "whip_left",
                "camera": "push_in",
                "mood": "explain",
                "faces": [
                    {"tag": "FACE 01", "title": "Visual Source", "sub": "Live UI / code context", "icon": "eye"},
                    {"tag": "FACE 02", "title": total_stars or f0, "sub": stars_today or "High growth traction", "icon": "spark"},
                    {"tag": "FACE 03", "title": f"{lang} Engine", "sub": "Clean modular execution", "icon": "rocket"},
                ],
            },
            {
                "type": "deck_deal_grid",
                "headline": "What makes" if script_lang == "english" else "Kyun sab use",
                "accent": "it effortless" if script_lang == "english" else "kar rahe hain",
                "stamp_text": "VERIFIED FREE",
                "transition": "flash_cut",
                "camera": "pan_drift",
                "mood": "win",
                "items": [
                    {"num": "1", "title": "Zero Complex Friction", "sub": "Runs right away"},
                    {"num": "2", "title": total_stars or f0, "sub": stars_today or "Verified momentum"},
                    {"num": "3", "title": "Clean Export", "sub": "Ready for production"},
                ],
            },
        ]
    else:
        # 'editorial' Claude Warm Cream Paper & default diverse composition
        scenes = [
            {
                "type": "ink_underline_opener",
                "badge": "CLAUDE PAPER EDITION" if is_web else f"{lang.upper()} SPOTLIGHT",
                "headline": short_title[:24],
                "accent": "works differently" if script_lang == "english" else "game badal raha hai",
                "card_title": short_title[:22],
                "card_mode": "READY NOW",
                "sub_text": desc[:48],
                "notes": [
                    {"title": "Old Manual Setup", "sub": "Slow switching"},
                    {"title": short_title[:18], "sub": "1-Step Flow"},
                ],
                "transition": "zoom_punch",
                "camera": "push_in",
                "mood": "hook",
            },
            {
                "type": "takram_radial_infographic",
                "headline": "Measured jump" if script_lang == "english" else "Asli speed",
                "accent": "with zero guesswork" if script_lang == "english" else "bina friction",
                "hero_stat": f0,
                "hero_label": "TRENDING IMPACT" if is_web else "GITHUB VELOCITY",
                "sub_text": "Clean automation vs slow tabs",
                "from_label": "Manual Work",
                "to_label": f"{short_title[:14]} Ready",
                "transition": "whip_left",
                "camera": "shake_hit",
                "mood": "chart",
                "topic_kind": "business" if is_web else "tech",
            },
            {
                "type": "cuboid_turn_3d" if len(media_items) >= 2 else "deck_deal_grid",
                "headline": "Inside every" if script_lang == "english" else "Har ek layer",
                "accent": "building block" if script_lang == "english" else "ek saath",
                "stamp_text": "OPEN ACCESS",
                "transition": "flash_cut",
                "camera": "push_in",
                "mood": "explain",
                "faces": [
                    {"tag": "01 INPUT", "title": "Smart Ingestion", "sub": "Reads structure cleanly", "icon": "eye"},
                    {"tag": "02 CORE", "title": f"{lang} Powered", "sub": "Zero redundant steps", "icon": "cpu"},
                    {"tag": "03 RESULT", "title": f0, "sub": "Ready to ship", "icon": "rocket"},
                ],
                "items": [
                    {"num": "1", "title": "Smart Ingestion", "sub": "Reads structure cleanly"},
                    {"num": "2", "title": f"{lang} Powered", "sub": "Zero redundant steps"},
                    {"num": "3", "title": f0, "sub": "Fast production output"},
                ],
            },
        ]

    if has_media:
        scenes.append({
            "type": "media_tour_zoom",
            "headline": "Closer look" if script_lang == "english" else "Live preview",
            "accent": "magnifying tour" if script_lang == "english" else "zoom karke dekho",
            "media_index": 0,
            "compare": len(media_items) >= 2 and not media_items[0].get("is_animated"),
            "caption_chip": media_items[0].get("label", short_title)[:30],
            "transition": "zoom_punch",
            "camera": "push_in",
            "mood": "point",
        })

    fifth_scene = (
        {
            "type": "apple_money_impact",
            "headline": "Zero overhead" if script_lang == "english" else "Zero jhanjhat",
            "accent": "real results" if script_lang == "english" else "pure results",
            "hero_stat": f0,
            "hero_label": "MEASURED MOMENTUM",
            "sub_text": f"Built with {short_title[:18]}",
            "transition": "whip_left",
            "camera": "shake_hit",
            "mood": "win",
            "topic_kind": "business" if is_web else "tech",
        }
        if (is_web or visual_engine == "carousel3d")
        else {
            "type": "code_diff_studio",
            "headline": "Before vs" if script_lang == "english" else "Pehle aur",
            "accent": "clean upgrade" if script_lang == "english" else "ab ka farak",
            "filename": cli_command[:24] or "workflow.config",
            "old_lines": ["- manual repetitive workflow", "- slow multi-tab bottlenecks"],
            "new_lines": [f"+ {short_title[:20]} automated", f"+ verified {f0} speed gain"],
            "transition": "blur_dissolve",
            "camera": "push_in",
            "mood": "type",
        }
    )

    scenes.extend([
        fifth_scene,
        {
            "type": "cta_closer",
            "headline": f'Comment "{cta_kw}"',
            "accent": "for direct link",
            "pill_text": f"💬 COMMENT {cta_kw}",
            "sub_text": f"Full breakdown & tools at {site_label}",
            "transition": "zoom_punch",
            "camera": "push_in",
            "mood": "win",
        },
    ])

    tags = build_clean_focused_hashtags(short_title, [], f"#{site_label.split('.')[0]}", is_website=is_web)
    caption = (
        f"🚀 {short_title}: Faster Workflow Breakdown\n\n"
        f"{desc}\n\n"
        f"• ⚡ Clean execution without complex friction\n"
        f"• 🔥 Built for builders, creators & fast movers\n\n"
        f"💬 Comment \"{cta_kw}\" below and I'll send the direct link!\n"
        f"🌐 Daily tools & breakdowns: https://{site_label}\n\n"
        f"{' '.join(tags)}"
    )
    return {
        "voiceover": vo,
        "caption": caption,
        "cta_keyword": cta_kw,
        "topic_kind": "business" if is_web else "tech",
        "scenes": scenes[:6],
    }


def _enrich_scenes_with_choreography(
    scenes: List[Dict[str, Any]],
    is_web: bool,
    media_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Upgrades legacy card-only scenes into Visual-First Cinema archetypes
    (node_architecture_flow, animated_chart_race, carousel_stage_3d, exploded_3d_stack, media_tour_zoom)
    and guarantees valid choreography & media indices.
    """
    transitions = ("zoom_punch", "whip_left", "flash_cut", "blur_dissolve")
    mood_map = {
        "ink_underline_opener": "hook",
        "whiteboard_desk_story": "shock",
        "cuboid_turn_3d": "explain",
        "takram_radial_infographic": "chart",
        "deck_deal_grid": "win",
        "hook_hero": "hook",
        "node_architecture_flow": "point",
        "code_diff_studio": "type",
        "ai_chat_demo": "explain",
        "comic_story_panels": "shock",
        "apple_money_impact": "win",
        "carousel_stage_3d": "explain",
        "exploded_3d_stack": "shock",
        "media_tour_zoom": "point",
        "media_showcase": "point",
        "animated_chart_race": "chart",
        "workflow_terminal": "type",
        "cta_closer": "win",
        "strike_or_check": "shock",
        "checklist_stack": "explain",
        "bento_metrics": "chart",
    }
    topic_kind = "business" if is_web else "tech"
    out: List[Dict[str, Any]] = []
    seen_chart = any(s.get("type") == "animated_chart_race" for s in scenes)
    seen_flow = any(s.get("type") == "node_architecture_flow" for s in scenes)

    for idx, sc in enumerate(scenes):
        entry = dict(sc)
        stype = entry.get("type", "")

        # Upgrade flat text-card scenes automatically to Visual-First equivalents
        if stype == "checklist_stack" and not seen_flow:
            seen_flow = True
            entry["type"] = "node_architecture_flow"
            entry["nodes"] = [
                {
                    "icon": ["eye", "cpu", "rocket"][k % 3],
                    "title": it.get("title") or it.get("label") or f"Step {k+1}",
                    "sub": it.get("sub") or "Clean workflow",
                }
                for k, it in enumerate((entry.get("items") or [])[:3])
            ]
            stype = "node_architecture_flow"
        elif stype == "bento_metrics" and not seen_chart:
            seen_chart = True
            cards = entry.get("cards") or []
            c0 = cards[0] if cards else {"tag": "IMPACT", "big": "10x Faster"}
            entry["type"] = "animated_chart_race"
            entry.setdefault("hero_stat", str(c0.get("big") or "10x"))
            entry.setdefault("hero_label", str(c0.get("tag") or "VERIFIED IMPACT"))
            entry.setdefault("bars", [
                {"label": "Manual Process", "pct": 24, "display": "Slow", "tone": "muted"},
                {"label": str(c0.get("sub") or "Automated Stack")[:24], "pct": 94, "display": str(c0.get("big") or "94%"), "tone": "accent"},
            ])
            stype = "animated_chart_race"
        elif stype == "media_showcase":
            entry["type"] = "media_tour_zoom"
            stype = "media_tour_zoom"

        entry.setdefault("transition", transitions[idx % len(transitions)])
        entry.setdefault("camera", "push_in" if stype in ("hook_hero", "media_tour_zoom", "workflow_terminal", "exploded_3d_stack", "code_diff_studio") else ("shake_hit" if stype in ("animated_chart_race", "apple_money_impact", "comic_story_panels") else "pan_drift"))
        entry["mood"] = mood_map.get(stype, "explain")
        entry.setdefault("topic_kind", topic_kind)
        if stype == "media_tour_zoom" and media_items:
            m_idx = int(entry.get("media_index") or 0)
            entry["media_index"] = max(0, min(m_idx, len(media_items) - 1))
        out.append(entry)
    return out


def generate_pro_motion_plan(
    target_info: Dict[str, Any],
    content_excerpt: str,
    media_items: List[Dict[str, Any]],
    brand_text: str = "falconspido.com",
    promo_url: str = "falconspido.com",
    script_lang: str = "hinglish",
    custom_script: str = "",
    custom_caption: str = "",
    research_bundle: Optional[Dict[str, Any]] = None,
    visual_engine: str = "editorial",
    edit_density: str = "visual_first",
    cut_pace: str = "balanced",
) -> Dict[str, Any]:
    """
    Calls Gemini to write BOTH:
      - Punchy 26-32s Hinglish/English voiceover script (~85-98 words, 3.2 wps)
      - 6-scene VISUAL-FIRST motion storyboard JSON (SVG diagrams, 3D Exploder, 3D Carousel, Chart Race, Shotcraft Tour)
    """
    is_web = target_info.get("source_type") == "website"
    name = target_info.get("name") or "Featured Project"
    short_name = (target_info.get("title") or name.split("/")[-1]).strip()
    desc = (target_info.get("description") or "").strip()
    url = target_info.get("url") or name
    site_label, site_https, brand_tag = _resolve_brand_site(brand_text=brand_text, promo_url=promo_url)
    cta_kw = "DESIGN" if target_info.get("craft_pack") == "uiux-18" else _derive_clean_keyword(short_name, url)

    facts_numbers = (research_bundle or {}).get("facts_numbers") or []
    cli_cmd = (research_bundle or {}).get("cli_command") or ""
    media_slots_summary = (research_bundle or {}).get("media_slots_summary") or []

    lang_rule = (
        "Write the voiceover in natural, punchy conversational HINGLISH (Roman Hindi mixed with clean English tech/business terms, like @sazztech & top Indian tech creators — e.g., 'Abhi bhi ghanto lagate ho? Ye free tool dekho!'). Keep sentences short and crisp ending with clean full stops."
        if script_lang == "hinglish"
        else "Write the voiceover in ultra-crisp, punchy English (short high-energy sentences, zero corporate fluff)."
    )
    if media_slots_summary:
        media_hint = "Researched visual slots:\n  - " + "\n  - ".join(media_slots_summary) + "\nAssign 'media_tour_zoom' (Shotcraft cursor tour) or 'carousel_stage_3d' using media_index (prefer MOVING VIDEO/GIF DEMO or HERO/PROOF visual at Step 4!)."
    elif media_items:
        media_hint = f"Extracted {len(media_items)} clean visual assets (media_index 0..{len(media_items)-1}). Include a 'media_tour_zoom' scene with media_index: 0."
    else:
        media_hint = "No external images extracted; lean heavily on 'exploded_3d_stack', 'node_architecture_flow', and 'animated_chart_race' visuals instead of plain cards!"

    facts_hint = ", ".join(facts_numbers) if facts_numbers else "Use verified repo/page context only"

    fb = _default_storyboard_fallback(
        target_info, media_items, cta_kw, site_label, script_lang,
        facts_numbers=facts_numbers, cli_command=cli_cmd,
        visual_engine=visual_engine,
    )
    example_scenes_json = json.dumps(fb["scenes"], ensure_ascii=False, indent=4)

    prompt = f"""
You are a viral short-form Visual Motion Director (combining Claude Warm Cream Paper editorial aesthetics, HyperFrames 3D Cuboids, Ink Press marker underlines, Takram Radial Infographics, Whiteboard Illustrated Stickman vignettes, Video-Shotcraft Magnifier Tours, and Hypit word popups).
NEVER repeat boring dark text-row boxes or generic cards! Create tactile, visually fresh scenes matched to this engine track: '{visual_engine}'.
Create a complete JSON production plan for a 27-to-32 second vertical Reel (1080x1920).

TARGET DETAILS:
- Name: {short_name} ({name})
- Type: {"Website / Business Story / Article" if is_web else "GitHub Open Source Repo"}
- Overview: {desc}
- Momentum/Stats: {target_info.get("stars_today", "")} | {target_info.get("total_stars", "")} | {target_info.get("language", "")}
- Grounded Numbers/Metrics Found: {facts_hint}
- Quickstart Command: {cli_cmd or url}
- Brand CTA Site: {site_label}
- Comment Trigger Word: {cta_kw}
- Visual Media Plan: {media_hint}
- Editing Density Rule (Taste/Hallmark): {edit_density} — Keep visual card headlines under 4 punchy words (ZERO walls of text, zero clichés like 'revolutionary'/'game-changer'/'seamless'). Let live visuals, cutouts & charts tell the story!

SOURCE EXCERPT:
{content_excerpt[:2800]}

STRICT JSON SCHEMA (return ONLY valid JSON, no markdown fences):
{{
  "voiceover": "82 to 98 spoken words (join all 6 scenes' vo_line verbatim!). No asterisks, no emojis.",
  "caption_title": "Catchy 1-line hook title (no asterisks)",
  "caption_summary": "2 short engaging sentences explaining the real takeaway.",
  "caption_bullets": ["short highlight 1", "short highlight 2", "short highlight 3"],
  "topic_hashtags": ["#tag1", "#tag2", "#tag3", "#tag4"],
  "scenes": {example_scenes_json}
}}
CRITICAL SYNC RULE FOR EVERY SCENE:
Every single object in "scenes" MUST include a `"vo_line"` field (10 to 16 spoken words, ending with `.` or `!`, {lang_rule}) that describes ONLY what is displayed on THAT exact scene's visual/widget!
{(
    "ONETAKE_MAP 6-STATION ORDER RULE: Station 0 = code & core hook -> Station 1 = architecture layers -> Station 2 = stars/traction stat (" + str(target_info.get('total_stars') or 'scale') + ") -> Station 3 = live visual examples/demos -> Station 4 = quick install CLI command (" + (cli_cmd or short_name) + ") -> Station 5 = interactive showcase & modes (NO CTA words inside Station 5!). Do NOT put 'Comment' in scene 5 headline or vo_line; the closing 'Comment " + cta_kw + " for the link and visit " + site_label + "!' sentence is appended separately for the final map summary card!" )
    if visual_engine in ("onetake_map", "cabinet_3d")
    else "Keep scenes 0..5 cleanly aligned with their vo_line, ending scene 5 with 'Comment " + cta_kw + " for the link and visit " + site_label + "!'"
}
SUPPORTED VISUAL ENGINE TYPES (mix creatively across 6 scenes — customize ALL titles/stats/labels cleanly to this project!):
  - "ink_underline_opener": Flying sticky notes + dashed slot + marker underline (headline, accent, card_title, card_mode, sub_text, notes: [{{title, sub}}])
  - "whiteboard_desk_story": Animated stickman pushing leaning stack -> happy desk + lightbulb (headline, accent, old_label, new_label)
  - "cuboid_turn_3d": Rotating 3D prism turning 90 deg per facet (headline, accent, faces: [{{tag, title, sub, icon}}])
  - "takram_radial_infographic": Double SVG concentric donut rings + circled stat + animated route curve (headline, accent, hero_stat, hero_label, sub_text, from_label, to_label)
  - "deck_deal_grid": Fan-dealt physical cards + rubber stamp mark (headline, accent, stamp_text, items: [{{num, title, sub}}])
  - "code_diff_studio": Red - / Green + code diff card (headline, accent, filename, old_lines: [...], new_lines: [...])
  - "ai_chat_demo": Prompt typing -> AI answer + notification chip (headline, accent, notif_title, notif_sub, prompt_text, reply_text, reply_chips: [...])
  - "comic_story_panels": 3-panel halftone comic with Dual Actors interacting (headline, accent, panels: [{{title, sub, sfx}}])
  - "apple_money_impact": Big keynote counter + golden-angle bursts + voice oscilloscope (headline, accent, hero_stat, hero_label, sub_text)
  - "media_tour_zoom": Magnifying loupe & cursor tour across media_index: 0 (headline, accent, media_index, compare, caption_chip)
  - "cta_closer": Orbiting crayon badges CTA finale (headline, accent, pill_text, sub_text)
Keep every label concise (<24 chars) so zero text overflows! Omit media_tour_zoom ONLY if no images are extracted.
For 'onetake_map', make every scene's headline (1-3 crisp words), sub_text (concise domain-true explanation, max 54 chars), input_text (authentic code snippet or CLI command for THIS specific repo/project, e.g. 'import * as THREE from three' or 'npm install three'), and hero_stat (factual number like stars/FPS/scale) match THIS exact repository/website 100%. Never use generic video-editor filler!
"""

    plan: Optional[Dict[str, Any]] = fb if (visual_engine == "cabinet_3d" and target_info.get("craft_pack") == "uiux-18") else None
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "maxOutputTokens": 4096},
    }

    if plan is None:
        for model in CANDIDATE_MODELS:
            for key in GEMINI_KEYS:
                u_api = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                try:
                    res = requests.post(u_api, headers=headers, json=payload, timeout=(4, 18))
                    if res.status_code != 200:
                        continue
                    data = res.json()
                    cands = data.get("candidates") or []
                    if not cands:
                        continue
                    txt = cands[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                    cleaned_json = clean_gemini_markdown(txt)
                    m = re.search(r"\{[\s\S]*\}", cleaned_json)
                    if m:
                        parsed = json.loads(m.group(0))
                        if isinstance(parsed, dict) and parsed.get("scenes") and parsed.get("voiceover"):
                            plan = parsed
                            break
                except Exception:
                    continue
            if plan:
                break

    # Note: fb already computed above for the prompt example track!
    if not plan:
        plan = fb

    scenes = [s for s in (plan.get("scenes") or fb["scenes"]) if isinstance(s, dict) and s.get("type")]
    if not media_items and visual_engine not in ("onetake_map", "cabinet_3d"):
        scenes = [s for s in scenes if s.get("type") not in ("media_showcase", "media_tour_zoom")]
    if len(scenes) < (6 if visual_engine in ("onetake_map", "cabinet_3d") else 4):
        scenes = fb["scenes"]
    scenes = _enrich_scenes_with_choreography(scenes[:7], is_web=is_web, media_items=media_items)
    from pro_motion.visual_craft import apply_hallmark_taste_director
    scenes = apply_hallmark_taste_director(
        scenes,
        edit_density=edit_density,
        cut_pace=cut_pace,
        media_items=media_items,
    )

    # Guarantee 1-to-1 sync between spoken voiceover (`vo_out`), Whisper captions, and each scene's `vo_line`!
    has_user_custom_vo = bool((custom_script or "").strip())
    finale_cta_vo = ""
    if visual_engine in ("onetake_map", "cabinet_3d"):
        finale_cta_vo = str(fb.get("finale_cta_vo") or (
            f"Direct link ke liye comment karo {cta_kw} aur {site_label} check karo!"
            if script_lang == "hinglish"
            else f"Comment {cta_kw} for the direct link, and visit {site_label}!"
        ))
    if has_user_custom_vo:
        vo_out = re.sub(r"[*_#`]+", "", str(custom_script)).strip()
        vo_out = _ensure_brand_voiceover_cta(vo_out, site_label)
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", vo_out) if s.strip()]
        n_sc = max(1, len(scenes))
        for idx, sc in enumerate(scenes):
            lo = int(round((idx / n_sc) * len(sents)))
            hi = int(round(((idx + 1) / n_sc) * len(sents)))
            slice_s = sents[lo:max(lo + 1, hi)] if lo < len(sents) else [sents[-1] if sents else ""]
            sc["vo_line"] = " ".join(x for x in slice_s if x).strip()
    else:
        scene_vos = [re.sub(r"[*_#`]+", "", str(s.get("vo_line") or "")).strip() for s in scenes]
        valid_count = sum(1 for v in scene_vos if len(v.split()) >= 4)
        if valid_count >= max(4, len(scenes) - 1):
            norm_lines: List[str] = []
            for idx, v in enumerate(scene_vos):
                if not v:
                    v = str(fb["scenes"][min(idx, len(fb["scenes"]) - 1)].get("vo_line") or scenes[idx].get("sub_text") or scenes[idx].get("headline") or short_name)
                if visual_engine in ("onetake_map", "cabinet_3d") and idx == len(scene_vos) - 1:
                    # Keep module 5 crisp without swallowing the dedicated finale CTA sentence
                    v = re.sub(r",?\s*(?:and\s+)?comment\b.*$", "", v, flags=re.IGNORECASE).strip()
                    if len(v.split()) < 4:
                        v = str(fb["scenes"][-1].get("vo_line") or "Explore interactive showcase modes live.")
                    if scenes[idx].get("type") == "cta_closer" or "comment" in str(scenes[idx].get("headline") or "").lower():
                        scenes[idx]["headline"] = "Live Presets"
                        scenes[idx]["sub_text"] = f"Built-in modes at {site_label}"
                if not v.endswith((".", "!", "?")):
                    v = v.rstrip(",;:") + "."
                scenes[idx]["vo_line"] = v
                norm_lines.append(v)
            if visual_engine in ("onetake_map", "cabinet_3d"):
                vo_out = " ".join(norm_lines + [finale_cta_vo]).strip()
            else:
                norm_lines[-1] = _ensure_brand_voiceover_cta(norm_lines[-1], site_label)
                scenes[-1]["vo_line"] = norm_lines[-1]
                vo_out = " ".join(norm_lines).strip()
        else:
            vo_out = re.sub(r"[*_#`]+", "", str(plan.get("voiceover") or fb["voiceover"])).strip()
            vo_out = _ensure_brand_voiceover_cta(vo_out, site_label)
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", vo_out) if s.strip()]
            n_sc = max(1, len(scenes))
            for idx, sc in enumerate(scenes):
                lo = int(round((idx / n_sc) * len(sents)))
                hi = int(round(((idx + 1) / n_sc) * len(sents)))
                slice_s = sents[lo:max(lo + 1, hi)] if lo < len(sents) else [sents[-1] if sents else ""]
                sc["vo_line"] = " ".join(x for x in slice_s if x).strip()

    if (custom_caption or "").strip():
        cap_out = clean_social_media_caption(custom_caption)
    else:
        c_title = clean_social_media_caption(str(plan.get("caption_title") or short_name))
        c_sum = clean_social_media_caption(str(plan.get("caption_summary") or desc))
        bullets = [clean_social_media_caption(str(b)) for b in (plan.get("caption_bullets") or []) if str(b).strip()][:4]
        bullet_block = "\n".join(f"• {b}" for b in bullets) if bullets else "• ⚡ Built for speed and clean workflow"
        tags = build_clean_focused_hashtags(
            short_name,
            [str(t) for t in (plan.get("topic_hashtags") or [])],
            brand_tag,
            is_website=is_web,
        )
        cap_out = (
            f"{c_title}\n\n"
            f"{c_sum}\n\n"
            f"{bullet_block}\n\n"
            f"💬 Comment \"{cta_kw}\" below and I'll DM you the direct link!\n"
            f"🌐 Daily tools & breakdowns: {site_https}\n\n"
            f"{' '.join(tags)}"
        )

    return {
        "voiceover": vo_out,
        "finale_cta_vo": finale_cta_vo,
        "caption": cap_out,
        "cta_keyword": cta_kw,
        "topic_kind": "business" if is_web else "tech",
        "scenes": scenes,
    }
