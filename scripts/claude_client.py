"""Calls the Claude API with the web search tool restricted to churchofjesuschrist.org."""
from __future__ import annotations

import os

from usage import add_usage

DEFAULT_MODEL = "claude-sonnet-5-5"
# Current web search version with dynamic filtering (Claude 4.6+). Override via
# WEB_SEARCH_TOOL_TYPE (e.g. "web_search_20250305") for older models.
DEFAULT_SEARCH_TOOL = "web_search_20260318"
MAX_SEARCH_USES = 5
MAX_PAUSE_RESUMES = 5


class ApiError(Exception):
    """Transient/retryable failure (rate limit, overload, network, refusal)."""


class FatalApiError(Exception):
    """Non-retryable failure (bad key, no permission, bad request)."""


PROMPT = """\
Today's Book of Mormon reading is {chapter}.

Use web search (restricted to churchofjesuschrist.org) to find 5 to 8 of the most relevant \
items for this chapter. Include a mix of:
- General Conference talks
- Liahona or Ensign articles
- Come, Follow Me or other study material

Prefer items that directly discuss or quote the chapter's main themes or specific verses. \
Mix recent and older items. Only include items you actually found in search results, and \
copy each URL exactly as it appeared in those results. Never invent or guess a URL.

Do not quote talk text beyond a short phrase. why_relevant must be one sentence in your own \
words (maximum 30 words).

Respond with strict JSON only: no prose, no markdown fences. Schema:
{{"items": [{{"title": string, "speaker_or_author": string, \
"type": "talk" | "article" | "manual" | "other", "year": integer, \
"url": string, "why_relevant": string}}]}}
"""


def call_claude(chapter: str) -> tuple[str, list[dict], str, dict[str, int]]:
    """Return (final_text, content_blocks_as_dicts, model, usage_totals). Raises ApiError/FatalApiError."""
    import anthropic  # imported lazily so dry runs and tests need no SDK

    model = os.environ.get("CLAUDE_MODEL") or DEFAULT_MODEL
    tool_type = os.environ.get("WEB_SEARCH_TOOL_TYPE") or DEFAULT_SEARCH_TOOL
    effort = os.environ.get("CLAUDE_EFFORT") or "medium"
    tools = [{
        "type": tool_type,
        "name": "web_search",
        "allowed_domains": ["churchofjesuschrist.org"],
        "max_uses": MAX_SEARCH_USES,
    }]
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY; SDK retries 429/5xx itself
    messages: list = [{"role": "user", "content": PROMPT.format(chapter=chapter)}]
    all_blocks: list[dict] = []
    usage: dict[str, int] = {}
    try:
        for _ in range(MAX_PAUSE_RESUMES + 1):
            with client.messages.stream(
                model=model,
                max_tokens=16000,
                tools=tools,
                messages=messages,
                output_config={"effort": effort},
            ) as stream:
                resp = stream.get_final_message()
            all_blocks.extend(b.model_dump() for b in resp.content)
            add_usage(usage, resp.usage)
            if resp.stop_reason == "pause_turn":
                # Server-side loop hit its limit: send the response back unchanged to resume.
                messages.append({"role": "assistant", "content": resp.content})
                continue
            if resp.stop_reason == "refusal":
                raise ApiError("model declined the request (stop_reason=refusal)")
            if resp.stop_reason == "max_tokens":
                raise ApiError("response truncated (stop_reason=max_tokens)")
            text = "".join(b.text for b in resp.content if b.type == "text")
            return text, all_blocks, model, usage
        raise ApiError(f"turn still paused after {MAX_PAUSE_RESUMES} resumes")
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise FatalApiError(
            f"{type(e).__name__} (HTTP {e.status_code}): check the ANTHROPIC_API_KEY secret, "
            "that the key's organization has credits, and that web search is enabled in "
            "Console privacy/settings."
        ) from None
    except anthropic.BadRequestError as e:
        raise FatalApiError(f"BadRequestError (HTTP 400): {e.message}") from None
    except anthropic.NotFoundError as e:
        raise FatalApiError(f"NotFoundError (HTTP 404): model {model!r} may be wrong: {e.message}") from None
    except anthropic.RateLimitError as e:
        raise ApiError(f"RateLimitError (HTTP 429) after SDK retries: {e.message}") from None
    except anthropic.APIConnectionError as e:
        raise ApiError(f"{type(e).__name__}: network problem reaching the API") from None
    except anthropic.APIStatusError as e:
        raise ApiError(f"{type(e).__name__} (HTTP {e.status_code}): {e.message}") from None
