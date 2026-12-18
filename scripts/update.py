#!/usr/bin/env python3
"""Daily job: pick today's chapter, ask Claude for study links, validate, write JSON.

Usage:
  python scripts/update.py                  # real run (needs ANTHROPIC_API_KEY)
  python scripts/update.py --dry-run        # use scripts/fixtures/sample_response.json
  python scripts/update.py --chapter "Alma 32"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chapters import chapter_for_date, parse_chapter, today_in_tz  # noqa: E402
from usage import format_usage  # noqa: E402
from validate import collect_search_urls, extract_json, search_error_codes, validate_items  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "sample_response.json"
MIN_ITEMS = 3
MAX_ATTEMPTS = 2  # first try + one retry


def redact(msg: str) -> str:
    """Defense in depth: workflow logs of a public repo are public. Never print the key."""
    msg = re.sub(r"sk-ant-[A-Za-z0-9_\-]+", "[REDACTED]", msg)
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    return msg.replace(key, "[REDACTED]") if len(key) >= 8 else msg


def log(msg: str) -> None:
    print(redact(msg), flush=True)


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def rebuild_index(data_dir: Path) -> None:
    entries = []
    for f in sorted((data_dir / "archive").glob("*.json"), reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            entries.append({"date": f.stem, "chapter": d.get("chapter", "")})
        except (OSError, json.JSONDecodeError):
            log(f"WARN: skipping unreadable archive file {f.name}")
    write_json(data_dir / "index.json", {"dates": entries})


def fetch(chapter: str, dry_run: bool) -> tuple[str, list[dict], str, dict]:
    if dry_run:
        fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
        text = "".join(b.get("text", "") for b in fx["content"] if b.get("type") == "text")
        return text, fx["content"], "fixture", {}
    from claude_client import call_claude
    return call_claude(chapter)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="use the local fixture instead of calling the API")
    ap.add_argument("--chapter", default=os.environ.get("CHAPTER_OVERRIDE", ""),
                    help='override the date logic, e.g. "Alma 32"')
    ap.add_argument("--date", help="override today's date (YYYY-MM-DD); for testing")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--out-dir", default=str(ROOT / "site" / "data"))
    args = ap.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    tz = cfg["timezone"]
    today = date.fromisoformat(args.date) if args.date else today_in_tz(tz)
    if args.chapter.strip():
        chapter = parse_chapter(args.chapter)
        log(f"Chapter override: {chapter}")
    else:
        chapter = chapter_for_date(today, date.fromisoformat(cfg["anchor_date"]),
                                   parse_chapter(cfg["anchor_chapter"]))
    log(f"Date ({tz}): {today}  Chapter: {chapter}")

    from claude_client import ApiError, FatalApiError

    items: list[dict] = []
    model = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        log(f"Attempt {attempt}/{MAX_ATTEMPTS}{' (dry run)' if args.dry_run else ''}")
        try:
            text, blocks, model, usage = fetch(str(chapter), args.dry_run)
        except FatalApiError as e:
            log(f"ERROR: {e}")
            return 1
        except ApiError as e:
            log(f"WARN: API call failed: {e}")
            continue
        if usage:
            log(format_usage(usage, model))
        for code in search_error_codes(blocks):
            log(f"WARN: web search tool returned error code: {code}")
        urls = collect_search_urls(blocks)
        log(f"Search returned {len(urls)} churchofjesuschrist.org URL(s)")
        try:
            items, dropped = validate_items(extract_json(text), urls)
        except ValueError as e:
            log(f"WARN: could not use model output: {e}")
            items = []
            continue
        for d in dropped:
            log(f"  dropped {d}")
        log(f"Valid items: {len(items)} (need {MIN_ITEMS})")
        if len(items) >= MIN_ITEMS:
            break
    else:
        log(f"ERROR: fewer than {MIN_ITEMS} valid items after {MAX_ATTEMPTS} attempts; "
            "leaving existing today.json untouched.")
        return 1

    data = {
        "date": today.isoformat(),
        "timezone": tz,
        "chapter": str(chapter),
        "chapter_url": chapter.url,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "dry_run": args.dry_run,
        "items": items,
    }
    out = Path(args.out_dir)
    write_json(out / "archive" / f"{today.isoformat()}.json", data)
    write_json(out / "today.json", data)
    rebuild_index(out)
    log(f"Wrote {out / 'today.json'} and archive/{today.isoformat()}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
