# orbisStats

orbisStats creates private, offline PlayStation Wrapped recaps from GoldHEN
lifetime counters and locally observed play sessions. It can import native
GoldHEN per-title INI files, dated normalized snapshots, and the sampler's local
JSONL ledger. GoldHEN `Time_Played` units default to raw because the native unit
is not established by a primary GoldHEN specification.

## Use the local exporter

```sh
python3 tools/wrapped.py /path/to/stats wrapped.html \
  --inventory /path/to/inventory.txt \
  --exclude-title CUSA00001 \
  --private-title CUSA00000
python3 tools/wrapped.py sessions.jsonl wrapped-2026.html \
  --inventory /path/to/inventory.txt --year 2026
make test
```

Native GoldHEN files are read-only. Add `--goldhen-time-unit seconds` only if
you have independently verified the unit. `--inventory` and `--title-map` map
IDs to local display names; `--exclude-title` removes non-game apps and
`--private-title` removes private rows before any aggregate is calculated.

See [plan.md](plan.md) for all formats, privacy rules, and limitations;
[research.md](research.md) records format/unit evidence; [roadmap.md](roadmap.md)
tracks implementation and remaining validation.

## Native PS4 sampler

Build with a Git-built PS4 payload SDK:

```sh
export PS4_PAYLOAD_SDK=/path/to/ps4-payload-sdk
export PATH=/opt/local/libexec/llvm-17/bin:$PATH
make payload
```

The sampler defaults to no recording. On the console, an explicitly approved
profile ID must be placed in `/data/orbisStats/allowed-user-id` with mode 0600.
Records are separated by profile under `/data/orbisStats/users/`. The payload
checks the same approved foreground user before and after each sample. It has
not been installed or run on hardware in this work.

All processing and export stay local. No personal backup rows, profile IDs,
config files, or generated reports are included in this repository.

## Status

Implemented: validated lifetime export, read-only GoldHEN INI import, title
mapping/exclusion/private filters, dated session and snapshot recaps, local
profile-gated PS4 sampler build, and CI host tests. Still unverified: GoldHEN's
native time unit, real-console sampler timing, and power-cut recovery.

## License

Not chosen yet. Treat as all rights reserved until a license is added.
