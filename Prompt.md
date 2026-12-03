# orbisStats — build brief

## Mission

Build private, offline PlayStation Wrapped recaps from GoldHEN lifetime
counters and locally observed play sessions. The host exporter creates a
self-contained HTML file. The native PS4 sampler stores per-profile JSONL
intervals on console for later local export.

## Privacy and data rules

- No upload, account, telemetry, leaderboard, or social comparison.
- Default deny recording until a user explicitly configures a local profile ID.
  Check that same foreground user before and after every sample and segregate
  ledgers by profile. Failed identity checks record nothing.
- Keep GoldHEN imports labeled and separate from observed sessions. Default
  `Time_Played` to raw units; require explicit operator selection to treat it as
  seconds because the official format/unit specification is unavailable.
- Exclude private and non-game title IDs before aggregation. Do not use the CUSA
  prefix as a game classifier.
- Suspend/resume gaps and clock discrepancies remain unknown, never active time.
- No date claims from lifetime aggregates. Period recaps need dated sessions or
  validated, explicitly covered snapshot deltas.
- Escape imported strings and publish through the atomic source-preserving
  helper; no scripts, remote assets, or network requests in HTML.

## Native modules

Daemon-world payload imports use `libkernel_web`, `libSceLibcInternal`,
`libSceSystemService`, plus `libSceUserService` only for explicit per-profile
foreground identity checks. That addition enforces the default-deny privacy
boundary; failure to load or query UserService disables recording. Never link
`libkernel.so` or an app-world module.

See [plan.md](plan.md) for normalized schemas, commands, and acceptance criteria.
