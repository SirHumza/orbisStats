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
