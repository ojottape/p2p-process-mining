"""Run each statement of a SQL file against the events view and print the results.

Usage:
    uv run python scripts/run_sql.py sql/01_overview.sql
"""

import sys
from pathlib import Path

from p2p.load import connect


def statements(sql: str) -> list[str]:
    """Split a SQL file on ';', dropping comment-only chunks."""
    parts = []
    for chunk in sql.split(";"):
        code = "\n".join(
            line for line in chunk.splitlines() if not line.strip().startswith("--")
        ).strip()
        if code:
            parts.append(code)
    return parts


def main(path: str) -> None:
    # DuckDB prints tables with box-drawing characters and the Windows console (cp1252) chokes on them
    sys.stdout.reconfigure(encoding="utf-8")
    con = connect()
    for stmt in statements(Path(path).read_text(encoding="utf-8")):
        print(con.sql(stmt))


if __name__ == "__main__":
    main(sys.argv[1])
