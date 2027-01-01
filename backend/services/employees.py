"""overene ucty zamestnancu, kvalifikace a nastaveni spoluprace."""
# - vstupy: hodnota dodana volajicim routerem

# - databazove modely, relace a dotazy
from sqlalchemy.orm import Session

# - tridy projektovych databazovych tabulek
from models import User
# - schemata vstupu a odpovedi projektu
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import func, select
# - tridy zaznamu projektovych databazovych tabulek
from models import Employee
# - otisky hesel a prevod casu prihlasovacich relaci
from security import hash_password
# - projektove sluzby obchodnich operaci
from services import data as shared




# ****************************************************************************
# *** povinne [p02.01, p02.05, p02.08, p02.09, p02.11 az p02.13] | novy zamestnanec ***
# otazka: kde se zalozi ucet a osobni pravidla?
# - hash_password vytvori otisk hesla.
# - shared.replace_employee_relations ulozi kvalifikace, vazby a limity.
# - shared.stale oznaci vstupy aktivnich vypoctu za zastarale.
# ****************************************************************************

# === metoda: create_employee ===
# vytvori zamestnance z overeneho vstupu a uctu vedouciho.
# vstup db: otevrena databazova relace od volajiciho
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup actor: prihlaseny ucet od volajiciho routeru
# vraci: schema odpovedi zamestnance
def create_employee(db: Session, data: EmployeeCreate, actor: User) -> EmployeeResponse:
    """vytvori ucet a zamestnance, otisk hesla a vazby kvalifikaci a spoluprace.

        odeslanim uctu do databaze ziska id, ktere pouzije i pro zamestnance.
        overi vsechny propojene kolegy a tydenni limity, jednou potvrdi transakci
        a vrati data pro frontend. novy ucet ma vzdy roli staff.
        dotcene bezici i pozastavene vypocty oznaci za zastarale."""
    # - provede overenou operaci sluzby
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - overi, zda email uz existuje bez rozliseni velikosti
    if db.scalar(select(User.id).where(func.lower(User.email) == str(data.email).lower())):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Tento e-mail už používá jiný účet.")
    # - vytvori ucet zamestnance s otiskem hesla
    user = User(email=str(data.email).lower(), full_name=data.name, role="staff",
                # - is_active: priznak povoleneho uctu
                # - password_hash: otisk hesla misto puvodniho textu
                is_active=data.active, password_hash=hash_password(data.password.get_secret_value()))
    # - prida zaznam do databazove relace
    db.add(user)
    # - ziska spolecny identifikator uctu a zamestnance
    db.flush()
    # - prida zaznam do databazove relace
    db.add(Employee(user_id=user.id, profession=data.profession, profession_type=data.profession_type,
                    # - min_shifts: osobni minimum smen za tyden
                    # - max_shifts: osobni maximum smen za tyden
                    # - max_hours: osobni maximum hodin za tyden
                    min_shifts=data.min_shifts, max_shifts=data.max_shifts, max_hours=data.max_hours))
    # - odesle zmeny, transakci ponecha otevrenou
    db.flush()
    # - ulozi vazby kvalifikaci a spoluprace
    shared.replace_employee_relations(db, user.id, data)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
    # - vrati pripraveny vysledek
    return next(row for row in shared.employees(db, True) if row.id == str(user.id))




# ****************************************************************************
# *** povinne [p02.02, p02.03, p02.06] | uprava a deaktivace ***
# otazka: kde se zamestnanec upravi nebo deaktivuje?
# - active=false vypne ucet; bod p02.03 dovoluje odebrani nebo deaktivaci.
# - replace_employee_relations nahradi overene kvalifikace, limity a spolupraci.
# - zmeny se potvrdi spolecne; fyzicke smazani zamestnance aplikace nenabizi.
# ****************************************************************************

# === metoda: update_employee ===
# aktualizuje vybraneho zamestnance pouze dodanymi poli.
# vstup db: otevrena databazova relace od volajiciho
# vstup employee_id: identifikator zaznamu dodany volajicim
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup actor: prihlaseny ucet od volajiciho routeru
# vraci: schema odpovedi zamestnance
def update_employee(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: Session, employee_id: int, data: EmployeePatch, actor: User
# - sipka urcuje typ vracene hodnoty
) -> EmployeeResponse:
    """pouzije jen vylozene dodana pole; null u limitu obnovi globalni vychozi hodnoty.

        prazdne heslo nebo none ponecha stavajici otisk. propojene radky meni
        v jedne transakci, odmitne vazbu na sebe a rozpornou spolupraci
        a oznaci dotcene vypocty za zastarale. zmena hesla, role a emailu
        zneplatni prihlasovaci relace."""
    # - provede overenou operaci sluzby
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - nacte ucet a zamkne jej pro upravu
    user = db.scalar(select(User).where(User.id == employee_id).with_for_update())
    # - dohleda osobni udaje vybraneho zamestnance
    employee = db.get(Employee, employee_id)
    # - overi chybejici data
    if user is None or employee is None or user.role != "staff":
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Zaměstnanec nebyl nalezen.")
    # - aktualni ulozene udaje zamestnance
    current = next(row for row in shared.employees(db, True) if row.id == str(employee_id))
    # - pouze vylozene dodana pole aktualizace
    changes = data.model_dump(exclude_unset=True)
    # - vyjme volitelne heslo ze seznamu zmen
    password = changes.pop("password", None)
    # - znovu overi ulozene a zmenene hodnoty
    complete = shared.validated(EmployeePatch, {
        # - exclude: pole vynechana pri prevodu modelu
        **current.model_dump(exclude={"id"}), **changes,
        # - textova hodnota zapsana primo v kodu
        "password": password,
    })
    # - hleda stejny email u jineho uctu
    if db.scalar(select(User.id).where(func.lower(User.email) == str(complete.email).lower(), User.id != employee_id)):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Tento e-mail už používá jiný účet.")
    # - zapise overeny email, jmeno a aktivaci
    user.email, user.full_name, user.is_active = str(complete.email).lower(), complete.name, complete.active
    # - heslo meni pouze pri neprazdnem zadani
    if password:
        # - nahradi otisk pouze pri zmene hesla
        user.password_hash = hash_password(password.get_secret_value())
    # - projde osobni profesni a pracovni udaje
    for key in ("profession", "profession_type", "min_shifts", "max_shifts", "max_hours"):
        # - zkopiruje overeny atribut do objektu zamestnance
        setattr(employee, key, getattr(complete, key))
    # - ulozi vazby kvalifikaci a spoluprace
    shared.replace_employee_relations(db, employee_id, complete)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
    # - vrati pripraveny vysledek
    return next(row for row in shared.employees(db, True) if row.id == str(employee_id))
