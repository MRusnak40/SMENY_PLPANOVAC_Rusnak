# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, Response

# - dodane zavislosti databaze a opravneni
from dependencies import DbSession, ManagerUser
# - schemata vstupu a odpovedi projektu
from schemas import GenerationControl, GenerationStart, JobResponse
# - funkce projektovych obchodnich operaci
from services import generation as service

# - skupina http cest
# - prefix='/generation': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/generation", tags=["Generation"])




# ****************************************************************************
# *** povinne [p07.01] | http vstup spusteni ***
# otazka: odkud se zavola hlavni metoda generovani?
# - fastapi overi vedouciho a vstupni schema.
# - service.start_generation z services/generation.py ulozi vstupy a zalozi beh.
# - skutecne procesy spousti processes.py -> coordinate -> launch_until.
# ****************************************************************************

# === metoda: start_generation ===
# spusti generovani rozpisu se zvolenym obdobim a rezimem.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
# - status_code=201: stavovy kod http odpovedi
@router.post("", response_model=JobResponse, status_code=201)
def start_generation(data: GenerationStart, user: ManagerUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    return service.start_generation(db, data, user)




# ****************************************************************************
# *** povinne [p07.02, p07.03] | http ovladani ***
# otazka: kde se predava pozastaveni, obnoveni a zastaveni?
# - router preda overenou akci sluzbe generation.control_generation.
# - sluzba ulozi stav do databaze a nastavi sdilene udalosti procesu.
# ****************************************************************************

# === metoda: control_generation ===
# preda pozastaveni, obnoveni nebo zastaveni ridici funkci generovani.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/control", status_code=204)
def control_generation(data: GenerationControl, user: ManagerUser, db: DbSession):
    # - preda overeny vstup servisni vrstve
    service.control_generation(db, data, user)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)
