# Build and run the host prototype

You need a POSIX host, C11 compiler, Make and Python 3 (for tests). No runtime
dependencies beyond the C library. The test log currently documents Linux;
on macOS use the Command Line Tools compiler and a local Python 3 install.

```sh
make
make test
make asan
make mutation
make bench
```

A synthetic 5-second session and a local report:

```sh
./build/orbisstats init demo.ledger
./build/orbisstats record demo.ledger local START 1 1 1700000000000 1000 CUSA-DEMO
./build/orbisstats record demo.ledger local STOP 1 2 1700000005000 6000 -
./build/orbisstats verify demo.ledger
./build/orbisstats export demo.ledger demo.html
```

The expected total is `sessions=1 active_ms=5000 unknown_ms=0 unbounded_sessions=0`.
Use a private working directory; this command creates files, not a service.
To mark an existing title private before producing another new export:

```sh
./build/orbisstats record demo.ledger local PRIVATE 0 0 0 0 CUSA-DEMO
./build/orbisstats export demo.ledger filtered.html
```

`recover <ledger>` marks an open session's final interval unknown after an
interruption. Use `repair-cache <ledger>` when `verify` reports a derived
summary mismatch. A corrupt complete record is not silently discarded.

No console payload is ready for installation. For cleanup, remove your own
test ledger, derived `.snapshot` and exported HTML if you no longer want them;
`make clean` removes only local builds.

## Optional: preview an orbisRPC legacy history

Use a static copy of a known single-profile orbisRPC log you own:

```sh
./build/orbisstats import-legacy demo.ledger legacy.log imported.html --own-profile
```

This writes only a new HTML report. Imported seconds are separately labeled,
not added to observed time. Display names are omitted and private titles are
filtered from both sections. This prototype does not read GoldHEN's store.

## Convert a foreground observation trace

The CLI can turn time-stamped foreground observations you already have into a
ledger. It does not collect observations from a console. Make a separate input
for each authorized local profile and unique monotonic clock domain (usually
one boot). Do not combine traces across a reboot or from different users.

```sh
./build/orbisstats ingest examples/foreground.tsv demo-trace.ledger
./build/orbisstats verify demo-trace.ledger
./build/orbisstats export demo-trace.ledger demo-trace.html
```

The example verifies as
`sessions=1 active_ms=1000 unknown_ms=1500 unbounded_sessions=0`.
Pass `-` instead of a filename to read the same format from standard input.

The first line is `orbisstats-trace/1`. Each subsequent LF-terminated line has
four tab-separated fields: Unix wall-clock milliseconds, positive and strictly
increasing monotonic milliseconds, an observation kind, and a title ID.
Kinds are `TITLE`, `IDLE`, `UNKNOWN`, `SUSPENDED`, and `GUEST`. Only `TITLE`
takes an ID (up to 63 ASCII letters, digits, dot, underscore or hyphen);
all other kinds require `-`. Guest evidence cannot contain a title. Use
`UNKNOWN` when you cannot classify what is in front. A zero wall clock is
treated as missing evidence.

Two consistent samples must confirm a title or idle. A gap over six seconds,
missing clock or large clock disagreement interrupts continuity even when both
sides show the same title. After the last observation, any open session has
an unknown end; it is not extended to the wall time of ingestion. This models
only the samples supplied, not what happened between unattended observations.

Ingest handles at most 250,000 bounded-size rows. It never appends to or
replaces an existing ledger. Use an owner-controlled directory on a filesystem
that supports hard links: input is validated in a private staged file before the
final name becomes visible. Malformed input publishes nothing. Raw traces and
ledgers may include your private title IDs; only share a filtered export.
