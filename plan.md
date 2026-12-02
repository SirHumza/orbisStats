# orbisStats — PlayStation Wrapped plan

## Product

Build a local, offline PlayStation Wrapped recap from private play history. The
first milestone imports GoldHEN's aggregate per-title counters and creates a
lifetime recap. Later milestones add period and calendar-year recaps when they
can be derived from dated local sessions or verified snapshots. Period stories
must state their source and coverage; do not infer missing activity.

Data stays on the console or the user's local machine. Export is an explicit
local action. No upload, account, telemetry, leaderboard, or social comparison.
GoldHEN imports remain a separately labeled namespace and never mix silently
with observed session data.

## Data sources and milestones

1. **Lifetime GoldHEN recap:** accept normalized records containing title or
   title ID, non-negative integer launches, and non-negative integer
   playtime-seconds. Show lifetime totals, longest-played and most-launched
titles, and up to five top titles by time. Label all values imported and
   approximate. The exact on-console format and units are not yet verified;
   never guess units silently.
2. **Native GoldHEN adapter:** first verify the actual GoldHEN storage/export
   format and units using primary evidence, then implement a read-only adapter
   that preserves all records and values. If format access is unavailable,
   retain an explicit normalized import path and document the limitation.
3. **Dated local session history:** add trusted session dates and period/year
   aggregation from locally recorded sessions. Handle suspend/resume gaps as
   unknown unless witnessed reliably; clock jumps must not create negative or
   misleading duration. Never fabricate dates for aggregate GoldHEN rows.
4. **Verified snapshot deltas:** where dated sessions are unavailable, period
   recaps may use two verified local GoldHEN snapshots. Show the snapshot dates
   and coverage, reject counter resets/decreases or ambiguous intervals, and do
   not present a delta as exact session time.
5. **Offline Wrapped export:** generate a self-contained HTML recap from an
   allowlisted view model, with inline CSS only. Escape imported text; include no
   scripts, external assets, network requests, or hidden metadata. Empty and
   incomplete periods must be shown honestly.

## Normalized import contract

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

A top-level record array is also accepted. A record requires a non-empty `title`
or `title_id`, plus non-negative integer `launches` and `playtime_seconds`.
Preserve the source label. The normalized input format is an interchange
contract, not a claim about GoldHEN's native files.

## Acceptance criteria

- Imported values retain their own source label and never mix with observed
  sessions; totals reconcile exactly to the imported integer counters.
- Invalid JSON, missing fields, negative values, and wrong types fail clearly.
- Native adapter support is claimed only after the actual source format and
  units are verified; import is read-only and lossless.
- Calendar-year or other period recaps use dated local sessions or validated
  snapshot deltas with explicit coverage. Aggregate lifetime rows never acquire
  invented dates.
- Suspend/resume uncertainty is excluded from active totals; backward clock
  jumps cannot create negative durations or false period placement.
- Title/source strings are escaped; generated HTML contains no scripts, remote
  URLs, or external assets and renders only allowlisted fields.
- The 57-record reference dataset can be imported unchanged when raw rows and
  units are available. Current research has aggregate leaders only.
