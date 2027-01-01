# - Environment: Credentials supplied by Docker Compose.
# - Operating system and environment helpers.
import os
# - Specialized collection types.
from collections.abc import Iterator

# - Database models, sessions, and queries.
from sqlalchemy import URL, create_engine
# - Database models, sessions, and queries.
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# - Connection URL from environment.
database_url = URL.create(
    # - drivername='postgresql+psycopg': Database dialect and driver.
    drivername="postgresql+psycopg",
    # - username: Database login user.
    username=os.environ["DB_USER"],
    # - password: Submitted account password.
    password=os.environ["DB_PASSWORD"],
    # - host: Database server address.
    host=os.environ["DB_HOST"],
    # - port: Database server port.
    # - int(): Convert to whole number.
    port=int(os.environ["DB_PORT"]),
    # - database: Database name.
    database=os.environ["DB_NAME"],
)

# - Database connection manager.
# - pool_pre_ping=True: Check connection before reuse.
# - hide_parameters=True: Hide SQL parameter values.
engine = create_engine(database_url, pool_pre_ping=True, hide_parameters=True)

# - Application database session factory.
# - bind: Database engine or connection.
SessionLocal = sessionmaker(bind=engine)


# === Class: Base ===
# Provides shared SQLAlchemy metadata for all database models.
class Base(DeclarativeBase):
    # - Inherit behavior without extra implementation.
    pass


# === Method: get_db ===
# Opens one database session and closes it after the request.
# Inputs: No arguments from caller.
# Returns: Iterator[Session].
def get_db() -> Iterator[Session]:
    # - Open session from session factory.
    with SessionLocal() as db:
        # - Provide resource until caller finishes.
        yield db
