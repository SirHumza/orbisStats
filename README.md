# orbisStats

orbisStats creates private, offline PlayStation Wrapped recaps from local play
history. The first milestone summarizes imported GoldHEN lifetime playtime,
launches, and top games in a self-contained HTML page. Later milestones add
period and calendar-year recaps when dated local sessions or verified snapshot
deltas support them.

Current GoldHEN evidence provides aggregate counters without verified
per-session dates, so the first recap is lifetime-only. Future period recaps
require dated local sessions or verified snapshot deltas with explicit coverage.
Imported counters remain labeled and separate from observed sessions; duration
values may be approximate. See [the scope and implementation plan](plan.md)
for the input contract and acceptance criteria, [research notes](research.md)
for the source evidence, and [roadmap](roadmap.md) for milestones.

## Status

Design and host-side export are in progress. A native GoldHEN adapter follows
verification of its actual source format and time units.

## License

Not chosen yet. Treat as all rights reserved until a license is added.
