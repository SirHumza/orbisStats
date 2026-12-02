# orbisStats

orbisStats creates a private, offline PlayStation Wrapped recap from imported
GoldHEN per-title play statistics. It summarizes lifetime playtime, launches,
and top games in a self-contained HTML page.

GoldHEN provides aggregate counters in the evidence currently available; no
verified per-session dates are present. The recap is therefore lifetime-only,
labels all values as imported, and never blends them with observed session data.
Its counters may be approximate. See [the scope and implementation plan](plan.md)
for the input contract and acceptance criteria, [research notes](research.md)
for the source evidence, and [roadmap](roadmap.md) for milestones.

## Status

Design and host-side export are in progress. The exact GoldHEN source export
format and its time units still need verification before direct console import.

## License

Not chosen yet. Treat as all rights reserved until a license is added.
