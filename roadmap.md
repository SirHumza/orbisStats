# orbisStats — roadmap

Correctness first. A dashboard on top of unverified arithmetic is worse than no
dashboard, because it looks authoritative.

## M0 — Semantics on paper, then a host model
- Write the session/time model as executable host code: transitions in, totals out.
- Property tests: monotonic input, backward clock jumps, duplicate close, crash
  between append and snapshot, suspend-shaped gaps.
- Exit: 100k synthetic sessions reconcile; every property has a failing case that
  proves the test can fail.

## M1 — Console sampler
- Foreground sampling via `libSceSystemService`, adaptive interval, debounce,
  user generation, unknown-interval marking.
- Exit: 30-minute real session on the FW 9.00 console records a duration within a
  stated tolerance; suspend during session produces unknown, not extra time; klog
  clean.

## M2 — Ledger durability
- Append-only records, idempotent close, single coarse checkpoint.
- Exit: induced power cut (pull power mid-session) recovers exactly once, pasted
  evidence; second cut during recovery also recovers.

## M3 — GoldHEN import
- Read-only import into a separate namespace, labelled in every view.
- Exit: 57 records land unchanged; observed totals unchanged; a viewer cannot tell
  the two apart only if explicitly told the label, which the UI must prevent.

## M4 — Export
- Allowlisted view model → static HTML with inlined CSS and generated SVG.
- Exit: 100k sessions export within stated time; allowlist diff test proves no
  unintended field can render; zero external URLs in output.

## M5 — Release
- Firmware matrix, uninstall residue check, README states exactly which numbers are
  observed, imported, or unknown.

## Deliberately not scheduled
- Remote sync, account linking, leaderboard, trophy correlation.
- Real-time dashboard (needs a network listener that the threat model has not
  justified).

## Cross-project notes
- Shares the sampler shape and the extra-time/guest rules with orbisRPC 2.0's play
  ledger. Duplicating the ledger is a bug; decide one owner before both ship.
