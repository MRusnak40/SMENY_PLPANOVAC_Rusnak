"""vylozene doplneni existujici databaze; spousti se po init_db.py."""

# - objekty cest k souborum
from pathlib import Path

# - databazove modely, relace a dotazy
from sqlalchemy import inspect
# - pripojeni a relace projektove databaze
from database import engine


# === Method: upgrade ===
# doplni chybejici sloupce planovani pomoci existujici sql migrace.
# vstup connection: otevrene pripojeni dodane sqlalchemy
# vraci: pravdivostni hodnota true nebo false
def upgrade(connection) -> bool:
    # - nazvy sloupcu ze zjistene struktury databaze
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    columns = {c["name"] for c in inspect(connection).get_columns("planning_periods")}
    # - overi zvolene planovaci obdobi
    if {"from_date", "to_date", "is_selected"} <= columns:
        # - vrati tuto pevnou hodnotu
        return False
    # - sql migrace nactene ze souboru
    source = (
        # - nacte a overi identifikator z adresy
        Path(__file__).parent / "migrations" / "001_planning_dates.sql"
    # - encoding='utf-8': kodovani textoveho souboru
    ).read_text(encoding="utf-8")
    # transakci vlastni volajici; blok do zustava jedinym prikazem ovladace.
    # - data pozadavku nebo rozebrana odpoved
    # - join(): spoji radky sql textu
    body = "\n".join(
        # - zachovany radek pripravovaneho sql textu
        line
        # - cyklus dodava dalsi polozku vytvarene kolekce
        for line in source.splitlines()
        # - textova hodnota zapsana primo v kodu
        if line.strip() not in {"BEGIN;", "COMMIT;"}
    )
    # - provede sql pres databazovy ovladac
    connection.exec_driver_sql(body)
    # - vrati tuto pevnou hodnotu
    return True


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - potvrdi celek; pri chybe vrati zmeny
    with engine.begin() as connection:
        # - priznak doplneni chybejicich poli migraci
        changed = upgrade(connection)
    # - vypise vysledek do terminalu
    print("Planning schema upgraded." if changed else "Schema already current.")
