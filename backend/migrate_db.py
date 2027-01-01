"""Explicit additive upgrades for an existing database; run after init_db.py."""

# - Filesystem path objects.
from pathlib import Path

# - Database models, sessions, and queries.
from sqlalchemy import inspect
# - Project database connection and sessions.
from database import engine


# === Method: upgrade ===
# Adds missing planning columns using the existing SQL migration.
# Input connection: Open connection supplied by SQLAlchemy.
# Returns: bool.
def upgrade(connection) -> bool:
    # - Column names from database inspection.
    # - Comprehension: Build collection using loop.
    columns = {c["name"] for c in inspect(connection).get_columns("planning_periods")}
    # - Check selected planning period.
    if {"from_date", "to_date", "is_selected"} <= columns:
        # - Return this fixed result.
        return False
    # - Migration SQL read from file.
    source = (
        # - Read and validate URL identifier.
        Path(__file__).parent / "migrations" / "001_planning_dates.sql"
    # - encoding='utf-8': Text file character encoding.
    ).read_text(encoding="utf-8")
    # The caller owns the transaction; retain the DO block as one driver command.
    # - Request data or parsed response.
    # - join(): Join rows with matching identifiers.
    body = "\n".join(
        line
        for line in source.splitlines()
        if line.strip() not in {"BEGIN;", "COMMIT;"}
    )
    # - Run SQL through database driver.
    connection.exec_driver_sql(body)
    # - Return this fixed result.
    return True


# - Run only when launched directly.
if __name__ == "__main__":
    # - Commit together; rollback on error.
    with engine.begin() as connection:
        # - Whether migration added missing fields.
        changed = upgrade(connection)
    # - Show result in terminal.
    print("Planning schema upgraded." if changed else "Schema already current.")
