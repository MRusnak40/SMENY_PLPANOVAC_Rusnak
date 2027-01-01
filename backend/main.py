"""http aplikace; planovani a obchodni operace predava vrstve services/."""
# - csrf: brani nechtenym zmenam pod prihlasenym uctem
# - cors: pravidla pristupu z jineho webu

# - rozebrani webove adresy
from urllib.parse import urlsplit
# - rizeny start a uvolneni prostredku
from contextlib import asynccontextmanager
# - zpravy a zapisovace logu pythonu
import logging

# - webovy framework a zavislosti endpointu
from fastapi import FastAPI, Request
# - webovy framework a zavislosti endpointu
from fastapi.exceptions import RequestValidationError
# - webovy framework a zavislosti endpointu
from fastapi.middleware.cors import CORSMiddleware
# - webovy framework a zavislosti endpointu
from fastapi.responses import JSONResponse
# - databazove modely, relace a dotazy
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
# - vyjimky zakladniho http frameworku
from starlette.exceptions import HTTPException

# - pomocne funkce konfigurace api
from config import ApiConfig, load_config
# - skupiny http cest projektu
from routers import (
    # - router prihlaseni a spravy relace
    auth,
    # - router spravy zamestnancu
    employees,
    # - router ovladani vypoctu
    generation,
    # - router prohlizeni logu
    logs,
    # - router vyberu planovaneho obdobi
    planning,
    # - router pozadavku zamestnancu
    requests,
    # - router zverejnovani rozpisu
    schedules,
    # - router ukladani nastaveni
    settings,
    # - router uprav smen a hledani vymen
    shifts,
    # - router nabidek a odpovedi vymen
    swaps,
    # - router souhrnnych dat pracovniho prostoru
    workspace,
)
# - pomocne funkce prihlaseni a relaci
from security import LoginThrottle
# - sdilene nastaveni trvalych logu
from logging_config import configure_logging




# ****************************************************************************
# *** povinne [p07.08, p07.14, p07.15] | zacatek a konec api ***
# otazka: kde se uklizeji procesy pri ukonceni api?
# - configure_logging zapne trvaly soubor logu.
# - recover_jobs oznaci ulohy prerusene minulym restartem jako neuspesne.
# - processes.shutdown zastavi potomky a vycka na koordinator.
# - cela compose aplikace se ukoncuje skriptem stop.ps1; akce vedeni v ui zatim chybi.
# ****************************************************************************

# === metoda: lifespan ===
# nastavi logovani a zaznamena spusteni i ukonceni aplikace.
# vstup app: aplikace dodana pri startu a ukonceni fastapi
# - ridi asynchronni spusteni a uklid
@asynccontextmanager
async def lifespan(app: FastAPI):
    # - nastavi trvale zapisovani logu procesu
    configure_logging()
    # - pred obsluhou pozadavku obnovi prerusene vypocty
    from database import get_db
    # - databazove dotazy a prace s tabulkami
    from sqlalchemy import inspect
    # - projektove sluzby obchodnich operaci
    from services import generation, data as business_data
    # - zvoli bezneho nebo testovaciho poskytovatele databaze
    provider = app.dependency_overrides.get(get_db, get_db)
    # - zavola funkci poskytujici databazovou relaci
    resource = provider()
    # - zacne chraneny blok s obsluhou chyb nebo uklidem
    try:
        # - prevezme prvni relaci z generatoru
        db = next(resource)
        # - obnovi vypocty jen pri existujici tabulce uloh
        if inspect(db.get_bind()).has_table("generation_jobs"):
            # - zamkne vstupy pred obnovou uloh
            business_data.lock_inputs(db)
            # - oznaci vypocty prerusene minulym restartem
            generation.recover_jobs(db)
            # - potvrdi obnovene stavy v databazi
            db.commit()
    # - zachyti selhani databazove operace
    except SQLAlchemyError:
        # - zapise nedostupnost obnovy do varovneho logu
        logging.getLogger(__name__).warning("Generation recovery unavailable; database is not ready")
    # - uklid se provede i pri chybe nebo preruseni
    finally:
        # - uzavre generator poskytujici databazovou relaci
        resource.close()
    # - zapise informacni zpravu do logu
    logging.getLogger(__name__).info("Application started")
    # - zachyti ocekavane chyby operace
    try:
        # - poskytne prostredek do dokonceni volajiciho
        yield
    # - uklid se provede i pri chybe nebo preruseni
    finally:
        # - pocka na ukonceni vsech vypocetnich procesu
        from services.processes import shutdown
        # - zastavi a uklidi vlastnene vypocetni procesy
        shutdown()
        # - zapise informacni zpravu do logu
        logging.getLogger(__name__).info("Application stopped")




# ****************************************************************************
# *** technicka volba | vstup do backendu ***
# otazka: kde aplikace zacina a jak pripojuje jednotlive casti?
# - create_app vytvori fastapi, pripoji routery a bezpecnostni obsluhu.
# - router generation predava spusteni metode services/generation.py -> start_generation.
# - autentizace a webove rozhrani jsou vlastni pozadavky v01; aplikace musi zustat ovladatelna podle p07.13.
# ****************************************************************************

# === metoda: create_app ===
# sestavi aplikaci fastapi vcetne cest, nastaveni a bezpecnostnich kontrol.
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vraci: objekt aplikace fastapi
def create_app(config: ApiConfig | None = None) -> FastAPI:
    # - nastavena aplikace fastapi
    # - title='hospital shift planning api': nazev dokumentace api
    # - lifespan: obsluha startu a ukonceni aplikace
    app = FastAPI(title="Hospital shift planning API", lifespan=lifespan)
    # - konfigurace aplikace nebo testu
    config = config or load_config()
    # - konfigurace aplikace nebo testu
    app.state.config = config
    # - vytvori evidenci omezujici pokusy o prihlaseni
    app.state.login_throttle = LoginThrottle()

    # === metoda: protect_api ===
    # overi https a puvod pozadavku a prida bezpecnostni hlavicky odpovedi.
    # vstup request: http pozadavek dodany fastapi
    # vstup call_next: dalsi obsluha dodana knihovnou starlette
    # - provede se kolem kazdeho http pozadavku
    @app.middleware("http")
    async def protect_api(request: Request, call_next):
        # - pozadavek miri na prohlizec logu
        logs_path = request.url.path == "/logs" or request.url.path.startswith("/logs/")
        # - pozadavek vyzaduje bezpecnostni kontroly http
        protected_path = request.url.path.startswith("/api/") or logs_path
        # - uplatni ochranu api a logu
        if protected_path:
            # - uplatni pozadavek na https cookie
            if config.cookie_secure and request.url.scheme != "https":
                # - vrati vypocitanou hodnotu
                # - status_code=400: stavovy kod http odpovedi
                return JSONResponse({"detail": "API vyžaduje HTTPS."}, status_code=400)
            # - chrani pozadavky menici data
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                # - puvodni stranka z hlavicky pozadavku
                origin = request.headers.get("origin")
                # - overi chybejici hodnotu
                if origin is None:
                    # - zachyti ocekavane chyby operace
                    try:
                        # - rozebrana zalozni hlavicka referer
                        referrer = urlsplit(request.headers.get("referer", ""))
                        # - puvodni stranka z hlavicky pozadavku
                        origin = f"{referrer.scheme}://{referrer.netloc}"
                    # - zachyti neplatnou hodnotu nebo format
                    except ValueError:
                        # - puvodni stranka z hlavicky pozadavku
                        origin = None
                # - odmitne nepovoleny puvod pozadavku
                if origin not in config.allowed_origins:
                    # - vrati vypocitanou hodnotu
                    return JSONResponse(
                        # - status_code=403: stavovy kod http odpovedi
                        {"detail": "Požadavek nemá důvěryhodný původ."}, status_code=403
                    )
        # - http odpoved na pozadavek
        # - await: pocka na asynchronni operaci
        response = await call_next(request)
        # - uplatni ochranu api a logu
        if protected_path:
            # - zakaze ukladani odpovedi do mezipameti
            response.headers["Cache-Control"] = "no-store"
            # - zakaze odhadovani typu obsahu prohlizecem
            response.headers["X-Content-Type-Options"] = "nosniff"
        # - prida bezpecnostni hlavicky prohlizece logu
        if logs_path:
            # - omezi nacitani obsahu na povolene zdroje
            response.headers["Content-Security-Policy"] = (
                # - textova hodnota zapsana primo v kodu
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
            )
            # - zakaze odesilani adresy predchozi stranky
            response.headers["Referrer-Policy"] = "no-referrer"
        # - vrati pripraveny vysledek
        return response

    # - zaregistruje sdilenou obsluhu http pozadavku
    app.add_middleware(
        # - mezivrstva pravidel pristupu z jinych webu
        CORSMiddleware,
        # - allow_origins: povolene zdrojove adresy prohlizece pro cors
        allow_origins=list(config.allowed_origins),
        # - allow_credentials=true: povoli posilani cookie pri cors
        allow_credentials=True,
        # - allow_methods: povolene metody http pozadavku
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        # - allow_headers: povolene hlavicky pozadavku prohlizece
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    # === metoda: http_error ===
    # vrati http chybu bez zmeny prihlasovacich cookie.
    # vstup request: http pozadavek dodany fastapi
    # vstup error: vyjimka dodana obsluhou fastapi
    # - obsluha teto vyjimky ve fastapi
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        # - http odpoved na pozadavek
        response = JSONResponse(
            # - textova hodnota zapsana primo v kodu
            {"detail": error.detail},
            # - status_code: stavovy kod http odpovedi
            status_code=error.status_code,
            # - headers: metadata pozadavku nebo odpovedi
            headers=error.headers,
        )
        # opozdene odmitnuti stare cookie nesmi odstranit novejsi prihlaseni.
        # prihlasovaci cookie meni pouze uspesne prihlaseni, obnoveni nebo odhlaseni.
        # - vrati pripraveny vysledek
        return response

    # === metoda: invalid_input ===
    # vrati chyby poli bez zverejneni odeslanych hesel nebo puvodniho vstupu.
    # vstup request: http pozadavek dodany fastapi
    # vstup error: vyjimka dodana obsluhou fastapi
    # - obsluha teto vyjimky ve fastapi
    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError):
        # do chyb validace se nikdy nevraci hesla ani puvodni telo pozadavku.
        # - bezpecne popisy chyb jednotlivych poli
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        errors = [
            # - join(): spoji casti nazvu pole teckou
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            # - cyklus dodava dalsi polozku vytvarene kolekce
            for item in error.errors()
        ]
        # - vrati vypocitanou hodnotu
        return JSONResponse(
            # - status_code=422: stavovy kod http odpovedi
            {"detail": "Neplatná vstupní data.", "errors": errors}, status_code=422
        )

    # === metoda: service_pending ===
    # vrati http 501, pokud operace sluzby dosud neni hotova.
    # vstup request: http pozadavek dodany fastapi
    # vstup error: vyjimka dodana obsluhou fastapi
    # - obsluha teto vyjimky ve fastapi
    @app.exception_handler(NotImplementedError)
    async def service_pending(request: Request, error: NotImplementedError):
        # - vrati vypocitanou hodnotu
        return JSONResponse(
            # - status_code=501: stavovy kod http odpovedi
            {"detail": f"Chybí implementace služby: {error}"}, status_code=501
        )

    # === metoda: conflicting_data ===
    # vrati http 409, pokud data odmitne databazove omezeni.
    # vstup request: http pozadavek dodany fastapi
    # vstup error: vyjimka dodana obsluhou fastapi
    # - obsluha teto vyjimky ve fastapi
    @app.exception_handler(IntegrityError)
    async def conflicting_data(request: Request, error: IntegrityError):
        # - vrati vypocitanou hodnotu
        return JSONResponse(
            # - status_code=409: stavovy kod http odpovedi
            {"detail": "Data jsou v konfliktu s existujícím záznamem."}, status_code=409
        )

    # === metoda: database_unavailable ===
    # vrati http 503, pokud selze databazova operace.
    # vstup request: http pozadavek dodany fastapi
    # vstup error: vyjimka dodana obsluhou fastapi
    # - obsluha teto vyjimky ve fastapi
    @app.exception_handler(SQLAlchemyError)
    async def database_unavailable(request: Request, error: SQLAlchemyError):
        # - vrati vypocitanou hodnotu
        return JSONResponse(
            # - textova hodnota zapsana primo v kodu
            {"detail": "Databáze není dostupná nebo není inicializovaná."},
            # - status_code=503: stavovy kod http odpovedi
            status_code=503,
        )

    # === metoda: root ===
    # vrati kratkou zpravu potvrzujici dostupnost backendu.
    # vstupy: volajici nepredava zadne argumenty
    # - zaregistruje obsluhu teto http cesty
    @app.get("/")
    def root():
        # - vrati odpoved jako slovnik
        return {"message": "Backend funguje"}

    # - zaregistruje tuto skupinu http cest
    app.include_router(logs.router)
    # - projde jednotlive uvedene moznosti
    for module in (
        # - router prihlaseni a spravy relace
        auth,
        # - router souhrnnych dat pracovniho prostoru
        workspace,
        # - router spravy zamestnancu
        employees,
        # - router pozadavku zamestnancu
        requests,
        # - router ukladani nastaveni
        settings,
        # - router ovladani vypoctu
        generation,
        # - router vyberu planovaneho obdobi
        planning,
        # - router zverejnovani rozpisu
        schedules,
        # - router uprav smen a hledani vymen
        shifts,
        # - router nabidek a odpovedi vymen
        swaps,
    ):
        # - zaregistruje tuto skupinu http cest
        # - prefix='/api': spolecny zacatek adres skupiny cest
        app.include_router(module.router, prefix="/api")
    # - vrati pripraveny vysledek
    return app


# - nastavena aplikace fastapi
app = create_app()
