"""sdilene zavislosti databaze, prihlaseni a opravneni pro http routery."""
# - annotated: typ doplneny o metadata zavislosti
# - depends: fastapi zavola poskytujici funkci

# - typove napovedy a metadata validace
from typing import Annotated

# - webovy framework a zavislosti endpointu
from fastapi import Depends, Header, HTTPException, Path, Request
# - databazove modely, relace a dotazy
from sqlalchemy import select
# - databazove modely, relace a dotazy
from sqlalchemy.orm import Session

# - pomocne funkce konfigurace api
from config import ApiConfig
# - pripojeni a relace projektove databaze
from database import get_db
# - tridy projektovych databazovych tabulek
from models import Assignment, Schedule, Shift, User
# - pomocne funkce prihlaseni a relaci
from security import authenticated_user

# - relace dodana funkci get_db
# - fastapi zavola tuto poskytujici funkci
DbSession = Annotated[Session, Depends(get_db)]
# - overene cele cislo z adresy
# - nacte a overi identifikator z adresy
# - ge=1: nejmensi povolena hodnota vcetne
# - le=2147483647: nejvetsi povolena hodnota vcetne
RecordId = Annotated[int, Path(ge=1, le=2147483647)]


# === Method: get_config ===
# nacte nastaveni api ulozene v aktualni aplikaci.
# vstup request: http pozadavek dodany fastapi
# vraci: objekt nastaveni api
def get_config(request: Request) -> ApiConfig:
    # - vrati vypocitanou hodnotu
    return request.app.state.config


# - nastaveni dodane funkci get_config
# - fastapi zavola tuto poskytujici funkci
Config = Annotated[ApiConfig, Depends(get_config)]
# - volitelna hlavicka s csrf tokenem
CsrfHeader = Annotated[
    # - pevna hodnota pouzita v teto operaci
    str | None,
    # - nacte tuto hlavicku http pozadavku
    Header(
        # - alias='x-csrf-token': vnejsi nazev v json nebo hlavicce
        alias="X-CSRF-Token",
        # - description: textovy popis pole
        description="Required for state-changing requests; read from the CSRF cookie.",
    ),
]


# === Method: get_current_user ===
# overi prihlasovaci relaci a vrati prihlaseneho uzivatele.
# vstup request: http pozadavek dodany fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# vraci: objekt uzivatele
def get_current_user(
    # - request: http pozadavek; doda fastapi pri zpracovani volani
    request: Request,
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: DbSession,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: Config,
    # - csrf_token: ochranny token z hlavicky pozadavku x-csrf-token
    csrf_token: CsrfHeader = None,
# - sipka urcuje typ vracene hodnoty
) -> User:
    # - vrati vypocitanou hodnotu
    return authenticated_user(db, request, config, csrf_token)


# - uzivatel dodany kontrolou prihlaseni
# - fastapi zavola tuto poskytujici funkci
CurrentUser = Annotated[User, Depends(get_current_user)]


# === Method: require_manager ===
# povoli pozadavek jen uzivateli s roli vedouciho.
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vraci: objekt uzivatele
def require_manager(user: CurrentUser) -> User:
    # - overi roli aktualniho uctu
    if user.role != "manager":
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Tato akce je dostupná jen vedení.")
    # - vrati pripraveny vysledek
    return user


# === Method: require_staff ===
# povoli pozadavek jen uzivateli s roli zamestnance.
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vraci: objekt uzivatele
def require_staff(user: CurrentUser) -> User:
    # - overi roli aktualniho uctu
    if user.role != "staff":
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Tato akce je dostupná jen zaměstnancům.")
    # - vrati pripraveny vysledek
    return user


# - uzivatel musi byt vedouci
# - fastapi zavola tuto poskytujici funkci
ManagerUser = Annotated[User, Depends(require_manager)]
# - uzivatel musi byt zamestnanec
# - fastapi zavola tuto poskytujici funkci
StaffUser = Annotated[User, Depends(require_staff)]


# === Method: owned_published_shift ===
# overi, ze uzivatel vlastni danou smenu ve zverejnenem rozpisu.
# vstup db: databazova relace dodana zavislosti get_db
# vstup shift_id: identifikator zaznamu dodany volajicim
# vstup user: objekt uctu predany volajicim
# vraci: objekt smeny
def owned_published_shift(db: Session, shift_id: int, user: User) -> Shift:
    # - vyhleda smenu podle vstupniho identifikatoru
    shift = db.get(Shift, shift_id)
    # - overi chybejici hodnotu
    if shift is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Směna nebyla nalezena.")
    # - dohleda rozpis nactene smeny
    schedule = db.get(Schedule, shift.schedule_id)
    # - scalar(): nacte jednu hodnotu dotazu
    assigned = db.scalar(
        # - where(): ponecha radky splnujici podminky
        select(Assignment.id).where(
            # - id: identifikator vysledneho zaznamu
            Assignment.shift_id == shift.id, Assignment.employee_id == user.id
        )
    )
    # - overi chybejici hodnotu
    if schedule is None or schedule.status != "published" or assigned is None:
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Vyber vlastní směnu ve zveřejněném rozpisu.")
    # - vrati pripraveny vysledek
    return shift
