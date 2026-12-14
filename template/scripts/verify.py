"""Run every project check, show each result, keep going after failures.

Exit code is non-zero if any check failed. Standard library only. Run it with the
worktree's own interpreter (e.g. .venv\\Scripts\\python scripts\\verify.py) so the checks
use this worktree's environment, never the root checkout's.
"""
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]

# --- Config: one (label, command, working directory) per check ----------------
CHECKS = [
    ("Tests", [sys.executable, "-m", "pytest", "-q"], ROOT),
    # {{ add lint, type checks, smoke runs, e.g.
    #    ("Lint", [sys.executable, "-m", "ruff", "check", "."], ROOT), }}
]
# -------------------------------------------------------------------------------


def main() -> int:
    results = []
    for label, command, cwd in CHECKS:
        print(f"\n{label}: {subprocess.list2cmdline(command)} (cwd: {cwd})", flush=True)
        start = time.monotonic()
        try:
            code = subprocess.run(command, cwd=cwd).returncode
        except OSError as exc:
            print(str(exc), file=sys.stderr)
            code = 127
        results.append((label, code, time.monotonic() - start))
    print("\nVerification results:")
    for label, code, elapsed in results:
        print(f"{'PASS' if code == 0 else 'FAIL'} {label}: exit {code}, {elapsed:.1f}s")
    return int(any(code != 0 for _, code, _ in results))


if __name__ == "__main__":
    sys.exit(main())
