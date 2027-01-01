# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Response

# - dodane zavislosti databaze a opravneni
from dependencies import DbSession, ManagerUser, RecordId
# - tridy projektovych databazovych tabulek
from models import Schedule
# - funkce projektovych obchodnich operaci
from services import schedules as service

# - skupina http cest
# - prefix='/schedules': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/schedules", tags=["Schedules"])


# === metoda: publish_schedule ===
# po potrebne validaci zverejni zvoleny rozpis.
# vstup schedule_id: identifikator zaznamu z cesty v adrese
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/{schedule_id}/publish", status_code=204)
def publish_schedule(schedule_id: RecordId, user: ManagerUser, db: DbSession):
    # - overi chybejici hodnotu
    if db.get(Schedule, schedule_id) is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    # - preda overeny vstup servisni vrstve
    service.publish_schedule(db, schedule_id, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)
