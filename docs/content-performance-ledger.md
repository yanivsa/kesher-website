# Kesher content performance ledger

Issue #396 needs a durable bridge between stable `content_id` analytics attribution and later 24h/7d learning decisions.

`python3 scripts/content_performance_ledger.py <record.json>` validates one already-measured observation and upserts it into `analytics/content-performance.jsonl`.

The ledger does **not** query GA4 or Search Console and never fills missing metrics. External authenticated collectors remain responsible for measurement.

## Record contract

Required fields:

- `schema_version`: currently `1`.
- `content_id`: stable ID emitted by the site's analytics layer.
- `content_type`: `article`, `video`, or `short`.
- `slug`: canonical content slug.
- `window`: `24h` or `7d`.
- `source`: measurement source, for example `ga4+search-console`.
- `observed_at`: ISO-8601 timestamp of the measurement.
- `metrics`: non-empty measured metric object. Unknown and negative metrics are rejected; unavailable values may be `null`.
- optional `decision`: `double_down`, `iterate`, `retire`, or `observe`.

The uniqueness key is `(content_id, window, source)`. Re-running a collector for the same key replaces that observation instead of duplicating it. Rows and JSON keys are sorted deterministically so diffs stay reviewable.

Supported metrics are users, sessions, pageviews, engagement seconds, shares, lead clicks, Search Console clicks/impressions/CTR/position. Search CTR is stored as a `0..1` ratio.

## Verification

Run:

```bash
npx vitest run tests/content-performance-ledger.test.ts
```

The same test is part of the repository's Vitest quality gate, so the persistence contract is protected by normal PR CI.

This phase intentionally stops before authenticated metric retrieval. It provides the deterministic persistence contract that a GA4/Search Console collector can write to without inventing data or adding secrets to the repository.

## Authenticated collection (exact article, no new scheduler)

Use the existing authenticated Google credentials and properties, for example:

```bash
python3 scripts/ingest_content_performance.py --slug stress-crossover-after-work --window 7d --ledger /private/path/content-performance.jsonl
python3 scripts/ingest_content_performance.py --generate-report --ledger /private/path/content-performance.jsonl --report-output /private/path/content_learning_weekly.md
```

The collector requires Node.js (the existing site publication catalog loader),
`GA4_PROPERTY_ID`, `GSC_SITE_URL`, and an existing
`GOOGLE_APPLICATION_CREDENTIALS` file plus the already used Google auth client
(`google-auth` and `requests`). It does not create credentials or grant access.
Both CLI paths must be explicit absolute paths outside Git, in existing owner-only directories (0700); files are written atomically with mode 0600. No default repository output is permitted. Query text is not persisted by the direct collector or printed in reports, including legacy query rows; only per-article ordinal and measured metrics are retained.

The `24h` key is a compatibility label for the publication calendar date, and
`7d` means that date through the sixth following date, inclusive. Date-only
article metadata cannot establish elapsed 24 hours since publication. GA4 uses
its property timezone; Search Console uses Pacific time. The exact hostname
and canonical article path/URL are always filtered. The same effective site
catalog and publishability policy apply to dedicated catalogs and overrides;
an invalid or duplicate catalog fails closed. The normalized ledger ID
`article:<slug>` maps to the raw page content ID `<slug>`.

GA4 and Search Console observations are separate records. A successful response
with no rows produces no observation for that source, not a zero. GA4 uses a
conservative seven-day processing lag, not a guarantee of immutable data. GSC
requests final web-search data and retains the returned top three query rows,
not an exhaustive query inventory. Contact-click counts are actual phone and
WhatsApp click events, not confirmed leads. Missing clicks are not inferred to
be zero. Request and response digests accompany direct API observations.
Invalid, ambiguous, incomplete or unauthenticated responses leave the ledger
untouched. Source-specific successful observations are upserted transactionally
and idempotently under the existing key; no new pipeline is created.

The report ranks only available comparable observations, labels missing metrics,
and avoids unsupported conversion or topic-performance claims. It is a partial
report until enough genuine measurements exist. This collector does not itself
schedule or authorize production execution.

On a successful partial refresh, prior observations from a missing source remain historical and receive an unavailable timestamp. They are excluded from rankings until a newer successful observation. A wholly failed or empty collection leaves the ledger untouched; reports label observations as historical, with no claim of full current coverage.

The .lock suffix is reserved for internal locking and cannot be used for a ledger or report. Newer successful measurements advance the observation timestamp even if their values are unchanged. Delayed observations cannot overwrite newer data; unavailable wins an equal-timestamp tie, and conflicting measured payloads at the same timestamp fail closed. The path checks protect routine owner-controlled storage, not a hostile local process able to rename trusted directories. Imported legacy provenance remains private; redaction applies to the direct collector and reports.
