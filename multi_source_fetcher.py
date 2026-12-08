import html
import json
import re
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional
from urllib.parse import urlparse

from trending_fetcher import (
    _urlopen_ipv4_first,
    fetch_trending_repos,
    parse_github_url_or_name,
)
from website_fetcher import website_display_name

SUPPORTED_SOURCES = ("github", "huggingface", "hackernews", "reddit")

_CACHE_TTL_SECONDS = 600  # 10 minutes keeps external APIs / Reddit RSS well within rate limits
_CACHE_LOCK = threading.Lock()
_FEED_CACHE: Dict[str, Dict] = {}

_CHROME_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_GITHUB_URL_RE = re.compile(
    r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?=[/?#\s\"'<>\)]|$)"
)
_HREF_RE = re.compile(r'href=["\'](https?://[^"\']+)["\']', re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_ASSET_EXT_RE = re.compile(r"\.(?:png|jpe?g|gif|webp|mp4|webm|svg)(?:$|\?)", re.IGNORECASE)

_REDDIT_SELF_HOSTS = {
    "reddit.com",
    "www.reddit.com",
    "old.reddit.com",
    "new.reddit.com",
    "redd.it",
    "v.redd.it",
    "i.redd.it",
    "preview.redd.it",
    "external-preview.redd.it",
    "redditmedia.com",
    "www.redditmedia.com",
}


def _clean_text(raw: str, max_len: int = 0) -> str:
    """Decode HTML entities, strip tags, and collapse whitespace."""
    if not raw:
        return ""
    stripped = _HTML_TAG_RE.sub(" ", raw)
    unescaped = html.unescape(stripped)
    collapsed = _WHITESPACE_RE.sub(" ", unescaped).strip()
    if max_len > 0 and len(collapsed) > max_len:
        return collapsed[: max_len - 1].rstrip() + "…"
    return collapsed


def _compact_count(value: int) -> str:
    """Format large numbers compactly (e.g. 12450 -> 12.5k)."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}k"
    return str(value)


def _extract_github_target(text: str) -> Optional[str]:
    """Return first valid owner/repo found inside raw text, if any."""
    if not text:
        return None
    for match in _GITHUB_URL_RE.findall(text):
        parsed = parse_github_url_or_name(match)
        if parsed:
            return parsed
    return None


def _is_github_url(url: str) -> bool:
    """Return True when url points directly to github.com."""
    host = (urlparse(url).netloc or "").lower()
    return host == "github.com" or host.endswith(".github.com")


def _http_get_text(url: str, accept: str = "application/json", timeout: float = 12.0) -> str:
    """Fetch URL content using IPv4-first socket opener from trending_fetcher."""
    headers = dict(_CHROME_HEADERS)
    headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    with _urlopen_ipv4_first(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_get_json(url: str, timeout: float = 12.0):
    """Fetch JSON payload from URL cleanly."""
    raw = _http_get_text(url, accept="application/json, text/plain;q=0.9", timeout=timeout)
    return json.loads(raw)


def _build_trend_item(
    *,
    rank: int,
    source_feed: str,
    badge_label: str,
    url: str,
    title: str,
    description: str,
    stars_today: str,
    total_stars: str,
    language: str,
    github_repo: Optional[str] = None,
    page_excerpt: str = "",
    keywords: Optional[List[str]] = None,
    allow_github_override: bool = False,
) -> Dict:
    """Build a unified FondPeace trend card dictionary compatible with lookup/script/render."""
    clean_title = _clean_text(title, 180)
    clean_desc = _clean_text(description, 260) or clean_title
    clean_excerpt = _clean_text(page_excerpt, 1800) or clean_desc

    parsed_gh = (
        (parse_github_url_or_name(github_repo or "") or parse_github_url_or_name(url))
        if allow_github_override
        else None
    )
    if parsed_gh:
        gh_url = f"https://github.com/{parsed_gh}"
        return {
            "rank": rank,
            "source_feed": source_feed,
            "badge_label": badge_label,
            "source_type": "github",
            "name": parsed_gh,
            "title": clean_title or parsed_gh,
            "url": gh_url,
            "domain": "github.com",
            "description": clean_desc,
            "tagline": clean_title,
            "page_excerpt": clean_excerpt,
            "stars_today": stars_today,
            "total_stars": total_stars,
            "language": language or "Open Source",
            "github_repo": parsed_gh,
            "keywords": keywords or [],
        }

    domain = website_display_name(url) or urlparse(url).netloc or "web"
    return {
        "rank": rank,
        "source_feed": source_feed,
        "badge_label": badge_label,
        "source_type": "website",
        "name": domain,
        "title": clean_title or domain,
        "url": url,
        "domain": domain,
        "description": clean_desc,
        "tagline": clean_desc,
        "page_excerpt": clean_excerpt,
        "headings": [clean_title] if clean_title else [],
        "features": (keywords or [])[:5],
        "stars_today": stars_today,
        "total_stars": total_stars,
        "language": language or "Web Trend",
        "keywords": keywords or [],
    }


def _fetch_hf_spaces(limit: int = 12) -> List[Dict]:
    """Fetch trending Hugging Face interactive Spaces directly on huggingface.co/spaces/..."""
    try:
        payload = _http_get_json(
            f"https://huggingface.co/api/spaces?sort=trendingScore&limit={limit}&full=true",
            timeout=12.0,
        )
    except Exception:
        return []
    if not isinstance(payload, list):
        return []

    items: List[Dict] = []
    for entry in payload:
        space_id = str(entry.get("id") or "").strip()
        if not space_id or entry.get("private"):
            continue
        card = entry.get("cardData") or {}
        title = str(card.get("title") or space_id.split("/")[-1]).strip()
        sdk = str(entry.get("sdk") or card.get("sdk") or "app").strip()
        likes = int(entry.get("likes") or 0)
        trend_score = int(entry.get("trendingScore") or 0)
        raw_desc = str(card.get("short_description") or "").strip()
        owner = space_id.split("/")[0] if "/" in space_id else "huggingface"
        desc = raw_desc or f"Interactive {sdk} AI app trending on Hugging Face Spaces by {owner}."
        tags = [str(t) for t in (entry.get("tags") or []) if t and not str(t).startswith("region:")][:4]
        space_url = f"https://huggingface.co/spaces/{space_id}"
        excerpt = (
            f"Hugging Face Space: {title} ({space_id}). {desc} "
            f"Built with {sdk}, trending score {trend_score} with {likes} likes on Hugging Face."
        )
        items.append(
            _build_trend_item(
                rank=len(items) + 1,
                source_feed="huggingface",
                badge_label="HF Space",
                url=space_url,
                title=title,
                description=desc,
                stars_today=f"🚀 {likes} likes",
                total_stars=f"🔥 Score {trend_score}",
                language=f"Space · {sdk}",
                page_excerpt=excerpt,
                keywords=tags or ["Hugging Face Space", sdk],
                allow_github_override=False,
            )
        )
    return items


def _fetch_hf_papers_raw(limit: int = 12) -> List[Dict]:
    """Fetch Hugging Face Daily Papers keeping URLs natively on huggingface.co/papers/..."""
    try:
        payload = _http_get_json("https://huggingface.co/api/daily_papers", timeout=12.0)
    except Exception:
        return []
    if not isinstance(payload, list):
        return []

    def _sort_key(entry: Dict):
        paper = entry.get("paper") or {}
        return (int(paper.get("upvotes") or 0), int(entry.get("numComments") or 0))

    sorted_entries = sorted(payload, key=_sort_key, reverse=True)
    results: List[Dict] = []

    for entry in sorted_entries[:limit]:
        paper = entry.get("paper") or {}
        paper_id = str(paper.get("id") or "").strip()
        title = str(entry.get("title") or paper.get("title") or "").strip()
        summary = str(paper.get("ai_summary") or entry.get("summary") or paper.get("summary") or "").strip()
        full_summary = str(paper.get("summary") or entry.get("summary") or summary).strip()
        upvotes = int(paper.get("upvotes") or 0)
        comments = int(entry.get("numComments") or 0)
        keywords = [str(k) for k in (paper.get("ai_keywords") or []) if k][:5]
        gh_ref = str(paper.get("githubRepo") or "").strip() or (_extract_github_target(f"{summary}\n{full_summary}") or "")

        hf_url = f"https://huggingface.co/papers/{paper_id}" if paper_id else "https://huggingface.co/papers"
        top_topic = keywords[0] if keywords else "AI Paper"
        authors = [a.get("name", "") for a in (paper.get("authors") or [])[:3] if isinstance(a, dict)]
        author_text = ", ".join(a for a in authors if a)

        excerpt_parts = [f"Hugging Face Daily Paper: {title}", summary, full_summary]
        if gh_ref:
            excerpt_parts.append(f"Companion code repository: {gh_ref}")
        if author_text:
            excerpt_parts.append(f"Authors: {author_text}")

        results.append(
            _build_trend_item(
                rank=len(results) + 1,
                source_feed="huggingface",
                badge_label="HF Paper",
                url=hf_url,
                title=title,
                description=summary,
                stars_today=f"🤗 {upvotes} upvotes",
                total_stars=f"💬 {comments} comments",
                language=top_topic,
                page_excerpt=" | ".join(p for p in excerpt_parts if p),
                keywords=keywords or ["AI Research", "Hugging Face"],
                allow_github_override=False,
            )
        )
    return results


def _fetch_hf_models(limit: int = 12) -> List[Dict]:
    """Fetch trending Hugging Face Models keeping URLs natively on huggingface.co/..."""
    try:
        payload = _http_get_json(
            f"https://huggingface.co/api/models?sort=trendingScore&limit={limit}",
            timeout=12.0,
        )
    except Exception:
        return []
    if not isinstance(payload, list):
        return []

    items: List[Dict] = []
    for entry in payload:
        model_id = str(entry.get("id") or entry.get("modelId") or "").strip()
        if not model_id or entry.get("private"):
            continue
        likes = int(entry.get("likes") or 0)
        downloads = int(entry.get("downloads") or 0)
        trend_score = int(entry.get("trendingScore") or 0)
        pipeline_tag = str(entry.get("pipeline_tag") or "ai-model").strip()
        lib_name = str(entry.get("library_name") or "transformers").strip()
        tags = [str(t) for t in (entry.get("tags") or []) if t and not str(t).startswith("license:")][:4]
        model_url = f"https://huggingface.co/{model_id}"
        desc = (
            f"Trending {pipeline_tag} model on Hugging Face ({lib_name}) with "
            f"{_compact_count(downloads)} downloads and {likes} likes."
        )
        excerpt = (
            f"Hugging Face Model: {model_id}. Task: {pipeline_tag}, framework: {lib_name}, "
            f"trending score {trend_score}, {likes} likes, {downloads:,} total pulls on huggingface.co."
        )
        items.append(
            _build_trend_item(
                rank=len(items) + 1,
                source_feed="huggingface",
                badge_label="HF Model",
                url=model_url,
                title=model_id,
                description=desc,
                stars_today=f"🔥 {likes} likes",
                total_stars=f"⬇ {_compact_count(downloads)} pulls",
                language=pipeline_tag,
                page_excerpt=excerpt,
                keywords=tags or [pipeline_tag, lib_name],
                allow_github_override=False,
            )
        )
    return items


def fetch_huggingface_trending(limit: int = 24) -> List[Dict]:
    """Fetch trending HF Spaces, Daily Papers & Models natively on huggingface.co (zero GitHub redirects)."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_spaces = pool.submit(_fetch_hf_spaces, 12)
        f_papers = pool.submit(_fetch_hf_papers_raw, 12)
        f_models = pool.submit(_fetch_hf_models, 12)
        spaces = f_spaces.result()
        papers = f_papers.result()
        models = f_models.result()

    # Interleave Space -> Paper -> Model round-robin so user gets diverse live Hugging Face trends
    blended: List[Dict] = []
    seen_urls = set()
    max_bucket = max(len(spaces), len(papers), len(models), 0)
    for idx in range(max_bucket):
        for bucket in (spaces, papers, models):
            if idx >= len(bucket):
                continue
            item = bucket[idx]
            u = item.get("url", "")
            if u and u not in seen_urls:
                seen_urls.add(u)
                rank = len(blended) + 1
                kind = item.get("badge_label", "HF").replace("HF ", "")
                item["rank"] = rank
                item["badge_label"] = f"HF #{rank} · {kind}"
                blended.append(item)
                if len(blended) >= limit:
                    return blended
    return blended


# Preserve symbol compatibility for any caller importing the older function name
fetch_huggingface_papers = fetch_huggingface_trending


def _fetch_hn_item(item_id: int) -> Optional[Dict]:
    """Fetch a single Hacker News item JSON safely."""
    try:
        data = _http_get_json(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=5.0)
        if not isinstance(data, dict) or data.get("deleted") or data.get("dead"):
            return None
        return data
    except Exception:
        return None


def fetch_hackernews_stories(limit: int = 24) -> List[Dict]:
    """Fetch up to 24 trending Show HN, Top & Best tech launches without redirecting into GitHub clone mode."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_show = pool.submit(_http_get_json, "https://hacker-news.firebaseio.com/v0/showstories.json", 10.0)
        f_top = pool.submit(_http_get_json, "https://hacker-news.firebaseio.com/v0/topstories.json", 10.0)
        f_best = pool.submit(_http_get_json, "https://hacker-news.firebaseio.com/v0/beststories.json", 10.0)
        show_ids = f_show.result() or []
        top_ids = f_top.result() or []
        best_ids = f_best.result() or []

    candidate_ids: List[int] = []
    seen = set()
    for raw_id in list(show_ids[:20]) + list(top_ids[:28]) + list(best_ids[:18]):
        if isinstance(raw_id, int) and raw_id not in seen:
            seen.add(raw_id)
            candidate_ids.append(raw_id)

    fetched: Dict[int, Dict] = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        future_map = {pool.submit(_fetch_hn_item, cid): cid for cid in candidate_ids}
        for fut in as_completed(future_map):
            cid = future_map[fut]
            item = fut.result()
            if item:
                fetched[cid] = item

    stories: List[Dict] = []
    for cid in candidate_ids:
        item = fetched.get(cid)
        if not item:
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        raw_url = str(item.get("url") or "").strip()
        if not raw_url and not item.get("text"):
            continue
        stories.append(item)

    # Sort Show HN & Top stories by HN score so viral launches & highest-signal posts stay on top
    stories.sort(
        key=lambda s: int(s.get("score") or 0) + (80 if str(s.get("title") or "").lower().startswith("show hn") else 0),
        reverse=True,
    )

    results: List[Dict] = []
    for item in stories:
        if len(results) >= limit:
            break
        cid = int(item.get("id") or 0)
        hn_thread_url = f"https://news.ycombinator.com/item?id={cid}"
        title = str(item.get("title") or "").strip()
        raw_url = str(item.get("url") or "").strip()
        score = int(item.get("score") or 0)
        comments = int(item.get("descendants") or 0)
        author = str(item.get("by") or "hn").strip()
        text_snippet = _clean_text(str(item.get("text") or ""), 650)
        is_show_hn = title.lower().startswith("show hn")

        # Keep product websites as their real URL; route GitHub-only or Ask HN posts to Hacker News thread
        if not raw_url or _is_github_url(raw_url) or "news.ycombinator.com" in raw_url:
            target_url = hn_thread_url
            ref_note = f" Linked repository/ref: {raw_url}." if raw_url and raw_url != hn_thread_url else ""
        else:
            target_url = raw_url
            ref_note = f" Hacker News discussion: {hn_thread_url}."

        idx = len(results) + 1
        excerpt = (
            f"{title}. Trending on Hacker News with {score} points and {comments} comments (by {author})."
            f"{ref_note}"
        )
        if text_snippet:
            excerpt = f"{excerpt} Summary: {text_snippet}"

        results.append(
            _build_trend_item(
                rank=idx,
                source_feed="hackernews",
                badge_label=f"HN #{idx}",
                url=target_url,
                title=title,
                description=f"{title} — {score} pts · {comments} comments on Hacker News",
                stars_today=f"🔥 {score} pts",
                total_stars=f"💬 {comments} · by {author}",
                language="Show HN" if is_show_hn else "Hacker News",
                page_excerpt=excerpt,
                keywords=["Show HN" if is_show_hn else "Tech News", "Hacker News"],
                allow_github_override=False,
            )
        )

    return results


def _parse_reddit_atom(xml_text: str, default_subreddit: str = "LocalLLaMA", limit: int = 24) -> List[Dict]:
    """Parse Reddit Atom XML into rich website-mode trend cards across communities."""
    root = ET.fromstring(xml_text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall("atom:entry", ns)

    parsed_items: List[Dict] = []
    skipped_meta_backup: List[Dict] = []
    seen_targets = set()

    for entry in entries:
        title_el = entry.find("atom:title", ns)
        link_el = entry.find("atom:link", ns)
        content_el = entry.find("atom:content", ns)
        cat_el = entry.find("atom:category", ns)

        title = _clean_text(title_el.text if title_el is not None and title_el.text else "", 180)
        permalink = link_el.attrib.get("href", "").strip() if link_el is not None else ""
        subreddit = (cat_el.attrib.get("term") if cat_el is not None else "") or default_subreddit
        raw_content = content_el.text if content_el is not None and content_el.text else ""
        body_text = _clean_text(raw_content, 950)
        body_text = re.sub(
            r"\bsubmitted by\s+/u/[^\s]+\s*(?:\[link\])?\s*(?:\[comments\])?",
            "",
            body_text,
            flags=re.IGNORECASE,
        ).strip()

        if not title:
            continue

        # Prefer non-Reddit external product/tool/HuggingFace websites; keep Reddit permalink if only image/GitHub/self
        external_site = ""
        gh_ref = ""
        for href in _HREF_RE.findall(raw_content):
            clean_href = html.unescape(href).strip()
            host = (urlparse(clean_href).netloc or "").lower()
            if not host or host in _REDDIT_SELF_HOSTS or _ASSET_EXT_RE.search(clean_href):
                continue
            if _is_github_url(clean_href):
                if not gh_ref:
                    gh_ref = clean_href
                continue
            if not external_site:
                external_site = clean_href

        target_url = external_site or permalink
        if not target_url or target_url in seen_targets:
            continue
        seen_targets.add(target_url)

        rank = len(parsed_items) + 1
        desc_source = (
            body_text
            if len(body_text) > 25
            else f"{title} — hot community post in r/{subreddit}."
        )
        excerpt = f"[r/{subreddit}] {title}. {desc_source}"
        if gh_ref:
            excerpt = f"{excerpt} Referenced repository: {gh_ref}."

        item_dict = _build_trend_item(
            rank=rank,
            source_feed="reddit",
            badge_label=f"r/{subreddit}",
            url=target_url,
            title=title,
            description=desc_source,
            stars_today=f"🔥 Hot #{rank}",
            total_stars="External Launch" if external_site else "Community Thread",
            language=f"r/{subreddit}",
            page_excerpt=excerpt,
            keywords=[subreddit, "Reddit AI"],
            allow_github_override=False,
        )

        lowered = title.lower()
        is_sticky_meta = any(k in lowered for k in ("megathread", "weekly ", "mod post", "rules", "self-promotion thread"))
        if is_sticky_meta:
            skipped_meta_backup.append(item_dict)
        else:
            parsed_items.append(item_dict)
            if len(parsed_items) >= limit:
                break

    for item in skipped_meta_backup:
        if len(parsed_items) >= limit:
            break
        parsed_items.append(item)

    for idx, item in enumerate(parsed_items, start=1):
        item["rank"] = idx
        item["stars_today"] = f"🔥 Hot #{idx}"

    return parsed_items


def _reddit_fallback_trends() -> List[Dict]:
    """Curated web-native AI fallback topics if Reddit temporarily throttles RSS (HTTP 429)."""
    fallback_specs = [
        ("https://ollama.com/", "Ollama: Run Open-Source LLMs Locally in One Command", "Run Llama, DeepSeek, Qwen, and Gemma locally on your own machine with zero cloud fees.", "LocalLLaMA"),
        ("https://huggingface.co/spaces", "Hugging Face Spaces: Live Interactive AI Demos", "Try thousands of trending image, voice, video, and agent apps directly in your browser.", "MachineLearning"),
        ("https://docs.vllm.ai/", "vLLM: High-Throughput Open-Source LLM Serving Engine", "Fast, memory-efficient LLM inference with PagedAttention discussed daily across r/LocalLLaMA.", "LocalLLaMA"),
        ("https://openwebui.com/", "Open WebUI: Extensible Self-Hosted AI Platform", "Full-featured offline ChatGPT-style interface supporting Ollama and OpenAI-compatible APIs.", "SideProject"),
        ("https://unsloth.ai/", "Unsloth: 2x Faster LLM Fine-Tuning with 70% Less VRAM", "Popular open-source toolkit for fine-tuning Llama, Qwen, and Mistral models on consumer GPUs.", "LocalLLaMA"),
        ("https://n8n.io/", "n8n: Open Workflow Automation for AI Agents & Teams", "Build multi-step AI agent pipelines visually with 400+ self-hostable integrations.", "SideProject"),
        ("https://www.comfy.org/", "ComfyUI: Node-Based Local Diffusion & Video Studio", "Modular node graph workflow for generative image and video models running locally.", "artificial"),
        ("https://lmstudio.ai/", "LM Studio: Discover, Download & Run Local AI Models", "Desktop workbench for running quantized GGUF models with an OpenAI-compatible local server.", "LocalLLaMA"),
    ]
    return [
        _build_trend_item(
            rank=idx,
            source_feed="reddit",
            badge_label=f"r/{sub}",
            url=url,
            title=title,
            description=desc,
            stars_today=f"🤖 Pick #{idx}",
            total_stars="Community Fallback",
            language=f"r/{sub}",
            page_excerpt=f"{title}. {desc}",
            keywords=[sub, "Open Source AI"],
            allow_github_override=False,
        )
        for idx, (url, title, desc, sub) in enumerate(fallback_specs, start=1)
    ]


def fetch_reddit_ai_trends(limit: int = 24) -> List[Dict]:
    """Fetch up to 24 trending posts across 5 AI & open-source subreddits in a single Atom RSS call."""
    rss_candidates = (
        ("LocalLLaMA+MachineLearning+SideProject+opensource+artificial", "LocalLLaMA"),
        ("LocalLLaMA", "LocalLLaMA"),
        ("SideProject", "SideProject"),
        ("opensource", "opensource"),
    )
    for idx, (sub_path, default_sub) in enumerate(rss_candidates):
        if idx > 0:
            time.sleep(1.1)
        rss_url = f"https://www.reddit.com/r/{sub_path}/hot/.rss?limit=45"
        try:
            xml_text = _http_get_text(
                rss_url,
                accept="application/atom+xml, application/xml;q=0.9, text/xml;q=0.8",
                timeout=12.0,
            )
            items = _parse_reddit_atom(xml_text, default_subreddit=default_sub, limit=limit)
            if items:
                return items
        except (urllib.error.HTTPError, urllib.error.URLError, ET.ParseError, OSError):
            continue

    return _reddit_fallback_trends()


def fetch_multi_source_trends(
    source: str = "github",
    force_refresh: bool = False,
    limit: int = 24,
) -> List[Dict]:
    """Route trend requests to GitHub, Hugging Face Trending, Hacker News, or Reddit."""
    norm_source = (source or "github").strip().lower()
    if norm_source == "github":
        return fetch_trending_repos(force_refresh=force_refresh)

    if norm_source not in SUPPORTED_SOURCES:
        raise ValueError(f"Unsupported source '{source}'. Expected one of: {', '.join(SUPPORTED_SOURCES)}")

    now = time.time()
    with _CACHE_LOCK:
        cached = _FEED_CACHE.get(norm_source)
        if not force_refresh and cached and (now - cached["ts"] < _CACHE_TTL_SECONDS):
            return list(cached["items"])

    fetchers = {
        "huggingface": fetch_huggingface_trending,
        "hackernews": fetch_hackernews_stories,
        "reddit": fetch_reddit_ai_trends,
    }

    try:
        items = fetchers[norm_source](limit=limit)
    except Exception:
        with _CACHE_LOCK:
            stale = _FEED_CACHE.get(norm_source)
            if stale and stale.get("items"):
                return list(stale["items"])
        raise

    if items:
        with _CACHE_LOCK:
            _FEED_CACHE[norm_source] = {"ts": now, "items": list(items)}
        return items

    with _CACHE_LOCK:
        stale = _FEED_CACHE.get(norm_source)
        if stale and stale.get("items"):
            return list(stale["items"])

    return []
