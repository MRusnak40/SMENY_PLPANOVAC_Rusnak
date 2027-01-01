# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Response
# - databazove modely, relace a dotazy
from sqlalchemy import select

# - dodane zavislosti databaze a opravneni
from dependencies import StaffUser, DbSession, RecordId, owned_published_shift
# - tridy projektovych databazovych tabulek
from models import Swap, SwapCandidate
# - schemata vstupu a odpovedi projektu
from schemas import SwapCreate, SwapRespond
# - funkce projektovych obchodnich operaci
from services import swaps as service

# - skupina http cest
# - prefix='/swaps': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/swaps", tags=["Swaps"])


# === metoda: create_swap ===
# vytvori nabidku vymeny s dvojicemi prijemcu a cilovych smen.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: zamestnanec dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("", status_code=204)
def create_swap(data: SwapCreate, user: StaffUser, db: DbSession):
    # - int(): prevede hodnotu na cele cislo
    owned_published_shift(db, int(data.offered_shift_id), user)
    # - overi vlastnictvi pozadovaneho zamestnance
    # - str(): prevede hodnotu na text
    if any(candidate.employee_id == str(user.id) for candidate in data.candidates):
        # - odmitne neplatne vstupni hodnoty
        raise HTTPException(422, "Vyber jiného zaměstnance.")
    # - preda overeny vstup servisni vrstve
    service.create_swap(db, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)


# === metoda: respond_swap ===
# zpracuje odpoved prijemce nebo zruseni odesilatelem.
# vstup swap_id: identifikator zaznamu z cesty v adrese
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: zamestnanec dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/{swap_id}/respond", status_code=204)
def respond_swap(swap_id: RecordId, data: SwapRespond, user: StaffUser, db: DbSession):
    # - vybrany databazovy zaznam
    record = db.get(Swap, swap_id)
    # - overi chybejici hodnotu
    if record is None:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Žádost o výměnu nebyla nalezena.")
    # - overi opravneni odesilatele zrusit nabidku
    if data.action == "cancel":
        # - overi shodu odesilatele s prihlasenym uzivatelem
        allowed = record.sender_id == user.id
    # - jinak se provede tato nahradni vetev
    else:
        # - overi, zda je uzivatel prijemcem nabidky
        allowed = (
            # - scalar(): nacte jednu hodnotu dotazu
            db.scalar(
                # - where(): ponecha radky splnujici podminky
                select(SwapCandidate.id).where(
                    # - vybere kandidaty prave resene nabidky
                    SwapCandidate.swap_id == swap_id,
                    # - id: identifikator vysledneho zaznamu
                    SwapCandidate.recipient_id == user.id,
                )
            )
            # - pevna hodnota pouzita v teto operaci
            is not None
        )
    # - odmitne volajiciho bez opravneni k vymene
    if not allowed:
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Tuto žádost o výměnu nemůžeš vyřídit.")
    # - preda overeny vstup servisni vrstve
    service.respond_swap(db, swap_id, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)
