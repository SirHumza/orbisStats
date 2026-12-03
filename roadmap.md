# orbisStats — roadmap

Canonical product scope and formats live in [plan.md](plan.md).

## M1 — Native sampler and validated host model — built, hardware-blocked

- Cross-build a daemon-world sampler using the verified SystemService
  foreground reader, monotonic clock, and explicit UserService profile check.
- Default deny until one local profile ID is allowlisted. Verify the same user
  before/after samples and segregate local JSONL files by that profile.
- Active time is monotonic. Unwitnessed gaps and wall/monotonic disagreement
  are unknown. Transitions and minute checkpoints append with fsync.
- Evidence: local SDK cross-build and host foreground classification test.
  Runtime timing, suspend/resume, power-cut recovery, and console ownership
  behavior have not been tested on hardware.

## M2 — GoldHEN INI import — implemented, unit caveat

- Read one `[GoldHEN Game Stats]` section and decimal `Time_Played` /
  `Game_Starts` keys from each per-title `.ini` file.
- Default time to raw units. Allow explicit seconds only by operator choice.
- Read local inventory/title maps and filter app/private IDs before aggregation.
  Exclude a bare `.ini` file with no title ID and report that coverage loss.
- Evidence: parser exercised read-only against the archived 52-file directory;
  raw field and count reconciliation performed locally. Personal rows/totals are
  intentionally omitted from the repository. GoldHEN's official source is
  private and its public README does not define the time unit.

## M3 — Lifetime Wrapped export — implemented

- Export total time/counter, launches, title count, top title, most launches, and
  top five titles from an allowlisted escaped view model.
- Publish atomically; preserve all source and auxiliary inputs against aliases
  and same-path output.
- Evidence: CLI and generated HTML assertions in `make test`.

## M4 — Dated periods — implemented for normalized data

- Import dated local JSONL or normalized sessions; split at UTC year boundaries.
- Import snapshot deltas only when adjacent dates/title sets/counters validate.
- Exclude unknown/suspended and clock-discrepant intervals from active totals;
  reject overlap and report unplaced gaps.
- Evidence: host tests for year splits, unknown time, clock jumps, overlaps,
  snapshot resets/cross-year boundaries, and source/HTML safety.

## M5 — CI and release evidence — host CI added

- GitHub Actions runs `make test` and `make asan`.
- Local command `make payload PS4_PAYLOAD_SDK=...` builds the PS4 ELF; SDK is
  not installed in CI.
- Remaining evidence: actual console runtime, duration tolerance, suspend/resume,
  crash recovery, exact native GoldHEN time unit, and release packaging.
