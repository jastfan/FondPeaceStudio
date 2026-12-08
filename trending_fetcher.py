import base64
import http.client
import json
import posixpath
import socket
import sys
import re
import threading
import time
import urllib.error
import urllib.request
from typing import List, Dict, Optional
from config import TRENDING_README_URL

def _create_connection_ipv4_first(
    address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None
):
    """Connect preferring IPv4 (AF_INET) so hosts with broken IPv6 routes don't stall."""
    host, port = address
    err = None
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    infos.sort(key=lambda info: 0 if info[0] == socket.AF_INET else 1)
    for af, socktype, proto, _canonname, sa in infos:
        sock = None
        try:
            sock = socket.socket(af, socktype, proto)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sa)
            err = None
            return sock
        except OSError as exc:
            err = exc
            if sock is not None:
                sock.close()
    if err is not None:
        raise err
    raise OSError("getaddrinfo returns an empty list")


class _IPv4FirstHTTPConnection(http.client.HTTPConnection):
    _create_connection = staticmethod(_create_connection_ipv4_first)


class _IPv4FirstHTTPSConnection(http.client.HTTPSConnection):
    _create_connection = staticmethod(_create_connection_ipv4_first)


class _IPv4FirstHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_IPv4FirstHTTPConnection, req)


class _IPv4FirstHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_IPv4FirstHTTPSConnection, req, context=self._context)


_HTTP_OPENER = urllib.request.build_opener(_IPv4FirstHTTPHandler(), _IPv4FirstHTTPSHandler())
_TRENDING_CACHE_LOCK = threading.Lock()
_TRENDING_CACHE: Dict[str, object] = {"ts": 0.0, "repos": None}
_TRENDING_CACHE_TTL_SEC = 300.0


def _urlopen_ipv4_first(req, timeout: float = 8.0):
    """Open URL with IPv4-preferred socket connection."""
    return _HTTP_OPENER.open(req, timeout=timeout)

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Verified high-impact fallback list if GitHub raw is ever unreachable
FALLBACK_TRENDING = [
    {
        "rank": 1,
        "name": "DietrichGebert/ponytail",
        "url": "https://github.com/DietrichGebert/ponytail",
        "description": "Makes your AI agent think like the laziest senior dev in the room. The best code is the code you never wrote.",
        "stars_today": "+1,894",
        "total_stars": "155,136",
        "language": "JavaScript"
    },
    {
        "rank": 2,
        "name": "pbakaus/impeccable",
        "url": "https://github.com/pbakaus/impeccable",
        "description": "The design language that makes your AI harness better at design.",
        "stars_today": "+1,171",
        "total_stars": "76,478",
        "language": "JavaScript"
    },
    {
        "rank": 3,
        "name": "Panniantong/Agent-Reach",
        "url": "https://github.com/Panniantong/Agent-Reach",
        "description": "Give your AI agent eyes to see the entire internet. Read & search Twitter, Reddit, YouTube, GitHub, Bilibili.",
        "stars_today": "+980",
        "total_stars": "91,122",
        "language": "Python"
    },
    {
        "rank": 4,
        "name": "affaan-m/ECC",
        "url": "https://github.com/affaan-m/ECC",
        "description": "The agent harness performance optimization system. Skills, instincts, memory, security for Claude Code & Cursor.",
        "stars_today": "+891",
        "total_stars": "273,090",
        "language": "JavaScript"
    },
    {
        "rank": 5,
        "name": "thedotmack/claude-mem",
        "url": "https://github.com/thedotmack/claude-mem",
        "description": "Persistent memory capture for Claude Code and coding agents across multi-turn sessions.",
        "stars_today": "+628",
        "total_stars": "96,239",
        "language": "TypeScript"
    }
]

def fetch_trending_repos(force_refresh: bool = False) -> List[Dict[str, str]]:
    """
    Fetches today's trending repositories from jastfan/github-trending registry.
    Handles cross-platform line endings and format changes with rock-solid fallback.
    """
    now = time.monotonic()
    if not force_refresh:
        with _TRENDING_CACHE_LOCK:
            cached_repos = _TRENDING_CACHE.get("repos")
            cached_ts = float(_TRENDING_CACHE.get("ts") or 0.0)
            if cached_repos and (now - cached_ts) < _TRENDING_CACHE_TTL_SEC:
                return list(cached_repos)

    content = ""
    try:
        req = urllib.request.Request(
            TRENDING_README_URL, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with _urlopen_ipv4_first(req, timeout=8) as resp:
            content = resp.read().decode('utf-8', errors='ignore')
    except Exception as e:
        print(f"[Trending Fetcher] Warning: Could not fetch online README ({e}), using cached breakout list.")
        return FALLBACK_TRENDING

    # Normalize line endings
    content = content.replace("\r\n", "\n")
    repos = []

    # 1. Parse Top Breakout Table lines directly
    # Rows look like: | 1 | [**DietrichGebert/ponytail**](https://github.com/DietrichGebert/ponytail) | `JavaScript` | ...
    for line in content.split("\n"):
        line = line.strip()
        if not line.startswith("|") or ":---:" in line or "Language" in line:
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) >= 6:
            rank_str = cols[0]
            repo_link = cols[1]
            lang = cols[2].replace("`", "").strip() if len(cols) > 2 else "Code"
            
            # Find repo name and url
            m_link = re.search(r"\[\*\*(.*?)\*\*\]\((https://github\.com/.*?)\)", repo_link)
            if not m_link:
                m_link = re.search(r"\[(.*?)\]\((https://github\.com/.*?)\)", repo_link)
            
            if m_link:
                name = m_link.group(1).replace("**", "").strip()
                url = m_link.group(2).strip()
                stars_today = cols[4].replace("🔥", "").replace("**", "").strip() if len(cols) > 4 else "Trending"
                total_stars = cols[5].replace("★", "").strip() if len(cols) > 5 else "Active"
                desc = cols[6].strip() if len(cols) > 6 else f"Breakout trending repository {name}"

                if not any(r['name'].lower() == name.lower() for r in repos):
                    repos.append({
                        "rank": int(rank_str) if rank_str.isdigit() else len(repos) + 1,
                        "name": name,
                        "url": url,
                        "description": desc,
                        "stars_today": stars_today,
                        "total_stars": total_stars,
                        "language": lang
                    })

    if not repos:
        print("[Trending Fetcher] Table parsing yielded 0 repos, using verified breakout list.")
        return FALLBACK_TRENDING

    with _TRENDING_CACHE_LOCK:
        _TRENDING_CACHE["repos"] = list(repos)
        _TRENDING_CACHE["ts"] = time.monotonic()

    return repos

def parse_github_url_or_name(input_str: str) -> Optional[str]:
    """
    Parses any GitHub repository URL, markdown link, or plain owner/repo string.
    Examples:
      - https://github.com/facebook/react -> facebook/react
      - https://github.com/facebook/react/tree/main -> facebook/react
      - github.com/facebook/react -> facebook/react
      - facebook/react -> facebook/react
    """
    if not input_str:
        return None
    clean = input_str.strip().rstrip("/")
    m = re.search(r"(?:https?://)?(?:www\.)?github\.com/([a-zA-Z0-9_\-\.]+)/([a-zA-Z0-9_\-\.]+)", clean)
    if m:
        repo_clean = m.group(2).replace(".git", "")
        return f"{m.group(1)}/{repo_clean}"
    
    parts = clean.split("/")
    if len(parts) == 2 and parts[0] and parts[1]:
        return f"{parts[0].strip()}/{parts[1].strip().replace('.git', '')}"
    return None

def _github_request_json(url: str, timeout: int = 10) -> Optional[dict]:
    """Issues a GitHub REST API GET request with 1 transient retry, returning JSON or None."""
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'FondPeaceStudio/3.0',
            'Accept': 'application/vnd.github+json',
        },
    )
    for attempt in range(2):
        try:
            with _urlopen_ipv4_first(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError:
            raise
        except Exception:
            if attempt == 0:
                continue
            raise
    return None


def fetch_repo_metadata(repo_name_or_url: str) -> Dict[str, str]:
    """
    Given any repo name or URL, fetches accurate metadata (stars, forks, branch,
    description, language) from GitHub API with graceful HTML fallback.
    """
    parsed = parse_github_url_or_name(repo_name_or_url)
    if not parsed:
        parsed = repo_name_or_url.strip()

    result = {
        "name": parsed,
        "url": f"https://github.com/{parsed}",
        "description": f"Repository {parsed}",
        "stars_today": "Trending",
        "total_stars": "Top",
        "total_forks": "",
        "default_branch": "main",
        "avatar_url": "",
        "license": "",
        "homepage": "",
        "language": "Code"
    }

    try:
        data = _github_request_json(f"https://api.github.com/repos/{parsed}", timeout=10)
        if data:
            result["name"] = data.get("full_name") or parsed
            result["description"] = data.get("description") or f"Open-source project {parsed}"
            stars = int(data.get("stargazers_count") or 0)
            forks = int(data.get("forks_count") or 0)
            result["total_stars"] = f"{stars:,}" if stars else "Active"
            result["total_forks"] = f"{forks:,}" if forks else "0"
            result["stars_today"] = "Trending"
            result["default_branch"] = data.get("default_branch") or "main"
            result["avatar_url"] = (data.get("owner") or {}).get("avatar_url") or ""
            lic_obj = data.get("license") or {}
            spdx = lic_obj.get("spdx_id") or ""
            result["license"] = spdx if spdx and spdx != "NOASSERTION" else (lic_obj.get("name") or "")
            result["homepage"] = data.get("homepage") or ""
            result["language"] = data.get("language") or "Code"
            return result
    except Exception:
        pass

    # HTML scraping fallback if API is rate-limited
    try:
        web_url = f"https://github.com/{parsed}"
        req = urllib.request.Request(web_url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        with _urlopen_ipv4_first(req, timeout=10) as resp:
            html = resp.read().decode('utf-8', errors='ignore')
            m_branch = re.search(r'"defaultBranch":"([^"]+)"', html)
            if m_branch:
                result["default_branch"] = m_branch.group(1).strip()
            m_desc = re.search(r'<meta[^>]+name="description"[^>]+content="(.*?)"', html)
            if m_desc:
                desc_txt = m_desc.group(1).replace("&quot;", '"').strip()
                suffix = f" - {parsed}"
                if desc_txt.endswith(suffix):
                    desc_txt = desc_txt[:-len(suffix)].strip()
                result["description"] = desc_txt
            m_stars = re.search(r'id="repo-stars-counter-star"[^>]*>([^<]+)</span>', html) or re.search(
                r'<strong>([\d.,]+[kKmM]?)</strong>\s*stars', html, re.IGNORECASE
            )
            if m_stars:
                result["total_stars"] = m_stars.group(1).strip()
            m_forks = re.search(r'id="repo-network-counter"[^>]*>([^<]+)</span>', html) or re.search(
                r'<strong>([\d.,]+[kKmM]?)</strong>\s*forks', html, re.IGNORECASE
            )
            if m_forks:
                result["total_forks"] = m_forks.group(1).strip()
    except Exception:
        pass

    return result


def fetch_repo_readme_details(repo_name: str, default_branch: str = "") -> Dict[str, str]:
    """
    Fetches the repository README via GitHub's official /readme REST API first so
    nested/non-standard READMEs (e.g. docs/README.md in sherlock-project/sherlock or
    README.rst) resolve reliably along with their exact branch and subdirectory base URL.
    """
    clean_name = parse_github_url_or_name(repo_name) or repo_name.strip()
    fallback_branch = (default_branch or "main").strip() or "main"

    def _make_base(branch: str, path: str) -> str:
        readme_dir = posixpath.dirname((path or "").strip("/"))
        root = f"https://raw.githubusercontent.com/{clean_name}/{branch}/"
        return f"{root}{readme_dir}/" if readme_dir else root

    # 1. Primary: Official GitHub /readme endpoint resolves docs/README.md, lowercase, rst, default branch
    try:
        data = _github_request_json(f"https://api.github.com/repos/{clean_name}/readme", timeout=8)
        if data:
            path = data.get("path") or "README.md"
            dl_url = data.get("download_url") or ""
            html_url = data.get("html_url") or ""
            branch = fallback_branch
            m_branch = re.search(r"raw\.githubusercontent\.com/[^/]+/[^/]+/([^/]+)/", dl_url)
            if not m_branch:
                m_branch = re.search(r"/blob/([^/]+)/", html_url)
            if m_branch:
                branch = m_branch.group(1)

            content = ""
            if data.get("encoding") == "base64" and data.get("content"):
                content = base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
            elif dl_url:
                req = urllib.request.Request(dl_url, headers={'User-Agent': 'FondPeaceStudio/3.0'})
                with _urlopen_ipv4_first(req, timeout=8) as resp:
                    content = resp.read().decode("utf-8", errors="ignore")

            if content:
                return {
                    "content": content,
                    "path": path,
                    "branch": branch,
                    "base_raw_url": _make_base(branch, path),
                }
    except Exception:
        pass

    # 2. Fallback: Probe common branches and nested README paths on raw.githubusercontent.com
    branches: List[str] = []
    for b in [default_branch, "main", "master", "HEAD"]:
        if b and b not in branches:
            branches.append(b)

    candidate_paths = [
        "README.md",
        "readme.md",
        "docs/README.md",
        "docs/readme.md",
        ".github/README.md",
        "README.rst",
        "docs/README.rst",
    ]
    for branch in branches:
        for rel_path in candidate_paths:
            try:
                url = f"https://raw.githubusercontent.com/{clean_name}/{branch}/{rel_path}"
                req = urllib.request.Request(url, headers={'User-Agent': 'FondPeaceStudio/3.0'})
                with _urlopen_ipv4_first(req, timeout=6) as resp:
                    text = resp.read().decode('utf-8', errors='ignore')
                    if text:
                        return {
                            "content": text,
                            "path": rel_path,
                            "branch": branch,
                            "base_raw_url": _make_base(branch, rel_path),
                        }
            except Exception:
                continue

    return {
        "content": "",
        "path": "README.md",
        "branch": fallback_branch,
        "base_raw_url": _make_base(fallback_branch, "README.md"),
    }


def fetch_repo_readme(repo_name: str) -> str:
    """Fetches raw README content from GitHub (supports root and nested docs/README.md)."""
    return fetch_repo_readme_details(repo_name).get("content", "")

if __name__ == "__main__":
    trending = fetch_trending_repos()
    print(f"Found {len(trending)} trending repos:")
    for r in trending[:5]:
        print(f"#{r['rank']}: {r['name']} ({r['language']}) - {r['stars_today']} stars today | {r['description']}")
