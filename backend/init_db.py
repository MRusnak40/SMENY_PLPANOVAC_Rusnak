import argparse

import models  # Register all model definitions.
from database import Base, engine
from sqlalchemy import create_mock_engine


def schema_sql() -> str:
    """Export PostgreSQL DDL without connecting to or changing a database."""
    statements = [
        "-- Generated from backend/models.py. Review before execution.",
        "BEGIN;",
    ]

    def collect(statement, *args, **kwargs):
        statements.append(str(statement.compile(dialect=target.dialect)).strip() + ";")

    target = create_mock_engine("postgresql+psycopg://", collect)
    Base.metadata.create_all(target)
    return "\n\n".join([*statements, "COMMIT;", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Create missing tables or export PostgreSQL DDL."
    )
    parser.add_argument(
        "--sql",
        action="store_true",
        help="Print SQL only; do not connect to a database.",
    )
    options = parser.parse_args()
    if options.sql:
        print(schema_sql())
    else:
        Base.metadata.create_all(bind=engine)
        print("Table initialization completed. Existing tables are not migrated.")
