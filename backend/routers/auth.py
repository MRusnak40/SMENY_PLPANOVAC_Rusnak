# - vstupy: fastapi nacte data http pozadavku
# - zavislosti: fastapi doda relaci a uzivatele
# - rozebrani webove adresy
from urllib.parse import urlsplit

# - webovy framework a zavislosti endpointu
from fastapi import APIRouter, HTTPException, Request, Response
# - dodane zavislosti databaze a opravneni
from dependencies import Config, CsrfHeader, CurrentUser, DbSession
# - volitelne oddelene uloziste vyvojovych hesel
from dev_login import account_rows, remember_password
# - schemata vstupu a odpovedi projektu
from schemas import LoginAccountsResponse, LoginRequest, UserResponse
# - pomocne funkce prihlaseni a relaci
from security import (
    # - overeni emailu, hesla a aktivniho uctu
    authenticate_user,
    # - ukonceni prihlaseni a zruseni cookie
    end_session,
    # - obnoveni jednorazovou vymenou tokenu
    refresh_session,
    # - zalozeni a ulozeni prihlasovaci relace
    start_session,
    # - prevod uctu na verejnou odpoved api
    user_response,
)

# - skupina http cest
# - prefix='/auth': spolecny zacatek adres skupiny cest
# - tags: popisky skupin v dokumentaci api
router = APIRouter(prefix="/auth", tags=["Authentication"])


# === Method: login_accounts ===
# vrati vyvojove ucty jen pri povolenem vyberu a puvodu pozadavku.
# vstup request: http pozadavek dodany fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.get("/accounts", response_model=LoginAccountsResponse)
def login_accounts(request: Request, db: DbSession, config: Config):
    # - overi zapnuti vyberu vyvojoveho uctu
    if not config.dev_account_picker:
        # - vrati odpoved jako slovnik
        return {"enabled": False, "accounts": []}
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
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Požadavek nemá důvěryhodný původ.")
    # - vrati odpoved jako slovnik
    return {
        # - enabled: zapnuti nebo docasne vypnuti pravidla
        "enabled": True,
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        "accounts": [
            # - slovnik s pojmenovanymi hodnotami
            {
                # - id: identifikator zaznamu
                # - str(): prevede hodnotu na text
                "id": str(row.id),
                # - name: zobrazovane jmeno
                "name": row.full_name,
                # - email: emailova adresa uctu
                "email": row.email,
                # - role: role urcujici opravneni uctu
                "role": "admin" if row.role == "manager" else "staff",
                # - active: priznak aktivniho uctu
                "active": row.is_active,
                # - password: odeslane heslo k uctu
                "password": row.password,
            }
            # - cyklus dodava dalsi polozku vytvarene kolekce
            for row in account_rows(db)
        ],
    }


# === Method: save_test_password ===
# pred ulozenim volitelne citelne vyvojove kopie overi heslo.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup request: http pozadavek dodany fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/accounts/password", status_code=204)
def save_test_password(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    data: LoginRequest, request: Request, db: DbSession, config: Config
):
    # - overi zapnuti vyberu vyvojoveho uctu
    if not config.dev_account_picker:
        # - ohlasi chybejici pozadovany zaznam
        raise HTTPException(404, "Testovací panel je vypnutý.")
    # - vyhledavaci klic aktualni operace
    key = (
        # - textova hodnota zapsana primo v kodu
        request.client.host if request.client else "unknown",
        # - str(): prevede hodnotu na text
        str(data.email).lower(),
    )
    # - overi cetnost pokusu pred prihlasenim
    request.app.state.login_throttle.check(key)
    # - nacteny nebo nove vytvareny ucet
    # - str(): prevede hodnotu na text
    # - get_secret_value(): nacte text chraneneho pole hesla
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    # - ulozi overenou vyvojovou kopii hesla
    # - get_secret_value(): nacte text chraneneho pole hesla
    remember_password(db, user, data.password.get_secret_value())
    # - potvrdi celou databazovou transakci
    db.commit()
    # - po uspechu vymaze historii neuspechu
    request.app.state.login_throttle.reset(key)
    # - vrati vypocitanou hodnotu
    # - status_code=204: stavovy kod http odpovedi
    return Response(status_code=204)


# === Method: login ===
# overi prihlasovaci udaje, zalozi relaci a vrati prihlaseny ucet.
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup request: http pozadavek dodany fastapi
# vstup response: odpoved od volajiciho nebo fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.post("/login", response_model=UserResponse)
def login(
    # - data: overeny vstupni model; vytvori jej router nebo volajici
    data: LoginRequest,
    # - request: http pozadavek; doda fastapi pri zpracovani volani
    request: Request,
    # - response: http odpoved; preda ji volajici nebo fastapi
    response: Response,
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: DbSession,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: Config,
):
    # - vyhledavaci klic aktualni operace
    key = (
        # - textova hodnota zapsana primo v kodu
        request.client.host if request.client else "unknown",
        # - str(): prevede hodnotu na text
        str(data.email).lower(),
    )
    # - overi cetnost pokusu pred overenim hesla
    request.app.state.login_throttle.check(key)
    # - nacteny nebo nove vytvareny ucet
    # - str(): prevede hodnotu na text
    # - get_secret_value(): nacte text chraneneho pole hesla
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    # - vysledek operace pro dalsi kontroly
    result = user_response(db, user)
    # - overi zapnuti vyberu vyvojoveho uctu
    if config.dev_account_picker:
        # - ulozi overenou vyvojovou kopii hesla
        # - get_secret_value(): nacte text chraneneho pole hesla
        remember_password(db, user, data.password.get_secret_value())
    # - vytvori a ulozi overenou relaci
    start_session(db, request, response, user, config)
    # - po uspechu vymaze historii neuspechu
    request.app.state.login_throttle.reset(key)
    # - vrati pripraveny vysledek
    return result


# === Method: current_account ===
# vrati ucet odpovidajici overene prihlasovaci relaci.
# vstup user: uzivatel dodany prihlasovaci zavislosti fastapi
# vstup db: databazova relace dodana zavislosti get_db
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.get("/me", response_model=UserResponse)
def current_account(user: CurrentUser, db: DbSession):
    # - vrati vypocitanou hodnotu
    return user_response(db, user)


# === Method: refresh ===
# preda obnovovaci pozadavek bezpecnostni funkci spravy relace.
# vstup request: http pozadavek dodany fastapi
# vstup response: odpoved od volajiciho nebo fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# - zaregistruje obsluhu teto http cesty
# - response_model: schema overujici vraceny json
@router.post("/refresh", response_model=UserResponse)
def refresh(
    # - request: http pozadavek; doda fastapi pri zpracovani volani
    request: Request,
    # - response: http odpoved; preda ji volajici nebo fastapi
    response: Response,
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: DbSession,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: Config,
    # - csrf_token: ochranny token z hlavicky pozadavku x-csrf-token
    csrf_token: CsrfHeader = None,
):
    # - vrati vypocitanou hodnotu
    return refresh_session(db, request, response, config, csrf_token)


# === Method: logout ===
# ukonci prihlasovaci relaci a vrati prazdnou uspesnou odpoved.
# vstup request: http pozadavek dodany fastapi
# vstup db: databazova relace dodana zavislosti get_db
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# - zaregistruje obsluhu teto http cesty
# - status_code=204: stavovy kod http odpovedi
@router.post("/logout", status_code=204)
def logout(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    request: Request, db: DbSession, config: Config, csrf_token: CsrfHeader = None
):
    # - http odpoved na pozadavek
    # - status_code=204: stavovy kod http odpovedi
    response = Response(status_code=204)
    # - ukonci aktualni prihlasovaci relaci
    end_session(db, request, response, config, csrf_token)
    # - vrati pripraveny vysledek
    return response
