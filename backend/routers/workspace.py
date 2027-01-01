# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - webovy framework a zavislosti endpointu
from fastapi import APIRouter

# - dodane zavislosti databaze a opravneni
from dependencies import CurrentUser, DbSession
# - schemata vstupu a odpovedi projektu
from schemas import PublicEmployeeResponse, WorkspaceResponse
# - funkce projektovych obchodnich operaci
from services import workspace as service

# - skupina http cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(tags=["Workspace"])


# === metoda: workspace ===
# sestavi odpoved pracovniho prostoru a podle role odfiltruje soukroma data.
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.get("/workspace", response_model=WorkspaceResponse)
def workspace(user: CurrentUser, db: DbSession):
    # - vysledek operace pro dalsi kontroly
    result = WorkspaceResponse.model_validate(service.get_workspace(db, user))
    # - overi roli aktualniho uctu
    if user.role == "manager":
        # - vysledek operace pro dalsi kontroly
        result = result.model_copy(
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            update={"swaps": [s for s in result.swaps if s.status == "accepted"]}
        )
    # - overi roli aktualniho uctu
    if user.role == "staff":
        # soukromi se vynucuje i v http vrstve pro pripad, ze sluzba vrati vice udaju.
        # - vysledek operace pro dalsi kontroly
        result = result.model_copy(
            # - update: nove hodnoty kopirovaneho modelu
            update={
                # - employees: odpovedi s udaji zamestnancu
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                "employees": [
                    # - model_dump(): prevede model na slovnik pythonu
                    PublicEmployeeResponse.model_validate(p.model_dump(
                        exclude={"profession", "profession_type", "qualifications"}
                        if p.id != str(user.id) else set()
                    ))
                    # - update: nove hodnoty kopirovaneho modelu
                    for p in result.employees
                ],
                # - schedules: odpovedi s udaji rozpisu
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                "schedules": [s for s in result.schedules if s.status == "published"],
                # - requests: planovaci pozadavky zamestnancu
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                "requests": [
                    # - str(): prevede hodnotu na text
                    r for r in result.requests if r.employee_id == str(user.id)
                ],
                # - swaps: nabidky vymeny smen
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                "swaps": [
                    # - update: nove hodnoty kopirovaneho modelu
                    s
                    # - update: nove hodnoty kopirovaneho modelu
                    for s in result.swaps
                    # - str(): prevede hodnotu na text
                    if s.sender_id == str(user.id) or str(user.id) in s.recipient_ids
                ],
                # - settings: sdilene nastaveni planovani
                "settings": None,
                # - job: aktualni uloha generovani
                "job": None,
            }
        )
    # - vrati pripraveny vysledek
    return result
