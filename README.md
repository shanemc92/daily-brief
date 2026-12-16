# daily-brief

[![build](https://github.com/shanemc92/daily-brief/actions/workflows/docker.yml/badge.svg)](https://github.com/shanemc92/daily-brief/actions)

RSS feeds in, a newspaper-style HTML page out, a link to it on your phone via ntfy. A small local model (Ollama) decides what is worth your time. Nothing leaves your network except the feed fetches and your own ntfy post.

![A sample edition: masthead, a watchlist banner, two lead stories with the other outlets that covered them, ranked stories in columns and tips of the day](docs/screenshot.png)

<sub>A sample edition built from made-up stories by `docs/sample_report.py`, using the real report renderer. Each run writes one self-contained HTML file like this.</sub>

## Quick start

Your feeds and interests live **outside** the image, in a folder you mount. The image contains no feeds and no topics, so it works for any RSS feeds.

```bash
git clone https://github.com/shanemc92/daily-brief && cd daily-brief
cp -r examples/general config        # or examples/security, then edit the three files
cp .env.example .env                 # set REPORTS_DIR, TZ, SCHEDULE, optional ntfy
mkdir -p data ollama reports && sudo chown 1000:1000 data reports
docker compose up -d
docker exec daily-brief python /app/digest.py --now    # run once now (first run downloads the model)
```

Image: `ghcr.io/shanemc92/daily-brief:latest` (amd64 and arm64). To build locally instead: `docker compose up -d --build`.

Dockge: create a stack, paste `compose.yaml` and `.env`, and put your config folder anywhere on the host, pointing `CONFIG_DIR` at it. Absolute host paths work.

## Your config folder

| File | Purpose |
|---|---|
| `feeds.txt` | One feed URL per line, `#` comments |
| `interests.md` | `## Heading` sections tell the model what you want. `## Ignore` lists headline keywords to drop. `## Priority` lists keywords (product names, malware families) that lift a story in the ranking |
| `highlights.txt` | Optional watchlist, `URL \| Label`, for podcasts and the like. Every new item is listed at the top, one per line, bypassing the model and the story cap. The URL must be a feed, not a web page |

Starting points are in `examples/` (`general` and `security`). All three files are re-read on every run. The `.gitignore` excludes `config/`, `data/`, `reports/` and `.env`, so your own settings never get committed.

## Settings (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `REPORTS_DIR` | `./reports` | Host folder for output, bind-mounted. Point it at your static web server folder |
| `PUID` / `PGID` | `1000` | User the container runs as. Must be able to write `REPORTS_DIR` and `./data` |
| `SCHEDULE` | `08:00` | 24h `HH:MM` list in `TZ`, e.g. `08:00,17:00`. Always set under compose (empty falls back to `08:00`). For a one-off run use `docker exec daily-brief python /app/digest.py --now` |
| `TZ` | `UTC` | Schedule, filenames and report times |
| `REPORT_BASE_URL` | empty | Public URL that maps to `REPORTS_DIR`. ntfy opens `<base>/YYYY/MM/<file>` |
| `NTFY_URL` / `NTFY_TOPIC` / `NTFY_TOKEN` | empty | ntfy server, topic, optional bearer token. Empty URL disables notifications |
| `MODEL` | `qwen2.5:3b` | Any Ollama model that supports structured output |
| `WINDOW_HOURS` | `24` | Ignore items older than this. Raise it (48) if you might miss a run |
| `MAX_STORIES` | `30` | Most stories per edition, best-ranked first |
| `SECTION_SHARE` | empty | Percent of `MAX_STORIES` per section, e.g. `Security News:40,Vulnerabilities:30,Tech News:20`. See below |
| `PRIORITY_BOOST` | `2` | Rank bonus for stories that mention a keyword from `## Priority` in `interests.md` |
| `COMIC_FEED` | empty | Feed whose newest picture entry is embedded at the bottom, e.g. `https://xkcd.com/atom.xml` |
| `MIN_SCORE` | `2` | Model score 1-5, items below are hidden |
| `PAPER_NAME` | `The Daily Brief` | Masthead |
| `DEDUPE_THRESHOLD` | `0.35` | Story similarity needed to merge two items (0-1). Lower merges more |
| `COVERAGE_BOOST` | `0.5` | Rank bonus per extra outlet on the same story (max 3 extra). `0` disables |
| `REPEAT_MARGIN` | `0.10` | Extra similarity needed to match a story already published in an earlier edition |
| `MAX_TIPS` | `2` | Most items in "Tips of the day", see below |
| `HIGHLIGHT_DAYS` | `7` | Ignore watchlist items older than this |
| `S3_BUCKET` | empty | Also upload each report to this S3 bucket, always to one object (see below). Empty = off |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | empty | Credentials for the bucket. Keep them in `.env` |
| `S3_REGION` / `S3_ENDPOINT` | `us-east-1` / empty | Region. Set the endpoint for non-AWS storage (MinIO, Cloudflare R2, Backblaze B2) |
| `S3_KEY` | `index.html` | Object the report is written to, overwritten by every edition |
| `S3_PUBLIC_URL` | empty | Where that object is served. Used as the ntfy link when `REPORT_BASE_URL` is empty |
| `HC_URL` | empty | Optional healthchecks ping per run (`/start`, success, `/fail`) |
| `RUN_ON_START` | `0` | `1` = also run once when the container starts |

## Publishing to S3

Set `S3_BUCKET`, `S3_ACCESS_KEY` and `S3_SECRET_KEY` (plus `S3_ENDPOINT` for anything that is not AWS) and every edition is also uploaded to `s3://<bucket>/<S3_KEY>`, replacing the previous one. Point a DNS name or CDN at that object and you have one fixed address that always shows the latest brief. The local archive in `REPORTS_DIR` is still written.

- Upload happens after the report is safely on disk. If the bucket is unreachable it retries three times, sends a ntfy warning and carries on, so a storage problem never costs you a story. The next edition uploads normally.
- Create a key that can only `s3:PutObject` that one object. Nothing else is needed.
- The page is private data (it shows what you follow). Serve it through something with access control, or accept that anyone with the address can read it. A private bucket behind CloudFront with an origin access control, or behind your own reverse proxy with authentication, both work.
- It is a plain signed `PUT` (no extra Python packages). AWS uses virtual-hosted URLs, a custom endpoint uses path style (`S3_PATH_STYLE=0` switches that to virtual-hosted).

## Resource limits

Ollama is capped at `OLLAMA_CPUS` (default 2) and `OLLAMA_MEM` (default 4g, no swap), runs at low CPU priority, handles one request at a time, and unloads the model 1 minute after a run. The digest container is capped at 0.5 CPU and 512 MB. Keep `NUM_THREAD` equal to `OLLAMA_CPUS`. Fewer cores means a slower run, not a failed one. For a smaller footprint, set `MODEL=qwen2.5:1.5b`.

## Tune it

- `interests.md`: each `## Heading` is a newspaper section, the text under it tells the model what belongs there. `## Ignore` is a bullet list of headline keywords dropped without asking the model.
- All config files are re-read on every run, so edits apply to the next edition with no restart.
- To re-judge today's items after editing interests: `docker exec daily-brief python /app/digest.py --redo`

## Duplicate stories

- Items are grouped into stories before the model sees them. Two items join the same story if they share a CVE id, or if their headline and summary text are similar enough (TF-IDF cosine, title words count double). Roundups listing more than 3 CVEs never merge by CVE.
- The model judges one headline per story, so duplicates also cut your run time.
- Each story shows the headline and summary from the item with the fullest summary, an "N sources" count, and a footer, "Also reported by", linking the other outlets. Hover a footer link to see that outlet's own headline.
- Each story is also tagged news, analysis, how-to or promo. How-to pieces lose 2 rank points and vendor sales pieces lose 4, so they sink to the bottom or fall off the `MAX_STORIES` cut.
- Ranking is the model score (1-5) plus `COVERAGE_BOOST` for each extra outlet, so a score-3 story covered by four outlets outranks a lone score-4.
- A new article about a story already shown in an earlier edition is skipped, not shown again. It needs `REPEAT_MARGIN` more similarity than a normal merge, because a wrong match here hides a story.
- Every merge is logged with its similarity, e.g. `merged 3: Fortinet warns... <- CISA (1.0), The Register (0.37)`. Use that to tune `DEDUPE_THRESHOLD`.
- Limit: this is lexical matching. Paraphrased headlines with no shared CVE or product name can slip through as duplicates, and two different stories about the same product can occasionally merge. Lower the threshold to merge more, raise it to merge less. If that is not enough, the next step is a small local embedding model.

## How it behaves

- Each run is an edition. Output: `REPORTS_DIR/YYYY/MM/brief-YYYY-MM-DD-HHMM.html`. Nothing is overwritten.
- An edition contains only items not seen in an earlier edition, so the evening paper does not repeat the morning one.
- If nothing new matches your interests, no file is written and no notification is sent.
- If a run fails (Ollama down, every feed dead, reports folder not writable), you get a high-priority ntfy message. The scheduler keeps going.
- A run is all or nothing. Everything it records is committed only after the report file is written, so a run that fails, or that is stopped by `docker stop` or a reboot, leaves no trace and its items are picked up by the next edition. Nothing is ever marked as seen without being shown.
- A failed model call is not saved, so that item is retried next edition. Rows older than 30 days are pruned.
- Only one run happens at a time. A manual `--now` while a scheduled run is going exits with "another run is already in progress".
- Feeds are downloaded in parallel (8 at a time), so a few slow servers no longer hold up the whole run.

## Security notes

- Feed text is untrusted. It is HTML-escaped, links are http/https only, and the page has a CSP that blocks all scripts and external loads.
- A hostile headline can still sway the model into ranking it higher. The worst outcome is a bad story in your report, not code execution.
- The digest container is read-only, non-root, all capabilities dropped. Ollama publishes no port. The ntfy token lives in `.env`, never in `compose.yaml`.
- Feed downloads are capped at 5 MB after decompression, 45 seconds and 5 redirects, so a hostile or broken server cannot exhaust memory or hang a run.
- Logs and failure notifications show a feed's host and path only. The query string (where private feeds keep their token) and any `user:password@` are never printed.
- Python dependencies are pinned with hashes (`requirements.txt`, generated from `requirements.in`), and the image rebuilds weekly to pick up base-image patches.
- Headlines are defanged before they go into the model prompt and the model's output is capped, so a crafted headline cannot close the prompt's `<item>` block or make the model ramble.
- S3 credentials live in `.env` only. Give them write access to a single object. Reports are uploaded with no ACL, so the bucket policy alone decides who can read them.
- Reports are plain static files. If your web server is public, anyone who guesses the URL can read them, and they reveal what you follow. Put them behind auth or a private path.
- CPU only: expect a few seconds per item with a 3B model. Uncomment the GPU block in `compose.yaml` if you have one.

## Tips of the day

A story only becomes a tip when the model calls it a tip (a practical tip, a new feature explained, or configuration or hardening advice you can apply today, not news or a hobby project) **and** its headline or summary reads like one (how to, harden, configure, enable, best practice, now available...). The best `MAX_TIPS` (default 2) go in a "Tips of the day" section at the bottom. If nothing qualifies there is no tips section, rather than filling it with news. Tip-heavy feeds such as vendor admin blogs and the SANS ISC diary give it more to choose from.

## Balancing sections

Ranking is by score across all sections, so a busy section such as security can fill the whole edition. `SECTION_SHARE` gives each section a percentage of the `MAX_STORIES` slots. With 30 stories, `Security News:40,Vulnerabilities:30,Tech News:20` means 12, 9 and 6 slots, and the remaining 3 go to the best of every other section. A section that cannot fill its slots hands them to the best stories left over, so you never get an empty slot. Names are the `## Headings` in your `interests.md` (case does not matter).

## Exploited remote code execution

When a story reports an RCE-type flaw (remote code execution, command injection, web shell) that is being exploited (in the wild, zero-day, KEV, actively), and says "unauthenticated" or the model agrees that it needs no login, it is marked **Exploited RCE**, always makes the cut, always goes first, bypasses the minimum score, and the ntfy message goes out at high priority with a rotating-light tag. If there are several, they take the top slots in rank order. The wording check is deliberately strict: a vague "exploited flaw" or an unexploited RCE advisory is not promoted by the model alone.

## Priority keywords

Put product names, malware families and the like under `## Priority` in `interests.md`, one per bullet. A story that mentions one as a whole word or phrase gets `PRIORITY_BOOST` (default +2) added to its rank, so your edge devices (FortiGate, Palo Alto, Cisco ASA, NetScaler...) float up without being forced past everything else.

## Comic

Set `COMIC_FEED` (for example `https://xkcd.com/atom.xml`) and each report ends with the newest entry of that feed that has a picture. The picture is downloaded by the container and embedded in the report, so opening it makes no request to the comic's site. Only pictures hosted by the same site as the feed are fetched (max 2 MB, PNG/JPEG/GIF), store promotions are skipped, and a failure just leaves the comic out.

## Rebuilding a past day

```
docker exec daily-brief python /app/digest.py --date 2026-12-14
```

Builds a report from what the feeds still hold for that local day (most feeds only keep their newest few dozen entries, so only the last few days work). Everything is judged from scratch in a throwaway database: nothing is marked as seen, so the normal editions are unaffected, and there is no upload or notification. The file is saved as `brief-2026-12-14-backfill.html` next to the other reports. It uses your current interests, so it is also a way to preview a tuning change on real stories.

## Notes

- CVE ids are used as a merge hint when present. For non-security feeds they never appear, so nothing changes.
- The image is built and tested by GitHub Actions on every push and pull request, and published on pushes to `main` (`:latest`, `:sha-<commit>`) and on `v1.2.3` tags (`:1.2.3`, `:1.2`, `:1`). It is also rebuilt weekly. After the first publish, set the package to public in the repo's Packages settings if you want anonymous pulls.
- Updating from an older checkout: `docker compose pull && docker compose up -d`. The container names changed to `daily-brief` and `daily-brief-ollama`, which compose handles by replacing them. Your data, reports and downloaded model are bind-mounted and untouched.

## Development

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v    # unit tests, no network or Ollama needed
python tests/ci_smoke.py                   # end to end against a stub Ollama and a local feed
python tests/ci_smoke.py --image daily-brief   # the same against a built image, as compose runs it
python docs/sample_report.py sample.html   # regenerate the sample report behind docs/screenshot.png
```

To change a dependency, edit `requirements.in` and run `pip-compile --generate-hashes --strip-extras -o requirements.txt requirements.in`.

## Licence

MIT
