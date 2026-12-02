# orbisStats — build brief

## Mission

Build a local, offline PlayStation Wrapped recap from GoldHEN's imported
per-title play statistics. The output is a self-contained HTML page showing
lifetime time, launches, and memorable titles.

## Product boundary

The first milestone is a lifetime recap because current GoldHEN evidence has
aggregate counters without verified per-session dates. This is not the product
ceiling: later period and calendar-year recaps may use dated local sessions or
verified GoldHEN snapshot deltas with explicit coverage. Never invent dates or
activity. Account for suspend/resume uncertainty and clock jumps before
assigning time to a period. Label every GoldHEN value as imported and keep it
separate from observed sessions; duration values may be approximate. Verify
GoldHEN native format and units before implementing a direct adapter.

Do not add a console sampler, remote service, account, leaderboard, telemetry,
or session-ledger system to this project scope. See [plan.md](plan.md) for the
canonical data contract, export requirements, and acceptance criteria.

## Data and output

Accept normalized JSON records containing a title or title ID, non-negative
integer launch count, and non-negative integer playtime seconds. Preserve the
source label. The normalized format is not GoldHEN’s native format. Verify the
actual file format and units before adding a read-only native adapter; never
guess them silently. Export an offline HTML recap with total playtime, total
launches, record count, longest-played title, most-launched title, and up to five
top titles by time. Escape imported text and render only allowlisted fields.
