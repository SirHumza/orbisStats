# orbisStats — agent scope

Build and maintain the product in [plan.md](plan.md): private, offline
PlayStation Wrapped recaps from GoldHEN lifetime counters and locally observed
sessions.

## Required behavior

- Keep imported counters labeled and separate from observed intervals. Default
  native GoldHEN `Time_Played` to raw values unless an operator explicitly
  supplies verified unit evidence.
- Filter user-marked private titles and non-game apps before totals or ranking;
  never infer that CUSA-prefixed titles are games.
- Use local inventory/title mappings only for presentation. Do not commit any
  user's backup rows, inventory, title map, profile ID, or generated HTML.
- Default native recording to deny. Require one explicitly configured local
  profile ID and require the same approved foreground user before/after each
  sample. Store ledgers in profile-specific directories, never include the
  profile ID in reports.
- `libSceUserService` is an explicit exception to the usual daemon import list,
  solely to enforce that profile boundary. If initialization or lookup fails,
  do not record. Never link `libkernel.so` or app-world libraries.
- Active duration uses monotonic deltas. Suspend/resume gaps and clock jumps
  stay unknown and are never assigned false dates. Append crash-safe JSONL with
  one-writer locking, private modes, and torn-tail recovery.
- Render an allowlisted escaped view model to offline HTML. Use the atomic
  publisher so report paths cannot replace source/auxiliary inputs.

## Evidence discipline

GoldHEN's archived raw INI schema is available locally, but its time unit is not
established by official public docs; raw is the default. Do not print or commit
personal counter totals. Report actual build/test output and mark console
behavior hardware-blocked until run on hardware. Preserve user work and work on
a branch; do not merge or publish a release without approval.
