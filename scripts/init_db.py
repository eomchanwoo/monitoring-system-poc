from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "early_warning.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
VIEWS_PATH = PROJECT_ROOT / "sql" / "views.sql"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Initialize the early warning SQLite database.")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help=f"SQLite database file path (default: {DB_PATH})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete the existing database file before recreating it.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    db_path = args.db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if args.reset and db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.executescript(VIEWS_PATH.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()

    print(f"Initialized SQLite database at: {db_path}")


if __name__ == "__main__":
    main()
