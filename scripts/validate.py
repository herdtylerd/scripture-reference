"""URL validation and model-output validation (anti-hallucination checks)."""
from __future__ import annotations

import json
import re
from typing import Any, Iterable
from urllib.parse import urlsplit

DOMAIN = "churchofjesuschrist.org"
TYPES = {"talk", "article", "manual", "other"}
MAX_ITEMS = 8
MAX_WHY_WORDS = 30


def is_church_url(url: Any) -> bool:
    """True only for https URLs on churchofjesuschrist.org or its subdomains."""
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or parts.username or parts.password:
        return False
    if port not in (None, 443):
        return False
    return host == DOMAIN or host.endswith("." + DOMAIN)


def url_key(url: str) -> str:
    """Comparison key: host (minus www.) + path, ignoring query, fragment, trailing slash."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    return f"{host}{parts.path.rstrip('/')}"


def collect_search_urls(blocks: Iterable[Any]) -> dict[str, str]:
    """Walk response content (as dicts) and map url_key -> URL for every
    web_search_result. Recursive so it still works if results are nested."""
    found: dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "web_search_result" and is_church_url(node.get("url")):
                found.setdefault(url_key(node["url"]), node["url"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(list(blocks))
    return found


def search_error_codes(blocks: Iterable[Any]) -> list[str]:
    """Error codes from web_search_tool_result blocks (errors arrive as HTTP 200)."""
    codes = []
    for b in blocks:
        if isinstance(b, dict) and b.get("type") == "web_search_tool_result":
            c = b.get("content")
            if isinstance(c, dict) and c.get("error_code"):
                codes.append(str(c["error_code"]))
    return codes


def extract_json(text: str) -> Any:
    """Parse the first JSON object/array in text; tolerates code fences and prose."""
    text = re.sub(r"```(?:json)?", "", text or "")
    decoder = json.JSONDecoder()
    for m in re.finditer(r"[\{\[]", text):
        try:
            value, _ = decoder.raw_decode(text, m.start())
            return value
        except json.JSONDecodeError:
            continue
    raise ValueError("no valid JSON found in model output")


def _clean(s: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", s).strip()[:limit] if isinstance(s, str) else ""


def _trim_words(s: str, n: int) -> str:
    words = s.split()
    return s if len(words) <= n else " ".join(words[:n]).rstrip(",;:") + "…"


def validate_items(raw: Any, search_urls: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Return (valid_items, drop_reasons). An item survives only if its URL is
    https on churchofjesuschrist.org AND was returned by web search."""
    if isinstance(raw, dict):
        raw = raw.get("items")
    if not isinstance(raw, list):
        raise ValueError("JSON must be a list of items or an object with an 'items' list")
    items: list[dict] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for i, it in enumerate(raw):
        if not isinstance(it, dict):
            dropped.append(f"#{i}: not an object")
            continue
        url = it.get("url")
        if not is_church_url(url):
            dropped.append(f"#{i}: not https churchofjesuschrist.org: {url!r}")
            continue
        key = url_key(url)
        if key not in search_urls:
            dropped.append(f"#{i}: URL not in search results: {url}")
            continue
        if key in seen:
            dropped.append(f"#{i}: duplicate URL: {url}")
            continue
        title = _clean(it.get("title"), 200)
        why = _trim_words(_clean(it.get("why_relevant"), 400), MAX_WHY_WORDS)
        if not title or not why:
            dropped.append(f"#{i}: missing title or why_relevant")
            continue
        year = it.get("year")
        if isinstance(year, str) and year.strip().isdigit():
            year = int(year)
        if not isinstance(year, int) or isinstance(year, bool) or not 1800 <= year <= 2100:
            year = None
        typ = it.get("type") if it.get("type") in TYPES else "other"
        seen.add(key)
        items.append({
            "title": title,
            "speaker_or_author": _clean(it.get("speaker_or_author"), 120),
            "type": typ,
            "year": year,
            "url": search_urls[key],  # canonical URL exactly as returned by search
            "why_relevant": why,
        })
        if len(items) >= MAX_ITEMS:
            break
    return items, dropped
