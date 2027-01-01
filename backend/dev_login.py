"""volitelne kopie vyvojovych hesel oddelene od bezneho prihlasovani.

prihlasovani vzdy overuje otisk hesla uctu. pro odstraneni vsech citelnych
vyvojovych hesel vypni vyber vyvojoveho uctu a spust `python dev_login.py --purge`."""

# - cteni argumentu prikazove radky
import argparse

# - databazove modely, relace a dotazy
from sqlalchemy import (
    # - definice jednoho databazoveho sloupce
    Column,
    # - odkaz na klic jine tabulky
    ForeignKey,
    # - databazovy typ celeho cisla
    Integer,
    # - sdilena evidence definic tabulek
    MetaData,
    # - databazovy typ textu
    String,
    # - definice databazove tabulky
    Table,
    # - sestaveni prikazu vlozeni do databaze
    insert,
    # - sestaveni dotazu na databazove zaznamy
    select,
    # - sestaveni prikazu zmeny ulozenych zaznamu
    update,
)
# - databazove modely, relace a dotazy
from sqlalchemy.orm import Session

# - tridy projektovych databazovych tabulek
from models import User

# samostatna metadata drzi volitelnou tabulku mimo export produkcniho schematu.
# - samostatna volitelna tabulka kopii hesel
test_credentials = Table(
    # - textova hodnota zapsana primo v kodu
    "dev_login_credentials",
    # - sdilena evidence definic tabulek
    MetaData(),
    # - definice jednoho databazoveho sloupce
    Column(
        # - nazev sloupce definovaneho v databazi
        "user_id",
        # - databazovy typ celeho cisla
        Integer,
        # - ondelete='cascade': chovani pri smazani propojeneho zaznamu
        ForeignKey(User.__table__.c.id, ondelete="CASCADE"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    ),
    # - nullable=false: nepovoli databazovou hodnotu null
    Column("password", String(1024), nullable=False),
    # - nullable=false: nepovoli databazovou hodnotu null
    Column("source_password_hash", String(255), nullable=False),
)


# === Method: create_table ===
# vytvori volitelnou tabulku vyvojovych hesel, pokud dosud neexistuje.
# vstup bind: databazovy engine nebo pripojeni od volajiciho
# vraci: zadna navratova hodnota
def create_table(bind) -> None:
    # - checkfirst=true: preskoci operaci pro existujici tabulku
    test_credentials.create(bind, checkfirst=True)


# === Method: remember_password ===
# ulozi kopii overeneho hesla pro volitelny vyber vyvojoveho uctu.
# vstup db: otevrena databazova relace od volajiciho
# vstup user: objekt uctu predany volajicim
# vstup password: odeslane heslo od volajiciho
# vraci: zadna navratova hodnota
def remember_password(db: Session, user: User, password: str) -> None:
    # vola se az po overeni bezneho hesla a pri zamknutem zaznamu uzivatele.
    # - hodnoty pripravene k ulozeni
    values = {"password": password, "source_password_hash": user.password_hash}
    # - scalar(): nacte jednu hodnotu dotazu
    existing = db.scalar(
        # - where(): ponecha radky splnujici podminky
        select(test_credentials.c.user_id).where(test_credentials.c.user_id == user.id)
    )
    # - overi chybejici hodnotu
    if existing is None:
        # - provede pripraveny sql prikaz
        # - user_id: identifikator propojeneho uctu
        # - **: rozbali slovnik na pojmenovane argumenty
        db.execute(insert(test_credentials).values(user_id=user.id, **values))
    # - jinak se provede tato nahradni vetev
    else:
        # - provede pripraveny sql prikaz
        db.execute(
            # - where(): ponecha radky splnujici podminky
            update(test_credentials)
            # - id: identifikator vysledneho zaznamu
            .where(test_credentials.c.user_id == user.id)
            # - **: rozbali slovnik na pojmenovane argumenty
            .values(**values)
        )


# === Method: account_rows ===
# nacte ucty a kopie hesel odpovidajici aktualnimu otisku hesla.
# vstup db: otevrena databazova relace od volajiciho
def account_rows(db: Session):
    # po zmene hesla se prestane nabizet jeho stara kopie.
    # - provede pripraveny sql prikaz
    return db.execute(
        # - order_by(): seradi radky podle uvedenych poli
        # - outerjoin(): ponecha i radky bez propojeneho zaznamu
        select(
            # - id: identifikator vysledneho zaznamu
            User.id,
            # - cele jmeno z databazoveho uctu
            User.full_name,
            # - email: emailova adresa uctu
            User.email,
            # - opravneni z databazoveho uctu
            User.role,
            # - is_active: priznak povoleneho uctu
            User.is_active,
            # - password: testovaci puvodni heslo
            test_credentials.c.password,
        )
        # - ponecha i zaznamy bez nalezeneho propojeni
        .outerjoin(
            # - volitelna tabulka vyvojovych kopii hesel
            test_credentials,
            # - id: identifikator vysledneho zaznamu
            (test_credentials.c.user_id == User.id)
            # - password_hash: otisk hesla misto puvodniho textu
            & (test_credentials.c.source_password_hash == User.password_hash),
        )
        # - id: identifikator vysledneho zaznamu
        .order_by(User.role, User.full_name, User.id)
    )


# === Method: purge ===
# odstrani volitelnou tabulku kopii hesel a zachova bezne ucty.
# vstup bind: databazovy engine nebo pripojeni od volajiciho
# vraci: zadna navratova hodnota
def purge(bind) -> None:
    # - checkfirst=true: preskoci operaci pro existujici tabulku
    test_credentials.drop(bind, checkfirst=True)


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - pomocne funkce konfigurace api
    from config import load_config
    # - pripojeni a relace projektove databaze
    from database import engine

    # - zpracovatel argumentu prikazove radky
    parser = argparse.ArgumentParser(
        # - description: textovy popis pole
        description="Remove the optional test-password table; preserve users and hashes."
    )
    # - action='store_true': pritomnost prepinace nastavi true
    # - required=true: tento argument prikazu je povinny
    parser.add_argument("--purge", action="store_true", required=True)
    # - nacte a overi argumenty prikazu
    parser.parse_args()
    # - overi zapnuti vyberu vyvojoveho uctu
    if load_config().dev_account_picker:
        # - ukonci prikaz s navodem na vypnuti vyberu
        parser.error(
            # - textova hodnota zapsana primo v kodu
            "Disable DEV_ACCOUNT_PICKER and restart the backend before purging."
        )
    # - odstrani pouze volitelnou tabulku vyvojovych hesel
    purge(engine)
    # - vypise vysledek do terminalu
    print("Readable test-password copies removed. Normal accounts are unchanged.")
