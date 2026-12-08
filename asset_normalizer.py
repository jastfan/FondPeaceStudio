import html as html_lib
import posixpath
import re
from urllib.parse import urljoin


_ALERT_META = {
    "note": ("Note", '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor"><path d="M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8Zm8-6.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM6.5 7.75A.75.75 0 0 1 7.25 7h1a.75.75 0 0 1 .75.75v2.75h.25a.75.75 0 0 1 0 1.5h-2a.75.75 0 0 1 0-1.5h.25v-2h-.25a.75.75 0 0 1-.75-.75ZM8 6a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"></path></svg>'),
    "tip": ("Tip", '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor"><path d="M8 1.5c-2.363 0-4 1.69-4 3.75 0 .984.424 1.625.984 2.304l.214.253c.223.264.47.556.673.848.284.411.537.896.621 1.49a.75.75 0 0 1-1.484.211c-.04-.282-.163-.547-.37-.847a8.456 8.456 0 0 0-.542-.68c-.084-.1-.173-.205-.268-.32C3.201 7.75 2.5 6.766 2.5 5.25 2.5 2.31 4.863 0 8 0s5.5 2.31 5.5 5.25c0 1.516-.701 2.5-1.328 3.259-.095.115-.184.22-.268.319-.207.245-.383.453-.541.681-.208.3-.33.565-.37.847a.751.751 0 0 1-1.485-.212c.084-.593.337-1.078.621-1.489.203-.292.45-.584.673-.848.075-.088.147-.173.213-.253.561-.679.985-1.32.985-2.304 0-2.06-1.637-3.75-4-3.75ZM5.75 12h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1 0-1.5ZM6 15.25a.75.75 0 0 1 .75-.75h2.5a.75.75 0 0 1 0 1.5h-2.5a.75.75 0 0 1-.75-.75Z"></path></svg>'),
    "important": ("Important", '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor"><path d="M0 1.75C0 .784.784 0 1.75 0h12.5C15.216 0 16 .784 16 1.75v9.5A1.75 1.75 0 0 1 14.25 13H8.06l-2.573 2.573A1.458 1.458 0 0 1 3 14.543V13H1.75A1.75 1.75 0 0 1 0 11.25Zm1.75-.25a.25.25 0 0 0-.25.25v9.5c0 .138.112.25.25.25h2a.75.75 0 0 1 .75.75v2.19l2.72-2.72a.749.749 0 0 1 .53-.22h6.5a.25.25 0 0 0 .25-.25v-9.5a.25.25 0 0 0-.25-.25Zm7 2.25v2.5a.75.75 0 0 1-1.5 0v-2.5a.75.75 0 0 1 1.5 0ZM9 9a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z"></path></svg>'),
    "warning": ("Warning", '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor"><path d="M6.457 1.047c.659-1.234 2.427-1.234 3.086 0l6.082 11.378A1.75 1.75 0 0 1 14.082 15H1.918a1.75 1.75 0 0 1-1.543-2.575Zm1.763.707a.25.25 0 0 0-.44 0L1.698 13.132a.25.25 0 0 0 .22.368h12.164a.25.25 0 0 0 .22-.368Zm.53 3.996v2.5a.75.75 0 0 1-1.5 0v-2.5a.75.75 0 0 1 1.5 0ZM9 11a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z"></path></svg>'),
    "caution": ("Caution", '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor"><path d="M4.47.22A.749.749 0 0 1 5 0h6c.199 0 .389.079.53.22l4.25 4.25c.141.14.22.331.22.53v6a.749.749 0 0 1-.22.53l-4.25 4.25A.749.749 0 0 1 11 16H5a.749.749 0 0 1-.53-.22L.22 11.53A.749.749 0 0 1 0 11V5c0-.199.079-.389.22-.53Zm.84 1.28L1.5 5.31v5.38l3.81 3.81h5.38l3.81-3.81V5.31L10.69 1.5ZM8 4a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 8 4Zm0 8a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"></path></svg>'),
}


def enable_markdown_in_html(text: str) -> str:
    """
    Ensures markdown inside HTML container tags (e.g. <div align="center">) is parsed
    by python-markdown while leaving fenced code examples untouched.
    """
    if not text:
        return ""

    # Protect fenced code blocks so code tutorials containing <div> are never mutated
    fenced_blocks = []

    def _stash_fence(m):
        fenced_blocks.append(m.group(0))
        return f"__FENCED_BLOCK_{len(fenced_blocks) - 1}__"

    protected = re.sub(r"(^```[\s\S]*?^```|^~~~[\s\S]*?^~~~)", _stash_fence, text, flags=re.MULTILINE)

    def add_md_attr(m):
        tag = m.group(0)
        if 'markdown=' in tag.lower():
            return tag
        return tag[:-1] + ' markdown="1">'

    protected = re.sub(
        r'<(div|p|header|section|article|details|summary|table|td|th)\b[^>]*>',
        add_md_attr,
        protected,
        flags=re.IGNORECASE,
    )

    # Convert standalone video attachment lines (.mp4 / .webm / .mov) into native <video> players
    protected = re.sub(
        r'^\s*(https?://[^\s<>"\']+\.(?:mp4|webm|mov)(?:\?[^\s<>"\']*)?)\s*$',
        r'<video src="\1" autoplay muted loop playsinline preload="auto"></video>',
        protected,
        flags=re.IGNORECASE | re.MULTILINE,
    )

    for idx, block in enumerate(fenced_blocks):
        protected = protected.replace(f"__FENCED_BLOCK_{idx}__", block)
    return protected


def preprocess_readme_source(text: str, readme_path: str = "") -> str:
    """Normalizes .rst READMEs minimally when needed, then enables GFM markdown inside HTML containers."""
    if not text:
        return ""
    s = text.replace("\r\n", "\n")
    if readme_path.lower().endswith(".rst"):
        # Basic RST directives -> Markdown so Python/legacy docs look readable
        s = re.sub(r"^\.\.\s+(?:image|figure)::\s*(\S+).*$", r"![](\1)", s, flags=re.MULTILINE)
        s = re.sub(r"^\.\.\s+code-block::\s*(\w*)\s*\n\n((?:[ \t]+.*\n?)*)", lambda m: f"```{m.group(1)}\n{m.group(2)}\n```\n", s, flags=re.MULTILINE)
        lines = s.split("\n")
        out_lines = []
        i = 0
        while i < len(lines):
            if i + 1 < len(lines) and lines[i].strip() and re.fullmatch(r"[=\-~^`]+", lines[i + 1].strip()) and len(lines[i + 1].strip()) >= 3:
                ch = lines[i + 1].strip()[0]
                prefix = "# " if ch == "=" else "## " if ch == "-" else "### "
                out_lines.append(prefix + lines[i].strip())
                i += 2
                continue
            out_lines.append(lines[i])
            i += 1
        s = "\n".join(out_lines)
    return enable_markdown_in_html(s)


def transform_gfm_alerts(html_str: str) -> str:
    """Transforms GitHub-style [!NOTE] / [!TIP] / [!IMPORTANT] / [!WARNING] / [!CAUTION] blockquotes."""
    if not html_str:
        return html_str

    pattern = re.compile(
        r"<blockquote>\s*<p>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(?:<br\s*/?>|\r?\n)?\s*([\s\S]*?)</blockquote>",
        flags=re.IGNORECASE,
    )

    def _repl(m):
        kind = m.group(1).lower()
        body = m.group(2).strip()
        if not body.startswith("<p"):
            body = f"<p>{body}"
        title, icon_svg = _ALERT_META.get(kind, _ALERT_META["note"])
        return (
            f'<div class="markdown-alert markdown-alert-{kind}">'
            f'<p class="markdown-alert-title">{icon_svg}<span>{title}</span></p>'
            f"{body}</div>"
        )

    return pattern.sub(_repl, html_str)


def transform_mermaid_blocks(html_str: str) -> str:
    """Converts ```mermaid fenced code blocks into renderable <div class="mermaid"> blocks."""
    if not html_str or "mermaid" not in html_str.lower():
        return html_str

    pattern = re.compile(
        r'<pre><code class="(?:language-)?mermaid">([\s\S]*?)</code></pre>',
        flags=re.IGNORECASE,
    )
    return pattern.sub(
        lambda m: f'<div class="mermaid">\n{html_lib.unescape(m.group(1)).strip()}\n</div>',
        html_str,
    )


def transform_task_lists(html_str: str) -> str:
    """Converts GFM task list markers ([x] / [ ]) inside list items into clean styled checkboxes."""
    if not html_str:
        return html_str

    out = re.sub(
        r"<li>(\s*(?:<p>)?)\s*\[[xX]\]\s*",
        r'<li class="task-list-item">\1<span class="task-checkbox checked">✓</span> ',
        html_str,
    )
    out = re.sub(
        r"<li>(\s*(?:<p>)?)\s*\[\s\]\s*",
        r'<li class="task-list-item">\1<span class="task-checkbox"></span> ',
        out,
    )
    return out


def postprocess_readme_html(html_str: str) -> str:
    """Applies GFM alert, Mermaid diagram, and task-list HTML enhancements cleanly."""
    if not html_str:
        return ""
    out = transform_gfm_alerts(html_str)
    out = transform_mermaid_blocks(out)
    out = transform_task_lists(out)
    return out


def normalize_github_readme_html(
    html: str,
    repo_name: str,
    readme_path: str = "",
    default_branch: str = "HEAD",
) -> str:
    """
    Transforms relative image, <picture>/<source>, srcset, and <video> asset URLs
    into absolute raw GitHub CDN URLs anchored to the README's actual branch & subdir.
    """
    if not html or not repo_name or "/" not in repo_name:
        return html

    owner, repo = repo_name.split("/", 1)
    branch = (default_branch or "HEAD").strip() or "HEAD"
    root_raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/"
    readme_dir = posixpath.dirname((readme_path or "").strip("/"))
    readme_raw_base = urljoin(root_raw_base, readme_dir + "/") if readme_dir else root_raw_base

    def resolve_url(src: str) -> str:
        s = (src or "").strip()
        if not s or s.startswith(("data:", "#")):
            return s
        if s.startswith("//"):
            return "https:" + s

        # Rewrite explicit github.com/<o>/<r>/(blob|raw)/<branch>/<path>?raw=true URLs to raw CDN
        gh_abs = re.match(
            r"^https?://(?:www\.)?github\.com/([^/]+)/([^/]+)/(?:blob|raw)/([^/]+)/([^?#]+)(?:\?raw=true|\?[^#]*)?(#.*)?$",
            s,
            re.IGNORECASE,
        )
        if gh_abs:
            u_owner, u_repo, u_branch, u_path, frag = gh_abs.groups()
            return f"https://raw.githubusercontent.com/{u_owner}/{u_repo}/{u_branch}/{u_path}{frag or ''}"

        if s.startswith(("http://", "https://")):
            return s

        if s.startswith("/"):
            clean = s.lstrip("/")
            pattern = rf"^{re.escape(owner)}/{re.escape(repo)}/(?:raw|blob)/([^/]+)/(.*)$"
            m = re.match(pattern, clean, re.IGNORECASE)
            if m:
                u_branch, rest = m.group(1), m.group(2)
                rest = re.sub(r"\?raw=true$", "", rest, flags=re.IGNORECASE)
                return f"https://raw.githubusercontent.com/{owner}/{repo}/{u_branch}/{rest}"
            return urljoin(root_raw_base, clean)

        # Subdirectory-relative URL resolved relative to README directory (e.g. docs/README.md)
        clean_rel = s[2:] if s.startswith("./") else s
        return urljoin(readme_raw_base, clean_rel)

    def rewrite_attr(tag_pattern: str, attr_name: str, text_in: str, transform_fn) -> str:
        def _sub(match):
            full_tag = match.group(0)
            val = match.group(1)
            fixed_val = transform_fn(val)
            return full_tag.replace(f'{attr_name}="{val}"', f'{attr_name}="{fixed_val}"').replace(
                f"{attr_name}='{val}'", f"{attr_name}='{fixed_val}'"
            )

        return re.sub(tag_pattern, _sub, text_in, flags=re.IGNORECASE)

    def rewrite_srcset(srcset_val: str) -> str:
        entries = []
        raw_parts = srcset_val.split(",")
        buf = ""
        for piece in raw_parts:
            candidate = (buf + "," + piece) if buf else piece
            if candidate.strip().lower().startswith("data:") and ";base64" in candidate.lower() and buf == "":
                buf = candidate
                continue
            buf = ""
            item = candidate.strip()
            if not item:
                continue
            parts = item.split(None, 1)
            url_part = resolve_url(parts[0])
            entries.append(f"{url_part} {parts[1]}" if len(parts) > 1 else url_part)
        if buf.strip():
            parts = buf.strip().split(None, 1)
            url_part = resolve_url(parts[0])
            entries.append(f"{url_part} {parts[1]}" if len(parts) > 1 else url_part)
        return ", ".join(entries)

    normalized = html
    normalized = rewrite_attr(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', "src", normalized, resolve_url)
    normalized = rewrite_attr(r'<img\b[^>]*\bsrcset=["\']([^"\']+)["\']', "srcset", normalized, rewrite_srcset)
    normalized = rewrite_attr(r'<source\b[^>]*\bsrcset=["\']([^"\']+)["\']', "srcset", normalized, rewrite_srcset)
    normalized = rewrite_attr(r'<source\b[^>]*\bsrc=["\']([^"\']+)["\']', "src", normalized, resolve_url)
    normalized = rewrite_attr(r'<video\b[^>]*\bsrc=["\']([^"\']+)["\']', "src", normalized, resolve_url)
    normalized = rewrite_attr(r'<video\b[^>]*\bposter=["\']([^"\']+)["\']', "poster", normalized, resolve_url)

    # Ensure embedded <video> tags auto-play silently in Playwright capture
    def _ensure_video_attrs(m):
        tag = m.group(0)
        low = tag.lower()
        additions = []
        for attr in ("autoplay", "muted", "loop", "playsinline"):
            if attr not in low:
                additions.append(attr)
        if "preload=" not in low:
            additions.append('preload="auto"')
        if not additions:
            return tag
        if tag.endswith("/>"):
            return tag[:-2].rstrip() + " " + " ".join(additions) + " />"
        return tag[:-1] + " " + " ".join(additions) + ">"

    normalized = re.sub(r"<video\b[^>]*>", _ensure_video_attrs, normalized, flags=re.IGNORECASE)

    # Guard styles & clean broken-asset fallback
    image_guard = """
    <style>
      img:not([src]), img[src=""] { display: none !important; }
      img[src*="#gh-light-mode-only"], source[srcset*="#gh-light-mode-only"] { display: none !important; }
      #readme-viewport img { max-width: 100%; height: auto; }
      #readme-viewport a > img { display: inline-block; vertical-align: middle; margin: 2px; }
      #readme-viewport video { max-width: 100%; height: auto; border-radius: 8px; display: block; margin: 12px auto; background: #0d1117; }
    </style>
    <script>
      (function() {
        document.querySelectorAll('#readme-viewport img').forEach(function(img) {
          img.addEventListener('error', function() { this.style.display = 'none'; });
        });
        document.querySelectorAll('#readme-viewport video').forEach(function(v) {
          v.addEventListener('error', function() { this.style.display = 'none'; });
        });
      })();
    </script>
    """
    normalized += image_guard
    return normalized
