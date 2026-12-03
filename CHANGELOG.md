# Changelog

All notable changes to TECH RADAR. Versions follow semantic versioning; dates
are the release date in Asia/Shanghai.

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
