"""Explicit additive upgrades for an existing database; run after init_db.py."""

from pathlib import Path

from sqlalchemy import inspect
from database import engine


def upgrade(connection) -> bool:
    columns = {c["name"] for c in inspect(connection).get_columns("planning_periods")}
    if {"from_date", "to_date", "is_selected"} <= columns:
        return False
    source = (
        Path(__file__).parent / "migrations" / "001_planning_dates.sql"
    ).read_text(encoding="utf-8")
    # The caller owns the transaction; retain the DO block as one driver command.
    body = "\n".join(
        line
        for line in source.splitlines()
        if line.strip() not in {"BEGIN;", "COMMIT;"}
    )
    connection.exec_driver_sql(body)
    return True


if __name__ == "__main__":
    with engine.begin() as connection:
        changed = upgrade(connection)
    print("Planning schema upgraded." if changed else "Schema already current.")
