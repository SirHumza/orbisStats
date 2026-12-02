# orbisStats — agent scope

Build and maintain the product defined in [plan.md](plan.md): an offline,
private PlayStation Wrapped recap from imported GoldHEN per-title lifetime
counters. `plan.md` is canonical; this file is only an execution reminder.

## Required behavior

- Do not claim period/year coverage from aggregate lifetime rows. Build dated
  recaps only from trusted local sessions or verified GoldHEN snapshot deltas,
  and state the coverage.
- Keep imported counters labeled and separate from any observed session data.
- Do not invent records from the reference console's published aggregate
  leaders. Import its 57 records unchanged only when raw rows and units exist.
- Validate the normalized JSON contract and never silently infer time units.
- Escape source/title strings and render an allowlisted view model only.
- Handle suspend/resume gaps as unknown when unwitnessed and prevent clock
  jumps from creating negative duration or false date placement.
- Generate static HTML with inline CSS and no scripts, external assets, or
  network requests.
- Preserve user work. Work on a branch; do not merge or publish a release
  without approval.

## Evidence discipline

Do not claim hardware behavior or direct GoldHEN format support without evidence.
Keep the README, roadmap, and implementation aligned with `plan.md`. Report the
commands run and their actual results. Do not represent a prototype or sample
fixture as the user's complete personal history.
