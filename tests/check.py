"""Black-box checks with synthetic IDs and no PS4, network, or account."""
import fcntl
import hashlib
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

BIN = Path(sys.argv[1]).resolve()


def run(*args, status=0):
    p = subprocess.run([BIN, *map(str, args)], capture_output=True, text=True)
    assert p.returncode == status, (args, p.returncode, p.stdout, p.stderr)
    assert "AddressSanitizer" not in p.stderr and "runtime error:" not in p.stderr, p.stderr
    return p


def wire(kind, session, seq, wall, mono, title="-"):
    body = f"{kind} {session} {seq} {wall} {mono} {title}".encode("ascii")
    h = 2166136261
    for byte in body:
        h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return body + f" {h:08x}\n".encode("ascii")


def observe(path, event, *args, status=0, profile="local"):
    return run("record", path, profile, event, *args, status=status)


def verify(path, s, a, u=0, x=0, status=0):
    p = run("verify", path, status=status)
    assert p.stdout == f"sessions={s} active_ms={a} unknown_ms={u} unbounded_sessions={x}\n", p
    return p


def suite(root):
    ledger = root / "roundtrip"
    run("init", ledger)
    snap = ledger.with_suffix(".snapshot")
    observe(ledger, "START", 1, 1, 4000000, 1000, "CUSA-A")
    observe(ledger, "STOP", 1, 3, 4001000, 2000, "-", status=1)
    observe(ledger, "STOP", 1, 2, 4001000, 2000, "-")
    prev = ledger.read_bytes()
    observe(ledger, "STOP", 1, 2, 4001000, 2000, "-")
    assert ledger.read_bytes() == prev
    observe(ledger, "STOP", 1, 2, 4001001, 2001, "-", status=1)
    verify(ledger, 1, 1000)

    observe(ledger, "START", 2, 1, 4001000, 2000, "CUSA-A")
    observe(ledger, "STOP", 2, 2, 401500, 3000, "-")
    verify(ledger, 2, 1000, x=1)
    observe(ledger, "START", 3, 1, 5001000, 3000, "CUSA-A")
    observe(ledger, "SUSPEND", 3, 2, 5002000, 4000, "-")
    observe(ledger, "RESUME", 3, 3, 5011000, 13000, "-")
    observe(ledger, "STOP", 3, 4, 5012000, 14000, "-")
    verify(ledger, 3, 3000, 9000, 1)
    observe(ledger, "START", 4, 1, 6001000, 15000, "PRIVATE-SENTINEL")
    observe(ledger, "STOP", 4, 2, 6005000, 19000, "-")
    verify(ledger, 4, 7000, 9000, 1)
    observe(ledger, "PRIVATE", 0, 0, 0, 0, "PRIVATE-SENTINEL")
    verify(ledger, 3, 3000, 9000, 1)
    for profile in ("guest", "unknown", "other-user"):
        observe(ledger, "START", 5, 1, 50, 50, "GUEST-SENTINEL",
                profile=profile, status=1 if profile == "other-user" else 0)
    assert b"GUEST-SENTINEL" not in ledger.read_bytes()
    verify(ledger, 3, 3000, 9000, 1)
    report = root / "view.html"
    run("export", ledger, report)
    html = report.read_text()
    assert "CUSA-A<td>3<td>5001000<td>3000<td>9000<td>1" in html
    assert all(x not in html for x in ("PRIVATE-SENTINEL", "GUEST-SENTINEL", "<script", "http:", "https:", "src=", "href="))
    run("export", ledger, report, status=1)
    observe(ledger, "START", 5, 1, 6005000, 19000, "BAD<script>", status=1)

    # Interruption 1: the close reached disk, but its derived snapshot did not.
    observe(ledger, "START", 5, 1, 6005000, 19000, "CUSA-B")
    with ledger.open("ab") as f:
        f.write(wire("STOP", 5, 2, 6007000, 21000))
    assert "diverges" in verify(ledger, 4, 5000, 9000, 1, status=1).stderr
    # Interruption 2: simulate a crash after a partial next record and a partial
    # unpublished replacement snapshot. The ledger remains the source of truth.
    with ledger.open("ab") as f:
        f.write(wire("START", 6, 1, 6008000, 22000, "CUSA-C")[:10])
    (root / "roundtrip.snapshot.staged").write_text("incomplete")
    assert "diverges" in verify(ledger, 4, 5000, 9000, 1, status=1).stderr
    run("repair-cache", ledger)
    assert "torn" in verify(ledger, 4, 5000, 9000, 1).stderr
    observe(ledger, "START", 6, 1, 6008000, 22000, "CUSA-C")
    verify(ledger, 5, 5000, 9000, 2)
    run("recover", ledger)
    prev = ledger.read_bytes()
    run("recover", ledger)
    assert ledger.read_bytes() == prev
    verify(ledger, 5, 5000, 9000, 2)
    assert b"STOP 6 2 0 0 -" in prev
    snap.write_text("invalid snapshot\n")
    assert "diverges" in verify(ledger, 5, 5000, 9000, 2, status=1).stderr
    run("repair-cache", ledger)
    verify(ledger, 5, 5000, 9000, 2)

    long = root / "heartbeat"
    run("init", long)
    observe(long, "START", 1, 1, 100000, 1, "LONG")
    observe(long, "TICK", 1, 2, 200000, 100001, "-")
    observe(long, "TICK", 1, 3, 300000, 200001, "-")
    observe(long, "CLOCK_JUMP", 1, 4, 4000000, 205000, "-")
    observe(long, "STOP", 1, 5, 4005000, 210000, "-")
    verify(long, 1, 205000, x=1)
    observe(long, "START", 2, 1, 4010000, 215000, "LONG")
    observe(long, "STOP", 2, 2, 4410000, 615000, "-")
    verify(long, 2, 205000, 400000, 1)

    corrupt = root / "bad"
    corrupt.write_bytes(prev.replace(b"CUSA-C", b"CUSA-D"))
    assert "corrupt ledger" in run("verify", corrupt, status=1).stderr
    corrupt.write_bytes(prev + b"\x00bogus\n")
    run("verify", corrupt, status=1)
    corrupt.write_bytes(prev + b"x" * 1000)
    run("verify", corrupt, status=1)
    link = root / "link"
    link.symlink_to(ledger)
    run("verify", link, status=1)
    print("ok: monotonic and backward clocks, invalid/duplicate close, suspend gap, "
          "guest/profile isolation, retroactive privacy, output allowlist, double interruption, "
          "idempotent recovery, invalid snapshot, corrupted records")


def legacy_suite(root):
    ledger, legacy = root / "observed", root / "legacy"
    run("init", ledger)
    observe(ledger, "START", 1, 1, 100000, 1, "CUSA-OBSERVED")
    observe(ledger, "STOP", 1, 2, 101000, 1001, "-")
    observe(ledger, "PRIVATE", 0, 0, 0, 0, "CUSA-HIDDEN")
    observed = verify(ledger, 1, 1000).stdout
    snapshot = ledger.with_suffix(".snapshot")
    rows = [(f"CUSA-{i:05d}", i) for i in range(1, 58)]
    legacy.write_text("".join(
        f"{title} DISPLAY SECRET <script> https://invalid.example {seconds}\n"
        for title, seconds in rows
    ) + "CUSA-HIDDEN secret display name 99999\n")
    originals = [p.read_bytes() for p in (ledger, snapshot, legacy)]
    out = root / "legacy.html"
    run("import-legacy", ledger, legacy, out, status=1)
    assert not out.exists()
    run("import-legacy", ledger, legacy, out, "--own-profile")
    html = out.read_text()
    assert observed.strip() in html
    assert "Imported orbisRPC legacy counters" in html
    assert "Imported rows: 57; reported seconds: 1653" in html
    imported = html.split("<section>", 1)[1]
    assert re.findall(r"<tr><td>([^<]+)<td>([0-9]+)\n", imported) == [
        (title, str(seconds)) for title, seconds in rows]
    assert "CUSA-OBSERVED" not in imported
    assert all(x not in html for x in ("CUSA-HIDDEN", "DISPLAY SECRET", "<script", "99999", "https:", "http:"))
    run("import-legacy", ledger, legacy, out, "--own-profile", status=1)
    assert [p.read_bytes() for p in (ledger, snapshot, legacy)] == originals
    verify(ledger, 1, 1000)

    bad = root / "bad-import"
    unused = root / "bad-import.html"
    for invalid in (
        b"CUSA-00001 name 1", b"CUSA-00001 name 0\n", b"CUSA-00001 name -1\n",
        b"CUSA-00001 name 18446744073709551616\n",
        b"CUSA-00001 name 18446744073709551615\nCUSA-00002 name 1\n",
        b"CUSA-FOO name 1\x00\n", b"<injection> name 100\n",
        b"T " + b"x" * 1024 + b" 1\n", b"a" * (1024 * 1024 + 1),
    ):
        bad.write_bytes(invalid)
        assert "invalid or unreadable" in run("import-legacy", ledger, bad, unused,
                                             "--own-profile", status=1).stderr
        assert not unused.exists()
    bad.unlink()
    bad.symlink_to(legacy)
    run("import-legacy", ledger, bad, unused, "--own-profile", status=1)
    assert not unused.exists()
    print("ok: 57 synthetic legacy rows preserved, one private row excluded, observed totals and input bytes unchanged, malformed and oversized inputs fail closed")



def sampler_suite(root, fixture):
    ledger, report = root / "synthetic-sampler", root / "sampler.html"
    run("init", ledger)
    records = subprocess.run([Path(fixture).resolve()], capture_output=True, text=True, check=True)
    assert not records.stderr
    for line in records.stdout.splitlines():
        observe(ledger, *line.split(" "))
    verify(ledger, 2, 62000, 11500, 1)
    run("export", ledger, report)
    html = report.read_text()
    assert "CUSA-SAMPLED<td>1<td>100500<td>62000<td>11500<td>0" in html
    assert "CUSA-SWITCHED<td>1<td>174000<td>0<td>0<td>1" in html
    assert all(x not in html for x in ("CUSA-DEBOUNCED", "CUSA-GUEST", "invalid<id>"))
    print("ok: sampler mock debounces titles and idle, preserves same session on resume, "
          "quarantines uncertain time, excludes guests, and routes generation-boundary closes")



def trace_suite(root):
    header = b"orbisstats-trace/1\n"
    body = header + b"""100000	1000	TITLE	CUSA-ALPHA
100500	1500	TITLE	CUSA-ALPHA
101500	2500	TITLE	CUSA-ALPHA
119000	20000	TITLE	CUSA-ALPHA
119500	20500	TITLE	CUSA-ALPHA
120500	21500	TITLE	CUSA-ALPHA
121500	22500	GUEST	-
122500	23500	TITLE	CUSA-BETA
123000	24000	TITLE	CUSA-BETA
124000	25000	TITLE	CUSA-BETA
"""
    trace = root / "valid.trace"
    trace.write_bytes(body)
    ledger = root / "ingested.ledger"
    expected = "sessions=2 active_ms=3000 unknown_ms=18000 unbounded_sessions=2\n"
    assert run("ingest", trace, ledger).stdout == expected
    assert ledger.stat().st_mode & 0o777 == 0o600
    assert verify(ledger, 2, 3000, 18000, 2).stdout == expected
    report = root / "ingested.html"
    run("export", ledger, report)
    html = report.read_text()
    assert "CUSA-ALPHA<td>1<td>100500<td>2000<td>18000<td>1" in html
    assert "CUSA-BETA<td>1<td>123000<td>1000<td>0<td>1" in html

    raw = ledger.read_bytes()
    run("ingest", trace, ledger, status=1)
    assert ledger.read_bytes() == raw
    assert trace.read_bytes() == body
    stream = root / "stdin.ledger"
    p = subprocess.run([BIN, "ingest", "-", stream], input=body, capture_output=True)
    assert p.returncode == 0 and p.stdout.decode() == expected and not p.stderr
    assert stream.read_bytes() == raw

    invalid = root / "unsafe.ledger"
    for broken in (
        b"bad-header\n", header, body[:-1],
        body + b"124000\t25000\tIDLE\t-\n",
        body + b"125000\t24999\tIDLE\t-\n",
        body + b"125000\t25001\tGUEST\tPRIVATE-TITLE\n",
        body + b"125000\t25001\tTITLE\t<script>\n",
        body + b"125000\t25001\tIDLE\t-\tstowaway\n",
        body + b"125000\t25001\tIDLE\t-\x00\n",
        body + b"125000\t25001\tTITLE\t" + b"x"*500 + b"\n",
        body + b"18446744073709551616\t25001\tIDLE\t-\n",
    ):
        trace.write_bytes(broken)
        failed = run("ingest", trace, invalid, status=1)
        assert not invalid.exists() and not list(root.glob("unsafe.ledger.ingest.*"))
        assert "PRIVATE-TITLE" not in failed.stderr and "<script>" not in failed.stderr
    trace.write_bytes(header + b"".join(
        f"{i}\t{i}\tIDLE\t-\n".encode() for i in range(1, 250002)
    ))
    run("ingest", trace, invalid, status=1)
    assert not invalid.exists()
    trace.write_bytes(body)
    invalid.symlink_to(ledger)
    run("ingest", trace, invalid, status=1)
    assert invalid.is_symlink() and ledger.read_bytes() == raw

    # An authorized reader may inspect an existing ledger while recovery
    # cannot write because it must take an exclusive journal lock.
    with ledger.open("rb") as f:
        fcntl.lockf(f, fcntl.LOCK_SH)
        assert "ledger busy" in run("recover", ledger, status=1).stderr
        verify(ledger, 2, 3000, 18000, 2)
    assert ledger.read_bytes() == raw
    print("ok: ingest commits complete file/stdin traces, rejects malformed or unsafe input atomically, quarantines sparse gaps and EOF, and locks recovery exclusively")



def bench(root):
    n = 100_000
    ledger, report = root / "load", root / "load.html"
    run("init", ledger)
    with ledger.open("ab") as f:
        for i in range(1, n + 1):
            t = i * 2000
            f.write(wire("START", i, 1, t + 10_000_000, t, f"T-{i % 1000}"))
            f.write(wire("STOP", i, 2, t + 10_001_000, t + 1000))
    start = time.monotonic()
    p = verify(ledger, n, n * 1000)
    verify_sec = time.monotonic() - start
    start = time.monotonic()
    run("export", ledger, report)
    export_sec = time.monotonic() - start
    html = report.read_bytes()
    assert p.stdout.strip().encode("ascii") in html
    assert html.count(b"<tr><td>") == n + 1000
    assert b"http:" not in html and b"https:" not in html
    print(f"ok: {n} synthetic sessions, verify {verify_sec:.3f}s, export {export_sec:.3f}s, "
          f"ledger {ledger.stat().st_size} bytes, HTML {len(html)} bytes, SHA-256 {hashlib.sha256(html).hexdigest()}")


with tempfile.TemporaryDirectory() as tmp:
    if "--bench" in sys.argv:
        bench(Path(tmp))
    else:
        suite(Path(tmp))
        legacy_suite(Path(tmp))
        trace_suite(Path(tmp))
        if "--sampler" in sys.argv:
            sampler_suite(Path(tmp), sys.argv[sys.argv.index("--sampler") + 1])
