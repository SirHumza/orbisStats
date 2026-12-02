"""Small targeted mutants; a passing mutant means that guard is untested."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile

checker = Path("tests/check.py").resolve()
source = Path("src/main.c").read_text()
mutants = {
    "trusted interval counted": ("if (trusted) { if (!sum(&s->active,wd))", "if (trusted) { if (!sum(&s->active,0))"),
    "backward jump marked unknown": ("s->unknown_unbounded=true;", "s->unknown_unbounded=false;"),
    "duplicate close is idempotent": ("            return 0;\n    }\n    if(!apply", "            return 1;\n    }\n    if(!apply"),
    "torn tail quarantined": ("l->torn&&ftruncate", "false&&l->torn&&ftruncate"),
    "suspend gap excluded": ("!s->paused&&e->k!=RESUME&&mono_ok", "mono_ok"),
    "guest records nothing": ('!strcmp(argv[3],"guest")||!strcmp(argv[3],"unknown")) return 0;', '!strcmp(argv[3],"guest")||!strcmp(argv[3],"unknown")) return 1;'),
    "private title excluded": ("s->id&&!hidden(l,s->title);", "s->id&&(hidden(l,s->title)||!hidden(l,s->title));"),
}
with tempfile.TemporaryDirectory() as tmp:
    temp = Path(tmp)
    for name, (before, after) in mutants.items():
        assert source.count(before) == 1, name
        code, exe = temp / "mutant.c", temp / "mutant"
        code.write_text(source.replace(before, after))
        subprocess.run([*shlex.split(os.environ.get("CC", "cc")), "-std=c11",
                        "-O2", "-Isrc", str(code), "src/sampler.c", "-o", str(exe)], check=True)
        p = subprocess.run([sys.executable, str(checker), str(exe)], capture_output=True, text=True)
        assert p.returncode != 0 and "AssertionError" in p.stderr, (name, p.stderr)
        print(f"ok: tests rejected mutant ({name})")
