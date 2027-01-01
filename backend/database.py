# - prostredi: prihlasovaci udaje z docker compose
# - prace se systemem a prostredim
import os
# - specialni typy kolekci
from collections.abc import Iterator

# - databazove modely, relace a dotazy
from sqlalchemy import URL, create_engine
# - databazove modely, relace a dotazy
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# - pripojovaci adresa z promenne prostredi
database_url = URL.create(
    # - drivername='postgresql+psycopg': typ databaze a pouzity ovladac
    drivername="postgresql+psycopg",
    # - username: prihlasovaci jmeno do databaze
    username=os.environ["DB_USER"],
    # - password: odeslane heslo k uctu
    password=os.environ["DB_PASSWORD"],
    # - host: adresa databazoveho serveru
    host=os.environ["DB_HOST"],
    # - port: port databazoveho serveru
    # - int(): prevede hodnotu na cele cislo
    port=int(os.environ["DB_PORT"]),
    # - database: nazev databaze
    database=os.environ["DB_NAME"],
)

# - spravce pripojeni k databazi
# - pool_pre_ping=true: overi spojeni pred dalsim pouzitim
# - hide_parameters=true: skryje hodnoty parametru sql
engine = create_engine(database_url, pool_pre_ping=True, hide_parameters=True)

# - tovarna vytvarejici databazove relace
# - bind: databazovy engine nebo pripojeni
SessionLocal = sessionmaker(bind=engine)


# === trida: Base ===
# poskytuje sdilena metadata sqlalchemy pro vsechny databazove modely.
class Base(DeclarativeBase):
    # - zdedi chovani bez dalsi implementace
    pass


# === metoda: get_db ===
# otevre databazovou relaci a po dokonceni pozadavku ji zavre.
# vstupy: volajici nepredava zadne argumenty
# vraci: iterator poskytujici databazovou relaci
def get_db() -> Iterator[Session]:
    # - otevre relaci pomoci tovarny
    with SessionLocal() as db:
        # - poskytne prostredek do dokonceni volajiciho
        yield db
