# orbisStats

An independent local playtime ledger for PS4 homebrew. It separates time
observed with trustworthy clocks from unknown intervals. No telemetry, online
account, or trophy integration.

**Current status: host prototype.** No PS4 installer or firmware compatibility
is claimed. Start with [INSTALL.md](INSTALL.md) and see [M0 evidence](docs/M0.md)
for measured checks and known limits. If you have an authorized single-profile
foreground trace, convert it into a ledger and an offline report:

```sh
make
./build/orbisstats ingest examples/foreground.tsv demo.ledger
./build/orbisstats verify demo.ledger
./build/orbisstats export demo.ledger demo.html
```

The observed ledger is separate from orbisRPC presence timing and from any
future imported GoldHEN counters. A read-only orbisRPC legacy preview is
available with separate provenance and totals. Raw journals may contain past title IDs.
Use the filtered HTML report, not a raw journal, when sharing stats.

See [Prompt.md](Prompt.md), [roadmap.md](roadmap.md) and [PRIOR_ART.md](docs/PRIOR_ART.md).
