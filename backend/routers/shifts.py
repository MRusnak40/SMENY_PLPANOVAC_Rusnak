# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Response

# - dodane zavislosti databaze a opravneni
from dependencies import (
    # - zavislost dodavajici prihlaseneho zamestnance
    StaffUser,
    # - zavislost dodavajici databazovou relaci
    DbSession,
    # - zavislost dodavajici prihlaseneho vedouciho
    ManagerUser,
    # - overovany identifikator zaznamu z adresy
    RecordId,
    # - kontrola vlastnictvi smeny ve zverejnenem rozpisu
    owned_published_shift,
)
# - tridy projektovych databazovych tabulek
from models import Shift
# - schemata vstupu a odpovedi projektu
from schemas import ShiftUpdate, SwapCandidateResponse
# - funkce projektovych obchodnich operaci
from services import shifts as service

# - skupina http cest
# - prefix='/shifts': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/shifts", tags=["Shifts"])


# === Method: update_shift ===
# po kontrole opravneni zmeni prirazeni vybrane smeny.
# vstup shift_id: identifikator zaznamu z cesty v adrese
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.patch("/{shift_id}", status_code=204)
def update_shift(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    shift_id: RecordId, data: ShiftUpdate, user: ManagerUser, db: DbSession
):
    # - overi chybejici hodnotu
    if db.get(Shift, shift_id) is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Směna nebyla nalezena.")
    # - preda overeny vstup servisni vrstve
    service.update_shift(db, shift_id, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)


# === Method: find_swap_candidates ===
# vyhleda mozne vymeny smeny vlastnene zamestnancem.
# vstup shift_id: identifikator zaznamu z cesty v adrese
# vstup user: zamestnanec dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.get("/{shift_id}/swap-candidates", response_model=list[SwapCandidateResponse])
def find_swap_candidates(shift_id: RecordId, user: StaffUser, db: DbSession):
    # - overi vlastni smenu ve zverejnenem rozpisu
    owned_published_shift(db, shift_id, user)
    # - preda overeny vstup servisni vrstve
    return service.find_swap_candidates(db, shift_id, user)
