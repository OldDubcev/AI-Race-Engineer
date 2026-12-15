"""Run each unit-test module in its own Python interpreter on Windows.

Windows Tcl/Tk interpreters are thread-affine. Running dozens of distinct Tk
roots in the same process, then later exercising real background socket/SQLite
workers, can trigger Tcl_AsyncDelete from garbage collection of an old root.
A subprocess per test module preserves *all tests*, real Tk and worker threads,
while giving each module production-like single-interpreter ownership.
A crashing module still fails the CI job, with its exact stderr.
"""
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted((ROOT / "tests").glob("test_*.py"))
assert len(FILES) >= 60, "Unexpected test discovery regression"

def main():
    total, skipped = 0, 0
    started = time.monotonic()
    for path in FILES:
        args = [sys.executable, "-m", "unittest", "discover",
                "-s", "tests", "-p", path.name, "-v"]
        try:
            result = subprocess.run(
                args, cwd=ROOT, capture_output=True, text=True,
                errors="replace", timeout=180, check=False)
        except subprocess.TimeoutExpired as e:
            print(f"TIMEOUT {path.name}: {e}", file=sys.stderr, flush=True)
            return 1
        output = result.stdout + "\n" + result.stderr
        match = re.search(r"Ran (\d+) tests? in", output)
        if result.returncode or not match or not re.search(
                r"^OK(?: \(skipped=\d+\))?$", output, re.MULTILINE):
            print(f"FAIL {path.name} exit={result.returncode}",
                  file=sys.stderr, flush=True)
            print(output[-18000:], file=sys.stderr, flush=True)
            return 1
        count = int(match.group(1))
        total += count
        skip = re.search(r"OK \(skipped=(\d+)\)", output)
        skipped += int(skip.group(1)) if skip else 0
        print(f"PASS {path.name}: {count} tests", flush=True)
    if total < 600:
        print(f"Discovered only {total} unit tests", file=sys.stderr)
        return 1
    print(f"Ran {total} tests in {time.monotonic()-started:.3f}s")
    print("OK" + (f" (skipped={skipped})" if skipped else ""))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
