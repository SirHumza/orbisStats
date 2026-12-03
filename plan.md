# orbisStats — PlayStation Wrapped plan

## Product

Build local, offline PlayStation Wrapped recaps from private play history. The
first recap imports GoldHEN's lifetime per-title counters. Later recaps cover a
calendar year or another period when backed by dated local sessions or
validated GoldHEN snapshot deltas. Every report states its source and coverage;
lifetime aggregates never receive invented dates.

Data stays on the console or the user's local machine. Export is explicit. No
upload, account, telemetry, leaderboard, or social comparison. Imported
GoldHEN values stay labeled and separate from observed sessions. Private and
excluded titles are filtered before aggregation.

## GoldHEN INI import

The archived per-title files provide primary evidence for this format: each
file has one `[GoldHEN Game Stats]` section with decimal `Time_Played` and
`Game_Starts` values. Identified `.ini` filenames supply title IDs. A bare
`.ini` filename has no identity and is excluded, with a coverage note; no title
is invented. The parser is read-only and rejects extra sections/keys, malformed
integers, duplicate keys, and files over 4 KiB.

The raw archive confirms the fields and counters, but does not prove the time
unit. A local audit report labels one `Time_Played` value in seconds; it is not a
GoldHEN primary specification. Therefore import defaults to displaying and
ranking `Time_Played` as raw units. An operator can explicitly opt into seconds
with `--goldhen-time-unit seconds` after independently verifying that unit.
`Game_Starts` remains a launch count.

A local inventory file or title-map JSON may provide display names. Use
`--exclude-title TITLE_ID` for non-game apps and `--private-title TITLE_ID` for
private entries. Filtering happens before totals and ranking. Do not treat a
`CUSA` prefix as proof that an entry is a game. No personal INI rows, inventory,
title map, user ID, or report output belongs in the repository.

## Native PS4 sampler

The `make payload` target builds a daemon-world ELF with SystemService for the
foreground title and UserService solely to verify an explicitly allowlisted
foreground profile. The UserService import is required to meet the product's
per-profile privacy boundary; no profile is selected by guessing from an ID
range.

Before the sampler records, the user must create `/data/orbisStats/allowed-user-id`
with one decimal profile ID and mode 0600. Missing/malformed allowlist, failed
UserService initialization/lookup, or differing before/after user readings fail
closed. Each record is stored under `/data/orbisStats/users/<id>/sessions.jsonl`
with no profile ID in its event lines. Directories and ledger must be owned by
the current process owner and have private modes. A file lock permits one
writer. The writer checkpoints active intervals, labels witnessed transitions
and suspend-shaped gaps as unknown, and appends a gap marker when wall/monotonic
clocks disagree. On boot it repairs only an unterminated tail line before
appending a discontinuity marker.

The host exporter reads this JSONL as local observed session history. Its
monotonic durations are used for active time; wall timestamps place sessions on
a calendar only when trustworthy. Unknown intervals are never added to active
totals. The native payload has been cross-built locally; hardware behavior and
power-cut recovery remain unverified.

## Other normalized inputs

### Dated local sessions

```json
{
  "source": "orbisStats observed",
  "sessions": [{"title": "Example Game", "title_id": "CUSA00000",
    "intervals": [
      {"state": "active", "start_utc": "2026-01-02T10:00:00Z",
       "end_utc": "2026-01-02T11:00:00Z", "active_seconds": 3600},
      {"state": "unknown", "start_utc": "2026-01-02T11:00:00Z",
       "end_utc": "2026-01-02T11:10:00Z"}
    ]}]
}
```

Timestamps are ISO-8601 with timezone and whole-second precision. Active
segments count when monotonic active seconds agree with the wall interval within
2 seconds. Larger disagreements and backward/empty intervals are excluded and
reported without false date placement. Unknown segments, including unwitnessed
suspend/resume gaps, never add to active time. Segments split at UTC year
boundaries. Overlaps are rejected.

### Normalized lifetime aggregates and snapshots

Lifetime aggregate JSON uses `{ "source": "GoldHEN", "records": [...] }`,
where each record contains `title` or `title_id`, non-negative integer
`launches`, and non-negative integer `playtime_seconds`. This is an interchange
format, not GoldHEN's raw unit format.

Snapshot JSON uses `{ "source": "GoldHEN", "snapshots": [...] }`, each with
`captured_at` (timezone-qualified timestamp) and normalized `records`. Deltas
require `--year YYYY`. Only consecutive snapshots whose dates are within the
selected UTC year, whose title sets match, and whose counters do not decrease
are included. Cross-year intervals, missing titles, and decreases are excluded.
Snapshot dates and labels are supplied input, not authenticated evidence; a
counter delta is not exact session timing.

## Offline report

`tools/wrapped.py INPUT OUTPUT [--year YYYY]` emits self-contained HTML through
an atomic publisher. It renders an allowlisted view model, escapes all imported
text, includes inline CSS only, and has no script, external asset, or network
request. The publisher preserves JSON, JSONL, INI directory, inventory, and title
map inputs against same-file, symlink, hardlink, and directory-contained output
overwrites.

The report shows scope, coverage, source, total time/counter, launches where
available, longest/most-launched title, top five titles, and uncertain/excluded
time separately. It never includes the local profile ID.

## Build and verification

- `make test`: Python CLI/report/import tests and the native foreground host
  classifier.
- `make asan`: host foreground classifier under ASan/UBSan.
- `make payload PS4_PAYLOAD_SDK=/path/to/ps4-payload-sdk`: cross-build the
  daemon-world sampler. This is a build check only; it does not deploy to PS4.
- GitHub Actions runs the host test and sanitizer targets. The SDK is not
  available in CI, so the PS4 ELF build remains a local build gate.
