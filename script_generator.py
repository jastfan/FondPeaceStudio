import os
import sys
import json
import re
import requests
from typing import Dict, Tuple, Optional

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from config import GEMINI_KEYS

CANDIDATE_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-flash-latest",
]

def clean_gemini_markdown(text: str) -> str:
    if not text:
        return ""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json|markdown)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()

def clean_social_media_caption(text: str) -> str:
    """
    Sanitizes AI-generated captions for Instagram, YouTube Shorts, Facebook Reels, and Threads.
    Completely removes markdown asterisks (**bold**, *italic*), backtick code blocks (```bash),
    and markdown headers, while preserving emojis, clean unicode bullets (•), and hashtags (#viral).
    """
    if not text:
        return ""
    
    # 1. Strip code fence blocks while preserving the command inside
    # e.g. ```bash\ngit clone ...\n``` -> git clone ...
    text = re.sub(r"```(?:bash|sh|zsh|python|javascript|json)?\s*\n?([\s\S]*?)```", r"\1", text)
    # Inline code ticks `foo` -> foo
    text = re.sub(r"`([^`]+)`", r"\1", text)
    
    # 2. Strip bold/italic markdown (**text**, *text*, __text__)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    
    # 3. Clean line by line
    lines = []
    for line in text.split("\n"):
        # Convert markdown headers ("### Header", "## Header") that are NOT hashtags
        # Note: A markdown header has space after hash, e.g. "### Title", while hashtags are "#trending"
        line_clean = re.sub(r"^#{1,6}\s+", "", line)
        
        # Convert bullet points: "* " or "- " -> "• "
        if re.match(r"^\s*[\*\-]\s+", line_clean):
            line_clean = re.sub(r"^\s*[\*\-]\s+", "• ", line_clean)
            
        # Clean any remaining rogue asterisks or underscores used for emphasis
        line_clean = re.sub(r"(?<=\s)\*([^*\n]+)\*(?=\s|$)", r"\1", line_clean)
        line_clean = line_clean.replace("**", "").replace("*", "")
        
        lines.append(line_clean)
        
    cleaned_caption = "\n".join(lines)
    # Collapse 3+ consecutive newlines to 2
    cleaned_caption = re.sub(r"\n{3,}", "\n\n", cleaned_caption)
    return cleaned_caption.strip()

def _clean_promo_domain(raw_url: str, fallback: str = "falconspido.com") -> Tuple[str, str]:
    """Normalizes any user-entered domain/URL into (domain_label, https_url)."""
    raw = (raw_url or "").strip()
    cleaned = re.sub(r"^https?://(?:www\.)?", "", raw, flags=re.IGNORECASE).strip("/@ ").strip()
    if not cleaned:
        fb = re.sub(r"^https?://(?:www\.)?", "", (fallback or "falconspido.com").strip(), flags=re.IGNORECASE).strip("/@ ").strip()
        cleaned = fb or "falconspido.com"
    label = cleaned.split("/", 1)[0].lower()
    https_url = f"https://{cleaned}" if "/" in cleaned else f"https://{label}"
    return label, https_url


def _resolve_brand_site(brand_text: str = "falconspido.com", promo_url: str = "falconspido.com") -> Tuple[str, str, str]:
    """
    Resolves the active brand domain CTA for voiceover & captions from Branding Badge Text
    or Promo URL. Returns (site_label, site_https, brand_hashtag).
    """
    raw_brand = (brand_text or "").strip()
    stripped_brand = re.sub(r"^https?://(?:www\.)?", "", raw_brand, flags=re.IGNORECASE).strip("/@ ").strip()
    if stripped_brand and re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+(?:/.*)?", stripped_brand):
        clean_domain, site_https = _clean_promo_domain(stripped_brand, "falconspido.com")
        tag_stem = re.sub(r"[^a-z0-9]", "", clean_domain.split(".", 1)[0]) or "falconspido"
        return clean_domain, site_https, f"#{tag_stem}"

    site_label, site_https = _clean_promo_domain(promo_url, "falconspido.com")
    tag_stem = re.sub(r"[^a-z0-9]", "", raw_brand.lower() or site_label.split(".", 1)[0].lower()) or "falconspido"
    return site_label.lower(), site_https, f"#{tag_stem}"


def _build_complete_hashtags(
    short_name: str,
    lang: str,
    brand_tag: str,
    is_promo: bool = False,
) -> list:
    """Builds a deduplicated 26+ latest hashtag list always including #fondpeace & #falconspido."""
    proj_slug = re.sub(r"[^a-z0-9]", "", (short_name or "").lower())
    lang_tag = {
        "c++": "cpp",
        "c#": "csharp",
        "f#": "fsharp",
    }.get((lang or "").lower(), re.sub(r"[^a-z0-9]", "", (lang or "").lower())) or "coding"

    ordered: list = []
    def _add(tag: str) -> None:
        clean_t = "#" + re.sub(r"[^a-z0-9]", "", tag.lstrip("#").lower())
        if len(clean_t) >= 3 and clean_t not in ordered:
            ordered.append(clean_t)

    _add("#fondpeace")
    _add("#falconspido")
    if brand_tag:
        _add(brand_tag)
    if proj_slug and len(proj_slug) >= 3:
        _add(proj_slug)
    _add(lang_tag)

    pool = (
        [
            "#aitools", "#webtools", "#productivity", "#automation", "#aiagents",
            "#techguide", "#softwaretools", "#digitalworkflow", "#creatortools", "#buildinpublic",
            "#onlineguide", "#techreviews", "#howto", "#learnai", "#efficiency",
            "#growonline", "#smarttools", "#workflowautomation", "#digitalskills", "#innovation",
            "#futuretech", "#techcommunity", "#techreels", "#reels", "#shorts", "#discover",
        ]
        if is_promo
        else [
            "#github", "#githubtrending", "#opensource", "#aitools", "#aiagents",
            "#agenticai", "#coding", "#programming", "#developer", "#softwareengineer",
            "#vibecoding", "#automation", "#webdev", "#buildinpublic", "#techreels",
            "#devlife", "#codinglife", "#learntocode", "#fullstack", "#softwaredeveloper",
            "#techtrends", "#futuretech", "#codetok", "#programmer", "#reels", "#shorts", "#discover",
        ]
    )
    for t in pool:
        _add(t)
    return ordered[:28]


def _ensure_brand_voiceover_cta(vo: str, site_label: str) -> str:
    """Guarantees clean sentence closure and naturally includes the brand website CTA in voiceover."""
    txt = re.sub(r"\s+", " ", (vo or "")).strip()
    if not txt:
        return txt

    # Trim dangling half-sentence if Gemini hit token truncation
    if txt[-1] not in ".!?":
        last_punct = max(txt.rfind("."), txt.rfind("!"), txt.rfind("?"))
        if last_punct > max(30, int(len(txt) * 0.55)):
            txt = txt[: last_punct + 1].strip()
        else:
            txt = txt.rstrip(",;:- ") + "."

    domain_stem = site_label.split(".", 1)[0].lower()
    low = txt.lower()
    if site_label.lower() in low or (len(domain_stem) >= 5 and domain_stem in low):
        return txt

    # Smoothly weave the website CTA into common closing link phrasing
    updated = re.sub(
        r"(direct\s+repo\s+link(?:\s+right\s+now)?|link(?:\s+right\s+now)?)[.!?]*$",
        rf"\1 — and for more info and full details, visit {site_label}!",
        txt,
        flags=re.IGNORECASE,
    )
    if updated != txt:
        return updated
    return f"{txt.rstrip('.!?')} — and visit {site_label} for more info and full tools!"


def _ensure_complete_social_caption(
    raw_caption: str,
    fallback_body: str,
    site_label: str,
    site_https: str,
    guaranteed_hashtags: list,
    truncated: bool = False,
) -> str:
    """
    Prevents short, incomplete, or mid-word truncated social captions and ensures
    the brand site CTA plus #fondpeace & #falconspido & 25+ valid hashtags are always present.
    """
    cleaned = clean_social_media_caption(raw_caption or "")
    lines = [ln.rstrip() for ln in cleaned.split("\n")]
    body_lines = []
    ai_tags = []
    for ln in lines:
        s = ln.strip()
        # Separate pure or mostly hashtag lines so we can validate & merge tags cleanly
        tokens = s.split()
        if tokens and sum(1 for t in tokens if t.startswith("#")) >= max(1, int(len(tokens) * 0.6)):
            for t in tokens:
                if t.startswith("#"):
                    tag_clean = "#" + re.sub(r"[^a-z0-9]", "", t[1:].lower())
                    if len(tag_clean) >= 4:
                        ai_tags.append(tag_clean)
        else:
            body_lines.append(ln)

    body = "\n".join(body_lines).strip()
    non_empty_lines = [ln for ln in body_lines if ln.strip()]
    is_incomplete = (
        truncated
        or len(body) < 340
        or len(non_empty_lines) < 4
        or ("•" not in body and len(body) < 460)
    )
    if is_incomplete:
        body = fallback_body.strip()

    if site_label.lower() not in body.lower():
        body = f"{body}\n\n🌐 Visit for full guide & tools:\n👉 {site_https}"

    merged_tags = []
    for t in list(guaranteed_hashtags) + ai_tags:
        if t not in merged_tags:
            merged_tags.append(t)
        if len(merged_tags) >= 28:
            break

    return f"{body.strip()}\n\n{' '.join(merged_tags)}"


def _build_promo_prompt_and_fallback(
    repo: Dict[str, str],
    content_excerpt: str,
    promo_url: str = "falconspido.com",
    guaranteed_hashtags: Optional[list] = None,
) -> Tuple[str, str, str]:
    """Builds the Gemini AI prompt and fallback script/caption for Website Traffic & Promo Mode."""
    name = repo.get("name", "Featured Tool")
    short_name = repo.get("title") or name.split("/")[-1]
    desc = repo.get("description", "")
    source_type = repo.get("source_type", "github")
    target_url = repo.get("url", "")
    promo_label, promo_https = _clean_promo_domain(promo_url, "falconspido.com")
    subject_kind = "website / platform" if source_type == "website" else "tool / project"
    tags_list = guaranteed_hashtags or _build_complete_hashtags(short_name, "Code", "", is_promo=True)

    prompt = f"""
You are a top-tier digital marketing strategist and short-form video creator (Instagram Reels, YouTube Shorts, Facebook Reels) creating a high-conversion explainer reel designed to educate viewers, rank in social search (SEO), and drive real traffic to {promo_label}.

Target Subject Details:
- Name: {short_name} ({name})
- Type: {subject_kind}
- Overview: {desc}
- Source Reference: {target_url}
- Destination Website CTA: {promo_label}

Researched Content / Page Documentation:
{content_excerpt[:3000]}

STRICT RULES:
1. VOICEOVER SCRIPT (26 to 34 seconds, 68 to 82 spoken words):
   - Start with a sharp problem/solution hook in the first 3 seconds.
   - Research the documentation/page above and explain clearly WHAT this does and WHY it genuinely benefits the viewer (time saved, workflow upgrade, features, or practical value).
   - DO NOT mention GitHub stars, forks, "+X today", or repository popularity metrics at all!
   - End with a clear, inviting website traffic CTA telling viewers to visit {promo_label} for more info, the complete guide, and full details (e.g., "Visit {promo_label} right now for more info and the complete guide!").
   - ONLY plain spoken words: NO markdown, NO asterisks, NO hashtags, NO emojis in the voiceover script.

2. SEO & TRAFFIC POST CAPTION (COMPLETE FULL-LENGTH FORMAT, NO MARKDOWN SYNTAX):
   - NEVER use `**`, `*`, or ``` code fences.
   - Always write a FULL complete caption (never abbreviated!).
   - Start with an engaging SEO-friendly title explaining the benefit/use-case (no "Trending GitHub repo" or star/fork numbers).
   - 💡 Why It Matters & What You Get: (2-3 clear sentences focused on user benefits)
   - 🚀 Key Benefits & Highlights: (3-4 clean unicode bullet points starting with • )
   - 🌐 Full Guide, Breakdown & Links:
     Visit {promo_https}
   - 👇 Save & Share CTA encouraging viewers to check out {promo_label}
   - 🏷️ 25+ complete SEO hashtags including #fondpeace and #falconspido plus targeted tags for {short_name}.

OUTPUT FORMAT EXACTLY:
---VOICEOVER---
<spoken script text here>
---CAPTION---
<full plain SEO social caption here>
"""

    clean_desc = desc if desc else f"{short_name} helps you work faster and smarter with zero extra friction."
    fb_vo = (
        f"Looking for a smarter way to level up your workflow? "
        f"Check out {short_name}. "
        f"{clean_desc} "
        f"It gives you faster execution, clear step-by-step control, and practical features you can start using right away without complicated setup. "
        f"Want the full breakdown, walkthrough, and direct access? "
        f"Visit {promo_label} right now for more info and the complete guide!"
    )
    fb_cap_body = (
        f"🚀 How {short_name} Makes Your Workflow Faster & Smarter\n\n"
        f"💡 Why It Matters:\n"
        f"{clean_desc}\n\n"
        f"✨ Key Benefits & Highlights:\n"
        f"• ⚡ Practical, ready-to-use features without complex setup\n"
        f"• 🧠 Saves hours of manual effort with cleaner workflows\n"
        f"• 📖 Full breakdown, walkthrough, and updates on our portal\n\n"
        f"🌐 Read the Full Guide & Access Details:\n"
        f"👉 {promo_https}\n\n"
        f"💾 Save this reel for later and visit {promo_label} to explore more!"
    )
    fb_cap = f"{fb_cap_body}\n\n{' '.join(tags_list)}"
    return prompt, fb_vo, fb_cap


def generate_voiceover_script(
    repo: Dict[str, str],
    readme_excerpt: str = "",
    script_mode: str = "repo",
    promo_url: str = "falconspido.com",
    brand_text: str = "falconspido.com",
) -> Tuple[str, str]:
    """
    Generates a crisp voiceover script and complete, full-length social media caption.
    Supports:
      - script_mode="repo" (default): Viral GitHub repo breakdown with stars, comment CTA, and brand site CTA
      - script_mode="promo": Website Traffic & SEO Promo research mode driving traffic to promo_url / brand site
    """
    content_excerpt = readme_excerpt or repo.get("page_excerpt", "") or ""
    use_promo = (script_mode == "promo") or (repo.get("source_type") == "website" and script_mode != "repo_only")
    fb_vo_override = None
    fb_cap_override = None

    name = repo.get("name", "Trending Project")
    short_name = (repo.get("title") or name.split("/")[-1]).strip()
    desc = repo.get("description", "")
    stars_today = (repo.get("stars_today") or "").strip()
    total_stars = repo.get("total_stars", "")
    total_forks = repo.get("total_forks", "")
    lang = repo.get("language", "Code")
    url = repo.get("url", f"https://github.com/{name}")
    cta_clean_parts = [p for p in re.split(r"[^a-zA-Z0-9]+", short_name) if p]
    if cta_clean_parts:
        first_part = cta_clean_parts[0].lower()
        cta_keyword = first_part
        for nxt in cta_clean_parts[1:]:
            if len(cta_keyword) + len(nxt) <= 14:
                cta_keyword += nxt.lower()
            else:
                break
        cta_keyword = cta_keyword[:16]
    else:
        cta_keyword = "link"

    site_label, site_https, brand_tag = _resolve_brand_site(
        brand_text=brand_text,
        promo_url=(promo_url or repo.get("domain") or "falconspido.com"),
    )
    if use_promo and promo_url and promo_url.strip().lower() != "falconspido.com":
        site_label, site_https = _clean_promo_domain(promo_url, site_label)

    guaranteed_hashtags = _build_complete_hashtags(short_name, lang, brand_tag, is_promo=use_promo)

    if use_promo:
        prompt, fb_vo_override, fb_cap_override = _build_promo_prompt_and_fallback(
            repo,
            content_excerpt,
            site_label,
            guaranteed_hashtags=guaranteed_hashtags,
        )
    else:
        has_daily_delta = bool(stars_today and stars_today.lower() not in ("trending", "hot", "popular", "live web", ""))
        has_numeric_stars = any(ch.isdigit() for ch in str(total_stars))
        momentum_line = f"- Momentum: {stars_today} gained today" if has_daily_delta else f"- Total Forks: {total_forks or 'Active community'}"
        viral_instruction = (
            f"- Mention that it's going viral right now with {stars_today} on GitHub."
            if has_daily_delta
            else (f"- Mention that it's going viral right now on GitHub with over {total_stars} stars." if has_numeric_stars else "- Mention that developers are rapidly adopting this project on GitHub right now.")
        )
        blowing_up_header = (
            f"- 🚀 Why it's blowing up today: (+{stars_today}, total stars)"
            if has_daily_delta
            else (f"- 🚀 Why it's blowing up today: ({total_stars} stars{f', {total_forks} forks' if total_forks else ''})" if has_numeric_stars else "- 🚀 Why it's blowing up today: (rapidly growing open-source project)")
        )
        lang_hash_hint = guaranteed_hashtags[3] if len(guaranteed_hashtags) > 3 else "#coding"

        prompt = f"""
You are a world-class viral developer content creator producing an Instagram Reel / TikTok / YouTube Short about a trending open-source GitHub repository.

Repository Details:
- Name: {name} (Short: {short_name})
- Primary Language: {lang}
- Tagline: {desc}
{momentum_line}
- Total Stars: {total_stars}
- Creator Website Brand: {site_label}

README Excerpt:
{content_excerpt[:2500]}

INSTRUCTIONS:
1. VOICEOVER SCRIPT (26 to 34 seconds, around 70 to 85 spoken words):
   - Start with a sharp "Stop ..." hook in the first 3 seconds addressing a real developer struggle.
   - Explain clearly in simple, punchy English what {short_name} is and how it works using 2 real features visible in the README.
   {viral_instruction}
   - End cleanly by combining BOTH the comment trigger AND our website CTA so viewers visit us:
     "Comment '{cta_keyword.upper()}' and I'll send you the direct repo link — and for more info and daily developer tools, visit {site_label}!"
   - NO markdown asterisks, no sound effects, no emojis in the voiceover script. ONLY plain spoken words ending in complete punctuation.

2. FULL COMPLETE POST CAPTION & HASHTAGS (FOR INSTAGRAM / YOUTUBE SHORTS / THREADS / FACEBOOK REELS):
   CRITICAL COMPLETENESS & FORMATTING RULES:
   DO NOT WRITE A SHORT OR TRUNCATED CAPTION! Write all sections completely!
   DO NOT USE ANY MARKDOWN SYNTAX IN THE CAPTION! Instagram, YouTube, Facebook, and Threads do NOT parse markdown!
   - NEVER use markdown bold/italic asterisks (NO `**`, NO `*`).
   - NEVER use markdown code blocks (NO ```bash or ``` fences). Write commands on a clean line (e.g. git clone {url}.git).
   - Use clean unicode bullet points (• ) for lists, NEVER markdown `* ` or `- `.
   - Use emoji accents for every section title below:
   Structure (include ALL sections):
   - Catchy title with fire/rocket emojis
   - 💡 What is it: (2 clear plain English sentences)
   {blowing_up_header}
   - ⚡ Key Features: (3-4 bullet points starting with • and emojis)
   - 🛠️ Quickstart command: (Plain single line command: git clone {url}.git)
   - 💻 Language & Tech stack:
   - 🔗 Direct Repository Link: {url}
   - 🌐 For More Info, Guides & Daily Tools: Visit {site_https}
   - 👇 Call to Action: "Comment '{cta_keyword.upper()}' below and I'll DM you the direct link!"
   - 🏷️ 25+ complete hashtags including #fondpeace, #falconspido, {lang_hash_hint} and latest developer/AI tags.

OUTPUT FORMAT EXACTLY:
---VOICEOVER---
<spoken script text here>
---CAPTION---
<full plain social caption here>
"""

    has_daily_delta = bool(stars_today and stars_today.lower() not in ("trending", "hot", "popular", "live web", ""))
    has_numeric_stars = any(ch.isdigit() for ch in str(total_stars))
    clean_desc = desc if desc else f"A powerful new open-source developer tool for {lang}."
    vo_momentum = (
        f"already gained {stars_today} on GitHub."
        if has_daily_delta
        else (f"already crossed {total_stars} stars on GitHub." if has_numeric_stars else "gaining rapid momentum with developers on GitHub.")
    )
    cap_momentum = (
        f"• 📈 Gained {stars_today} in the last 24 hours alone!"
        if has_daily_delta
        else (f"• 🍴 {total_forks} Forks & Strong Community Adoption!" if total_forks else "• 🔥 Trending Breakout Open-Source Release!")
    )
    fallback_vo = fb_vo_override if (use_promo and fb_vo_override) else (
        f"Stop doing everything the slow way by hand. "
        f"This breakout GitHub project called {short_name} is blowing up right now. "
        f"{clean_desc} "
        f"It is completely open source, easy to run locally, and {vo_momentum} "
        f"Comment '{cta_keyword.upper()}' and I will send you the direct repo link — and for more info and daily developer tools, visit {site_label}!"
    )
    fallback_cap_body = (
        fb_cap_override.rsplit("\n\n#", 1)[0]
        if (use_promo and fb_cap_override)
        else (
            f"🚀 NEW TRENDING GITHUB REPO: {name}\n\n"
            f"💡 What is it?\n"
            f"{clean_desc}\n\n"
            f"🔥 Why It's Blowing Up Today:\n"
            f"{cap_momentum}\n"
            f"• 🏆 Total Stars: ★ {total_stars}\n"
            f"• 💻 Language: {lang}\n"
            f"• ⚡ Instant setup with zero friction\n"
            f"• 🔒 100% Free & Open Source\n\n"
            f"🛠️ Quickstart:\n"
            f"git clone {url}.git\n\n"
            f"🔗 Direct Repository Link:\n"
            f"{url}\n\n"
            f"🌐 For More Info, Guides & Daily Dev Tools:\n"
            f"👉 {site_https}\n\n"
            f"👇 Comment '{cta_keyword.upper()}' below and I'll DM you the link directly!\n"
            f"💾 Save this reel so you don't lose it for your next project 🚀"
        )
    )

    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.65,
            "maxOutputTokens": 4096,
        },
    }

    # Try multi-key Gemini pool across candidate models (iterate model -> keys so one 429 model doesn't skip working models/keys)
    for model in CANDIDATE_MODELS:
        for key_idx, key in enumerate(GEMINI_KEYS):
            url_gemini = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            try:
                res = requests.post(url_gemini, headers=headers, json=payload, timeout=(4, 15))
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        finish_reason = candidates[0].get("finishReason", "")
                        parts = candidates[0]["content"].get("parts", [])
                        if parts and "text" in parts[0]:
                            raw_out = clean_gemini_markdown(parts[0]["text"])
                            if "---VOICEOVER---" in raw_out and "---CAPTION---" in raw_out:
                                split_parts = raw_out.split("---CAPTION---", 1)
                                vo_raw = split_parts[0].replace("---VOICEOVER---", "").strip()
                                raw_caption = split_parts[1].strip()
                                vo_clean = re.sub(r'[*_#`]', '', vo_raw).strip()
                                if len(vo_clean.split()) >= 35:
                                    vo_final = _ensure_brand_voiceover_cta(vo_clean, site_label)
                                    caption_final = _ensure_complete_social_caption(
                                        raw_caption,
                                        fallback_body=fallback_cap_body,
                                        site_label=site_label,
                                        site_https=site_https,
                                        guaranteed_hashtags=guaranteed_hashtags,
                                        truncated=(finish_reason == "MAX_TOKENS"),
                                    )
                                    print(f"✅ Generated high-retention script & full social caption via Gemini AI ({model}, Key #{key_idx+1})!")
                                    return vo_final, caption_final
                elif res.status_code == 429:
                    print(f"[Gemini Script] Rate limit on {model} (Key #{key_idx+1}). Failing over...")
                    continue
            except Exception:
                continue

    # Fallback High-Retention Script & Full-Detail Clean Social Caption
    print("[Notice] Using built-in high-retention script template.")
    vo_final = _ensure_brand_voiceover_cta(fallback_vo, site_label)
    caption_final = _ensure_complete_social_caption(
        fallback_cap_body,
        fallback_body=fallback_cap_body,
        site_label=site_label,
        site_https=site_https,
        guaranteed_hashtags=guaranteed_hashtags,
        truncated=False,
    )
    return vo_final, caption_final

if __name__ == "__main__":
    dummy_repo = {
        "name": "Panniantong/Agent-Reach",
        "description": "Give your AI agent eyes to see the entire internet. Read & search Twitter, Reddit, YouTube, GitHub — one CLI, zero API fees.",
        "stars_today": "+1,696 stars",
        "total_stars": "90,018",
        "language": "Python",
        "url": "https://github.com/Panniantong/Agent-Reach"
    }
    v, c = generate_voiceover_script(dummy_repo)
    print("VOICEOVER SCRIPT:")
    print(v)
    print("\nFULL POST CAPTION:")
    print(c)
