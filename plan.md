# orbisStats — PlayStation Wrapped plan

## Scope

Build a local, offline “PlayStation Wrapped” recap from GoldHEN's imported
per-title play statistics. It turns a user's imported lifetime counters into a
shareable static HTML page. The recap must label every value as imported and
keep it separate from any orbisStats observed-session data.

This scope does not include a live sampler, append-only session ledger, console
payload, remote service, account, or calendar-year story. The available GoldHEN
records are aggregate per-title counters without verified session dates, so the
report is lifetime-only. Do not invent yearly trends, streaks, or timelines.

## Data contract

The importer accepts normalized UTF-8 JSON:

```json
{
  "source": "GoldHEN",
  "records": [
    {
      "title": "Example Game",
      "title_id": "CUSA00000",
      "launches": 12,
      "playtime_seconds": 36000
    }
  ]
}
```

A top-level array of records is also accepted. Each record requires a non-empty
`title` or `title_id`, plus non-negative integer `launches` and
`playtime_seconds`. GoldHEN's exact on-console export format is not verified;
normalization must be explicit and must not silently guess time units. Retain the
source label. Never imply that imported counters are measured session time.

## Recap content

- Total imported playtime and launches, plus number of title records.
- Longest-played title and most-launched title.
- Top five titles by imported playtime.
- Clear “Imported / Lifetime” labeling and an approximation note.
- Responsive, self-contained HTML with inline CSS only; no scripts, external
  assets, network requests, or hidden metadata.
- Escape all imported text before HTML output. Render only allowlisted fields.

For an empty dataset, render an honest empty state. A report must not fabricate
missing title rows or use the known reference-console aggregates as a user's
personal dataset.

## Milestones

1. **Input and recap contract:** normalize validated GoldHEN records into an
   imported-only view model; reject invalid or ambiguous values.
2. **Offline Wrapped export:** generate the lifetime recap above, with no
   external dependencies or network references.
3. **Evidence and release:** document the input contract, verify output against
   representative valid and invalid data, and state clearly that no hardware
   timing or yearly activity is inferred.

## Acceptance criteria

- Imported totals reconcile exactly to input integer counters.
- Imported values never mix with observed sessions.
- Invalid JSON, missing fields, negative values, and wrong types fail clearly.
- Title/source strings are HTML-escaped; output contains no script tags, remote
  URLs, or external fonts/assets.
- Export labels scope as lifetime and imported, and does not imply date coverage.
- The 57-record reference dataset can be represented unchanged once its raw rows
  and verified units are available. Current research has only aggregate leaders,
  not those raw rows.
