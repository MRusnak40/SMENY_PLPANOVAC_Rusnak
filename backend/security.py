"""pomocne funkce hesel a serverove prihlasovaci relace oddelene od planovani."""
# - csrf: brani nechtenym zmenam pod prihlasenym uctem
# - cors: pravidla pristupu z jineho webu

# - otiskove funkce standardni knihovny
import hashlib
# - prevod mezi objekty a textem json
import json
# - pomocne funkce regularnich vyrazu
import re
# - bezpecne nahodne vytvareni tokenu
import secrets
# - specialni typy kolekci
from collections import OrderedDict, deque
# - datumy, casove udaje a delky
from datetime import UTC, datetime, timedelta
# - zamky a synchronizace vlaken
from threading import Lock
# - hodiny pro mereni uplynuleho casu
from time import monotonic

# - webovy framework a zavislosti endpointu
from fastapi import HTTPException, Request, Response
# - knihovna pro otisky a overovani hesel
from pwdlib import PasswordHash
# - knihovna pro otisky a overovani hesel
from pwdlib.exceptions import HashVerificationError, UnknownHashError
# - databazove modely, relace a dotazy
from sqlalchemy import delete, event, func, inspect, select, update
# - databazove modely, relace a dotazy
from sqlalchemy.orm import Session

# - pomocne funkce konfigurace api
from config import ApiConfig
# - tridy projektovych databazovych tabulek
from models import (
    # - model pristupove prihlasovaci relace
    AuthSession,
    # - model osobnich udaju zamestnance
    Employee,
    # - model propojeni zamestnance a kvalifikace
    EmployeeQualification,
    # - model pojmenovane kvalifikace
    Qualification,
    # - model obnovovaciho tokenu a jeho historie
    RefreshToken,
    # - model prihlasovaciho uctu
    User,
)
# - schemata vstupu a odpovedi projektu
from schemas import UserResponse

# - vychozi nastaveni knihovny hesel
password_hasher = PasswordHash.recommended()


# === metoda: hash_password ===
# vytvori otisk hesla pomoci nainstalovane knihovny.
# vstup plain_password: odeslane heslo od volajiciho
# vraci: textova hodnota
def hash_password(plain_password: str) -> str:
    # - vrati vypocitanou hodnotu
    return password_hasher.hash(plain_password)


# === metoda: verify_password ===
# overi zadane heslo proti ulozenemu otisku.
# vstup plain_password: odeslane heslo od volajiciho
# vstup stored_hash: ulozeny otisk hesla od volajiciho
# vraci: pravdivostni hodnota true nebo false
def verify_password(
    # - plain_password: puvodni heslo pro vytvoreni otisku; od volajiciho
    plain_password: str,
    # - stored_hash: ulozeny otisk hesla; nacteny volajicim z uctu
    stored_hash: str,
# - sipka urcuje typ vracene hodnoty
) -> bool:
    # - vrati vypocitanou hodnotu
    return password_hasher.verify(plain_password, stored_hash)


# - otisk pro kontrolu neexistujiciho uctu
_DUMMY_HASH = hash_password("unused-authentication-timing-password")
# - pozadovany format nahodneho tokenu
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")


# === metoda: token_digest ===
# prevede token na otisk sha-256 pro ulozeni do databaze.
# vstup token: text tokenu predany volajicim
# vraci: textova hodnota
def token_digest(token: str) -> str:
    # - vrati vypocitanou hodnotu
    return hashlib.sha256(token.encode("ascii")).hexdigest()


# === metoda: read_session_token ===
# nacte pristupovou cookie a overi jeji format.
# vstup request: http pozadavek dodany fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vraci: text nebo chybejici hodnota none
def read_session_token(request: Request, config: ApiConfig) -> str | None:
    # - nacte pristupovou cookie z pozadavku
    value = request.cookies.get(config.session_cookie, "")
    # - vrati vypocitanou hodnotu
    return value if _TOKEN.fullmatch(value) else None


# === metoda: read_refresh_token ===
# nacte obnovovaci cookie a overi jeji format.
# vstup request: http pozadavek dodany fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vraci: text nebo chybejici hodnota none
def read_refresh_token(request: Request, config: ApiConfig) -> str | None:
    # - nacte obnovovaci cookie z pozadavku
    value = request.cookies.get(config.refresh_cookie, "")
    # - vrati vypocitanou hodnotu
    return value if _TOKEN.fullmatch(value) else None


# === metoda: _utc ===
# prevede cas na utc a zohledni casy testovaci sqlite.
# vstup value: hodnota predana volajicim
# vraci: datum a cas
def _utc(value: datetime) -> datetime:
    # postgresql vraci casy s pasmem; testovaci data sqlite pasmo vynechavaji.
    # - vrati vypocitanou hodnotu
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# === metoda: credential_digest ===
# vytvori otisk udaju uctu, aby jejich zmeny zrusily platnost relaci.
# vstup user: objekt uctu predany volajicim
# vraci: textova hodnota
def credential_digest(user: User) -> str:
    # zmena hesla, emailu nebo opravneni automaticky zneplatni stare relace.
    # - hodnoty pripravene k ulozeni
    values = [user.password_hash, user.email, user.role, user.is_active]
    # - vrati vypocitanou hodnotu
    return hashlib.sha256(
        # - separators: oddelovace pri prevodu na json
        json.dumps(values, separators=(",", ":")).encode()
    # - vrati vypocteny otisk jako sestnactkovy text
    ).hexdigest()


# === metoda: revoke_user_sessions ===
# v teto transakci smaze pristupove a obnovovaci zaznamy uzivatele.
# vstup db: otevrena databazova relace od volajiciho
# vstup user_id: identifikator zaznamu dodany volajicim
# vraci: zadna navratova hodnota
def revoke_user_sessions(db: Session, user_id: int) -> None:
    """pouziva se ve stejne transakci pri zmene prihlasovacich udaju hromadnym nebo primym sql."""
    # - provede pripraveny sql prikaz
    # - with_for_update(): zamkne vybrane radky po dobu transakce
    # - where(): ponecha radky splnujici podminky
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    # - provede pripraveny sql prikaz
    # - where(): ponecha radky splnujici podminky
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
    # - provede pripraveny sql prikaz
    # - where(): ponecha radky splnujici podminky
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))


# === metoda: revoke_changed_credentials ===
# smaze relace pred ulozenim zmenenych prihlasovacich udaju pomoci sqlalchemy.
# vstup mapper: mapovani modelu dodane sqlalchemy
# vstup connection: otevrene pripojeni dodane sqlalchemy
# vstup user: objekt uctu predany volajicim
# vraci: zadna navratova hodnota
# - sqlalchemy zavola obsluhu teto udalosti
@event.listens_for(User, "before_update")
def revoke_changed_credentials(mapper, connection, user: User) -> None:
    # zruseni relaci musi trvat i po navratu k puvodni roli nebo emailu.
    # - sledovani zmen uctu pomoci sqlalchemy
    state = inspect(user)
    # - zjisti zmeny bezpecnostnich udaju uctu
    if any(
        # - zjisti zmenu sledovaneho atributu uctu
        state.attrs[name].history.has_changes()
        # - textova hodnota zapsana primo v kodu
        for name in ("password_hash", "email", "role", "is_active")
    ):
        # operace s tokeny nejprve zamykaji uzivatele, aby vzdy zachovaly poradi zamku.
        # - provede pripraveny sql prikaz
        # - with_for_update(): zamkne vybrane radky po dobu transakce
        # - where(): ponecha radky splnujici podminky
        connection.execute(select(User.id).where(User.id == user.id).with_for_update())
        # - provede pripraveny sql prikaz
        # - where(): ponecha radky splnujici podminky
        connection.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        # - provede pripraveny sql prikaz
        # - where(): ponecha radky splnujici podminky
        connection.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))


# === metoda: authenticate_user ===
# overi email, heslo a aktivni stav uctu.
# vstup db: otevrena databazova relace od volajiciho
# vstup email: email uctu od volajiciho
# vstup password: odeslane heslo od volajiciho
# vraci: objekt uzivatele
def authenticate_user(db: Session, email: str, password: str) -> User:
    # - nacteny nebo nove vytvareny ucet
    # - scalar(): nacte jednu hodnotu dotazu
    user = db.scalar(
        # - with_for_update(): zamkne vybrane radky po dobu transakce
        # - where(): ponecha radky splnujici podminky
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )
    # - zachyti ocekavane chyby operace
    try:
        # - vysledek overeni hesla
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    # - zachyti dany typ vyjimky
    except (HashVerificationError, UnknownHashError):
        # - provede overeni i pro neexistujici ucet
        verify_password(password, _DUMMY_HASH)
        # - vysledek overeni hesla
        valid = False
    # - overi platnost casu a uctu
    if not valid or user is None or not user.is_active:
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Neplatný e-mail nebo heslo.")
    # - vrati pripraveny vysledek
    return user


# === metoda: user_response ===
# sestavi verejne udaje prihlaseneho uctu a prevede roli vedouciho.
# vstup db: otevrena databazova relace od volajiciho
# vstup user: objekt uctu predany volajicim
# vraci: schema odpovedi s udaji uzivatele
def user_response(db: Session, user: User) -> UserResponse:
    # - nacteny nebo sestavovany zamestnanec
    employee = db.get(Employee, user.id)
    # - overi roli aktualniho uctu
    if employee is None and user.role == "staff":
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Účet zaměstnance není dokončený.")
    # - nazvy kvalifikaci z databaze
    qualifications = (
        # - vytvori seznam hodnot
        list(
            # - scalars(): nacte hodnoty prvniho sloupce dotazu
            db.scalars(
                # - order_by(): seradi radky podle uvedenych poli
                # - where(): ponecha radky splnujici podminky
                # - join(): propoji radky se shodnymi identifikatory
                select(Qualification.name)
                # - propoji radky souvisejicich tabulek
                .join(
                    # - model propojeni zamestnance a kvalifikace
                    EmployeeQualification,
                    # - id: identifikator vysledneho zaznamu
                    EmployeeQualification.qualification_id == Qualification.id,
                )
                # - id: identifikator vysledneho zaznamu
                .where(EmployeeQualification.employee_id == user.id)
                # - name: zobrazovany nazev nebo jmeno
                .order_by(Qualification.name)
            )
        )
        # - filtr ponecha pouze polozky splnujici podminku
        if employee
        # - jinak pouzije prazdny seznam
        else []
    )
    # - vrati vypocitanou hodnotu
    return UserResponse(
        # - id: identifikator zaznamu
        # - str(): prevede hodnotu na text
        id=str(user.id),
        # - name: zobrazovane jmeno
        name=user.full_name,
        # - email: emailova adresa uctu
        email=user.email,
        # - role: role urcujici opravneni uctu
        role="admin" if user.role == "manager" else "staff",
        # - profession: zobrazovany nazev profese
        profession=employee.profession if employee else "Vedení",
        # - profession_type: kategorie lekar nebo sestra
        profession_type=employee.profession_type if employee else None,
        # - qualifications: nazvy kvalifikaci zamestnance
        qualifications=qualifications,
    )


# === metoda: set_session_cookies ===
# prida pristupovou, obnovovaci a csrf cookie se spravnou platnosti.
# vstup response: odpoved od volajiciho nebo fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup token: text tokenu predany volajicim
# vstup refresh: novy obnovovaci token od volajiciho
# vstup csrf: novy csrf token od volajiciho
# vstup refresh_expires_at: konec obnoveni od volajici metody
# vraci: zadna navratova hodnota
def set_session_cookies(
    # - response: http odpoved; preda ji volajici nebo fastapi
    response: Response,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: ApiConfig,
    # - token: text tokenu; preda jej volajici prihlasovaci funkce
    token: str,
    # - refresh: novy obnovovaci token; vytvori jej prihlasovaci kod
    refresh: str,
    # - csrf: novy ochranny token csrf; vytvori jej prihlasovaci kod
    csrf: str,
    # - refresh_expires_at: konec platnosti obnoveni; spocita jej volajici
    refresh_expires_at: datetime,
# - sipka urcuje typ vracene hodnoty
) -> None:
    # - zbyvajici casovy nebo velikostni limit
    remaining = max(
        # - int(): prevede hodnotu na cele cislo
        1, int((_utc(refresh_expires_at) - datetime.now(UTC)).total_seconds())
    )
    # - projde jednotlive uvedene moznosti
    for name, value, http_only, path, max_age in (
        # - zacatek seskupenych hodnot n-tice
        (
            # - nazev pristupove cookie z konfigurace
            config.access_cookie,
            # - nahodna hodnota pristupoveho tokenu
            token,
            # - pevna hodnota pouzita v teto operaci
            True,
            # - textova hodnota zapsana primo v kodu
            "/",
            # - platnost omezi zbyvajicim casem prihlaseni
            min(config.access_ttl_seconds, remaining),
        ),
        # - pevna hodnota pouzita v teto operaci
        (config.refresh_cookie, refresh, True, "/api/auth", remaining),
        # - textova hodnota zapsana primo v kodu
        (config.csrf_cookie, csrf, False, "/", remaining),
    ):
        # - zapise cookie do http odpovedi
        response.set_cookie(
            # - nazev prave nastavovane nebo mazane cookie
            name,
            # - hodnota prave nastavovane cookie
            value,
            # - max_age: platnost cookie v sekundach
            max_age=max_age,
            # - secure: cookie se posila jen pres https
            secure=config.cookie_secure,
            # - httponly: zakaze pristup javascriptu ke cookie
            httponly=http_only,
            # - samesite='strict': omezi posilani cookie mezi weby
            samesite="strict",
            # - path: cesta v adrese nebo souborovem systemu
            path=path,
        )
    # - nastavi vyprseni cookie v odpovedi
    response.delete_cookie(
        # - textova hodnota zapsana primo v kodu
        "__Host-shift_session" if config.cookie_secure else "shift_session",
        # - path='/': cesta v adrese nebo souborovem systemu
        path="/",
        # - secure: cookie se posila jen pres https
        secure=config.cookie_secure,
        # - httponly=true: zakaze pristup javascriptu ke cookie
        httponly=True,
        # - samesite='strict': omezi posilani cookie mezi weby
        samesite="strict",
    )


# === metoda: clear_session_cookies ===
# odstrani prihlasovaci cookie v odpovedi prohlizeci.
# vstup response: odpoved od volajiciho nebo fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vraci: zadna navratova hodnota
def clear_session_cookies(response: Response, config: ApiConfig) -> None:
    # - projde jednotlive uvedene moznosti
    for name, http_only, path in (
        # - textova hodnota zapsana primo v kodu
        (config.access_cookie, True, "/"),
        # - pevna hodnota pouzita v teto operaci
        (config.refresh_cookie, True, "/api/auth"),
        # - textova hodnota zapsana primo v kodu
        (config.csrf_cookie, False, "/"),
        # - zacatek seskupenych hodnot n-tice
        (
            # - textova hodnota zapsana primo v kodu
            "__Host-shift_session" if config.cookie_secure else "shift_session",
            # - pevna hodnota pouzita v teto operaci
            True,
            # - textova hodnota zapsana primo v kodu
            "/",
        ),
    ):
        # - nastavi vyprseni cookie v odpovedi
        response.delete_cookie(
            # - nazev prave nastavovane nebo mazane cookie
            name,
            # - path: cesta v adrese nebo souborovem systemu
            path=path,
            # - secure: cookie se posila jen pres https
            secure=config.cookie_secure,
            # - httponly: zakaze pristup javascriptu ke cookie
            httponly=http_only,
            # - samesite='strict': omezi posilani cookie mezi weby
            samesite="strict",
        )


# === metoda: _revoke_family ===
# smaze pristupove a obnovovaci zaznamy jedne rodiny prihlaseni.
# vstup db: otevrena databazova relace od volajiciho
# vstup family_id: identifikator zaznamu dodany volajicim
# vraci: zadna navratova hodnota
def _revoke_family(db: Session, family_id: str) -> None:
    # - otisky pristupu v rodine prihlaseni
    # - where(): ponecha radky splnujici podminky
    access_hashes = select(RefreshToken.access_token_hash).where(
        # - vybere tokeny stejne rodiny prihlaseni
        RefreshToken.family_id == family_id
    )
    # - provede pripraveny sql prikaz
    db.execute(
        # - where(): ponecha radky splnujici podminky
        delete(AuthSession).where(AuthSession.token_hash.in_(access_hashes)),
        # - execution_options: nastaveni provedeni prikazu sqlalchemy
        execution_options={"synchronize_session": False},
    )
    # - provede pripraveny sql prikaz
    db.execute(
        # - where(): ponecha radky splnujici podminky
        delete(RefreshToken).where(RefreshToken.family_id == family_id),
        # - execution_options: nastaveni provedeni prikazu sqlalchemy
        execution_options={"synchronize_session": False},
    )


# === metoda: _mint_pair ===
# vytvori nahodne tokeny a pripravi jejich databazove zaznamy bez potvrzeni transakce.
# vstup db: otevrena databazova relace od volajiciho
# vstup user: objekt uctu predany volajicim
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup family_id: identifikator zaznamu dodany volajicim
# vstup expires_at: pevny konec platnosti od volajici metody
# vraci: trojice textovych hodnot
def _mint_pair(
    # - user: ucet; doda volajici nebo zavislost overujici prihlaseni
    db: Session, user: User, config: ApiConfig, family_id: str, expires_at: datetime
# - sipka urcuje typ vracene hodnoty
) -> tuple[str, str, str]:
    # - aktualni cas pro kontrolu platnosti
    now = datetime.now(UTC)
    # - odmitne jiz vyprselou platnost prihlaseni
    if expires_at <= now:
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Přihlášení vypršelo. Přihlas se znovu.")
    # - rozbali hodnoty do samostatnych promennych
    access, refresh, csrf = (secrets.token_urlsafe(32) for _ in range(3))
    # - rozbali hodnoty do samostatnych promennych
    fingerprint, csrf_hash = credential_digest(user), token_digest(csrf)
    # - prida zaznam do databazove relace
    db.add(
        # - model pristupove prihlasovaci relace
        AuthSession(
            # - token_hash: ulozeny otisk tokenu
            token_hash=token_digest(access),
            # - user_id: identifikator propojeneho uctu
            user_id=user.id,
            # - csrf_hash: ulozeny otisk csrf tokenu
            csrf_hash=csrf_hash,
            # - credential_hash: otisk aktualniho stavu uctu
            credential_hash=fingerprint,
            # - created_at: cas vytvoreni zaznamu
            created_at=now,
            # - expires_at: pevny cas vyprseni platnosti
            expires_at=min(
                # - seconds: casovy rozdil zadany v sekundach
                now + timedelta(seconds=config.access_ttl_seconds), expires_at
            ),
        )
    )
    # - prida zaznam do databazove relace
    db.add(
        # - model obnovovaciho tokenu a jeho historie
        RefreshToken(
            # - token_hash: ulozeny otisk tokenu
            token_hash=token_digest(refresh),
            # - family_id: rodina tokenu jednoho prihlaseni
            family_id=family_id,
            # - user_id: identifikator propojeneho uctu
            user_id=user.id,
            # - access_token_hash: otisk propojeneho pristupoveho tokenu
            access_token_hash=token_digest(access),
            # - csrf_hash: ulozeny otisk csrf tokenu
            csrf_hash=csrf_hash,
            # - credential_hash: otisk aktualniho stavu uctu
            credential_hash=fingerprint,
            # - created_at: cas vytvoreni zaznamu
            created_at=now,
            # - expires_at: pevny cas vyprseni platnosti
            expires_at=expires_at,
        )
    )
    # - vrati vypocitanou hodnotu
    return access, refresh, csrf


# === metoda: _check_csrf ===
# overi odeslany csrf token proti jeho ulozenemu otisku.
# vstup value: hodnota predana volajicim
# vstup expected: ocekavany otisk nacteny z relace
# vraci: zadna navratova hodnota
def _check_csrf(value: str | None, expected: str) -> None:
    # - overi povoleny format souboru nebo textu
    if (
        # - rozpozna chybejici nebo prazdny token
        not value
        # - pripadne staci splneni teto dalsi podminky
        or not _TOKEN.fullmatch(value)
        # - pripadne staci splneni teto dalsi podminky
        or not secrets.compare_digest(token_digest(value), expected)
    ):
        # - odmitne akci bez opravneni
        raise HTTPException(403, "Chybí platný CSRF token. Přihlas se znovu.")




# ****************************************************************************
# *** vlastni [v01.01] | prihlaseni a cookie ***
# otazka: kde vznika prihlasovaci relace?
# - authenticate_user predtim overi heslo a aktivni ucet.
# - _mint_pair vytvori pristupovy, obnovovaci a csrf token; databaze uchovava otisky.
# - set_session_cookies vrati chranene cookie prohlizeci.
# ****************************************************************************

# === metoda: start_session ===
# nahradi tuto prihlasovaci relaci a po potvrzeni transakce odesle nove cookie.
# vstup db: otevrena databazova relace od volajiciho
# vstup request: http pozadavek dodany fastapi
# vstup response: odpoved od volajiciho nebo fastapi
# vstup user: objekt uctu predany volajicim
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vraci: zadna navratova hodnota
def start_session(
    # - user: ucet; doda volajici nebo zavislost overujici prihlaseni
    db: Session, request: Request, response: Response, user: User, config: ApiConfig
# - sipka urcuje typ vracene hodnoty
) -> None:
    # - aktualni cas pro kontrolu platnosti
    now = datetime.now(UTC)
    # uspesne overeni hesla drzi zamek uzivatele az do tohoto potvrzeni.
    # - drive vydana obnovovaci cookie
    old_refresh = read_refresh_token(request, config)
    # - vyhleda rodinu predchoziho obnovovaciho tokenu
    if old_refresh:
        # - drive ulozeny prihlasovaci zaznam
        previous = db.get(RefreshToken, token_digest(old_refresh))
        # - overi chybejici hodnotu
        if previous is not None and previous.user_id == user.id:
            # - zrusi celou rodinu prihlaseni
            _revoke_family(db, previous.family_id)
    # - jinak se provede tato nahradni vetev
    else:
        # - drive vydana pristupova cookie
        old_access = read_session_token(request, config)
        # - vyhleda rodinu predchoziho pristupoveho tokenu
        if old_access:
            # - drive ulozeny prihlasovaci zaznam
            # - scalar(): nacte jednu hodnotu dotazu
            previous = db.scalar(
                # - where(): ponecha radky splnujici podminky
                select(RefreshToken).where(
                    # - dohleda rodinu puvodniho pristupoveho tokenu
                    RefreshToken.access_token_hash == token_digest(old_access),
                    # - id: identifikator vysledneho zaznamu
                    RefreshToken.user_id == user.id,
                )
            )
            # - overi chybejici hodnotu
            if previous is not None:
                # - zrusi celou rodinu prihlaseni
                _revoke_family(db, previous.family_id)
    # - provede pripraveny sql prikaz
    db.execute(
        # - where(): ponecha radky splnujici podminky
        delete(AuthSession).where(
            # - id: identifikator vysledneho zaznamu
            AuthSession.user_id == user.id, AuthSession.expires_at <= now
        ),
        # - execution_options: nastaveni provedeni prikazu sqlalchemy
        execution_options={"synchronize_session": False},
    )
    # - provede pripraveny sql prikaz
    db.execute(
        # - where(): ponecha radky splnujici podminky
        delete(RefreshToken).where(
            # - id: identifikator vysledneho zaznamu
            RefreshToken.user_id == user.id, RefreshToken.expires_at <= now
        ),
        # - execution_options: nastaveni provedeni prikazu sqlalchemy
        execution_options={"synchronize_session": False},
    )
    # - pevny konec platnosti relace
    expires_at = now + timedelta(seconds=config.refresh_ttl_seconds)
    # - rozbali hodnoty do samostatnych promennych
    access, refresh, csrf = _mint_pair(
        # - pevna hodnota pouzita v teto operaci
        db, user, config, secrets.token_hex(16), expires_at
    )
    # - potvrdi celou databazovou transakci
    db.commit()
    # - prida nove vydane cookie relace
    set_session_cookies(response, config, access, refresh, csrf, expires_at)


# === metoda: _locked_refresh ===
# pred zmenou relace zamkne uzivatele i obnovovaci zaznam.
# vstup db: otevrena databazova relace od volajiciho
# vstup token_hash: otisk tokenu predany volajicim
# vraci: dvojice obnovovaciho zaznamu a uzivatele, nebo none
def _locked_refresh(db: Session, token_hash: str) -> tuple[RefreshToken, User] | None:
    # - mozny odpovidajici obnovovaci zaznam
    candidate = db.get(RefreshToken, token_hash)
    # - overi chybejici hodnotu
    if candidate is None:
        # - vrati tuto pevnou hodnotu
        return None
    # - nacteny nebo nove vytvareny ucet
    # - scalar(): nacte jednu hodnotu dotazu
    # - with_for_update(): zamkne vybrane radky po dobu transakce
    # - where(): ponecha radky splnujici podminky
    user = db.scalar(select(User).where(User.id == candidate.user_id).with_for_update())
    # - vybrany databazovy zaznam
    # - scalar(): nacte jednu hodnotu dotazu
    record = db.scalar(
        # - with_for_update(): zamkne vybrane radky po dobu transakce
        # - where(): ponecha radky splnujici podminky
        select(RefreshToken)
        # - ponecha zaznamy splnujici uvedenou podminku
        .where(RefreshToken.token_hash == token_hash)
        # - zamkne vybrane zaznamy do konce transakce
        .with_for_update()
        # - populate_existing=true: znovu nacte objekty z databaze
        .execution_options(populate_existing=True)
    )
    # - vrati vypocitanou hodnotu
    return (record, user) if record is not None and user is not None else None




# ****************************************************************************
# *** technicka volba | jednorazova obnova prihlaseni ***
# otazka: jak pokracuje prihlaseni po vyprseni kratkeho tokenu?
# - _locked_refresh zamkne uzivatele a obnovovaci zaznam.
# - _check_csrf overi ochranu pozadavku; novy par neprodlouzi puvodni konec prihlaseni.
# ****************************************************************************

# === metoda: refresh_session ===
# jednou pouzije obnovovaci token a nahradi dvojici tokenu.
# vstup db: otevrena databazova relace od volajiciho
# vstup request: http pozadavek dodany fastapi
# vstup response: odpoved od volajiciho nebo fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# vraci: schema odpovedi s udaji uzivatele
def refresh_session(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: Session,
    # - request: http pozadavek; doda fastapi pri zpracovani volani
    request: Request,
    # - response: http odpoved; preda ji volajici nebo fastapi
    response: Response,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: ApiConfig,
    # - csrf_token: ochranny token z hlavicky pozadavku x-csrf-token
    csrf_token: str | None,
# - sipka urcuje typ vracene hodnoty
) -> UserResponse:
    # - token nacteny z cookie pozadavku
    token = read_refresh_token(request, config)
    # - zamknuty obnovovaci zaznam a ucet
    locked = _locked_refresh(db, token_digest(token)) if token else None
    # - overi chybejici hodnotu
    if locked is None:
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Obnovení přihlášení není platné.")
    # - rozbali hodnoty do samostatnych promennych
    record, user = locked
    # - rozbali hodnoty do samostatnych promennych
    now, expires_at = datetime.now(UTC), _utc(record.expires_at)
    # - odmitne relaci po zmene prihlasovacich udaju
    if (
        # - overi, zda uz vyprsela platnost prihlaseni
        expires_at <= now
        # - is_active: priznak povoleneho uctu
        or not user.is_active
        # - pripadne staci splneni teto dalsi podminky
        or not secrets.compare_digest(record.credential_hash, credential_digest(user))
    ):
        # - zrusi celou rodinu prihlaseni
        _revoke_family(db, record.family_id)
        # - potvrdi celou databazovou transakci
        db.commit()
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    # - overi csrf token navazany na relaci
    _check_csrf(csrf_token, record.csrf_hash)
    # - odmitne jiz pouzity obnovovaci token
    if record.used_at is not None:
        # pouzite tokeny zustavaji do konce platnosti, aby opakovane pouziti zrusilo celou rodinu.
        # - zrusi celou rodinu prihlaseni
        _revoke_family(db, record.family_id)
        # - potvrdi celou databazovou transakci
        db.commit()
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Opakované použití refresh tokenu. Přihlas se znovu.")
    # - vysledek operace pro dalsi kontroly
    result = user_response(db, user)
    # - vysledek jednorazove aktualizace tokenu
    claimed = db.execute(
        # - where(): ponecha radky splnujici podminky
        update(RefreshToken)
        # - ponecha zaznamy splnujici uvedenou podminku
        .where(
            # - pevna hodnota pouzita v teto operaci
            RefreshToken.token_hash == record.token_hash, RefreshToken.used_at.is_(None)
        )
        # - used_at: cas pouziti obnovovaciho tokenu
        .values(used_at=now),
        # - execution_options: nastaveni provedeni prikazu sqlalchemy
        execution_options={"synchronize_session": False},
    )
    # - vyzaduje aktualizaci prave jednoho tokenu
    if claimed.rowcount != 1:
        # - zrusi celou rodinu prihlaseni
        _revoke_family(db, record.family_id)
        # - potvrdi celou databazovou transakci
        db.commit()
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Obnovení přihlášení již bylo použito.")
    # - provede pripraveny sql prikaz
    db.execute(
        # - where(): ponecha radky splnujici podminky
        delete(AuthSession).where(AuthSession.token_hash == record.access_token_hash)
    )
    # - rozbali hodnoty do samostatnych promennych
    access, refresh, csrf = _mint_pair(db, user, config, record.family_id, expires_at)
    # - potvrdi celou databazovou transakci
    db.commit()
    # - prida nove vydane cookie relace
    set_session_cookies(response, config, access, refresh, csrf, expires_at)
    # - vrati pripraveny vysledek
    return result


# === metoda: end_session ===
# overi ochranu odhlaseni, zrusi tuto rodinu prihlaseni a odstrani cookie.
# vstup db: otevrena databazova relace od volajiciho
# vstup request: http pozadavek dodany fastapi
# vstup response: odpoved od volajiciho nebo fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# vraci: zadna navratova hodnota
def end_session(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: Session,
    # - request: http pozadavek; doda fastapi pri zpracovani volani
    request: Request,
    # - response: http odpoved; preda ji volajici nebo fastapi
    response: Response,
    # - config: nastaveni api; pochazi ze zavislosti nebo volajici funkce
    config: ApiConfig,
    # - csrf_token: ochranny token z hlavicky pozadavku x-csrf-token
    csrf_token: str | None,
# - sipka urcuje typ vracene hodnoty
) -> None:
    # - token nacteny z cookie pozadavku
    token = read_refresh_token(request, config)
    # - pokracuje dodanym obnovovacim tokenem
    if token:
        # - zamknuty obnovovaci zaznam a ucet
        locked = _locked_refresh(db, token_digest(token))
    # - jinak se provede tato nahradni vetev
    else:
        # - zamknuty obnovovaci zaznam a ucet
        locked = None
    # - overi chybejici hodnotu
    if locked is None:
        # - nacte a overi format pristupoveho tokenu
        access = read_session_token(request, config)
        # - mozny odpovidajici obnovovaci zaznam
        candidate = (
            # - scalar(): nacte jednu hodnotu dotazu
            db.scalar(
                # - where(): ponecha radky splnujici podminky
                select(RefreshToken).where(
                    # - vybere obnoveni navazane na aktualni pristup
                    RefreshToken.access_token_hash == token_digest(access),
                    # - pevna hodnota pouzita v teto operaci
                    RefreshToken.used_at.is_(None),
                )
            )
            # - filtr ponecha pouze polozky splnujici podminku
            if access
            # - pevna hodnota pouzita v teto operaci
            else None
        )
        # - zamknuty obnovovaci zaznam a ucet
        locked = (
            # - pevna hodnota pouzita v teto operaci
            _locked_refresh(db, candidate.token_hash) if candidate is not None else None
        )
    # - overi chybejici hodnotu
    if locked is not None:
        # - rozbali hodnoty do samostatnych promennych
        record, _ = locked
        # - overi csrf token navazany na relaci
        _check_csrf(csrf_token, record.csrf_hash)
        # - zrusi celou rodinu prihlaseni
        _revoke_family(db, record.family_id)
        # - potvrdi celou databazovou transakci
        db.commit()
    # - odstrani cookie v odpovedi prohlizeci
    clear_session_cookies(response, config)


# === metoda: authenticated_user ===
# overi pristup, stav uctu, platnost relace a ochranu menicich pozadavku.
# vstup db: otevrena databazova relace od volajiciho
# vstup request: http pozadavek dodany fastapi
# vstup config: nastaveni ze zavislosti nebo od volajiciho
# vstup csrf_token: token z hlavicky x-csrf-token pozadavku
# vraci: objekt uzivatele
def authenticated_user(
    # - db: otevrena databazova relace; preda ji volajici sluzba nebo router
    db: Session, request: Request, config: ApiConfig, csrf_token: str | None = None
# - sipka urcuje typ vracene hodnoty
) -> User:
    # - token nacteny z cookie pozadavku
    token = read_session_token(request, config)
    # - overi chybejici hodnotu
    if token is None:
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Přihlášení je vyžadováno.")
    # - vybrany databazovy zaznam
    row = db.execute(
        # - where(): ponecha radky splnujici podminky
        # - join(): propoji radky se shodnymi identifikatory
        select(User, AuthSession)
        # - id: identifikator vysledneho zaznamu
        .join(AuthSession, AuthSession.user_id == User.id)
        # - propoji radky souvisejicich tabulek
        .join(
            # - model obnovovaciho tokenu a jeho historie
            RefreshToken,
            # - propoji obnovovaci a pristupovy zaznam otiskem
            (RefreshToken.access_token_hash == AuthSession.token_hash)
            # - id: identifikator vysledneho zaznamu
            & (RefreshToken.user_id == User.id),
        )
        # - ponecha zaznamy splnujici uvedenou podminku
        .where(
            # - vybere relaci odpovidajici predanemu tokenu
            AuthSession.token_hash == token_digest(token),
            # - vyzaduje dosud platny pristupovy token
            AuthSession.expires_at > datetime.now(UTC),
            # - pevna hodnota pouzita v teto operaci
            User.is_active.is_(True),
            # - pevna hodnota pouzita v teto operaci
            RefreshToken.used_at.is_(None),
            # - vyzaduje dosud platny obnovovaci token
            RefreshToken.expires_at > datetime.now(UTC),
        )
    # - nacte prvni nalezenou dvojici zaznamu
    ).first()
    # - overi chybejici hodnotu
    if row is None:
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    # - rozbali hodnoty do samostatnych promennych
    user, session = row
    # - odmitne relaci po zmene prihlasovacich udaju
    if not secrets.compare_digest(session.credential_hash, credential_digest(user)):
        # - odmitne chybejici nebo neplatne prihlaseni
        raise HTTPException(401, "Údaje účtu se změnily. Přihlas se znovu.")
    # - chrani pozadavky menici data
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        # - overi csrf token navazany na relaci
        _check_csrf(csrf_token, session.csrf_hash)
    # - ulozi otisk relace do stavu pozadavku
    request.state.session_hash = session.token_hash
    # - vrati pripraveny vysledek
    return user


# === trida: LoginThrottle ===
# sleduje nedavne neuspesne pokusy o prihlaseni v tomto procesu.
class LoginThrottle:
    """omezovani cetnosti v kazdem procesu pro soucasne nasazeni s jednim procesem api."""

    # === metoda: __init__ ===
    # vytvori evidenci pokusu o prihlaseni s limitem a casovym oknem.
    # vstup self: aktualni instance vytvorena pythonem
    # vstup limit: nejvyssi pocet od volajiciho
    # vstup window: delka okna pokusu v sekundach
    # vraci: zadna navratova hodnota
    def __init__(self, limit: int = 5, window: int = 60) -> None:
        # - rozbali hodnoty do samostatnych promennych
        self.limit, self.window = limit, window
        # - shromazdene pokusy nebo zaznamy logu
        self.entries: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
        # - zamek chrani sdilenou evidenci pokusu
        self.lock = Lock()

    # === metoda: check ===
    # zaznamena pokus o prihlaseni a odmitne prekroceni limitu v casovem okne.
    # vstup self: aktualni instance vytvorena pythonem
    # vstup key: klient a email od volajiciho
    # vraci: zadna navratova hodnota
    def check(self, key: tuple[str, str]) -> None:
        # - aktualni cas pro kontrolu platnosti
        now = monotonic()
        # - chrani stav sdileny mezi vlakny
        with self.lock:
            # - shromazdene pokusy nebo zaznamy logu
            entries = self.entries.setdefault(key, deque())
            # - projde jednotlive polozky nebo podminky
            while entries and entries[0] <= now - self.window:
                # - odstrani nejstarsi vyprsely pokus
                entries.popleft()
            # - overi pocet, velikost nebo jedinecnost
            # - len(): spocita znaky nebo polozky
            if len(entries) >= self.limit:
                # - odmitne prilis mnoho prihlasovacich pokusu
                raise HTTPException(
                    # - text chybove zpravy pro tuto podminku
                    429,
                    # - text chybove zpravy pro tuto podminku
                    "Příliš mnoho pokusů. Zkus to za minutu.",
                    # - headers: metadata pozadavku nebo odpovedi
                    # - str(): prevede hodnotu na text
                    headers={"Retry-After": str(self.window)},
                )
            # - prida polozku do seznamu
            entries.append(now)
            # - oznaci klienta jako naposledy pouziteho
            self.entries.move_to_end(key)
            # - projde jednotlive polozky nebo podminky
            # - len(): spocita znaky nebo polozky
            while len(self.entries) > 1024:
                # - odstrani nejstarsi ulozeny zaznam klienta
                self.entries.popitem(last=False)

    # === metoda: reset ===
    # vymaze historii pokusu o prihlaseni jednoho klienta a emailu.
    # vstup self: aktualni instance vytvorena pythonem
    # vstup key: klient a email od volajiciho
    # vraci: zadna navratova hodnota
    def reset(self, key: tuple[str, str]) -> None:
        # - chrani stav sdileny mezi vlakny
        with self.lock:
            # - odstrani evidenci pokusu pro tento klic
            self.entries.pop(key, None)
