# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, Response

# - dodane zavislosti databaze a opravneni
from dependencies import DbSession, ManagerUser
# - schemata vstupu a odpovedi projektu
from schemas import SettingsPayload
# - funkce projektovych obchodnich operaci
from services import settings as service

# - skupina http cest
# - prefix='/settings': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/settings", tags=["Settings"])


# === metoda: save_settings ===
# ulozi overene obsazeni, limity a dalsi nastaveni planovani.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.put("", status_code=204)
def save_settings(data: SettingsPayload, user: ManagerUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    service.save_settings(db, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)
