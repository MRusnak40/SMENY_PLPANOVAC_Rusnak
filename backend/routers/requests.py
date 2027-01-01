# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Response

# - dodane zavislosti databaze a opravneni
from dependencies import CurrentUser, DbSession, ManagerUser, RecordId, StaffUser
# - tridy projektovych databazovych tabulek
from models import EmployeeRequest
# - schemata vstupu a odpovedi projektu
from schemas import RequestCreate, RequestDecision, RequestPatch, RequestResponse
# - funkce projektovych obchodnich operaci
from services import requests as service

# - skupina http cest
# - prefix='/requests': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/requests", tags=["Requests"])


# === metoda: submit_requests ===
# pred uzaverkou odesle rozepsane pozadavky prihlaseneho zamestnance.
# vstup user: zamestnanec dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/submit", status_code=204)
def submit_requests(user: StaffUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    service.submit_requests(db, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)


# === metoda: create_request ===
# vytvori pozadavek po overeni ciloveho zamestnance a volajiciho.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
# - status_code=201: stavovy kod http odpovedi
@router.post("", response_model=RequestResponse, status_code=201)
def create_request(data: RequestCreate, user: CurrentUser, db: DbSession):
    # - overi roli aktualniho uctu
    if user.role == "staff":
        # - overi vlastnictvi pozadovaneho zamestnance
        # - str(): prevede hodnotu na text
        if data.employee_id is not None and data.employee_id != str(user.id):
            # - odmitne akci bez opravneni
            raise HTTPException(403, "Můžeš vytvářet pouze vlastní požadavky.")
        # - overi vybraneho kolegu a vlastnictvi
        # - str(): prevede hodnotu na text
        if data.colleague_id == str(user.id):
            # - odmitne neplatne vstupni hodnoty
            raise HTTPException(422, "Vyber jiného zaměstnance.")
        # - data vstupu nebo odpovedi
        # - str(): prevede hodnotu na text
        data = data.model_copy(update={"employee_id": str(user.id), "status": "draft"})
    # - overi vlastnictvi pozadovaneho zamestnance
    elif data.employee_id is None:
        # - odmitne neplatne vstupni hodnoty
        raise HTTPException(422, "Vyber zaměstnance pro tento požadavek.")
    # - preda overeny vstup servisni vrstve
    return service.create_request(db, data, user)


# === metoda: update_request ===
# overi vlastnictvi pozadavku a preda dodane zmeny servisni vrstve.
# vstup request_id: identifikator zaznamu z cesty v adrese
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.patch("/{request_id}", response_model=RequestResponse)
def update_request(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    request_id: RecordId, data: RequestPatch, user: CurrentUser, db: DbSession
):
    # - vybrany databazovy zaznam
    record = db.get(EmployeeRequest, request_id)
    # - overi chybejici hodnotu
    if record is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - overi roli aktualniho uctu
    if user.role == "staff" and record.employee_id != user.id:
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Tento požadavek nemůžeš upravit.")
    # - overi vlastnictvi pozadovaneho zamestnance
    # - str(): prevede hodnotu na text
    if data.employee_id is not None and data.employee_id != str(record.employee_id):
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Vlastníka požadavku nelze změnit.")
    # - overi roli aktualniho uctu
    if user.role == "staff":
        # - data vstupu nebo odpovedi
        data = data.model_copy(update={"status": "draft"})
    # - preda overeny vstup servisni vrstve
    return service.update_request(db, request_id, data, user)


# === metoda: decide_request ===
# ulozi rozhodnuti vedouciho o vybranem pozadavku zamestnance.
# vstup request_id: identifikator zaznamu z cesty v adrese
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/{request_id}/decision", status_code=204)
def decide_request(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    request_id: RecordId, data: RequestDecision, user: ManagerUser, db: DbSession
):
    # - overi chybejici hodnotu
    if db.get(EmployeeRequest, request_id) is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - preda overeny vstup servisni vrstve
    service.decide_request(db, request_id, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)
