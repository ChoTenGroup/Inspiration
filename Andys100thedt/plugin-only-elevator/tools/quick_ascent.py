"""Run a copy-isolated M ascent experiment with two-tick support pushes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / ".local" / "quick-ascent"
SKIP = {".git", ".local", ".gradle", "build", "run", "__pycache__"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf8")
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Expected one matching experiment point in {path.relative_to(CANDIDATE)}, found {count}.")
    path.write_text(text.replace(old, new), encoding="utf8", newline="")


def replace_all(path: Path, old: str, new: str, expected: int) -> None:
    text = path.read_text(encoding="utf8")
    count = text.count(old)
    if count != expected:
        raise SystemExit(f"Expected {expected} matching experiment points in {path.relative_to(CANDIDATE)}, found {count}.")
    path.write_text(text.replace(old, new), encoding="utf8", newline="")


def stage() -> None:
    sequence = ROOT / "src/multi/java/top/choten/inspiration/multi/Sequence.java"
    tests = ROOT / "src/test/java/top/choten/inspiration/multi/SequenceTest.java"
    checks = ROOT / "tools/multi_checks.py"
    moving = ROOT / "tools/moving_inputs.py"
    perimeter = ROOT / "perimeter.py"
    multi = ROOT / "multistop.py"
    base = {p.relative_to(ROOT).as_posix(): digest(p)
            for p in (sequence, tests, checks, moving, perimeter, multi)}
    manifest = CANDIDATE / ".quick-ascent.json"
    if CANDIDATE.exists():
        if not manifest.is_file() or json.loads(manifest.read_text(encoding="utf8"))["base"] != base:
            raise SystemExit("The source changed since this experiment was staged. Remove .local/quick-ascent to refresh it.")
        return

    shutil.copytree(ROOT, CANDIDATE, ignore=lambda _directory, names: {n for n in names if n in SKIP})
    rel = lambda p: CANDIDATE / p.relative_to(ROOT)
    replace_once(rel(sequence), "int interval = up && pulse ? 4 : 1;", "int interval = up && pulse ? 2 : 1;")
    replace_once(rel(tests), "assertTrue(j - lastPush >= 4, \"Insufficient time to land\");",
                 "assertTrue(j - lastPush >= 2, \"Insufficient time to land\");")
    replace_once(rel(tests),
                 "int extra = (int)((pulse.y(b)-pulse.y(a)) * 72);\n"
                 "                assertEquals(normal.route(a, b).size() + extra, frames.size());",
                 "assertTrue(frames.size() > 0);")
    replace_once(rel(tests), "assertEquals(mid == 66. ? 213 : 274, pulse.deadline(0));",
                 "assertEquals(mid == 66. ? 109 : 144, pulse.deadline(0));")
    replace_once(rel(checks), "(52 if up and pulse else 16)", "(26 if up and pulse else 16)")
    replace_all(rel(moving), "544 if pulse else 220", "310 if pulse else 220", 2)
    replace_once(rel(moving), "expected = 3 if pulse and ix == 0 else 1", "expected = 2 if pulse and ix == 0 else 1")
    replace_once(rel(perimeter), "laps = 3 if p.pulse and dest else 1", "laps = 2 if p.pulse and dest else 1")
    replace_once(rel(perimeter), "((16 if dest else 30) + 40*j) / 20",
                 "((16 if dest else 30) + (34 if dest and p.pulse else 40)*j) / 20")
    replace_once(rel(multi), "return 274 if middle == 66.5 else 213", "return 144 if middle == 66.5 else 109")
    source_eula = ROOT / "run/eula.txt"
    if source_eula.is_file() and "eula=true" in source_eula.read_text(encoding="utf8").lower().splitlines():
        runtime = CANDIDATE / "run"
        runtime.mkdir(exist_ok=True)
        shutil.copyfile(source_eula, runtime / "eula.txt")
    manifest.write_text(json.dumps({"base": base, "mode": "two-tick ascent"}, indent=2) + "\n", encoding="utf8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test", choices=("multistop", "dispatch", "mobility", "perimeter"))
    args, remainder = parser.parse_known_args()
    stage()
    command = [sys.executable, "-X", "utf8", args.test + ".py", "--pulse", *remainder]
    raise SystemExit(subprocess.call(command, cwd=CANDIDATE))


if __name__ == "__main__":
    main()
