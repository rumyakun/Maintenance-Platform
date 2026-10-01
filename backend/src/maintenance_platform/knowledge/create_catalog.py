"""One-time creation of the fixed synthetic SQLite search catalog."""

from __future__ import annotations

import argparse

from .sqlite_repository import create_synthetic_catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a new synthetic-only catalog")
    parser.add_argument("path", help="new .sqlite3 file; existing files are never overwritten")
    args = parser.parse_args()
    create_synthetic_catalog(args.path)


if __name__ == "__main__":
    main()
