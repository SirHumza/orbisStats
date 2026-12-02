# orbisStats — roadmap

The product is local, offline PlayStation Wrapped recaps from private play
history. Lifetime GoldHEN counters are the first milestone, not the product
ceiling. The canonical scope and acceptance criteria live in [plan.md](plan.md).

## M1 — Validated GoldHEN input

- Accept normalized JSON record arrays or an object containing `source` and
  `records`.
- Validate title/title ID, launch count, and playtime seconds without guessing
  units or accepting negative/fractional values.
- Keep imported data in its own labeled namespace.
- Exit: malformed and ambiguous inputs fail clearly; imported counters reconcile
  unchanged.

## M2 — Native GoldHEN adapter

- Verify GoldHEN’s real storage/export format and units from primary evidence.
- Add a read-only, lossless adapter only after verification; otherwise document
  the blocker and keep normalized import available.
- Exit: raw records and totals are preserved unchanged and remain labeled as
  imported.

## M3 — Lifetime Wrapped export

- Generate a static, responsive, self-contained HTML recap.
- Show total time, launches, title count, longest-played title, most-launched
  title, and top five by time.
- Escape imported strings; include no scripts, remote URLs, or external assets.
- State that the data is imported, lifetime-scoped, and approximate.
- Exit: empty and populated datasets render accurately; output meets the offline
  and privacy requirements in `plan.md`.

## M4 — Dated periods and yearly recaps

- Derive date-based recaps from trusted local session dates, or from verified
  GoldHEN snapshots with explicit date coverage. Never assign dates to aggregate
  lifetime rows.
- Treat unwitnessed suspend/resume gaps as unknown; prevent backward clock jumps
  from creating negative duration or false period placement.
- Exit: each period recap states source and coverage; resets, counter decreases,
  and ambiguous intervals are rejected or marked unknown.

## M5 — Evidence and release

- Document the normalized input contract and exact export command.
- Verify valid/invalid inputs and output privacy properties.
- Import the reference console's 57 rows only when raw rows and units are
  available; do not reconstruct a personal dataset from aggregate leaders.
- Exit: release notes distinguish verified behavior from the still-unverified
  GoldHEN source format and hardware behavior.

## Not in scope

Remote sync, accounts, social comparison, and telemetry. Period recaps are in
scope only when backed by dated local sessions or verified snapshot deltas.
