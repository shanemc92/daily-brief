# daily-brief

[![build](https://github.com/shanemc92/daily-brief/actions/workflows/docker.yml/badge.svg)](https://github.com/shanemc92/daily-brief/actions)

RSS feeds in, a newspaper-style HTML page out, a link to it on your phone via ntfy. A small local model (Ollama) decides what is worth your time. Nothing leaves your network except the feed fetches and your own ntfy post.

![A sample edition: masthead, a Patch Tuesday banner, a watchlist banner, two lead stories with EPSS chips and the other outlets that covered them, the rest grouped under a heading per section, tips of the day and the Entertainment section](docs/screenshot.png)

<sub>A sample edition built from made-up stories by `docs/sample_report.py`, using the real report renderer. Each run writes one self-contained HTML file like this.</sub>

## Quick start

Your feeds and interests live **outside** the image, in a folder you mount. The image contains no feeds and no topics, so it works for any RSS feeds.

```bash
git clone https://github.com/shanemc92/daily-brief && cd daily-brief
cp -r examples/general config        # or examples/security, then edit the three files
cp .env.example .env                 # every setting, explained and commented out with its default. Set REPORTS_DIR, TZ, optional ntfy
mkdir -p data ollama reports && sudo chown 1000:1000 data reports
docker compose up -d
docker exec daily-brief python /app/digest.py --now    # run once now (first run downloads the model)
```

Image: `ghcr.io/shanemc92/daily-brief:latest` (amd64 and arm64). To build locally instead: `docker compose up -d --build`.

Dockge: create a stack, paste `compose.yaml` and `.env`, and put your config folder anywhere on the host, pointing `CONFIG_DIR` at it. Absolute host paths work. The compose file passes `.env` into the app with `env_file`, which needs Docker Compose 2.24 or newer (Dockge has it).

## Your config folder

| File | Purpose |
|---|---|
| `feeds.txt` | One feed URL per line, `#` comments |
| `interests.md` | `## Heading` sections tell the model what you want. `## Ignore` lists headline keywords to drop. `## Priority` lists keywords (product names, malware families) that lift a story in the ranking |
| `highlights.txt` | Optional watchlist, `URL \| Label`, for podcasts and the like. Every new item is listed at the top, one per line, bypassing the model and the story cap. The URL must be a feed, not a web page |

Starting points are in `examples/` (`general` and `security`). All three files are re-read on every run. The `.gitignore` excludes `config/`, `data/`, `reports/` and `.env`, so your own settings never get committed.

## Settings

Everything is set in one file, `.env` (in Dockge, the stack's `.env` tab). `.env.example` lists every option, grouped, with an explanation beside each, commented out with its built-in default, so an uncommented line is a change you made on purpose. The compose file hands the whole `.env` to the app, so there is nothing to copy into the compose file, and no default is written down in two places: the code holds the defaults, the table below documents them. A blank value counts as not set. Changes need a redeploy (`docker compose up -d`, no rebuild).

An older compose file with a long `environment:` list keeps working, because a value in `environment:` still wins over `.env`. To tidy it, move those values into `.env` and use the new `compose.yaml`, which needs Docker Compose 2.24 or newer (Dockge has it).

At start-up the log warns when a number is out of range (it is clamped) and when a minimum is set above its maximum (it is lowered to the maximum). A value that is not a number stops the start with a plain message.

**Minimums and maximums**

| Maximum | Minimum | What the minimum does |
|---|---|---|
| `MAX_STORIES` (30) | `MIN_STORIES` (0) | Short of it, the best on-topic stories that scored just under `MIN_SCORE` are brought in |
| `MAX_TIPS` (2) | `MIN_TIPS` (0) | Short of it, looser how-to items the model marked as tips fill in |
| `SECTION_SHARE` (percent) | `SECTION_MIN` (count) | Reserves slots and gives a short section a second look at its hinted feeds |
| `MAX_PER_FEED` (25), `MAX_ITEMS` (400) | none | These only cap work; a minimum would not mean anything |

| Variable | Default | Meaning |
|---|---|---|
| `REPORTS_DIR` | `./reports` | Host folder for output, bind-mounted. Point it at your static web server folder |
| `PUID` / `PGID` | `1000` | User the container runs as. Must be able to write `REPORTS_DIR` and `./data` |
| `SCHEDULE` | `08:00` | 24h `HH:MM` list in `TZ`, e.g. `08:00,17:00`. Always set under compose (empty falls back to `08:00`). For a one-off run use `docker exec daily-brief python /app/digest.py --now` |
| `TZ` | `UTC` | Schedule, filenames and report times |
| `REPORT_BASE_URL` | empty | Public URL that maps to `REPORTS_DIR`. The ntfy "View report" button opens `<base>/YYYY/MM/<file>` (the tap target when `S3_PUBLIC_URL` is empty) |
| `NTFY_URL` / `NTFY_TOPIC` / `NTFY_TOKEN` | empty | ntfy server, topic, optional bearer token. Empty URL disables notifications |
| `USER_AGENT` | `daily-brief/1.1 (+https://github.com/shanemc92/daily-brief)` | What every download calls itself. Keep a contact URL in it: some hosts stall an unidentified client until it times out. See "Feed problems" |
| `FEED_ALERTS` | `1` | ntfy message when a feed starts failing and when it is back. `0` = off. See "Feed problems" |
| `FEED_ALERT_AFTER` | `1` | Runs in a row a feed must fail before the first alert. Raise to `2` to ignore one-off blips |
| `FLASH_FEED` | empty | One feed checked between editions: every new item in it is pushed to ntfy at once. See "Flash alerts" |
| `FLASH_EVERY` | `60` | Minutes between flash checks (10 or more) |
| `EPSS` | `1` | Exploit-likelihood chip beside each CVE, from FIRST's public EPSS service. `0` = off. See "EPSS chips" |
| `PATCH_TUESDAY` | `1` | A banner around Microsoft's monthly security release. `0` = off |
| `MODEL` | `qwen2.5:3b` | Any Ollama model that supports structured output |
| `WINDOW_HOURS` | `24` | Ignore items older than this. Raise it (48) if you might miss a run |
| `MAX_STORIES` | `30` | Most stories per edition, best-ranked first |
| `MIN_STORIES` | `0` | Fewest stories. Short of it, the best items that scored under `MIN_SCORE` fill in. `0` = no minimum |
| `GROUP_SECTIONS` | `1` | After the two lead stories, one block per section (in the order of `interests.md`) instead of one ranked grid. `0` = the flat grid |
| `CVE_SPLIT` | empty | `Vulnerabilities|Security News`: a hard rule that only stories mentioning a CVE (a number, or the word CVE/CVEs) are in the first section and the rest of the security stories are in the second. See "Grouping by section" |
| `SECTION_MIN` | empty | At least this many stories from a section when the day has any, e.g. `Tech News:4`. See "Balancing sections" |
| `SECTION_SHARE` | empty | Percent of `MAX_STORIES` per section, e.g. `Security News:40,Vulnerabilities:30,Tech News:20`. See below |
| `PRIORITY_BOOST` | `2` | Rank bonus for stories that mention a keyword from `## Priority` in `interests.md` |
| `LIGHT_RELIEF` | `1` | A joke, then a brainteaser or a fact (they alternate by day), at the bottom. `0` = off. See "Entertainment" |
| `JOKE_URL` | empty | Scrape the joke from this page instead of using the built-in list. `YYYY-MM-DD` in it stands for the date, e.g. `https://jokesoftheday.com/joke-of-the-day/YYYY-MM-DD` |
| `PUZZLE_URL` | empty | Optional: scrape the brainteaser from this page instead of the bundled list (it replaces the brainteaser on brainteaser days only), e.g. `https://dailybrainchallenge.org/daily-puzzle` |
| `WORD_URL` | empty | Add a word of the day from this page, e.g. `https://www.dictionary.com/word-of-the-day` |
| `COMIC_FEED` | empty | Feed whose newest picture entry is embedded at the bottom, e.g. `https://xkcd.com/atom.xml` |
| `COMIC_RANDOM` | `1` | No new strip today: show a random older one (the same all day, marked "From the archive") instead of repeating the newest. xkcd draws from its whole archive through its own JSON interface, any other comic from the feed's other entries. `0` = repeat the newest |
| `MIN_SCORE` | `2` | Model score 1-5, items below are hidden |
| `PAPER_NAME` | `The Daily Brief` | Masthead |
| `DEDUPE_THRESHOLD` | `0.35` | Story similarity needed to merge two items (0-1). Lower merges more |
| `COVERAGE_BOOST` | `0.5` | Rank bonus per extra outlet on the same story (max 3 extra). `0` disables |
| `REPEAT_MARGIN` | `0.10` | Extra similarity needed to match a story already published in an earlier edition |
| `MAX_TIPS` | `2` | Most items in "Tips of the day", see below |
| `MIN_TIPS` | `0` | Fewest tips. Short of it, looser how-to items fill in. `0` = no minimum |
| `HIGHLIGHT_DAYS` | `7` | Ignore watchlist items older than this |
| `S3_BUCKET` | empty | Also upload each report to this S3 bucket, always to one object (see below). Empty = off |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | empty | Credentials for the bucket. Keep them in `.env` |
| `S3_REGION` / `S3_ENDPOINT` | `us-east-1` / empty | Region. Set the endpoint for non-AWS storage (MinIO, Cloudflare R2, Backblaze B2) |
| `S3_KEY` | `index.html` | Object the report is written to, overwritten by every edition |
| `S3_PUBLIC_URL` | empty | Where that object is served. Tapping the ntfy notification opens it |
| `HC_URL` | empty | Optional healthchecks ping per run (`/start`, success, `/fail`) |
| `RUN_ON_START` | `0` | `1` = also run once when the container starts |

## Publishing to S3

Set `S3_BUCKET`, `S3_ACCESS_KEY` and `S3_SECRET_KEY` (plus `S3_ENDPOINT` for anything that is not AWS) and every edition is also uploaded to `s3://<bucket>/<S3_KEY>`, replacing the previous one. Point a DNS name or CDN at that object and you have one fixed address that always shows the latest brief. The local archive in `REPORTS_DIR` is still written.

- Upload happens after the report is safely on disk. If the bucket is unreachable it retries three times, sends a ntfy warning and carries on, so a storage problem never costs you a story. The next edition uploads normally.
- Create a key that can only `s3:PutObject` that one object. Nothing else is needed.
- The page is private data (it shows what you follow). Serve it through something with access control, or accept that anyone with the address can read it. A private bucket behind CloudFront with an origin access control, or behind your own reverse proxy with authentication, both work.
- It is a plain signed `PUT` (no extra Python packages). AWS uses virtual-hosted URLs, a custom endpoint uses path style (`S3_PATH_STYLE=0` switches that to virtual-hosted).

## Feed problems

A feed that cannot be read (HTTP error, timeout, too large, or a page that is not a feed) never stops a run, but the tool now tells you. It covers `feeds.txt`, the watchlist in `highlights.txt` and the `COMIC_FEED`. After the run you get one ntfy message listing the feeds that started failing, with the reason (`HTTPError 403`, `feed took longer than 45s`, `empty or unparsable`). A feed that stays broken is not repeated on every run; when it works again you get one low-priority "working again" message.

- Feeds are named by host and path only. A token in the query string or user info (`?token=...`, `user:pass@`) never reaches the notification, the log, or the database, which keeps only a hash of the URL.
- The alert is sent even when a run finds no new stories and writes no report.
- `FEED_ALERT_AFTER=2` waits for two failed runs in a row, so a single timeout stays quiet. Nothing is sent for a past-day rebuild with `--date`.
- `FEED_ALERTS=0` turns the messages off. They need `NTFY_URL` and `NTFY_TOPIC`, like every notification.
- If every feed fails (for example the network is down) the run itself fails and you get the "run failed" message instead.

How downloads behave, so fewer feeds fail in the first place:

- Every request names itself (`USER_AGENT`, with a contact URL) and says it wants a feed (`Accept: application/rss+xml, application/atom+xml, ...`). Some hosts, Sophos for one, stall a nameless client until it times out. Such a timeout is reported with a hint to check `USER_AGENT`.
- A busy server (HTTP 429, 500, 502, 503, 504) or a dropped connection gets one retry after a short pause, or the server's `Retry-After` (at most 10 seconds). A 403 or 404, a certificate error or a read timeout is not retried. The whole download, retry included, still has to finish inside 45 seconds.
- At most two downloads run against one host at a time, so ten feeds on one site do not arrive as a burst.

## Flash alerts

The editions run at fixed times, so something nasty published at 09:00 waits for the evening paper. `FLASH_FEED` names ONE feed to watch in between:

```
FLASH_FEED=https://www.ncsc.gov.ie/news/alerts.rss
```

The scheduler checks it every `FLASH_EVERY` minutes (default 60). Each item it has not seen before is pushed to ntfy straight away, with a tap-through link to the item. It costs one small download per check and no model run.

- It is urgent (ntfy priority 5) when the headline names a `## Priority` keyword from `interests.md` (FortiGate, NetScaler...), the message says which, and it is high (4) otherwise.
- The first check only records what the feed already holds, so switching it on never floods your phone. Everything after that is an alert.
- A push that fails (ntfy down) is not lost: that item is retried on the next check.
- If more than five new items turn up at once (a feed that was re-keyed, a lost database), you get one summary message instead of a burst.
- The feed also appears in your normal `feeds.txt` if you list it there, so the same advisory shows up in the next edition as a story. The flash alert is the heads-up, the edition is the write-up.
- If the feed stops loading for about six hours you get a "feed failing" message, and another when it is back (see "Feed problems"). `FEED_ALERTS=0` silences those.
- Checks and editions never overlap: a check waits for a running edition to finish, and is skipped (then made at the next interval) while a manual `--now` run holds the lock.
- `docker exec daily-brief python /app/digest.py --flash` runs one check now and exits.

It needs `NTFY_URL` and `NTFY_TOPIC`; without them the alerts have nowhere to go (the log says so at start-up).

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
- The masthead carries a running edition number, `No. 001`, `No. 002` and so on, kept in the database. A run that writes a report takes the next number. A run with nothing new, a failed run and a `--date` rebuild do not use one, and a rebuild shows no number. Delete `/data/brief.db` and the count starts again at 001.
- An edition contains only items not seen in an earlier edition, so the evening paper does not repeat the morning one.
- If nothing new matches your interests, no file is written and no notification is sent.
- If a run fails (Ollama down, every feed dead, reports folder not writable), you get a high-priority ntfy message. The scheduler keeps going.
- If one feed fails (see "Feed problems"), the run carries on without it and you get a normal-priority ntfy message.
- A run is all or nothing. Everything it records is committed only after the report file is written, so a run that fails, or that is stopped by `docker stop` or a reboot, leaves no trace and its items are picked up by the next edition. Nothing is ever marked as seen without being shown.
- A failed model call is not saved, so that item is retried next edition. Rows older than 30 days are pruned.
- Only one run happens at a time. A manual `--now` while a scheduled run is going exits with "another run is already in progress".
- Feeds are downloaded in parallel (8 at a time), so a few slow servers no longer hold up the whole run.
- The report page itself makes no requests. Building it does: your feeds, the optional comic, joke, puzzle and word pages, the EPSS service (CVE numbers only) and, if you set it, your S3 bucket.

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

## Grouping by section

After the two lead stories the report has one block per section, headed with the section's name and in the order the sections appear in `interests.md` (put the one you care about most first). Inside a block the best-ranked story comes first. A section with nothing in it gets no block, and the section name is not repeated above each headline. The two leads, the tips and the Entertainment section are not affected. `GROUP_SECTIONS=0` goes back to a single ranked grid where every story names its section.

`CVE_SPLIT=Vulnerabilities|Security News` keeps two sections apart where a small model blurs them: a story the model files under either one goes to the first if its headline or summary (or any outlet's that was merged into it) contains a CVE number, and to the second if not. Stories filed anywhere else are left alone.

## Home and away links

With both `S3_PUBLIC_URL` (the bucket) and `REPORT_BASE_URL` (your local copy) set, tapping the edition notification opens the S3 copy, which works from anywhere, and a **View report** button opens that edition's file on your own server. With only one of the two set you get a single tap-through link and no button. The S3 copy is always the latest edition, so tapping an older notification shows today's report, while the button keeps pointing at its own edition.

## Balancing sections

Ranking is by score across all sections, so a busy section such as security can fill the whole edition. `SECTION_SHARE` gives each section a percentage of the `MAX_STORIES` slots. With 30 stories, `Security News:40,Vulnerabilities:30,Tech News:20` means 12, 9 and 6 slots, and the remaining 3 go to the best of every other section. A section that cannot fill its slots hands them to the best stories left over, so you never get an empty slot. Names are the `## Headings` in your `interests.md` (case does not matter).

### A minimum for a section

A small model tends to wave ordinary tech news through as "none", so a percentage cannot fill a section whose stories never get that far. `SECTION_MIN=Tech News:4` sets a floor. It reserves four slots for that section, and if fewer than four stories made it, the model gets a second look at the newest items from feeds you have tied to the section. Tie a feed to a section in `feeds.txt` with a hint after a bar:

```
https://www.theverge.com/rss/index.xml | Tech News
https://feeds.arstechnica.com/arstechnica/index | Tech News
```

The second look offers the model only that one topic, so it can no longer answer "none" for an off-topic security story, and it re-asks at most 12 items per short section. Items it still rejects stay out, so a day with nothing worth reading gives fewer than the floor, and there is no padding. The log says what happened, for example `Tech News: 1 of 4 wanted, second look at 12 hinted items found 3 more`.

## Exploited remote code execution

When a story reports an RCE-type flaw (remote code execution, command injection, web shell) that is being exploited (in the wild, zero-day, KEV, actively), and says "unauthenticated" or the model agrees that it needs no login, it is marked **Exploited RCE**, always makes the cut, always goes first, bypasses the minimum score, and the ntfy message goes out at high priority with a rotating-light tag. If there are several, they take the top slots in rank order. The wording check is deliberately strict: a vague "exploited flaw" or an unexploited RCE advisory is not promoted by the model alone.

## Dark mode

![The top of the same edition in dark mode: black background, white and grey text, red accents](docs/screenshot-dark.png)

A small moon icon sits in the top right corner of every report (a sun when dark is on). One click turns the page black with white and grey text and brighter red accents, and the choice is remembered in the browser (`localStorage`). The default is always the light page, which has a faint newsprint grain (drawn from a tiny inline SVG, so nothing extra is fetched; dark mode and print leave it off), whatever the device's own setting says. Printing and PDF export always use the light page. The page's content-security policy allows exactly one inline script, by its hash, and still no other script and no outside request. Without JavaScript the button is hidden and the page stays light.

## Priority keywords

Put product names, malware families and the like under `## Priority` in `interests.md`, one per bullet. A story that mentions one as a whole word or phrase gets `PRIORITY_BOOST` (default +2) added to its rank, so your edge devices (FortiGate, Palo Alto, Cisco ASA, NetScaler...) float up without being forced past everything else.

## EPSS chips

Stories that mention a CVE number get a small chip per CVE (three at most, the most likely first), for example `CVE-2026-0342 · EPSS 2%`. EPSS is the [FIRST](https://www.first.org/epss/) estimate of the chance that a vulnerability is exploited in the next 30 days: a quick way to tell the bugs attackers are using from the ones that only exist on paper. Red is 50% or more, outlined is 10% or more, grey is lower. Hover a chip for the percentile; click it for the NVD entry.

The scores come from `https://api.first.org/data/v1/epss`, a public service with no key. Each edition sends it only the CVE numbers it found (up to 150, fifty per request), which tells FIRST which CVEs you read about. If that is more than you want to share, or the service is down, the chips are simply left out and the report is otherwise unchanged. `EPSS=0` turns them off; `EPSS_URL` points at a different server. A CVE FIRST does not know yet (very new, or not assigned) gets no chip.

## Patch Tuesday

On the second Tuesday of the month Microsoft publishes its security updates, and Adobe, SAP, Fortinet, Ivanti and others publish theirs the same day. From three days before to two days after, the report opens with a one-line banner (a countdown, "today", then a reminder that exploits for freshly fixed bugs often follow within days) and a link to Microsoft's Update Guide. It only needs the calendar. `PATCH_TUESDAY=0` removes it.

## Entertainment: comic, joke, brainteaser, word of the day

The report ends with an "Entertainment" section: the comic, a joke beside a brainteaser or a fact, then the word of the day. The brainteaser's answer and the word's explanation fold away behind a plain HTML `<details>` (no script). Set `LIGHT_RELIEF=0` to leave the joke, brainteaser and word out.

By default the joke comes from a built-in list of 30, one per calendar day. The slot beside it alternates: a brainteaser on one day (the answer folds away), "Did you know?" with a fact on the next. Both lists are bundled in `content/` (about 190 brainteasers and 195 facts, in a shuffled order), and each steps through in order, so the morning and evening editions agree and neither repeats for about a year and more (`content/brainteasers.txt`, `content/facts.txt`). To use your own, add `jokes.txt` (`setup | punchline`), `brainteasers.txt` (`question | answer`) and/or `facts.txt` (one per line) to the config folder, `#` for comments. A file with at least one valid line replaces the bundled list. The bundled answers were checked in code where they can be (the arithmetic, ciphers and anagrams), and the facts are common, well documented ones. Open an issue if you spot a wrong one.

Three settings scrape live content instead. Each takes a few requests per run with an identifiable user agent, credits its source with a link, and falls back quietly (the built-in joke or brainteaser, or no word at all) whenever the site is down, changed, or has nothing for the day. Check a site's terms before pointing the tool at it, and remember the joke and puzzle text is theirs: if you publish the report (for example to a public S3 bucket) you are republishing it.

- `JOKE_URL=https://jokesoftheday.com/joke-of-the-day/YYYY-MM-DD` reads that day's joke page (`YYYY-MM-DD` becomes the edition's date). The site's own category varies (clean, marriage, bar, golf), and jokes over about 1,800 characters are skipped for the built-in one.
- `PUZZLE_URL=https://dailybrainchallenge.org/daily-puzzle` shows the site's puzzle for the day with its options, answer and written solution. That page is script-driven: its HTML is a cached copy with no answer, so the tool reads the puzzle list from the data script the page loads and picks the day's puzzle the way the site does (days since 1970-01-01 modulo the list length, 21 puzzles at the time of writing).
- `WORD_URL=https://www.dictionary.com/word-of-the-day` shows the word with pronunciation, part of speech, definition and example. The site's day starts in US time, so a morning edition can still show the previous word, and the page only holds the last five days, which limits `--date` for this item.

For the comic, set `COMIC_FEED` (for example `https://xkcd.com/atom.xml`) and each report ends with the newest entry of that feed that has a picture. The picture is downloaded by the container and embedded in the report, so opening it makes no request to the comic's site. Only pictures hosted by the same site as the feed are fetched (max 2 MB, PNG/JPEG/GIF), store promotions are skipped, and a failure just leaves the comic out.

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
