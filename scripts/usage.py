"""Token/search usage accounting for the log. Estimates only; the Console is the source of truth."""
from __future__ import annotations

from typing import Any

# (input, output) USD per million tokens. Update when prices change; unknown models log "n/a".
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.00, 20.00),
}


def _n(v: Any) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def add_usage(total: dict[str, int], usage: Any) -> None:
    """Accumulate one response's usage (SDK object or dict) into `total`."""
    get = (lambda k: usage.get(k)) if isinstance(usage, dict) else (lambda k: getattr(usage, k, None))
    for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        total[k] = total.get(k, 0) + _n(get(k))
    stu = get("server_tool_use")
    searches = stu.get("web_search_requests") if isinstance(stu, dict) else getattr(stu, "web_search_requests", None)
    total["web_searches"] = total.get("web_searches", 0) + _n(searches)


def format_usage(total: dict[str, int], model: str) -> str:
    inp, out = total.get("input_tokens", 0), total.get("output_tokens", 0)
    parts = [f"input={inp:,}", f"output={out:,}"]
    for k, label in (("cache_creation_input_tokens", "cache_write"), ("cache_read_input_tokens", "cache_read")):
        if total.get(k):
            parts.append(f"{label}={total[k]:,}")
    parts.append(f"web_searches={total.get('web_searches', 0)}")
    price = PRICES.get(model)
    if price:
        cost = (inp * price[0] + out * price[1]) / 1_000_000
        parts.append(f"est_token_cost=${cost:.4f} (excludes per-search fees and cache pricing)")
    else:
        parts.append("est_token_cost=n/a (model not in price table)")
    return "Usage: " + ", ".join(parts)
