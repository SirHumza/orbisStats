"""Black-box checks with synthetic IDs and no PS4, network, or account."""
import hashlib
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
