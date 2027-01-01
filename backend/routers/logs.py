# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - objekty cest k souborum
from pathlib import Path
# - typove napovedy a metadata validace
from typing import Annotated

# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Query
# - webovy framework a zavislosti endpointu
from fastapi.responses import FileResponse
# - pomocne funkce validace a schemat
from pydantic import BaseModel

# - dodane zavislosti databaze a opravneni
from dependencies import ManagerUser
# - pomocne funkce omezeneho cteni logu
from log_reader import clear_logs, read_log_tail
# - sdilene nastaveni trvalych logu
from logging_config import log_directory

# - skupina http cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(tags=["Logs"])
# - slozka statickych souboru prohlizece logu
# - nacte a overi identifikator z adresy
WEB = Path(__file__).resolve().parents[1] / "web" / "logs"


# === trida: LogEntry ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LogEntry(BaseModel):
    # - nazev zdrojoveho souboru logu
    file: str
    # - zobrazovany text zaznamu logu
    text: str


# === trida: LogTail ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LogTail(BaseModel):
    # - shromazdene pokusy nebo zaznamy logu
    entries: list[LogEntry]
    # - pocet prohlednutych souboru
    files: int
    # - priznak vynechane casti vystupu
    truncated: bool
    # - pocet necitelnych souboru logu
    unavailable: int


class LogClear(BaseModel):
    cleared: int
    unavailable: int


@router.post("/api/logs/clear", response_model=LogClear)
def logs_clear(user: ManagerUser):
    try:
        return clear_logs(log_directory())
    except OSError:
        raise HTTPException(503, "Logy teď nelze vyčistit.") from None


# === metoda: logs_page ===
# vrati stranku prohlizece logu bez soukromych zaznamu.
# vstupy: volajici nepredava zadne argumenty
# - zaregistruje obsluhu teto http cesty
# - include_in_schema=false: zahrne cestu do dokumentace api
@router.get("/logs", include_in_schema=False)
def logs_page():
    # stranka sama neobsahuje data logu; prihlaseni vynucuje cesta /api/logs.
    # - vrati vypocitanou hodnotu
    # - media_type='text/html': typ vraceneho obsahu souboru
    return FileResponse(WEB / "index.html", media_type="text/html")


# === metoda: logs_script ===
# vrati soubor javascriptu prohlizece logu.
# vstupy: volajici nepredava zadne argumenty
# - zaregistruje obsluhu teto http cesty
# - include_in_schema=false: zahrne cestu do dokumentace api
@router.get("/logs/assets/app.mjs", include_in_schema=False)
def logs_script():
    # - vrati vypocitanou hodnotu
    # - media_type='text/javascript': typ vraceneho obsahu souboru
    return FileResponse(WEB / "app.mjs", media_type="text/javascript")


# === metoda: logs_style ===
# vrati soubor stylu prohlizece logu.
# vstupy: volajici nepredava zadne argumenty
# - zaregistruje obsluhu teto http cesty
# - include_in_schema=false: zahrne cestu do dokumentace api
@router.get("/logs/assets/style.css", include_in_schema=False)
def logs_style():
    # - vrati vypocitanou hodnotu
    # - media_type='text/css': typ vraceneho obsahu souboru
    return FileResponse(WEB / "style.css", media_type="text/css")


# === metoda: logs_tail ===
# po overeni role vedouciho vrati nedavne zaznamy logu.
# vstup user: vedouci dodany zavislosti fastapi kontrolujici roli
# vstup limit: nejvyssi pocet od volajiciho
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.get("/api/logs", response_model=LogTail)
# - nacte a overi parametr z adresy
# - ge=1: nejmensi povolena hodnota vcetne
# - le=500: nejvetsi povolena hodnota vcetne
def logs_tail(user: ManagerUser, limit: Annotated[int, Query(ge=1, le=500)] = 200):
    # - zachyti ocekavane chyby operace
    try:
        # - vrati vypocitanou hodnotu
        return read_log_tail(log_directory(), limit)
    # - zachyti chybu pristupu k souborum
    except OSError:
        # - ohlasi docasne nedostupny prostredek
        raise HTTPException(503, "Logy teď nejsou dostupné.") from None
