"""Check that a fresh run's tables match the committed reference tables.

Text must match exactly and numbers to a relative tolerance of 1e-4 (absolute 1e-9), so
platform-level floating-point noise, such as in p-values below 1e-11, does not count as a change.

Usage: python scripts/compare_tables.py reports/tables docs/reference/tables
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd


def compare(fresh: Path, reference: Path) -> list[str]:
    problems = []
    fresh_names = {path.name for path in fresh.glob("*.csv")}
    reference_names = {path.name for path in reference.glob("*.csv")}
    for name in sorted(fresh_names ^ reference_names):
        problems.append(f"{name}: present in only one folder")
    for name in sorted(fresh_names & reference_names):
        a, b = pd.read_csv(fresh / name), pd.read_csv(reference / name)
        if a.shape != b.shape or list(a.columns) != list(b.columns):
            problems.append(f"{name}: different shape or columns")
            continue
        for column in a.columns:
            x, y = a[column], b[column]
            if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
                same = np.isclose(x, y, rtol=1e-4, atol=1e-9, equal_nan=True).all()
            else:
                same = x.astype(str).equals(y.astype(str))
            if not same:
                problems.append(f"{name}: column {column!r} differs")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    problems = compare(Path(argv[0]), Path(argv[1]))
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print("Reference tables are out of date: run `make reference`.", file=sys.stderr)
        return 1
    print("Reference tables are up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
