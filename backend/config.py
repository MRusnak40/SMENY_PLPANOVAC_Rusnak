"""nastaveni http a prihlasovacich relaci. nesifrovane http cookie jsou povoleny jen pro mistni adresy."""
# - csrf: brani nechtenym zmenam pod prihlasenym uctem
# - cors: pravidla pristupu z jineho webu
# - puvod stranky: protokol, adresa a pripadny port
# - prostredi: promenne z compose nebo terminalu
# - tuple[str, ...]: libovolne dlouha n-tice textu

# - prace se systemem a prostredim
import os
# - automaticke vytvoreni konfiguracni tridy
from dataclasses import dataclass
# - rozebrani webove adresy
from urllib.parse import urlsplit


# === Class: ApiConfig ===
# uchovava nastaveni api a po vytvoreni overi jeho hodnoty.
@dataclass(frozen=True)
class ApiConfig:
    # - cookie vyzaduje sifrovane https
    cookie_secure: bool = True
    # - zapne vyber vyvojoveho uctu
    dev_account_picker: bool = False
    # - platnost pristupoveho tokenu v sekundach
    access_ttl_seconds: int = 300
    # - platnost prihlaseni v sekundach
    refresh_ttl_seconds: int = 604800
    # - povolene adresy zdrojovych stranek
    allowed_origins: tuple[str, ...] = (
        # - frontend: mistni pocitac, port 5173
        "http://localhost:5173",
        # - frontend: mistni adresa ipv4, port 5173
        "http://127.0.0.1:5173",
        # - backend: mistni pocitac, port 8000
        "http://localhost:8000",
        # - backend: mistni adresa ipv4, port 8000
        "http://127.0.0.1:8000",
    )

    # === Method: __post_init__ ===
    # overi nastaveni pote, co python vytvori tento objekt konfigurace.
    # vstup self: aktualni instance vytvorena pythonem
    # vraci: zadna navratova hodnota
    def __post_init__(self) -> None:
        # - platnost pristupu 60 az 3600 sekund
        if not 60 <= self.access_ttl_seconds <= 3600:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("ACCESS_TOKEN_TTL_SECONDS must be between 60 and 3600.")
        # - obnovovaci token musi platit dele
        if not self.access_ttl_seconds < self.refresh_ttl_seconds <= 2592000:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError(
                # - text chybove zpravy pro tuto podminku
                "Refresh lifetime must exceed access lifetime and be at most 30 days."
            )
        # - vyzaduje alespon jednu povolenou adresu
        if not self.allowed_origins:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("At least one APP_ALLOWED_ORIGINS entry is required.")
        # - projde jednotlive polozky nebo podminky
        for origin in self.allowed_origins:
            # - overeny vstup nebo rozebrana adresa
            parsed = urlsplit(origin)
            # - odmitne prihlasovaci udaje a cestu v adrese
            if (
                # - povoli jen protokol http nebo https
                parsed.scheme not in {"http", "https"}
                # - nebo chybi adresa serveru
                or not parsed.hostname
                # - nebo adresa obsahuje prihlasovaci jmeno
                or parsed.username
                # - nebo adresa obsahuje heslo
                or parsed.password
                # - nebo adresa obsahuje cestu za serverem
                or parsed.path
                # - nebo adresa obsahuje parametry dotazu
                or parsed.query
                # - nebo adresa obsahuje kotvu za mrizkou
                or parsed.fragment
            ):
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError(
                    # - text chybove zpravy pro tuto podminku
                    "Allowed origins must be HTTP(S) origins without paths."
                )
            # - uplatni pozadavek na https cookie
            if not self.cookie_secure and parsed.hostname not in {
                # - textovy nazev tohoto pocitace
                "localhost",
                # - mistni adresa tohoto pocitace v ipv4
                "127.0.0.1",
                # - mistni adresa tohoto pocitace v ipv6
                "::1",
            }:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError(
                    # - text chybove zpravy pro tuto podminku
                    "Cookies without Secure are allowed only on loopback origins."
                )

    # === Method: session_cookie ===
    # vrati nazev pristupove cookie pouzivany starsim volajicim kodem.
    # vstup self: aktualni instance vytvorena pythonem
    # vraci: textova hodnota
    # - metoda se cte jako vlastnost
    @property
    def session_cookie(self) -> str:
        # - vrati vypocitanou hodnotu
        return self.access_cookie

    # === Method: access_cookie ===
    # vrati nazev pristupove cookie pro http nebo https.
    # vstup self: aktualni instance vytvorena pythonem
    # vraci: textova hodnota
    # - metoda se cte jako vlastnost
    @property
    def access_cookie(self) -> str:
        # - vrati vypocitanou hodnotu
        return "__Host-shift_access" if self.cookie_secure else "shift_access"

    # === Method: refresh_cookie ===
    # vrati nazev obnovovaci cookie pro http nebo https.
    # vstup self: aktualni instance vytvorena pythonem
    # vraci: textova hodnota
    # - metoda se cte jako vlastnost
    @property
    def refresh_cookie(self) -> str:
        # obnovovaci cookie prohlizec posila pouze prihlasovacim endpointum.
        # - vrati vypocitanou hodnotu
        return "__Secure-shift_refresh" if self.cookie_secure else "shift_refresh"

    # === Method: csrf_cookie ===
    # vrati nazev csrf cookie pro http nebo https.
    # vstup self: aktualni instance vytvorena pythonem
    # vraci: textova hodnota
    # - metoda se cte jako vlastnost
    @property
    def csrf_cookie(self) -> str:
        # - vrati vypocitanou hodnotu
        return "__Host-shift_csrf" if self.cookie_secure else "shift_csrf"


# === Method: load_config ===
# nacte promenne prostredi a sestavi nastaveni api.
# vstupy: volajici nepredava zadne argumenty
# vraci: objekt nastaveni api
def load_config() -> ApiConfig:
    # - cookie se posila jen pres https
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower()
    # - prijme pouze text true nebo false
    if secure not in {"true", "false"}:
        # - odmitne hodnoty porusujici pravidlo
        raise ValueError("SESSION_COOKIE_SECURE must be true or false.")
    # - nacte prepinac vyvojovych uctu z prostredi
    picker = os.getenv("DEV_ACCOUNT_PICKER", "false").lower()
    # - prijme pouze text true nebo false
    if picker not in {"true", "false"}:
        # - odmitne hodnoty porusujici pravidlo
        raise ValueError("DEV_ACCOUNT_PICKER must be true or false.")
    # - nacte povolene zdrojove adresy z prostredi
    raw = os.getenv("APP_ALLOWED_ORIGINS")
    # - oddeli adresy carkou; jinak pouzije vychozi
    origins = (
        # - textova hodnota zapsana primo v kodu
        tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())
        # - prednost maji vylozene zadane adresy
        if raw is not None
        # - jinak pouzije vychozi adresy konfigurace
        else ApiConfig.allowed_origins
    )
    # - vrati vypocitanou hodnotu
    return ApiConfig(
        # - cookie_secure: cookie vyzaduje sifrovane https
        cookie_secure=secure == "true",
        # - dev_account_picker: zapne vyber vyvojoveho uctu
        dev_account_picker=picker == "true",
        # - access_ttl_seconds: platnost pristupoveho tokenu v sekundach
        # - int(): prevede hodnotu na cele cislo
        access_ttl_seconds=int(
            # - nacte promennou prostredi nebo vychozi hodnotu
            os.getenv(
                # - textova hodnota zapsana primo v kodu
                "ACCESS_TOKEN_TTL_SECONDS", os.getenv("SESSION_TTL_SECONDS", "300")
            )
        ),
        # - refresh_ttl_seconds: platnost prihlaseni v sekundach
        # - int(): prevede hodnotu na cele cislo
        refresh_ttl_seconds=int(os.getenv("REFRESH_TOKEN_TTL_SECONDS", "604800")),
        # - allowed_origins: povolene adresy zdrojovych stranek
        allowed_origins=origins,
    )
