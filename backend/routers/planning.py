# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter

# - dodane zavislosti databaze a opravneni
from dependencies import DbSession, ManagerUser
# - schemata vstupu a odpovedi projektu
from schemas import PlanningInput, PlanningResponse
# - funkce projektovych obchodnich operaci
from services import planning as service

# - skupina http cest
# - prefix='/planning': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/planning", tags=["Planning"])


# === metoda: select_period ===
# zvoli planovana data a vrati informace o jejich uzaverce.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.put("", response_model=PlanningResponse)
def select_period(data: PlanningInput, user: ManagerUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    return service.select_period(db, data, user)
