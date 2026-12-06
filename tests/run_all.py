"""Run every test_*.py in this folder; exit 1 when one fails.

Each test is a plain script on a bare Home Assistant instance: it prints
PASS / FAIL lines and ends with ALL PASS (or SOME FAILED). A test fails when
it prints FAIL, raises (Traceback) or exits with an error.

Tests run in parallel (one process per CPU core by default); every test is a
separate process with its own Home Assistant instance, so they don't share
state. Results are printed in alphabetical order.

    python tests/run_all.py            # all
    python tests/run_all.py lux need   # only the tests whose name contains "lux" or "need"
    python tests/run_all.py -j 1       # one at a time
    RC_COVERAGE=1 python tests/run_all.py   # under coverage.py (CI measures with the pytest tests)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
TIMEOUT = 120  # s per test


def run_one(test: Path) -> tuple[str, bool, str, float]:
    """Run one test script; return (name, failed, output, seconds)."""
    start = time.time()
    try:
        cmd, env = [sys.executable, str(test)], None
        if os.environ.get("RC_COVERAGE"):
            root = HERE.parent
            cmd = [sys.executable, "-m", "coverage", "run", "-p", f"--source={root / 'custom_components' / 'roomcontrol'}", str(test)]
            env = {**os.environ, "COVERAGE_FILE": str(root / ".coverage")}
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, cwd=HERE, env=env)
        out = run.stdout + run.stderr
        bad = run.returncode != 0 or "Traceback" in out or any(line.startswith("FAIL") for line in out.splitlines())
    except subprocess.TimeoutExpired:
        out, bad = f"timed out after {TIMEOUT} s", True
    return test.stem, bad, out, time.time() - start


def main(args: list[str]) -> int:
    jobs = os.cpu_count() or 1
    if "-j" in args:
        i = args.index("-j")
        jobs = max(1, int(args[i + 1]))
        args = args[:i] + args[i + 2:]
    tests = sorted(HERE.glob("test_*.py"))
    if args:
        tests = [t for t in tests if any(a in t.stem for a in args)]
    failed: list[tuple[str, str]] = []
    start = time.time()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        # map keeps the order, so the output reads the same as a serial run
        for name, bad, out, secs in pool.map(run_one, tests):
            print(f"{'FAIL' if bad else 'ok  '} {name} ({secs:.1f} s)", flush=True)
            if bad:
                lines = [line for line in out.splitlines() if line.startswith("FAIL") or "Error" in line or "Traceback" in line]
                failed.append((name, "\n".join(lines[:5]) or out[-500:]))
    print(f"\n{len(tests) - len(failed)} of {len(tests)} passed in {time.time() - start:.0f} s ({jobs} at a time)")
    for name, why in failed:
        print(f"\n== {name}\n{why}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
