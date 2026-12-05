"""Falla si algún notebook versionado incluye salidas de ejecución."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from job_helper.application.notebook_commit_guard import (  # noqa: E402
    find_notebook_violations_under,
)


def main() -> int:
    violations = find_notebook_violations_under(_ROOT)
    if not violations:
        return 0
    for message in violations:
        print(message, file=sys.stderr)
    print(
        "Limpia las salidas (Cell → All Output → Clear) antes de commitear.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
