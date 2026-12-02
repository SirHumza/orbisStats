# orbisStats — roadmap

The product is a local, offline PlayStation Wrapped recap built from imported
GoldHEN lifetime counters. The canonical scope, data contract, and acceptance
criteria live in [plan.md](plan.md).

## M1 — Validated GoldHEN input

- Accept normalized JSON record arrays or an object containing `source` and
  `records`.
- Validate title/title ID, launch count, and playtime seconds without guessing
  units or accepting negative/fractional values.
- Keep imported data in its own labeled namespace.
- Exit: malformed and ambiguous inputs fail clearly; imported counters reconcile
  unchanged.

## M2 — Lifetime Wrapped export

- Generate a static, responsive, self-contained HTML recap.
- Show total time, launches, title count, longest-played title, most-launched
  title, and top five by time.
- Escape imported strings; include no scripts, remote URLs, or external assets.
- State that the data is imported, lifetime-scoped, and approximate.
- Exit: empty and populated datasets render accurately; output meets the offline
  and privacy requirements in `plan.md`.

## M3 — Evidence and release

- Document the normalized input contract and exact export command.
- Verify valid/invalid inputs and output privacy properties.
- Import the reference console's 57 rows only when raw rows and units are
  available; do not reconstruct a personal dataset from aggregate leaders.
- Exit: release notes distinguish verified behavior from the still-unverified
  GoldHEN source format and hardware behavior.

## Not in scope

Console sampling, session timing, append-only ledger, calendar-year recaps,
remote sync, accounts, social comparison, and telemetry. If trustworthy dated
session data becomes available, revise `plan.md` before adding date-based stories.
