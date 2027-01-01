# - Command-line argument parsing.
import argparse

# - Project database table classes.
# - Register all model definitions.
import models
# - Project database connection and sessions.
from database import Base, engine
# - Database models, sessions, and queries.
from sqlalchemy import create_mock_engine


# === Method: schema_sql ===
# Builds PostgreSQL table SQL without opening a database connection.
# Inputs: No arguments from caller.
# Returns: str.
def schema_sql() -> str:
    """Export PostgreSQL DDL without connecting to or changing a database."""
    # - Collected SQL creation statements.
    statements = [
        "-- Generated from backend/models.py. Review before execution.",
        "BEGIN;",
    ]

    # === Method: collect ===
    # Converts a table creation statement into SQL and saves its text.
    # Input statement: SQL statement supplied by SQLAlchemy.
    # Input args: Extra positional arguments from caller.
    # Input kwargs: Extra named arguments from caller.
    def collect(statement, *args, **kwargs):
        # - Add item to this list.
        # - str(): Convert value to text.
        statements.append(str(statement.compile(dialect=target.dialect)).strip() + ";")

    # - Destination object or log directory.
    target = create_mock_engine("postgresql+psycopg://", collect)
    # - Create missing model tables.
    Base.metadata.create_all(target)
    # - Return the computed result.
    # - join(): Join rows with matching identifiers.
    return "\n\n".join([*statements, "COMMIT;", ""])


# - Run only when launched directly.
if __name__ == "__main__":
    # - Command-line argument reader.
    parser = argparse.ArgumentParser(
        # - description: Human-readable field description.
        description="Create missing tables or export PostgreSQL DDL."
    )
    parser.add_argument(
        "--sql",
        # - action='store_true': Requested control or exchange action.
        action="store_true",
        # - help: Command-line option help.
        help="Print SQL only; do not connect to a database.",
    )
    # - Parsed command-line options.
    options = parser.parse_args()
    # - Choose SQL export without database.
    if options.sql:
        # - Show result in terminal.
        print(schema_sql())
    else:
        # - Create missing model tables.
        # - bind: Database engine or connection.
        Base.metadata.create_all(bind=engine)
        # - Project API configuration helpers.
        from config import load_config

        # - Check optional test picker flag.
        if load_config().dev_account_picker:
            # - Optional isolated test-password storage.
            from dev_login import create_table

            # - Create optional test-password table.
            create_table(engine)
        # - Show result in terminal.
        print("Table initialization completed. Existing tables are not migrated.")
