import asyncio
import html as html_lib
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict
from urllib.parse import urlparse

from playwright.async_api import async_playwright


_GITHUB_RESERVED_PREFIXES = {
    "features", "sponsors", "orgs", "topics", "collections", "marketplace",
    "explore", "search", "settings", "about", "pricing", "security",
    "enterprise", "team", "solutions", "login", "signup", "join", "trending",
}


def is_github_repo_input(raw_input: str) -> bool:
    """
    Returns True when the user input clearly specifies a GitHub repository
    (e.g. 'owner/repo' or 'https://github.com/owner/repo') rather than a website URL.
    """
    if not raw_input:
        return False
    s = raw_input.strip()
    low = s.lower()
    if "github.com/" in low:
        m = re.search(r"github\.com/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)", s, re.IGNORECASE)
        if not m:
            return False
        return m.group(1).lower() not in _GITHUB_RESERVED_PREFIXES
    if low.startswith(("http://", "https://")):
        return False
    # Plain owner/repo shorthand (owner must not be a domain like fondpeace.com)
    parts = s.rstrip("/").split("/")
    if len(parts) == 2 and parts[0] and parts[1] and "." not in parts[0] and " " not in s:
        return parts[0].lower() not in _GITHUB_RESERVED_PREFIXES
    return False


def normalize_website_url(raw_input: str) -> str:
    """Normalizes custom website input into a valid http(s) URL."""
    s = (raw_input or "").strip()
    if not s:
        return ""
    if not s.lower().startswith(("http://", "https://")):
        if s.lower().startswith(("localhost", "127.0.0.1")):
            return f"http://{s}"
        return f"https://{s}"
    return s


def website_display_name(url: str) -> str:
    """Returns concise human-readable site/page label that keeps deep subpage paths distinct."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parsed.path or "").strip("/")
    q = (parsed.query or "").strip()
    suffix = f"?{q[:18]}" if q else ""
    full = f"{host}/{path}{suffix}" if path else f"{host}{suffix}"
    if len(full) <= 58:
        return full or url
    if path:
        tail = path.split("/")[-1][:26]
        return f"{host}/.../{tail}{suffix}"[:60]
    return full[:58]


def _extract_html_fallback(url: str) -> Dict[str, Any]:
    """Lightweight urllib fallback when headless Chromium cannot complete navigation."""
    display = website_display_name(url)
    parsed = urlparse(url)
    domain = (parsed.netloc or display).lower()
    if domain.startswith("www."):
        domain = domain[4:]
    title = display
    desc = f"Explore {display} — features, workflows, and full interactive guide."
    excerpt = ""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"
            },
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            m_t = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw, re.IGNORECASE)
            if m_t:
                title = html_lib.unescape(re.sub(r"\s+", " ", m_t.group(1))).strip()
            m_d = re.search(
                r'<meta[^>]+(?:name=["\']description["\']|property=["\']og:description["\'])[^>]+content=["\']([^"\']*)["\']',
                raw,
                re.IGNORECASE,
            ) or re.search(
                r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:name=["\']description["\']|property=["\']og:description["\'])',
                raw,
                re.IGNORECASE,
            )
            if m_d and m_d.group(1).strip():
                desc = html_lib.unescape(m_d.group(1)).strip()

            cleaned = re.sub(r"<(script|style|noscript|svg)[\s\S]*?</\1>", " ", raw, flags=re.IGNORECASE)
            cleaned = re.sub(r"<[^>]+>", " ", cleaned)
            cleaned = html_lib.unescape(re.sub(r"\s+", " ", cleaned)).strip()
            excerpt = f"Title: {title}\nDescription: {desc}\nContent:\n{cleaned[:3000]}"
    except Exception:
        excerpt = f"Title: {title}\nDescription: {desc}"

    return {
        "source_type": "website",
        "name": display,
        "title": title,
        "url": url,
        "domain": domain,
        "description": desc,
        "stars_today": "Live Web",
        "total_stars": domain,
        "total_forks": "",
        "license": "",
        "language": "Website",
        "page_excerpt": excerpt,
        "rank": "Web",
    }


async def fetch_website_research_async(raw_url: str) -> Dict[str, Any]:
    """
    Loads a non-GitHub website URL in headless Chromium, waits for network/fonts/images/hydration
    to settle completely, and extracts structured research context for Promo AI script generation.
    """
    url = normalize_website_url(raw_url)
    if not url:
        raise ValueError("Empty website URL.")

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = await browser.new_context(
                viewport={"width": 654, "height": 1064},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            )
            page = await context.new_page()
            page.set_default_timeout(30000)

            await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            try:
                await page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                pass

            # Wait for fonts, images, and SPA hydration stability
            await page.evaluate("""() => new Promise(resolve => {
                const done = () => resolve();
                setTimeout(done, 3500);
                (async () => {
                    try {
                        if (document.fonts && document.fonts.ready) await document.fonts.ready;
                        const imgs = Array.from(document.querySelectorAll('img')).slice(0, 20);
                        await Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(r => {
                            img.onload = img.onerror = r;
                            setTimeout(r, 1500);
                        })));
                    } catch (e) {}
                    setTimeout(done, 450);
                })();
            })""")

            final_url = page.url or url
            extracted = await page.evaluate("""() => {
                const title = (document.title || '').trim();
                const metaDesc = (
                    document.querySelector('meta[name="description"]')?.content ||
                    document.querySelector('meta[property="og:description"]')?.content ||
                    ''
                ).trim();
                const headings = Array.from(document.querySelectorAll('h1, h2, h3'))
                    .map(el => (el.innerText || '').trim())
                    .filter(t => t.length > 2 && t.length < 180)
                    .slice(0, 14);
                const bodyBlocks = Array.from(document.querySelectorAll('main p, article p, section p, article div > p, blockquote, p, li'))
                    .map(el => (el.innerText || '').replace(/\\s+/g, ' ').trim())
                    .filter(t => t.length >= 16 && t.length <= 550);
                const uniqBlocks = [];
                const seen = new Set();
                for (const b of bodyBlocks) {
                    const key = b.slice(0, 80);
                    if (!seen.has(key)) {
                        seen.add(key);
                        uniqBlocks.push(b);
                    }
                    if (uniqBlocks.length >= 20) break;
                }
                return {
                    title,
                    metaDesc,
                    headings,
                    bodyText: uniqBlocks.join('\\n'),
                    lang: document.documentElement?.lang || '',
                    scrollHeight: document.documentElement?.scrollHeight || 1064
                };
            }""")

            await context.close()
            await browser.close()

        display = website_display_name(final_url)
        parsed = urlparse(final_url)
        domain = (parsed.netloc or display).lower()
        if domain.startswith("www."):
            domain = domain[4:]

        title = extracted.get("title") or (extracted.get("headings") or [display])[0]
        desc = extracted.get("metaDesc") or ""
        if not desc and extracted.get("bodyText"):
            desc = extracted["bodyText"].split("\n")[0][:200]
        if not desc:
            desc = f"Discover {title} and its key tools & features."

        headings_str = "\n".join(f"- {h}" for h in (extracted.get("headings") or []))
        research_parts = [
            f"Website URL: {final_url}",
            f"Page Title: {title}",
            f"Meta Description: {desc}",
        ]
        if headings_str:
            research_parts.append(f"Key Sections & Headings:\n{headings_str}")
        if extracted.get("bodyText"):
            research_parts.append(f"Visible Page Content:\n{extracted['bodyText'][:2800]}")

        return {
            "source_type": "website",
            "name": display,
            "title": title,
            "url": final_url,
            "domain": domain,
            "description": desc,
            "stars_today": "Live Web",
            "total_stars": domain,
            "total_forks": "",
            "license": "",
            "language": "Website",
            "page_excerpt": "\n\n".join(research_parts),
            "rank": "Web",
        }
    except Exception as e:
        print(f"[Website Fetcher] Playwright fallback for {url}: {e}")
        return _extract_html_fallback(url)


def fetch_website_research(raw_url: str) -> Dict[str, Any]:
    """Synchronous wrapper safe whether called outside or inside a running event loop."""
    try:
        asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, fetch_website_research_async(raw_url)).result()
    except RuntimeError:
        return asyncio.run(fetch_website_research_async(raw_url))

