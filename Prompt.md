# orbisStats — build brief

## Mission

Build a local, offline PlayStation Wrapped recap from GoldHEN's imported
per-title play statistics. The output is a self-contained HTML page showing
lifetime time, launches, and memorable titles.

## Product boundary

GoldHEN stats are aggregate counters in the evidence currently available, with
no verified per-session dates. The recap is lifetime-only. Do not invent annual
activity, play sessions, streaks, or timelines. Label every GoldHEN value as
imported and keep it separate from any observed data. Treat its duration values
as approximate.

Do not add a console sampler, remote service, account, leaderboard, telemetry,
or session-ledger system to this project scope. See [plan.md](plan.md) for the
canonical data contract, export requirements, and acceptance criteria.

## Data and output

Accept normalized JSON records containing a title or title ID, non-negative
integer launch count, and non-negative integer playtime seconds. Preserve the
source label. The actual GoldHEN file format and units remain unverified; never
guess them silently. Export an offline HTML recap with total playtime, total
launches, record count, longest-played title, most-launched title, and up to five
top titles by time. Escape imported text and render only allowlisted fields.
