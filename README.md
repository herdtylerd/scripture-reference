# Daily Book of Mormon Study Links

> **Taken down.** The schedule and the Pages deploy job were removed from the workflow, the generated data was deleted, and the site was unpublished. The code is kept for reference. Re-enabling needs the cron trigger, the deploy job and the `ANTHROPIC_API_KEY` secret restored (see git history).

A small static site (GitHub Pages) that shows talks and articles from churchofjesuschrist.org related to a daily Book of Mormon chapter. A scheduled GitHub Action does the AI work once a day; the page only displays the result.

Unofficial personal study tool. Not affiliated with or endorsed by The Church of Jesus Christ of Latter-day Saints. The app links out and does not republish content.

## How it works

1. `scripts/update.py` computes today's chapter (in the configured timezone) from `config.json`.
2. It calls the Claude API with the web search tool restricted to `churchofjesuschrist.org` (max 4 searches).
3. It validates the result: every URL must be https on churchofjesuschrist.org **and** appear in the search results the API returned. Anything else is dropped. At least 3 valid items are required; otherwise it retries once, then exits non-zero and leaves the previous `today.json` untouched.
4. It writes `site/data/today.json`, `site/data/archive/YYYY-MM-DD.json` and `site/data/index.json`.
5. The workflow commits changed data files, then deploys `site/` with `actions/upload-pages-artifact` and `actions/deploy-pages`.

The API key lives only in the Actions secret. It is never in the repo or the browser.

## Setup

1. **Create an API key.** Sign in at https://console.anthropic.com, add credits under Billing, then create a key under API Keys.
2. **Add the secret.** In your GitHub repo: Settings > Secrets and variables > Actions > **Secrets** tab > New repository secret. Name: `ANTHROPIC_API_KEY`. Value: the key. It must be a *secret*, never a *variable*: variables are stored and shown in plain text and are not masked in logs. If a key was ever saved as a variable, delete the variable and rotate the key in the Console.
3. **Enable Pages.** Settings > Pages > Build and deployment > Source: **GitHub Actions**.
4. **Set your anchor** in `config.json` (see below) and commit it.
5. **Run it once manually.** Actions tab > "Daily update and deploy" > Run workflow. Optionally enter a chapter such as `Alma 32` to override the date logic. When it finishes, the page URL appears on the deploy job.
6. After that it runs daily on its own. If you change files under `site/`, run the workflow manually to redeploy (pushes do not trigger it, to avoid paying for an API call on every commit).

Notes:

- The **web search tool may need to be enabled** for your organization in the Claude Console (organization settings / privacy). If calls fail with a permission error, check there.
- **API usage is billed separately** from any Claude subscription (Pro/Max). It is pay-as-you-go against your Console credits. One run is a handful of searches plus a few thousand tokens, typically a few cents.

## Security

- The key exists only as an Actions secret, passed to a single workflow step. It is never written to a file, committed, or deployed. Only `site/` is published.
- Logs of a public repo are public. The script redacts anything key-shaped from its output.
- Jobs run with least privilege: `build` has `contents: write`; `deploy` has `pages: write` and `id-token: write`. The `GITHUB_TOKEN` is kept off disk until the push step.
- No `pull_request` trigger, so forks cannot reach the secret. Only people with write access can run the workflow manually.
- The page uses textContent only, accepts only https links, and ships a strict Content-Security-Policy.
- In the Console, set a monthly spend limit for the key's workspace so a leaked key or runaway job is capped.
- Actions are pinned to full commit SHAs (version in a trailing comment). Dependabot (`.github/dependabot.yml`) opens weekly PRs to update them; review each before merging.

## Configuration

`config.json`:

| Key | Meaning |
|---|---|
| `anchor_date` | A date (`YYYY-MM-DD`) whose chapter you know. Placeholder: `2026-01-01`. |
| `anchor_chapter` | The chapter read on `anchor_date`, e.g. `"Alma 32"`. Placeholder: `"1 Nephi 1"`. |
| `timezone` | IANA zone used to decide what "today" is. Default `America/Denver`. |

The chapter for a date is the anchor chapter advanced by the number of days since `anchor_date`, in order through all 239 chapters, wrapping from Moroni 10 to 1 Nephi 1. Dates before the anchor count backwards.

To change it, edit `config.json`. Example: if you read Alma 32 on 2026-03-15, set `"anchor_date": "2026-03-15"` and `"anchor_chapter": "Alma 32"`.

### Changing the model

The default is `claude-sonnet-5-5`, set as `DEFAULT_MODEL` in `scripts/claude_client.py`. To override without editing code, add repository **variables** (Settings > Secrets and variables > Actions > Variables): `CLAUDE_MODEL` (e.g. `claude-haiku-5-5`) and `CLAUDE_EFFORT` (`low`, `medium` or `high`; default `medium`). Manual runs also accept one-off `model` and `effort` inputs, which take priority over the variables. Other optional env vars: `WEB_SEARCH_TOOL_TYPE` (default `web_search_20260318`; use `web_search_20250305` for older models).

## Local development

Python 3.12+. The tests and dry run use only the standard library; the real run needs `pip install -r requirements.txt`.

```bash
python -m unittest discover -s tests          # unit tests
python scripts/update.py --dry-run            # uses scripts/fixtures/sample_response.json, no API call
python scripts/update.py --chapter "Alma 32"  # real call (needs ANTHROPIC_API_KEY)
python -m http.server -d site 8000            # view at http://localhost:8000
```

A dry run writes sample data into `site/data/` (marked `"dry_run": true`, and the page shows a notice). Delete those files before committing, or let the next real run overwrite them. Use `--out-dir` to write elsewhere.

## Layout

```
config.json                 anchor settings
scripts/chapters.py         chapter sequence and date math
scripts/validate.py         URL and model-output validation
scripts/claude_client.py    Claude API call (web search tool)
scripts/update.py           entry point (--dry-run, --chapter, --date, --out-dir)
scripts/fixtures/           offline fixture for --dry-run
site/                       static page (HTML/CSS/JS, no build step)
tests/                      unit tests
.github/workflows/daily.yml schedule + deploy
```

## Notes and limits

- The schedule is `23 7 * * *` UTC: 12:23 AM MST or 1:23 AM MDT, always just after local midnight. It is set early on purpose because GitHub can start scheduled runs several hours late.
- Each API attempt logs a `Usage:` line (tokens, web searches, estimated token cost) in the workflow log. Prices live in `scripts/usage.py`; the Console Usage page is the source of truth.
- The page shows a notice when `today.json` is missing or more than 2 days old.
- Scheduled workflows are disabled by GitHub after 60 days without repo activity; the daily data commit counts as activity.
- Web search results are not guaranteed to surface the very best items; validation guarantees only that links are real search results on the official site, not that each item is a perfect fit.
