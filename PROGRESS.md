# Progress

- **M0 host checks pass on Linux.** Implemented the append/replay CLI,
  interrupted-write recovery, private-title filtering, offline export and
  benchmark. 100,000 synthetic sessions reconcile; verify 0.289 s and export
  0.339 s in this run. Normal tests, ASan/UBSan workaround and seven mutation
  checks passed. [Commands and evidence](docs/M0.md).
- **M1, M2 and release gates are not verified.** No PS4 tests, actual power
  cuts, hardware compatibility claims or GoldHEN dataset import. macOS
  build/test also remains to run. [Prior art and ownership](docs/PRIOR_ART.md).
- **M3 legacy import groundwork passes on Linux.** In a separate labeled section,
  57 synthetic orbisRPC rows round-trip exactly; one private row and all display
  names are excluded. Observed totals and input files remain unchanged.
  [Commands, bounds and limitations](docs/M3.md). Real GoldHEN import is open.
- **M1 portable foreground policy passes on Linux.** The mock sends
  debounced observations through the actual M0 record/verify/export path,
  with two sessions and 62,000 active / 11,500 uncertain milliseconds.
  [Policy contract and evidence](docs/M1.md). Real PS4 binding and measurements
  remain open.
- **M1 public-header boundary compiled.** Clang 19 produced an x86-64
  FreeBSD-target relocatable object for two public user/app declarations,
  with only those two unresolved symbols. A trustworthy title, focus and
  suspend observation contract remains unverified. [Probe evidence](docs/M1.md).
- **Foreground ingest is available in the host CLI.** Convert bounded
  single-profile TSV input (file or stdin) into an exclusively published
  ledger, then run ordinary verification/export. Synthetic tests cover
  sparse gaps, guest/EOF boundaries, conversion rollback, lock contention
  and unsafe input. This is not a console observation source.
