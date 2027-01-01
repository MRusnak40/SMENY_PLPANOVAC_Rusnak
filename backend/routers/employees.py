# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException

# - dodane zavislosti databaze a opravneni
from dependencies import DbSession, ManagerUser, RecordId
# - tridy projektovych databazovych tabulek
from models import Employee
# - schemata vstupu a odpovedi projektu
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse
# - funkce projektovych obchodnich operaci
from services import employees as service

# - skupina http cest
# - prefix='/employees': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/employees", tags=["Employees"])


# === metoda: create_employee ===
# vytvori zamestnance z overeneho vstupu a uctu vedouciho.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
# - status_code=201: stavovy kod http odpovedi
@router.post("", response_model=EmployeeResponse, status_code=201)
def create_employee(data: EmployeeCreate, user: ManagerUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    return service.create_employee(db, data, user)


# === metoda: update_employee ===
# aktualizuje vybraneho zamestnance pouze dodanymi poli.
# vstup employee_id: identifikator zaznamu z cesty v adrese
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    employee_id: RecordId, data: EmployeePatch, user: ManagerUser, db: DbSession
):
    # - overi chybejici hodnotu
    if db.get(Employee, employee_id) is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Zaměstnanec nebyl nalezen.")
    # - preda overeny vstup servisni vrstve
    return service.update_employee(db, employee_id, data, user)
