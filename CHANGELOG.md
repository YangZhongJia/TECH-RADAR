# Changelog

All notable changes to TECH RADAR. Versions follow semantic versioning; dates
are the release date in Asia/Shanghai.

## [0.3.2] - 2026-12-06

### Fixed
- Project avatars on the home ranking panel and the rankings page showed blank
  squares. `avatars.githubusercontent.com/<login>` answers 200 with a generic
  placeholder for accounts without a custom image, so the image "loaded" and the
  UI had nothing to fall back on. Collection now stores the owner avatar the
  GitHub API reports (it carries the numeric id and always resolves), avatars
  prefer it, and a backfill command filled the rows that predate the column —
  436/436 projects.
- Two translation tests asserted that the network was unreachable; they passed
  only while the free endpoint was down and flipped when it came back. They now
  stub the translator, which is what the fallback contract is about.

## [0.3.1] - 2026-12-05

### Added
- `polish-copy`: rewrites a project's Chinese blurb into a one-line answer to
  "what is this for" plus a short second paragraph, using the LLM and storing
  the result on the row with `copy_polished_at` so a later run skips it. Runs
  from the CLI and three times a night for newly collected projects.
- Model and org avatars now render: the proxy routes Hugging Face through a
  reachable image proxy, which was the only thing keeping 41 models on monograms.

### Fixed
- Three vendor logos (`kimi_code`, `trae_cn`, `zhipu_glm`) were saved HTML pages
  with an `.svg` extension, so every plan row for those vendors showed a broken
  image. Two now use the vendors' real icons; Trae publishes nothing fetchable,
  so it falls back to its monogram instead of a broken file.
- The vendor logo tile is light in both themes. Dark artwork on a dark tile was
  invisible, and two SVGs flipped to white under a dark OS theme regardless of
  the site's own theme.
- Avatars pointing at gravatar, which has no route from the deployment, are
  dropped rather than requested.

## [0.3.0] - 2026-12-05

### Added
- Admin dashboard at `/admin/dashboard`: traffic (today, yesterday, 7/30-day,
  the equal-length period before it), a daily trend chart of views and visitors,
  today's hour-of-day shape, the busiest paths, engagement (likes, submissions,
  feedback and what is waiting), content totals with today's published count and
  whether today's briefing exists, and per-source health with last success,
  failures and items collected in the window.
- `GET /api/v1/admin/dashboard?days=N`, computed on every request. A cached
  dashboard is easier to serve and easier to distrust.

### Changed
- The aggregation lives in `app/services/dashboard.py` rather than in the route,
  so the numbers can be verified without an authenticated HTTP session.

## [0.2.6] - 2026-12-04

### Changed
- Hugging Face avatars are no longer attempted. `huggingface.co` resolves to a
  poisoned address from this deployment and its CDN times out, so the URL only
  bought a request and a 404 before the same fallback.
- The initials fallback is now a monogram tinted per name, at low saturation and
  mixed with the theme surface. A model page full of fallbacks reads as
  deliberate styling instead of broken images.

## [0.2.5] - 2026-12-04

### Fixed
- The avatar cache is writable by the container user, so it actually persists.

## [0.2.4] - 2026-12-04

### Fixed
- Avatar URLs map directly to `avatars.githubusercontent.com`, removing both
the redirect hop and the API lookup that was hitting the hourly rate limit.

## [0.2.2] - 2026-12-04

### Fixed
- Project avatars stayed as two-letter placeholders when GitHub's CDN was
  unreachable. `github.com/{owner}.png` answers with a redirect to the CDN, but
  that redirect lives inside the image request — if the first hop times out,
  nothing follows it. The URL is now rewritten to
  `avatars.githubusercontent.com/{owner}`, which answers directly. No API call:
  the unauthenticated limit is 60 an hour and a sweep exhausted it.
- A failed avatar no longer pins the card to initials for the session: the 404
  is served with `Cache-Control: no-store` so the next visit asks again.
- A new `warm_avatars` task fetches avatars for published projects and models
  twice a day, so a reader never waits on the CDN. It runs six fetches at a
  time; serially it exceeded its own timeout past a couple of hundred entries.
- The avatar cache directory is created in the image and owned by the runtime
  user. It was root-owned on a 755 mount while the process runs as uid 10001,
  so every write failed and the cache silently stayed empty — the proxy kept
  re-fetching, which worked only while the CDN was up.
- The avatar cache moved from `/tmp` to a named volume shared by the api and
  worker containers. `/tmp` is per container and is wiped on every deploy, so
  the cache was rebuilt from whatever the browser happened to request — which
  is why the same card showed an image one day and initials the next.

## [0.2.1] - 2026-12-04

### Changed
- Automatic review runs hourly instead of twice a day. Overnight collections
  used to sit in the queue until 13:20, so the site moved in two jumps; it now
  stays current through the day.
- The scheduled report task reviews, builds and **publishes** its own day. The
  publish step used to be missing, so a 23:55 report went live thirteen hours
  later and the morning page always showed yesterday.
- A second report run at 07:10 puts the overnight collection on the site before
  anyone opens it. The 23:55 run replaces it with the finished day.
- `partial` now treats the final hour as a complete day, so a finished report no
  longer says 当日尚未结束 forever.

### Fixed
- An operator's report draft can no longer be published by the hourly sweep.
  `auto_publish` no longer touches reports at all; only the scheduled task
  publishes, and only the date it just built.

### Docs
- The site claimed AI content was "published only after human review". That
  stopped being true when automatic approval shipped. The daily intros, the
  sidebar note, the project-analysis labels, the about page and the README now
  describe the actual gate: automatic approval by source confidence, with
  editorial review and withdrawal available afterwards — in all six locales.

## [0.2.0] - 2026-12-03

### Added
- Site-wide like button in the top bar, with a count each visitor contributes
  once. Identity is a server-issued cookie plus a request fingerprint, so
  clearing cookies does not buy a second vote. The total starts at 79 as a
  constant, not as seeded rows — a row means a person actually voted.
- `GET /api/v1/likes` and `POST /api/v1/likes`. The POST body is ignored; the
  server returns its own count, so a client cannot send a fake total.
- A translation backfill that rewrites published items whose Chinese fields are
  still English, plus a nightly task so the morning page is readable.
- robots.txt support for the one HTML fetch in the project (GitHub Trending),
  implementing the RFC 9309 rules that decide a single fetch.
- `CRAWLER_CONTACT_EMAIL`, published in the crawler User-Agent and as a mailto
  link on /about, so a source operator can ask us to stop.
- Contact address on /about; the compliance page previously said "contact the
  maintainer" without saying how.

### Changed
- Discussion and paper headlines now translate the subject, not just the
  prefix, and the backfill rewrites the quoted title inside a summary too.
- The sources table states the exact schedule the beat config runs instead of
  ranges like "6–24 hours", in all six locales.
- The daily page holds up to 24 items per section instead of 12.
- The hero date pill is gone; rank rows get an explicit line-height and a 3px
  gap so a row does not shift with the length of its copy.
- Version is 0.2.0 across `pyproject.toml`, `package.json`, the OpenAPI schema
  and `/health`.

### Fixed
- Feedback form fields overlapped and the submit button stretched the full
  width, because the page reused another component's scoped class names.
- Like button returned `liked: false` on a first visit: the state was rebuilt
  from the request cookie, which the browser had not sent yet.
- Like button showed its two digits to screen readers and changed width when
  the label changed.

## [0.1.0]

Initial MVP: collection from GitHub, Hacker News, arXiv, Hugging Face,
SWE-bench, LiteLLM pricing and AI news feeds; rankings, daily report, admin
review, and the public site.
