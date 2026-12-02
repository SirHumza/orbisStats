# orbisStats — build brief

## Mission
A trustworthy local play ledger for a jailbroken PS4. It records per-title active
time, sessions and last-played, keeps everything on console, and exports a static
dashboard. It exists because the playtime numbers available today are not
reliable enough to reason about.

## Non-goals
- Not a social profile and not a leaderboard. No upload, no account, no comparison.
- Not a replacement for PSN trophy data. Trophies are a different record.
- Not a spy tool. Reading another local user's history requires an explicit
  per-profile decision; default is own-profile only.
- No telemetry, no crash reporting, no remote sync.

## Why this exists
GoldHEN play stats on the reference console hold 57 records: Spider-Man 101
launches, Tekken 7 97, Goat Simulator 27. Reported time leaders are GTA: San
Andreas DE at 55h23, Goat Simulator at 52h51, God of War III at 44h34. Launch
counts and time counters disagree with each other in ways that suggest counter
anomalies. A ledger with defined semantics and unknown-interval handling is worth
building; a prettier view of the same counters is not.

## Semantics (the product is the definition)
- **Session**: interval from a trusted foreground observation to the next
  transition away from that title, with an identity that survives reboot.
- **Active time**: only trusted wall-clock deltas. A gap with no reliable clock or
  power event across it is recorded as **unknown**, never as elapsed.
- **Uncertain time** is displayed separately and never added to totals.
- Recording is append-only with idempotent close, keyed by (user, session,
  transition sequence). Crash between append and snapshot must not double count.
- Backward wall-clock jumps cannot create negative time.

## Constraints
- Daemon-world payload only (`libkernel_web`, `libSceLibcInternal`, `libSceNet`,
  `libSceSystemService` for foreground). Never `libkernel.so`.
- Single-owner reactor, no worker threads. Foreground sampling must be adaptive
  with a stated maximum detection latency.
- sqlite amalgamation vendored (as orbisRPC already does) — but only if a flat
  append file cannot meet the recovery and query needs. Justify before adopting.
- Disk full → read-only local mode, trim caches, never lose a committed session.
- Guest/unknown user → record nothing.

## Deliverables
1. `sampler` — foreground title, user identity, adaptive interval, debounce on
   uncertain reads.
2. `ledger` — append-only records with crash-safe close semantics.
3. `import` — one-shot, read-only import of GoldHEN play stats into a *separate*
   labelled namespace so imported and observed numbers are never mixed silently.
4. `export` — static HTML dashboard generated offline: per-title totals, last
   played, uncertain-time badge, session list. No external fonts, scripts or URLs.
5. `verify` — self-check that recomputes totals from the raw ledger and reports any
   divergence.

## Acceptance criteria
- Power cut during a session recovers with the session present exactly once.
- Clock moved backwards by 1 hour produces zero negative durations.
- Import of 57 GoldHEN records lands in the imported namespace with an unchanged
  observed total.
- 100k synthetic sessions: export completes in stated time, totals match `verify`.
- No query ever returns a title the user marked private, in any path including
  import and export.

## Definition of done
Ledger survives an induced crash with pasted evidence, and totals reconcile. A
dashboard that renders is not the deliverable; correct arithmetic is.
