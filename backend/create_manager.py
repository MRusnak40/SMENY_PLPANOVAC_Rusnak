# - skryte zadani hesla v terminalu
from getpass import getpass

# - databazove modely, relace a dotazy
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
# - pomocne funkce validace a schemat
from pydantic import EmailStr, TypeAdapter, ValidationError

# - pripojeni a relace projektove databaze
from database import SessionLocal
# - tridy projektovych databazovych tabulek
from models import User
# - pomocne funkce prihlaseni a relaci
from security import hash_password


# === Method: main ===
# nacte vstup z terminalu, overi jej a vytvori ucet vedouciho.
# vstupy: volajici nepredava zadne argumenty
def main():
    # - jmeno zadane v terminalu
    full_name = input("Full name: ").strip()
    # - email zbaveny okrajnich mezer a sjednoceny na mala pismena
    email = input("Email: ").strip().lower()
    # - zadane nebo testem dodane heslo
    password = getpass("Password: ")
    # - opakujici zadani hesla z terminalu
    confirmation = getpass("Confirm password: ")

    # - overi pocet, velikost nebo jedinecnost
    # - len(): spocita znaky nebo polozky
    if not full_name or len(full_name) > 150:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Name must contain 1–150 characters.")

    # - zachyti ocekavane chyby operace
    try:
        # - email zbaveny okrajnich mezer a sjednoceny na mala pismena
        # - str(): prevede hodnotu na text
        email = str(TypeAdapter(EmailStr).validate_python(email))
    # - zachyti neplatna vstupni data
    except ValidationError:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Enter a valid email address.") from None
    # - overi pocet, velikost nebo jedinecnost
    # - len(): spocita znaky nebo polozky
    if len(email) > 254:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Enter an email address.")

    # - overi delku zadaneho hesla
    # - len(): spocita znaky nebo polozky
    if len(password) < 8:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Use at least 8 characters.")
    # - overi delku zadaneho hesla
    # - len(): spocita znaky nebo polozky
    if len(password) > 1024:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Use at most 1024 characters.")

    # - vyzaduje shodu obou hesel
    if password != confirmation:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit("Passwords do not match.")

    # - zachyti ocekavane chyby operace
    try:
        # - potvrdi celek; pri chybe vrati zmeny
        with SessionLocal.begin() as session:
            # - nacteny nebo nove vytvareny ucet
            user = User(
                # - full_name: cele jmeno uzivatele uctu
                full_name=full_name,
                # - email: emailova adresa uctu
                email=email,
                # - password_hash: ulozeny otisk hesla
                password_hash=hash_password(password),
                # - role='manager': role urcujici opravneni uctu
                role="manager",
                # - is_active=true: priznak aktivniho uctu
                is_active=True,
            )
            # - prida zaznam do databazove relace
            session.add(user)
    # - zachyti poruseni databazovych omezeni
    except IntegrityError:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit(
            # - text chybove zpravy pro tuto podminku
            "Account creation failed. Check whether the email is already used."
        # - nezobrazi puvodni vnorenou vyjimku
        ) from None
    # - zachyti selhani databazove operace
    except SQLAlchemyError:
        # - ukonci prikaz s chybovou zpravou
        raise SystemExit(
            # - text chybove zpravy pro tuto podminku
            "Database unavailable. Check configuration and initialize tables."
        # - nezobrazi puvodni vnorenou vyjimku
        ) from None

    # - vypise vysledek do terminalu
    print("Management account created.")


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - spusti interaktivni vytvoreni uctu vedouciho
    main()
