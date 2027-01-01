# - cteni argumentu prikazove radky
import argparse

# - tridy projektovych databazovych tabulek
# - zaregistruje definice vsech modelu
import models
# - pripojeni a relace projektove databaze
from database import Base, engine
# - databazove modely, relace a dotazy
from sqlalchemy import create_mock_engine




# ****************************************************************************
# *** povinne [p13.17] | vytvoreni databazoveho schematu ***
# otazka: kde je sql pro vytvoreni databaze?
# - sqlalchemy prelozi models.py do postgresql ddl bez pripojeni k databazi.
# - vystup v backend/schema.sql je uzavren v transakci; existujici databazi upravuje migrate_db.py -> upgrade.
# ****************************************************************************

# === metoda: schema_sql ===
# sestavi sql pro tabulky postgresql bez otevreni databazoveho spojeni.
# vstupy: volajici nepredava zadne argumenty
# vraci: textova hodnota
def schema_sql() -> str:
    """export definic tabulek postgresql bez pripojeni k databazi a bez zmen databaze."""
    # - shromazdene prikazy pro vytvoreni databaze
    statements = [
        # - textova hodnota zapsana primo v kodu
        "-- vytvoreno z backend/models.py; pred spustenim zkontroluj.",
        # - sql zacatek spolecne transakce
        "BEGIN;",
    ]

    # === metoda: collect ===
    # prevede prikaz vytvoreni tabulky na sql a ulozi jeho text.
    # vstup statement: sql prikaz dodany sqlalchemy
    # vstup args: dalsi pozicni argumenty od volajiciho
    # vstup kwargs: dalsi pojmenovane argumenty od volajiciho
    def collect(statement, *args, **kwargs):
        # - prida polozku do seznamu
        # - str(): prevede hodnotu na text
        statements.append(str(statement.compile(dialect=target.dialect)).strip() + ";")

    # - engine pouze preklada sql, neotevira spojeni
    target = create_mock_engine("postgresql+psycopg://", collect)
    # - vytvori chybejici tabulky modelu
    Base.metadata.create_all(target)
    # - vrati vypocitanou hodnotu
    # - join(): spoji texty prazdnym radkem
    return "\n\n".join([*statements, "COMMIT;", ""])


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - zpracovatel argumentu prikazove radky
    parser = argparse.ArgumentParser(
        # - description: textovy popis pole
        description="Create missing tables or export PostgreSQL DDL."
    )
    # - prida volbu exportu sql bez pripojeni
    parser.add_argument(
        # - textova hodnota zapsana primo v kodu
        "--sql",
        # - action='store_true': pritomnost prepinace nastavi true
        action="store_true",
        # - help: napoveda argumentu prikazu
        help="Print SQL only; do not connect to a database.",
    )
    # - zpracovane argumenty prikazove radky
    options = parser.parse_args()
    # - zvoli export sql bez pripojeni
    if options.sql:
        # - vypise vysledek do terminalu
        print(schema_sql())
    # - jinak se provede tato nahradni vetev
    else:
        # - vytvori chybejici tabulky modelu
        # - bind: databazovy engine nebo pripojeni
        Base.metadata.create_all(bind=engine)
        # - pomocne funkce konfigurace api
        from config import load_config

        # - overi zapnuti vyberu vyvojoveho uctu
        if load_config().dev_account_picker:
            # - volitelne oddelene uloziste vyvojovych hesel
            from dev_login import create_table

            # - vytvori volitelnou tabulku vyvojovych hesel
            create_table(engine)
        # - vypise vysledek do terminalu
        print("Table initialization completed. Existing tables are not migrated.")
