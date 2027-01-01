"""regresni kontroly http a zabezpeceni pouzivajici pouze oddelenou databazi v pameti."""
# - vstupy: umela data z testu
# - self: testovaci instance vytvorena knihovnou unittest
# - fixtures: sdilena data ze souboru fixtures.py
# - patch: docasna nahrada metody nebo hodnoty
# - kontroly: skutecna a pote ocekavana hodnota
# - 200: pozadavek probehl uspesne
# - 201: zaznam byl vytvoren
# - 204: uspech bez tela odpovedi
# - 400: neplatny pozadavek nebo prenos
# - 401: je vyzadovano platne prihlaseni
# - 403: pozadovana akce je zakazana
# - 404: pozadovany prostredek nebyl nalezen
# - 422: selhalo overeni vstupnich dat
# - 429: prilis mnoho prihlasovacich pokusu
# - 501: operace sluzby neni implementovana
# - 503: pozadovany prostredek je nedostupny
# - csrf: brani nechtenym zmenam pod prihlasenym uctem
# - cors: pravidla pristupu z jineho webu

# - prace se systemem a prostredim
import os
# - pomocne funkce cest importu pythonu
import sys
# - testovaci knihovna pythonu a nahrady
import unittest
# - docasne testovaci slozky s automatickym uklidem
import tempfile
# - datumy, casove udaje a delky
from datetime import UTC, datetime, timedelta
# - objekty cest k souborum
from pathlib import Path
# - testovaci knihovna pythonu a nahrady
from unittest.mock import patch

# - nastavi oddelenou testovaci databazi
os.environ.update(
    # - db_user: testovaci uzivatel databaze
    # - db_password: testovaci heslo databaze
    # - db_host: testovaci adresa databazoveho serveru
    # - db_port: testovaci port databazoveho serveru
    # - db_name: nazev oddelene testovaci databaze
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
# - umozni zde importovat moduly backendu
# - nacte a overi identifikator z adresy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# - webovy framework a zavislosti endpointu
from fastapi.testclient import TestClient
# - databazove modely, relace a dotazy
from sqlalchemy import create_engine, event, func, select
# - databazove modely, relace a dotazy
from sqlalchemy.orm import sessionmaker
# - databazove modely, relace a dotazy
from sqlalchemy.pool import StaticPool

# - pomocne funkce konfigurace api
from config import ApiConfig
# - pripojeni a relace projektove databaze
from database import Base, get_db
# - volitelne oddelene uloziste vyvojovych hesel
from dev_login import (
    # - import vytvoreni tabulky pod testovacim nazvem
    create_table as create_test_password_table,
    # - import smazani kopii hesel pod testovacim nazvem
    purge as purge_test_passwords,
    # - volitelna tabulka vyvojovych kopii hesel
    test_credentials,
)
# - tovarna vytvarejici aplikaci fastapi
from main import create_app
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
from schemas import EmployeePatch, GenerationStart, RequestResponse
# - pomocne funkce prihlaseni a relaci
from security import hash_password, token_digest
# - funkce projektovych obchodnich operaci
from services import requests, workspace
# - funkce projektovych obchodnich operaci
from services import employees, generation, planning, settings as settings_service
# - umela data ze souboru tests/fixtures.py
from fixtures import (
    # - import umeleho zamestnance pod testovacim nazvem
    employee as employee_fixture,
    # - import umele konfigurace pod testovacim nazvem
    settings as settings_fixture,
    # - import umeleho pracovniho prostoru pod testovacim nazvem
    workspace as workspace_fixture,
)


# === Class: ApiTests ===
# sdruzuje testy, ktere knihovna unittest vyhleda a spusti.
class ApiTests(unittest.TestCase):
    # === Method: setUpClass ===
    # pred testy tridy jednou vytvori spolecny testovaci otisk hesla.
    # vstup cls: aktualni trida dodana pythonem
    # - python doda tridu cls misto instance self
    @classmethod
    def setUpClass(cls):
        # - zadane nebo testem dodane heslo
        cls.password = "Example-password-8"
        # - vystup knihovny hesel pro ulozeni
        cls.password_hash = hash_password(cls.password)

    # === Method: setUp ===
    # pred kazdou testovaci metodou pripravi cerstva testovaci data.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def setUp(self):
        # - spravce pripojeni k databazi
        self.engine = create_engine(
            # - poolclass: strategie opetovneho pouziti databazovych spojeni
            # - connect_args: volby pripojeni databazoveho ovladace
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )

        # === Method: sqlite_functions ===
        # prida sql funkce a kontroly cizich klicu potrebne pro testy sqlite.
        # vstup connection: otevrene pripojeni dodane sqlalchemy
        # vstup record: zaznam pripojeni dodany sqlalchemy
        # - sqlalchemy zavola obsluhu teto udalosti
        @event.listens_for(self.engine, "connect")
        def sqlite_functions(connection, record):
            # - zaregistruje pomocnou sql funkci pro sqlite
            # - lambda: kratka nepojmenovana pomocna funkce
            connection.create_function("btrim", 1, lambda value: value.strip())
            # - provede pripraveny sql prikaz
            connection.execute("PRAGMA foreign_keys = ON")

        # - vybrane definice tabulek sqlalchemy
        tables = [
            # - definice databazove tabulky uvedeneho modelu
            User.__table__,
            # - definice databazove tabulky uvedeneho modelu
            Employee.__table__,
            # - definice databazove tabulky uvedeneho modelu
            Qualification.__table__,
            # - definice databazove tabulky uvedeneho modelu
            EmployeeQualification.__table__,
            # - definice databazove tabulky uvedeneho modelu
            AuthSession.__table__,
            # - definice databazove tabulky uvedeneho modelu
            RefreshToken.__table__,
        ]
        # - vytvori chybejici tabulky modelu
        Base.metadata.create_all(self.engine, tables=tables)
        # - tovarna vytvarejici databazove relace
        self.sessions = sessionmaker(self.engine)
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - pripravi vice zaznamu k ulozeni
            db.add_all(
                # - zacatek seznamu souvisejicich zaznamu
                [
                    # - model prihlasovaciho uctu
                    User(
                        # - id=1: identifikator zaznamu
                        id=1,
                        # - email='manager@example.com': emailova adresa uctu
                        email="manager@example.com",
                        # - full_name='manager': cele jmeno uzivatele uctu
                        full_name="Manager",
                        # - password_hash: ulozeny otisk hesla
                        password_hash=self.password_hash,
                        # - role='manager': role urcujici opravneni uctu
                        role="manager",
                        # - is_active=true: priznak aktivniho uctu
                        is_active=True,
                    ),
                    # - model prihlasovaciho uctu
                    User(
                        # - id=2: identifikator zaznamu
                        id=2,
                        # - email='staff@example.com': emailova adresa uctu
                        email="staff@example.com",
                        # - full_name='staff': cele jmeno uzivatele uctu
                        full_name="Staff",
                        # - password_hash: ulozeny otisk hesla
                        password_hash=self.password_hash,
                        # - role='staff': role urcujici opravneni uctu
                        role="staff",
                        # - is_active=true: priznak aktivniho uctu
                        is_active=True,
                    ),
                ]
            )
            # - odesle vlozeni, transakci ponecha otevrenou
            db.flush()
            # - prida zaznam do databazove relace
            # - user_id=2: identifikator propojeneho uctu
            # - profession='doctor': zobrazovany nazev profese
            # - profession_type='doctor': kategorie lekar nebo sestra
            db.add(Employee(user_id=2, profession="Doctor", profession_type="doctor"))
        # - konfigurace aplikace nebo testu
        self.config = ApiConfig(
            # - cookie_secure=true: cookie pouze pres https
            # - allowed_origins: povolene adresy zdrojovych stranek
            # - carka: jednoprvkova n-tice, nikoli text
            # - testserver: nazev https adresy testovaciho klienta
            cookie_secure=True, allowed_origins=("https://testserver",)
        )
        # - nastavena aplikace fastapi
        self.app = create_app(self.config)

        # === Method: test_db ===
        # misto skutecne zavislosti poskytne oddelenou testovaci databazovou relaci.
        # vstupy: volajici nepredava zadne argumenty
        def test_db():
            # - otevre relaci pomoci tovarny
            with self.sessions() as db:
                # - poskytne prostredek do dokonceni volajiciho
                yield db

        # - nahradi poskytovani databaze oddelenou testovaci relaci
        self.app.dependency_overrides[get_db] = test_db
        # - pripravi https testovaciho klienta s hlavickou puvodu
        self.client = TestClient(
            # - testovana instance aplikace
            self.app,
            # - base_url='https://testserver': adresa serveru testovaciho klienta
            base_url="https://testserver",
            # - headers: metadata pozadavku nebo odpovedi
            headers={"Origin": "https://testserver"},
        )

    # === Method: tearDown ===
    # po kazde testovaci metode uzavre jeji prostredky.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def tearDown(self):
        # - uzavre tento prostredek
        self.client.close()
        # - uvolni spojeni databazoveho enginu
        self.engine.dispose()

    # === Method: login ===
    # prihlasi se vybranym testovacim klientem a overi odpoved.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    # vstup client: volitelny klient od volajiciho testu
    # vstup email: email uctu od volajiciho
    def login(self, client=None, email="manager@example.com"):
        # - pouzije dodaneho klienta, jinak vychoziho
        client = client or self.client
        # - http odpoved na pozadavek
        response = client.post(
            # - json: telo pozadavku ve formatu json
            "/api/auth/login", json={"email": email, "password": self.password}
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200, response.text)
        # - vrati pripraveny vysledek
        return response

    # === Method: csrf ===
    # sestavi csrf hlavicku z cookie vybraneho testovaciho klienta.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    # vstup client: volitelny klient od volajiciho testu
    def csrf(self, client=None):
        # - pouzije dodaneho klienta, jinak vychoziho
        client = client or self.client
        # - vrati odpoved jako slovnik
        return {"X-CSRF-Token": client.cookies.get(self.config.csrf_cookie)}

    # === Method: test_account_picker_is_disabled_by_default ===
    # overovane chovani: overi, ze vyber vyvojoveho uctu je vychozim nastavenim vypnut.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_account_picker_is_disabled_by_default(self):
        # - http odpoved na pozadavek
        response = self.client.get("/api/auth/accounts")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.json(), {"enabled": False, "accounts": []})

    # === Method: test_https_test_picker_can_be_explicitly_enabled ===
    # overovane chovani: overi vylozene povoleni vyberu uctu pres https.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_https_test_picker_can_be_explicitly_enabled(self):
        # - konfigurace aplikace nebo testu
        config = ApiConfig(
            # - dev_account_picker=true: zapne vyber vyvojoveho uctu
            # - allowed_origins: povolene adresy zdrojovych stranek
            # - carka: jednoprvkova n-tice, nikoli text
            # - testserver: nazev https adresy testovaciho klienta
            dev_account_picker=True, allowed_origins=("https://testserver",)
        )
        # - vyzaduje pravdivou podminku
        self.assertTrue(config.cookie_secure)

    # === Method: picker_client ===
    # sestavi mistniho http klienta se zapnutym vyberem vyvojoveho uctu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def picker_client(self):
        # - vytvori volitelnou tabulku v testovaci databazi
        create_test_password_table(self.engine)
        # - nastavena aplikace fastapi
        app = create_app(
            # - objekt nastaveni prihlaseni a puvodu pozadavku
            ApiConfig(
                # - cookie_secure=false: povoli mistni http cookie
                cookie_secure=False,
                # - dev_account_picker=true: zapne vyber vyvojoveho uctu
                dev_account_picker=True,
                # - allowed_origins: povolene adresy zdrojovych stranek
                # - carka: jednoprvkova n-tice, nikoli text
                # - localhost: tento pocitac, puvod http testu
                allowed_origins=("http://localhost",),
            )
        )
        # - preda testovaci aplikaci stejnou nahradu databaze
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        # - vrati vypocitanou hodnotu
        return TestClient(
            # - base_url='http://localhost': adresa serveru testovaciho klienta
            # - headers: metadata pozadavku nebo odpovedi
            app, base_url="http://localhost", headers={"Origin": "http://localhost"}
        )

    # === Method: test_local_account_picker_returns_metadata_without_authenticating ===
    # overovane chovani: overi, ze mistni vyber uctu vraci metadata bez prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_local_account_picker_returns_metadata_without_authenticating(self):
        # - vytvori volitelnou tabulku v testovaci databazi
        create_test_password_table(self.engine)
        # - nastavena aplikace fastapi
        app = create_app(
            # - objekt nastaveni prihlaseni a puvodu pozadavku
            ApiConfig(
                # - cookie_secure=false: povoli mistni http cookie
                cookie_secure=False,
                # - dev_account_picker=true: zapne vyber vyvojoveho uctu
                dev_account_picker=True,
                # - allowed_origins: povolene adresy zdrojovych stranek
                # - carka: jednoprvkova n-tice, nikoli text
                # - localhost: tento pocitac, puvod http testu
                allowed_origins=("http://localhost",),
            )
        )
        # - preda testovaci aplikaci stejnou nahradu databaze
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        # - po bloku uzavre testovaciho klienta
        # - base_url='http://localhost': adresa serveru testovaciho klienta
        with TestClient(app, base_url="http://localhost") as client:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(client.get("/api/auth/accounts").status_code, 403)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                client.get(
                    # - headers: metadata pozadavku nebo odpovedi
                    "/api/auth/accounts", headers={"Origin": "http://evil.example"}
                # - hodnota porovnavana v tomto overeni testu
                ).status_code,
                # - hodnota porovnavana v tomto overeni testu
                403,
            )
            # - http odpoved na pozadavek
            response = client.get(
                # - headers: metadata pozadavku nebo odpovedi
                "/api/auth/accounts", headers={"Referer": "http://localhost/"}
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(response.status_code, 200)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                response.json(),
                # - hodnota porovnavana v tomto overeni testu
                {
                    # - enabled: zapnuti nebo docasne vypnuti pravidla
                    "enabled": True,
                    # - hodnota porovnavana v tomto overeni testu
                    "accounts": [
                        # - hodnota porovnavana v tomto overeni testu
                        {
                            # - id: identifikator zaznamu
                            "id": "1",
                            # - name: zobrazovane jmeno
                            "name": "Manager",
                            # - email: emailova adresa uctu
                            "email": "manager@example.com",
                            # - role: role urcujici opravneni uctu
                            "role": "admin",
                            # - active: priznak aktivniho uctu
                            "active": True,
                            # - password: odeslane heslo k uctu
                            "password": None,
                        },
                        # - hodnota porovnavana v tomto overeni testu
                        {
                            # - id: identifikator zaznamu
                            "id": "2",
                            # - name: zobrazovane jmeno
                            "name": "Staff",
                            # - email: emailova adresa uctu
                            "email": "staff@example.com",
                            # - role: role urcujici opravneni uctu
                            "role": "staff",
                            # - active: priznak aktivniho uctu
                            "active": True,
                            # - password: odeslane heslo k uctu
                            "password": None,
                        },
                    ],
                },
            )
            # - odmitne neocekavanou polozku nebo text
            self.assertNotIn("set-cookie", response.headers)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(client.get("/api/auth/me").status_code, 401)

    # === Method: test_test_password_can_be_saved_without_creating_a_session ===
    # overovane chovani: overi ulozeni vyvojoveho hesla bez zalozeni relace.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_test_password_can_be_saved_without_creating_a_session(self):
        # - po bloku uzavre testovaciho klienta
        with self.picker_client() as client:
            # - data vstupu nebo odpovedi
            data = {"email": "manager@example.com", "password": self.password}
            # - http odpoved na pozadavek
            # - json: telo pozadavku ve formatu json
            response = client.post("/api/auth/accounts/password", json=data)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(response.status_code, 204)
            # - odmitne neocekavanou polozku nebo text
            self.assertNotIn("set-cookie", response.headers)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(client.get("/api/auth/me").status_code, 401)
            # - odesle pozadavek testovacim klientem
            accounts = client.get("/api/auth/accounts")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(accounts.headers["Cache-Control"], "no-store")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(accounts.json()["accounts"][0]["password"], self.password)
            # - odesle pozadavek testovacim klientem
            # - json: telo pozadavku ve formatu json
            client.post("/api/auth/accounts/password", json=data)
            # - otevre relaci pomoci tovarny
            with self.sessions() as db:
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(
                    # - scalar(): nacte jednu hodnotu dotazu
                    db.scalar(select(func.count()).select_from(test_credentials)), 1
                )

    # === Method: test_test_password_rejects_incorrect_passwords_and_untrusted_origins ===
    # overovane chovani: overi odmitnuti chybneho vyvojoveho hesla a neduveryhodneho puvodu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_test_password_rejects_incorrect_passwords_and_untrusted_origins(self):
        # - po bloku uzavre testovaciho klienta
        with self.picker_client() as client:
            # - odesle pozadavek testovacim klientem
            wrong = client.post(
                # - textova hodnota zapsana primo v kodu
                "/api/auth/accounts/password",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": "incorrect-password"},
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(wrong.status_code, 401)
            # - odesle pozadavek testovacim klientem
            blocked = client.post(
                # - textova hodnota zapsana primo v kodu
                "/api/auth/accounts/password",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": self.password},
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Origin": "http://evil.example"},
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(blocked.status_code, 403)
            # - otevre relaci pomoci tovarny
            with self.sessions() as db:
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(
                    # - scalar(): nacte jednu hodnotu dotazu
                    db.scalar(select(func.count()).select_from(test_credentials)), 0
                )

    # === Method: test_test_mode_login_captures_password_but_normal_login_does_not ===
    # overovane chovani: overi, ze vyvojove prihlaseni zachyti heslo, ale bezne prihlaseni ne.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_test_mode_login_captures_password_but_normal_login_does_not(self):
        # - po bloku uzavre testovaciho klienta
        with self.picker_client() as client:
            # - prihlasi se testovaci pomocnou funkci
            self.login(client)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                client.get("/api/auth/accounts").json()["accounts"][0]["password"],
                # - hodnota porovnavana v tomto overeni testu
                self.password,
            )
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - provede pripraveny sql prikaz
            db.execute(test_credentials.delete())
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(test_credentials)), 0
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/accounts/password",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": self.password},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            404,
        )

    # === Method: test_changed_password_stops_offering_an_outdated_test_copy ===
    # overovane chovani: overi, ze po zmene hesla neni nabizena jeho stara kopie.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_changed_password_stops_offering_an_outdated_test_copy(self):
        # - po bloku uzavre testovaciho klienta
        with self.picker_client() as client:
            # - odesle pozadavek testovacim klientem
            client.post(
                # - textova hodnota zapsana primo v kodu
                "/api/auth/accounts/password",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": self.password},
            )
            # - potvrdi celek; pri chybe vrati zmeny
            with self.sessions.begin() as db:
                # - vystup knihovny hesel pro ulozeni
                db.get(User, 1).password_hash = hash_password("New-example-password-8")
            # - vyzaduje chybejici ulozenou hodnotu
            self.assertIsNone(
                # - hodnota porovnavana v tomto overeni testu
                client.get("/api/auth/accounts").json()["accounts"][0]["password"]
            )

    # === Method: test_purging_test_passwords_preserves_normal_accounts_and_login ===
    # overovane chovani: overi, ze smazani vyvojovych hesel zachova bezne ucty a prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_purging_test_passwords_preserves_normal_accounts_and_login(self):
        # - po bloku uzavre testovaciho klienta
        with self.picker_client() as client:
            # - odesle pozadavek testovacim klientem
            client.post(
                # - textova hodnota zapsana primo v kodu
                "/api/auth/accounts/password",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": self.password},
            )
        # - smaze pouze testovaci tabulku kopii hesel
        purge_test_passwords(self.engine)
        # - zopakuje odstraneni testovacich kopii hesel
        purge_test_passwords(self.engine)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.get("/api/auth/accounts").json(),
            # - hodnota porovnavana v tomto overeni testu
            {"enabled": False, "accounts": []},
        )
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
            # - porovna skutecnou a ocekavanou hodnotu
            # - scalar(): nacte jednu hodnotu dotazu
            self.assertEqual(db.scalar(select(func.count()).select_from(User)), 2)

    # === Method: test_all_contract_routes_are_registered ===
    # overovane chovani: overi registraci vsech cest rozhrani.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_all_contract_routes_are_registered(self):
        # - pozadovane cesty nebo vysledne hodnoty
        expected = {
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/auth/login"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/auth/refresh"),
            # - textova hodnota zapsana primo v kodu
            ("get", "/api/auth/me"),
            # - textova hodnota zapsana primo v kodu
            ("get", "/api/logs"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/auth/logout"),
            # - textova hodnota zapsana primo v kodu
            ("get", "/api/workspace"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/employees"),
            # - textova hodnota zapsana primo v kodu
            ("patch", "/api/employees/{employee_id}"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/requests"),
            # - textova hodnota zapsana primo v kodu
            ("patch", "/api/requests/{request_id}"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/requests/{request_id}/decision"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/requests/submit"),
            # - textova hodnota zapsana primo v kodu
            ("put", "/api/settings"),
            # - textova hodnota zapsana primo v kodu
            ("put", "/api/planning"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/generation"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/generation/control"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/schedules/{schedule_id}/publish"),
            # - textova hodnota zapsana primo v kodu
            ("patch", "/api/shifts/{shift_id}"),
            # - textova hodnota zapsana primo v kodu
            ("get", "/api/shifts/{shift_id}/swap-candidates"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/swaps"),
            # - textova hodnota zapsana primo v kodu
            ("post", "/api/swaps/{swap_id}/respond"),
        }
        # - zjistene cesty nebo vysledne hodnoty
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        actual = {
            # - dvojice http metody a adresy cesty
            (method, path)
            # - textova hodnota zapsana primo v kodu
            for path, methods in self.app.openapi()["paths"].items()
            # - cyklus dodava dalsi polozku vytvarene kolekce
            for method in methods
        }
        # - vyzaduje pravdivou podminku
        self.assertTrue(expected <= actual)

    # === Method: test_anonymous_requests_require_authentication ===
    # overovane chovani: overi, ze anonymni pozadavky vyzaduji prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_anonymous_requests_require_authentication(self):
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/workspace").status_code, 401)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_logs_shell_is_available_without_exposing_log_data ===
    # overovane chovani: overi dostupnost stranky logu bez zverejneni dat logu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_logs_shell_is_available_without_exposing_log_data(self):
        # - odesle pozadavek testovacim klientem
        page = self.client.get("/logs")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(page.status_code, 200)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn('id="login-form"', page.text)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn('id="output"', page.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(page.headers["cache-control"], "no-store")
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        # - projde jednotlive vstupni pripady testu
        for path, mime in (
            # - textova hodnota zapsana primo v kodu
            ("/logs/assets/app.mjs", "text/javascript"),
            # - textova hodnota zapsana primo v kodu
            ("/logs/assets/style.css", "text/css"),
        ):
            # - http odpoved na pozadavek
            response = self.client.get(path)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(response.status_code, 200)
            # - vyzaduje ocekavanou polozku nebo text
            self.assertIn(mime, response.headers["content-type"])

    # === Method: test_log_data_requires_management_and_honors_session_expiry ===
    # overovane chovani: overi, ze data logu vyzaduji vedeni a respektuji platnost relace.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_log_data_requires_management_and_honors_session_expiry(self):
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/logs").status_code, 401)
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/logs").status_code, 403)
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - docasne nahradi chovani vybrane metody
        with (
            # - docasna slozka s automatickym uklidem
            tempfile.TemporaryDirectory() as directory,
            # - textova hodnota zapsana primo v kodu
            patch.dict(os.environ, {"LOG_DIR": directory}),
        ):
            # - vybrany log nebo docasny soubor
            # - nacte a overi identifikator z adresy
            path = Path(directory) / "backend-42.log"
            # - zapise text do testovaciho souboru
            # - encoding='utf-8': kodovani textoveho souboru
            path.write_text("2027-01-01 10:00:00,000 INFO: First\n", encoding="utf-8")
            # - vysledek operace pro dalsi kontroly
            result = self.client.get("/api/logs")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(result.status_code, 200, result.text)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(result.headers["cache-control"], "no-store")
            # - vyzaduje ocekavanou polozku nebo text
            self.assertIn("First", result.json()["entries"][0]["text"])
            # - po bloku automaticky zavre soubor
            # - encoding='utf-8': kodovani textoveho souboru
            with path.open("a", encoding="utf-8") as stream:
                # - pripise novy uplny zaznam testovaciho logu
                stream.write("2027-01-01 10:00:01,000 INFO: New line\n")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(len(self.client.get("/api/logs").json()["entries"]), 2)
            # - umyslne zneplatni aktualni testovaci pristup
            self.expire_access()
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(self.client.get("/api/logs").status_code, 401)

    # === Method: test_log_limit_and_https_are_enforced ===
    # overovane chovani: overi vynuceni limitu logu a https.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_log_limit_and_https_are_enforced(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - projde jednotlive vstupni pripady testu
        for limit in (0, 501, "bad"):
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - params: parametry dotazu v adrese
                self.client.get("/api/logs", params={"limit": limit}).status_code, 422
            )
        # - po bloku uzavre testovaciho klienta
        # - base_url='http://testserver': adresa serveru testovaciho klienta
        with TestClient(self.app, base_url="http://testserver") as plain:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(plain.get("/logs").status_code, 400)

    # === Method: test_log_directory_errors_do_not_expose_internal_paths ===
    # overovane chovani: overi, ze chyby slozky logu neprozradi interni cesty.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_log_directory_errors_do_not_expose_internal_paths(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - docasne nahradi chovani vybrane metody
        with patch(
            # - side_effect: nahradni chovani pro tento test
            "routers.logs.read_log_tail", side_effect=PermissionError("private/path")
        ):
            # - http odpoved na pozadavek
            response = self.client.get("/api/logs")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 503)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("private/path", response.text)

    # === Method: test_staff_is_denied_every_management_write ===
    # overovane chovani: overi odmitnuti zamestnance pri vsech zapisech pro vedeni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staff_is_denied_every_management_write(self):
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - scenare pozadavku definovane testem
        cases = [
            # - zacatek seskupenych hodnot n-tice
            (
                # - textova hodnota zapsana primo v kodu
                "POST",
                # - textova hodnota zapsana primo v kodu
                "/api/employees",
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - name: zobrazovane jmeno
                    "name": "Test",
                    # - email: emailova adresa uctu
                    "email": "new@example.com",
                    # - password: odeslane heslo k uctu
                    "password": "12345678",
                    # - profession: zobrazovany nazev profese
                    "profession": "Doctor",
                    # - professiontype: kategorie lekar nebo sestra
                    "professionType": "doctor",
                },
            ),
            # - pevna hodnota pouzita v teto operaci
            ("PATCH", "/api/employees/2", {"active": False}),
            # - textova hodnota zapsana primo v kodu
            ("PUT", "/api/settings", settings_fixture()),
            # - textova hodnota zapsana primo v kodu
            ("PUT", "/api/planning", {"month": "2027-02"}),
            # - zacatek seskupenych hodnot n-tice
            (
                # - textova hodnota zapsana primo v kodu
                "POST",
                # - textova hodnota zapsana primo v kodu
                "/api/generation",
                # - pevna hodnota pouzita v teto operaci
                {"month": "2027-02", "processes": 2, "mode": "LIMIT", "limit": 1},
            ),
            # - textova hodnota zapsana primo v kodu
            ("POST", "/api/generation/control", {"action": "pause"}),
            # - pevna hodnota pouzita v teto operaci
            ("POST", "/api/schedules/1/publish", None),
            # - textova hodnota zapsana primo v kodu
            ("PATCH", "/api/shifts/1", {"employeeIds": []}),
            # - textova hodnota zapsana primo v kodu
            ("POST", "/api/requests/1/decision", {"status": "approved"}),
        ]
        # - projde jednotlive polozky nebo podminky
        for method, path, body in cases:
            # - path: cesta v adrese nebo souborovem systemu
            with self.subTest(path=path):
                # - vysledek operace pro dalsi kontroly
                result = self.client.request(
                    # - json: telo pozadavku ve formatu json
                    # - headers: metadata pozadavku nebo odpovedi
                    method, path, json=body, headers=self.csrf()
                )
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(result.status_code, 403, result.text)

    # === Method: test_manager_cannot_execute_staff_swap_actions ===
    # overovane chovani: overi, ze vedouci nesmi provadet zamestnanecke akce vymeny.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_cannot_execute_staff_swap_actions(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - projde jednotlive vstupni pripady testu
        for method, path, body in [
            # - pevna hodnota pouzita v teto operaci
            ("GET", "/api/shifts/1/swap-candidates", None),
            # - zacatek seskupenych hodnot n-tice
            (
                # - textova hodnota zapsana primo v kodu
                "POST",
                # - textova hodnota zapsana primo v kodu
                "/api/swaps",
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - offeredshiftid: identifikator nabizene smeny odesilatele
                    "offeredShiftId": "1",
                    # - candidates: dvojice prijemcu a cilovych smen
                    "candidates": [{"employeeId": "2", "shiftId": "3"}],
                },
            ),
            # - textova hodnota zapsana primo v kodu
            ("POST", "/api/swaps/1/respond", {"action": "accept"}),
            # - pevna hodnota pouzita v teto operaci
            ("POST", "/api/requests/submit", None),
        ]:
            # - path: cesta v adrese nebo souborovem systemu
            with self.subTest(path=path):
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(
                    # - hodnota porovnavana v tomto overeni testu
                    self.client.request(
                        # - json: telo pozadavku ve formatu json
                        # - headers: metadata pozadavku nebo odpovedi
                        method, path, json=body, headers=self.csrf()
                    # - hodnota porovnavana v tomto overeni testu
                    ).status_code,
                    # - hodnota porovnavana v tomto overeni testu
                    403,
                )

    # === Method: test_manager_employee_write_delegates_and_filters_response ===
    # overovane chovani: overi predani zapisu zamestnance sluzbe a filtrovani odpovedi.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_employee_write_delegates_and_filters_response(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - data pozadavku nebo rozebrana odpoved
        body = {
            # - name: zobrazovane jmeno
            "name": "Test",
            # - email: emailova adresa uctu
            "email": "new@example.com",
            # - password: odeslane heslo k uctu
            "password": "12345678",
            # - profession: zobrazovany nazev profese
            "profession": "Doctor",
            # - professiontype: kategorie lekar nebo sestra
            "professionType": "doctor",
        }
        # - docasne nahradi chovani vybrane metody
        with patch.object(
            # - router spravy zamestnancu
            employees,
            # - textova hodnota zapsana primo v kodu
            "create_employee",
            # - return_value: hodnota vracena nahradni metodou
            # - **mapping: slouci existujici hodnoty slovniku
            return_value={**employee_fixture(), "password_hash": "must-not-leak"},
        # - zpristupni nahradu volani pro overeni testem
        ) as operation:
            # - http odpoved na pozadavek
            response = self.client.post(
                # - json: telo pozadavku ve formatu json
                # - headers: metadata pozadavku nebo odpovedi
                "/api/employees", json=body, headers=self.csrf()
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 201, response.text)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("password", response.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - get_secret_value(): nacte text chraneneho pole hesla
            operation.call_args.args[1].password.get_secret_value(), "12345678"
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(operation.call_args.args[2].id, 1)

    # === Method: test_employee_patch_keeps_new_rules_and_omitted_fields ===
    # overovane chovani: overi zachovani novych pravidel a vynechanych poli pri uprave zamestnance.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_employee_patch_keeps_new_rules_and_omitted_fields(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - docasne nahradi chovani vybrane metody
        with patch.object(
            # - return_value: hodnota vracena nahradni metodou
            employees, "update_employee", return_value=employee_fixture()
        # - zpristupni nahradu volani pro overeni testem
        ) as operation:
            # - http odpoved na pozadavek
            response = self.client.patch(
                # - nazev nebo hodnota docasne nahrady v testu
                "/api/employees/2",
                # - json: telo pozadavku ve formatu json
                json={"limitRules": [{"scope": "week", "minDay": 2}], "active": False},
                # - headers: metadata pozadavku nebo odpovedi
                headers=self.csrf(),
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200, response.text)
        # - overena aktualizace predana routerem
        change = operation.call_args.args[2]
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(change.limit_rules[0].min_day, 2)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("password", change.model_fields_set)

    # === Method: test_settings_and_period_selection_delegate_validated_configuration ===
    # overovane chovani: overi predani overene konfigurace nastaveni a vyberu obdobi.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_settings_and_period_selection_delegate_validated_configuration(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - docasne nahradi chovani vybrane metody
        with patch.object(settings_service, "save_settings") as save:
            # - http odpoved na pozadavek
            response = self.client.put(
                # - json: telo pozadavku ve formatu json
                # - headers: metadata pozadavku nebo odpovedi
                "/api/settings", json=settings_fixture(), headers=self.csrf()
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 204, response.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(save.call_args.args[1].cutoff_days, 7)
        # - docasne nahradi chovani vybrane metody
        with patch.object(
            # - router vyberu planovaneho obdobi
            planning,
            # - textova hodnota zapsana primo v kodu
            "select_period",
            # - return_value: hodnota vracena nahradni metodou
            return_value={
                # - month: klic planovaneho mesice
                "month": "2027-02",
                # - from: prvni datum intervalu vcetne
                "from": "2027-02-03",
                # - to: posledni datum intervalu vcetne
                "to": "2027-03-02",
                # - cutoff: datum uzaverky pozadavku zamestnancu
                "cutoff": "2027-01-27",
                # - closed: priznak prekrocene uzaverky pozadavku
                "closed": False,
            },
        # - zpristupni nahradu vyberu obdobi
        ) as select_period:
            # - http odpoved na pozadavek
            response = self.client.put(
                # - textova hodnota zapsana primo v kodu
                "/api/planning",
                # - json: telo pozadavku ve formatu json
                json={"month": "2027-02", "from": "2027-02-03", "to": "2027-03-02"},
                # - headers: metadata pozadavku nebo odpovedi
                headers=self.csrf(),
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200, response.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            select_period.call_args.args[1].to_date.isoformat(), "2027-03-02"
        )

    # === Method: test_generation_modes_reach_service_without_unused_values ===
    # overovane chovani: overi predani rezimu generovani sluzbe bez nepouzitych hodnot.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_generation_modes_reach_service_without_unused_values(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - projde jednotlive vstupni pripady testu
        for mode, extra in (
            # - textova hodnota zapsana primo v kodu
            ("UNLIMITED", {}),
            # - pevna hodnota pouzita v teto operaci
            ("LIMIT", {"limit": 1}),
            # - pevna hodnota pouzita v teto operaci
            ("TIMEOUT", {"timeout": 1}),
        ):
            # - mode: rezim zpracovani nebo generovani
            with self.subTest(mode=mode):
                # - data odpovedi ulohy generovani
                job = dict(
                    # - id='1': identifikator zaznamu
                    id="1",
                    # - month='2027-02': klic planovaneho mesice
                    month="2027-02",
                    # - mode: rezim zpracovani nebo generovani
                    mode=mode,
                    # - processes=2: pozadovany pocet pracovnich procesu
                    processes=2,
                    # - status='running': aktualni stav zaznamu
                    status="running",
                    # - found=0: pocet ulozenych reseni
                    found=0,
                    # - target: cilovy pocet reseni rezimu limit
                    target=extra.get("limit"),
                    # - stale=false: vstupy zmenene po spusteni generovani
                    stale=False,
                    # - workers: zaznamy prubehu pracovnich procesu
                    workers=[],
                )
                # - docasne nahradi chovani vybrane metody
                with patch.object(
                    # - return_value: hodnota vracena nahradni metodou
                    generation, "start_generation", return_value=job
                # - zpristupni nahradu spusteni generovani
                ) as start:
                    # - http odpoved na pozadavek
                    response = self.client.post(
                        # - textova hodnota zapsana primo v kodu
                        "/api/generation",
                        # - json: telo pozadavku ve formatu json
                        # - **mapping: slouci existujici hodnoty slovniku
                        json={
                            # - month: klic planovaneho mesice
                            "month": "2027-02",
                            # - processes: pozadovany pocet pracovnich procesu
                            "processes": 2,
                            # - mode: rezim zpracovani nebo generovani
                            "mode": mode,
                            # - rozbali dalsi pojmenovane volby testu
                            **extra,
                        },
                        # - headers: metadata pozadavku nebo odpovedi
                        headers=self.csrf(),
                    )
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(response.status_code, 201, response.text)
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(start.call_args.args[1].mode, mode)
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(start.call_args.args[1].processes, 2)

    # === Method: test_all_run_controls_delegate_without_implicit_restart ===
    # overovane chovani: overi predani vsech povelu bez nevyzadaneho restartu vypoctu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_all_run_controls_delegate_without_implicit_restart(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - projde jednotlive vstupni pripady testu
        for action in ("pause", "resume", "stop"):
            # - docasne nahradi chovani vybrane metody
            with (
                # - action: pozadovana ridici akce nebo akce vymeny
                self.subTest(action=action),
                # - textova hodnota zapsana primo v kodu
                patch.object(generation, "control_generation") as control,
            ):
                # - http odpoved na pozadavek
                response = self.client.post(
                    # - textova hodnota zapsana primo v kodu
                    "/api/generation/control",
                    # - json: telo pozadavku ve formatu json
                    json={"action": action},
                    # - headers: metadata pozadavku nebo odpovedi
                    headers=self.csrf(),
                )
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(response.status_code, 204, response.text)
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(control.call_args.args[1].action, action)

    # === Method: test_manager_workspace_exposes_only_completed_swaps ===
    # overovane chovani: overi, ze pracovni prostor vedouciho zobrazuje jen uzavrene vymeny.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_workspace_exposes_only_completed_swaps(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - data vstupu nebo odpovedi
        data = workspace_fixture()
        # - nabidky vymeny smen
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        data["swaps"] = [
            # - vytvori slovnik klicu a hodnot
            dict(
                # - id: identifikator zaznamu
                id=str(i),
                # - senderid='2': identifikator odesilatele nabidky vymeny
                senderId="2",
                # - recipientids: serazene identifikatory prijemcu
                recipientIds=["3"],
                # - offeredshiftid='1': identifikator nabizene smeny odesilatele
                offeredShiftId="1",
                # - targetshiftids: odpovidajici identifikatory cilovych smen
                targetShiftIds=["2"],
                # - status: aktualni stav zaznamu
                status=status,
            )
            # - pevna hodnota pouzita v teto operaci
            for i, status in enumerate(("pending", "accepted", "rejected"), 1)
        ]
        # - docasne nahradi chovani vybrane metody
        # - return_value: hodnota vracena nahradni metodou
        with patch.object(workspace, "get_workspace", return_value=data):
            # - http odpoved na pozadavek
            response = self.client.get("/api/workspace")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200, response.text)
        # - porovna skutecnou a ocekavanou hodnotu
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.assertEqual([s["status"] for s in response.json()["swaps"]], ["accepted"])

    # === Method: test_private_advanced_rules_never_reach_staff ===
    # overovane chovani: overi, ze soukroma pokrocila pravidla nikdy nedostane zamestnanec.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_private_advanced_rules_never_reach_staff(self):
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - data vstupu nebo odpovedi
        data = workspace_fixture()
        # - nahradi vybrane hodnoty slovniku
        data["employees"][0].update(
            # - limitrules: pokrocila pravidla pracovnich limitu
            # - scope='week': limity za tyden nebo obdobi
            # - minday=2: nejmensi pocet dennich smen
            limitRules=[dict(scope="week", minDay=2)],
            # - cooperationrules: pokrocila pravidla vztahu s kolegy
            # - relationtype='required': zakazana nebo pozadovana spoluprace
            # - colleagueids: identifikatory propojenych zamestnancu
            cooperationRules=[dict(relationType="required", colleagueIds=["3"])],
        )
        # - docasne nahradi chovani vybrane metody
        # - return_value: hodnota vracena nahradni metodou
        with patch.object(workspace, "get_workspace", return_value=data):
            # - http odpoved na pozadavek
            response = self.client.get("/api/workspace")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 200, response.text)
        # - projde jednotlive vstupni pripady testu
        for key in ("email", "limitRules", "cooperationRules", "blockedIds"):
            # - odmitne neocekavanou polozku nebo text
            self.assertNotIn(key, response.json()["employees"][0])
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(response.json()["settings"])

    # === Method: test_login_stores_only_digests_and_secure_cookies ===
    # overovane chovani: overi ukladani jen otisku a bezpecnych cookie pri prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_login_stores_only_digests_and_secure_cookies(self):
        # - http odpoved na pozadavek
        response = self.login()
        # - token nacteny z cookie pozadavku
        token = self.client.cookies.get(self.config.session_cookie)
        # - csrf token z prihlasovaciho kodu
        csrf = self.client.cookies.get(self.config.csrf_cookie)
        # - nacte vsechny hlavicky nastavujici cookie
        cookies = response.headers.get_list("set-cookie")
        # - najde pristupovou cookie podle nastaveneho nazvu
        auth_cookie = next(
            # - hodnota vybrana predchozi casti testu
            value
            # - cyklus dodava dalsi polozku vytvarene kolekce
            for value in cookies
            # - textova hodnota zapsana primo v kodu
            if value.startswith(self.config.session_cookie + "=")
        )
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("HttpOnly", auth_cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Secure", auth_cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("SameSite=strict", auth_cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Path=/", auth_cookie)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("Domain=", auth_cookie)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(token), 43)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn(token, response.text)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("password", response.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.json()["role"], "admin")
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - relace nactena z databaze
            # - scalar(): nacte jednu hodnotu dotazu
            stored = db.scalar(select(AuthSession))
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(stored.token_hash, token_digest(token))
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(stored.csrf_hash, token_digest(csrf))
            # - vyzaduje rozdilne skutecne hodnoty
            self.assertNotEqual(stored.token_hash, token)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.headers["cache-control"], "no-store")

    # === Method: test_invalid_credentials_do_not_create_sessions ===
    # overovane chovani: overi, ze neplatne prihlasovaci udaje nevytvori relaci.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_invalid_credentials_do_not_create_sessions(self):
        # - projde jednotlive vstupni pripady testu
        for email in ("manager@example.com", "missing@example.com"):
            # - vysledek operace pro dalsi kontroly
            result = self.client.post(
                # - json: telo pozadavku ve formatu json
                "/api/auth/login", json={"email": email, "password": "wrong-password"}
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(result.status_code, 401)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(result.json()["detail"], "Neplatný e-mail nebo heslo.")
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    # === Method: test_bad_relogin_keeps_the_existing_valid_session ===
    # overovane chovani: overi zachovani platne relace po neuspesnem novem prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_bad_relogin_keeps_the_existing_valid_session(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - http odpoved na pozadavek
        response = self.client.post(
            # - textova hodnota zapsana primo v kodu
            "/api/auth/login",
            # - json: telo pozadavku ve formatu json
            json={"email": "manager@example.com", "password": "wrong"},
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(response.status_code, 401)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_csrf_origin_and_token_are_required ===
    # overovane chovani: overi povinny puvod pozadavku a csrf token.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_csrf_origin_and_token_are_required(self):
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/login",
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Origin": "https://evil.example"},
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": self.password},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            403,
        )
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 403)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - headers: metadata pozadavku nebo odpovedi
                "/api/auth/logout", headers={"X-CSRF-Token": "a" * 43}
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            403,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - headers: metadata pozadavku nebo odpovedi
                # - **mapping: slouci existujici hodnoty slovniku
                "/api/auth/logout", headers={**self.csrf(), "Origin": "null"}
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            403,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )

    # === Method: test_logout_revokes_replayed_cookie ===
    # overovane chovani: overi, ze odhlaseni zneplatni znovu pouzitou cookie.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_logout_revokes_replayed_cookie(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - token nacteny z cookie pozadavku
        token = self.client.cookies.get(self.config.session_cookie)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.get(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/me",
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Cookie": f"{self.config.session_cookie}={token}"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            401,
        )
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    # === Method: test_login_rotates_existing_session ===
    # overovane chovani: overi nahrazeni existujici relace novym prihlasenim.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_login_rotates_existing_session(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - predchozi cookie pred prihlasenim
        old = self.client.cookies.get(self.config.session_cookie)
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - vyzaduje rozdilne skutecne hodnoty
        self.assertNotEqual(old, self.client.cookies.get(self.config.session_cookie))
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.get(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/me",
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Cookie": f"{self.config.session_cookie}={old}"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            401,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_expired_session_is_rejected ===
    # overovane chovani: overi odmitnuti vyprsele relace.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_expired_session_is_rejected(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - relace nactena z databaze
            # - scalar(): nacte jednu hodnotu dotazu
            stored = db.scalar(select(AuthSession))
            # - cas vytvoreni zaznamu
            stored.created_at = datetime.now(UTC) - timedelta(hours=2)
            # - pevny konec platnosti relace
            stored.expires_at = datetime.now(UTC) - timedelta(hours=1)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: expire_access ===
    # upravi ulozene casy tak, aby platnost soucasneho pristupoveho tokenu vyprsela.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def expire_access(self):
        # - token nacteny z cookie pozadavku
        token = self.client.cookies.get(self.config.access_cookie)
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - vybrany databazovy zaznam
            record = db.get(AuthSession, token_digest(token))
            # - cas vytvoreni zaznamu
            record.created_at = datetime.now(UTC) - timedelta(minutes=10)
            # - pevny konec platnosti relace
            record.expires_at = datetime.now(UTC) - timedelta(minutes=5)

    # === Method: test_refresh_cookie_scope_and_digest_storage ===
    # overovane chovani: overi rozsah obnovovaci cookie a ukladani otisku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_refresh_cookie_scope_and_digest_storage(self):
        # - http odpoved na pozadavek
        response = self.login()
        # - obnovovaci token z prihlasovaciho kodu
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - nacte vsechny hlavicky nastavujici cookie
        cookies = response.headers.get_list("set-cookie")
        # - vybere obnovovaci cookie podle nastaveneho nazvu
        cookie = next(
            # - textova hodnota zapsana primo v kodu
            v for v in cookies if v.startswith(self.config.refresh_cookie + "=")
        )
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("HttpOnly", cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Secure", cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("SameSite=strict", cookie)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Path=/api/auth", cookie)
        # - vybere pristupovou cookie podle nastaveneho nazvu
        access_cookie = next(
            # - textova hodnota zapsana primo v kodu
            v for v in cookies if v.startswith(self.config.access_cookie + "=")
        )
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Max-Age=300", access_cookie)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn(refresh, response.text)
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - vybrany databazovy zaznam
            record = db.get(RefreshToken, token_digest(refresh))
            # - vyzaduje existujici hodnotu
            self.assertIsNotNone(record)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                record.access_token_hash,
                # - hodnota porovnavana v tomto overeni testu
                token_digest(self.client.cookies.get(self.config.access_cookie)),
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                record.csrf_hash,
                # - hodnota porovnavana v tomto overeni testu
                token_digest(self.client.cookies.get(self.config.csrf_cookie)),
            )
            # - vyzaduje chybejici ulozenou hodnotu
            self.assertIsNone(record.used_at)
            # - porovna cisla v povolene odchylce
            self.assertAlmostEqual(
                # - delta=1: povolena odchylka ciselneho porovnani
                (record.expires_at - record.created_at).total_seconds(), 604800, delta=1
            )

    # === Method: test_refresh_rotates_pair_without_extending_absolute_expiry ===
    # overovane chovani: overi obnoveni dvojice tokenu bez prodlouzeni pevne platnosti prihlaseni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_refresh_rotates_pair_without_extending_absolute_expiry(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - drive vydana pristupova cookie
        old_access = self.client.cookies.get(self.config.access_cookie)
        # - drive vydana obnovovaci cookie
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - drive vydana csrf cookie
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        # - umyslne zneplatni aktualni testovaci pristup
        self.expire_access()
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        # - vysledek operace pro dalsi kontroly
        # - headers: metadata pozadavku nebo odpovedi
        result = self.client.post("/api/auth/refresh", headers=self.csrf())
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 200, result.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.json()["id"], "1")
        # - vyzaduje rozdilne skutecne hodnoty
        self.assertNotEqual(
            # - hodnota porovnavana v tomto overeni testu
            old_access, self.client.cookies.get(self.config.access_cookie)
        )
        # - vyzaduje rozdilne skutecne hodnoty
        self.assertNotEqual(
            # - hodnota porovnavana v tomto overeni testu
            old_refresh, self.client.cookies.get(self.config.refresh_cookie)
        )
        # - vyzaduje rozdilne skutecne hodnoty
        self.assertNotEqual(old_csrf, self.client.cookies.get(self.config.csrf_cookie))
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.get(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/me",
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Cookie": f"{self.config.access_cookie}={old_access}"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            401,
        )
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - shromazdene zaznamy ke zpracovani
            records = list(
                # - scalars(): nacte hodnoty prvniho sloupce dotazu
                # - order_by(): seradi radky podle uvedenych poli
                db.scalars(select(RefreshToken).order_by(RefreshToken.created_at))
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(len(records), 2)
            # - vyzaduje existujici hodnotu
            self.assertIsNotNone(records[0].used_at)
            # - vyzaduje chybejici ulozenou hodnotu
            self.assertIsNone(records[1].used_at)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(records[0].family_id, records[1].family_id)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(records[0].expires_at, records[1].expires_at)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(AuthSession)), 1
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    # === Method: test_replayed_refresh_revokes_entire_family_only ===
    # overovane chovani: overi, ze opakovane obnoveni zrusi jen celou prislusnou rodinu tokenu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_replayed_refresh_revokes_entire_family_only(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - drive vydana obnovovaci cookie
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - drive vydana csrf cookie
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        # - po bloku uzavre testovaciho klienta
        with TestClient(
            # - testovana instance aplikace
            self.app,
            # - base_url='https://testserver': adresa serveru testovaciho klienta
            base_url="https://testserver",
            # - headers: metadata pozadavku nebo odpovedi
            headers={"Origin": "https://testserver"},
        # - zpristupni druheho oddeleneho testovaciho klienta
        ) as other:
            # - prihlasi se testovaci pomocnou funkci
            self.login(other)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - headers: metadata pozadavku nebo odpovedi
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                # - hodnota porovnavana v tomto overeni testu
                200,
            )
            # - odesle pozadavek testovacim klientem
            replay = self.client.post(
                # - textova hodnota zapsana primo v kodu
                "/api/auth/refresh",
                # - headers: metadata pozadavku nebo odpovedi
                headers={
                    # - textova hodnota zapsana primo v kodu
                    "Cookie": f"{self.config.refresh_cookie}={old_refresh}",
                    # - textova hodnota zapsana primo v kodu
                    "X-CSRF-Token": old_csrf,
                },
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(replay.status_code, 401)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - headers: metadata pozadavku nebo odpovedi
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                # - hodnota porovnavana v tomto overeni testu
                401,
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(other.get("/api/auth/me").status_code, 200)

    # === Method: test_refresh_requires_valid_csrf_and_origin ===
    # overovane chovani: overi povinny platny csrf token a puvod pri obnoveni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_refresh_requires_valid_csrf_and_origin(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - ulozena hodnota pred operaci
        original = self.client.cookies.get(self.config.refresh_cookie)
        # - projde jednotlive vstupni pripady testu
        for headers in (
            # - slovnik s pojmenovanymi hodnotami
            {},
            # - pevna hodnota pouzita v teto operaci
            {"X-CSRF-Token": "a" * 43},
            # - **mapping: slouci existujici hodnoty slovniku
            {**self.csrf(), "Origin": "https://evil.example"},
        ):
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - headers: metadata pozadavku nebo odpovedi
                self.client.post("/api/auth/refresh", headers=headers).status_code, 403
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(original, self.client.cookies.get(self.config.refresh_cookie))
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    # === Method: test_refresh_expiry_revokes_access_too ===
    # overovane chovani: overi, ze vyprseni obnovovaciho tokenu zrusi i pristup.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_refresh_expiry_revokes_access_too(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - relace nactena z databaze
            # - scalar(): nacte jednu hodnotu dotazu
            stored = db.scalar(select(RefreshToken))
            # - cas vytvoreni zaznamu
            stored.created_at = datetime.now(UTC) - timedelta(days=8)
            # - pevny konec platnosti relace
            stored.expires_at = datetime.now(UTC) - timedelta(days=1)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 401
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    # === Method: test_logout_works_after_access_expiry_and_is_idempotent ===
    # overovane chovani: overi opakovatelnost odhlaseni a jeho funkci po vyprseni pristupu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_logout_works_after_access_expiry_and_is_idempotent(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - umyslne zneplatni aktualni testovaci pristup
        self.expire_access()
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - headers: metadata pozadavku nebo odpovedi
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 204)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.post("/api/auth/refresh").status_code, 401)
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(self.client.cookies.get(self.config.refresh_cookie))
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    # === Method: test_access_and_refresh_tokens_are_not_interchangeable ===
    # overovane chovani: overi nezamenitelnost pristupoveho a obnovovaciho tokenu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_access_and_refresh_tokens_are_not_interchangeable(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - odesle pozadavek testovacim klientem
        access = self.client.cookies.get(self.config.access_cookie)
        # - obnovovaci token z prihlasovaciho kodu
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.get(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/me",
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Cookie": f"{self.config.access_cookie}={refresh}"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            401,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/refresh",
                # - headers: metadata pozadavku nebo odpovedi
                # - **mapping: slouci existujici hodnoty slovniku
                headers={
                    # - hodnota porovnavana v tomto overeni testu
                    **self.csrf(),
                    # - hodnota porovnavana v tomto overeni testu
                    "Cookie": f"{self.config.refresh_cookie}={access}",
                },
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            401,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_credential_changes_revoke_refresh_history ===
    # overovane chovani: overi zruseni historie obnovovani po zmene prihlasovacich udaju.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_credential_changes_revoke_refresh_history(self):
        # - projde jednotlive vstupni pripady testu
        for field, value in (
            # - textova hodnota zapsana primo v kodu
            ("email", "changed@example.com"),
            # - textova hodnota zapsana primo v kodu
            ("password_hash", "changed-hash"),
            # - textova hodnota zapsana primo v kodu
            ("role", "staff"),
            # - pevna hodnota pouzita v teto operaci
            ("is_active", False),
        ):
            # - oznaci samostatny pripad pro kazde menene pole
            with self.subTest(field=field):
                # - prihlasi se testovaci pomocnou funkci
                self.login()
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(
                    # - hodnota porovnavana v tomto overeni testu
                    self.client.post(
                        # - headers: metadata pozadavku nebo odpovedi
                        "/api/auth/refresh", headers=self.csrf()
                    # - hodnota porovnavana v tomto overeni testu
                    ).status_code,
                    # - hodnota porovnavana v tomto overeni testu
                    200,
                )
                # - potvrdi celek; pri chybe vrati zmeny
                with self.sessions.begin() as db:
                    # - nacteny nebo nove vytvareny ucet
                    user = db.get(User, 1)
                    # - ulozena hodnota pred operaci
                    # - getattr(): nacte atribut podle jeho nazvu
                    original = getattr(user, field)
                    # - zmeni bezpecnostni udaj testovaciho uctu
                    setattr(user, field, value)
                # - potvrdi celek; pri chybe vrati zmeny
                with self.sessions.begin() as db:
                    # - vrati puvodni hodnotu pro overeni zruseni relaci
                    setattr(db.get(User, 1), field, original)
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(
                    # - hodnota porovnavana v tomto overeni testu
                    self.client.post(
                        # - headers: metadata pozadavku nebo odpovedi
                        "/api/auth/refresh", headers=self.csrf()
                    # - hodnota porovnavana v tomto overeni testu
                    ).status_code,
                    # - hodnota porovnavana v tomto overeni testu
                    401,
                )
                # - otevre relaci pomoci tovarny
                with self.sessions() as db:
                    # - porovna skutecnou a ocekavanou hodnotu
                    self.assertEqual(
                        # - scalar(): nacte jednu hodnotu dotazu
                        db.scalar(select(func.count()).select_from(RefreshToken)), 0
                    )

    # === Method: test_credential_change_revokes_session ===
    # overovane chovani: overi zruseni relace po zmene prihlasovacich udaju.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_credential_change_revokes_session(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - email zbaveny okrajnich mezer a sjednoceny na mala pismena
            db.get(User, 1).email = "changed@example.com"
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_inactive_account_is_rejected ===
    # overovane chovani: overi odmitnuti neaktivniho uctu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_inactive_account_is_rejected(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - priznak aktivniho uctu
            db.get(User, 1).is_active = False
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_reactivation_does_not_restore_old_sessions ===
    # overovane chovani: overi, ze opetovna aktivace neobnovi stare relace.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_reactivation_does_not_restore_old_sessions(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - priznak aktivniho uctu
            db.get(User, 1).is_active = False
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - priznak aktivniho uctu
            db.get(User, 1).is_active = True
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_csrf_token_is_bound_to_its_session ===
    # overovane chovani: overi vazbu csrf tokenu na jeho relaci.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_csrf_token_is_bound_to_its_session(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - po bloku uzavre testovaciho klienta
        with TestClient(
            # - testovana instance aplikace
            self.app,
            # - base_url='https://testserver': adresa serveru testovaciho klienta
            base_url="https://testserver",
            # - headers: metadata pozadavku nebo odpovedi
            headers={"Origin": "https://testserver"},
        # - zpristupni druheho oddeleneho testovaciho klienta
        ) as other:
            # - prihlasi se testovaci pomocnou funkci
            self.login(other)
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - headers: metadata pozadavku nebo odpovedi
                other.post("/api/auth/logout", headers=self.csrf()).status_code, 403
            )
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - headers: metadata pozadavku nebo odpovedi
                other.post("/api/auth/logout", headers=self.csrf(other)).status_code,
                # - hodnota porovnavana v tomto overeni testu
                204,
            )

    # === Method: test_staff_cannot_use_management_endpoints ===
    # overovane chovani: overi, ze zamestnanec nema pristup k cestam pro vedeni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staff_cannot_use_management_endpoints(self):
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - vysledek operace pro dalsi kontroly
        result = self.client.post(
            # - json: telo pozadavku ve formatu json
            # - headers: metadata pozadavku nebo odpovedi
            "/api/generation/control", json={"action": "stop"}, headers=self.csrf()
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 403)

    # === Method: test_unimplemented_services_report_501 ===
    # overovane chovani: overi odpoved 501 pri neimplementovane sluzbe.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_unimplemented_services_report_501(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - vysledek operace pro dalsi kontroly
        # - overuje prevod vyjimky, nikoli nehotovost skutecne sluzby.
        with patch.object(workspace, "get_workspace", side_effect=NotImplementedError("services.workspace.get_workspace")):
            # - nacte pracovni prostor pres testovaci http rozhrani
            result = self.client.get("/api/workspace")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 501)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("services.workspace.get_workspace", result.json()["detail"])

    # === Method: test_staff_cannot_spoof_request_owner_or_approval ===
    # overovane chovani: overi, ze zamestnanec nemuze podvrhnout vlastnika nebo schvaleni pozadavku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staff_cannot_spoof_request_owner_or_approval(self):
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - data pozadavku nebo rozebrana odpoved
        body = {
            # - textova hodnota zapsana primo v kodu
            "type": "Dovolená",
            # - from: prvni datum intervalu vcetne
            "from": "2027-01-01",
            # - to: posledni datum intervalu vcetne
            "to": "2027-01-02",
            # - employeeid: identifikator uctu zamestnance
            "employeeId": "1",
            # - status: aktualni stav zaznamu
            "status": "approved",
        }
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - json: telo pozadavku ve formatu json
                # - headers: metadata pozadavku nebo odpovedi
                "/api/requests", json=body, headers=self.csrf()
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            403,
        )
        # - identifikator uctu zamestnance
        body["employeeId"] = "2"

        # === Method: service_result ===
        # overi data pozadavku dodana routerem a vrati umele vysledky sluzby.
        # vstup db: otevrena databazova relace od volajiciho
        # vstup data: overeny vstup od volajiciho nebo fastapi
        # vstup actor: prihlaseny ucet od volajiciho routeru
        def service_result(db, data, actor):
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(data.employee_id, "2")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(data.status, "draft")
            # - vrati vypocitanou hodnotu
            # - id='1': identifikator zaznamu
            # - **: rozbali slovnik na pojmenovane argumenty
            # - model_dump(): prevede model na slovnik pythonu
            return RequestResponse(id="1", **data.model_dump())

        # - docasne nahradi chovani vybrane metody
        # - side_effect: nahradni chovani pro tento test
        with patch.object(requests, "create_request", side_effect=service_result):
            # - vysledek operace pro dalsi kontroly
            # - json: telo pozadavku ve formatu json
            # - headers: metadata pozadavku nebo odpovedi
            result = self.client.post("/api/requests", json=body, headers=self.csrf())
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 201, result.text)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.json()["status"], "draft")

    # === Method: test_staff_workspace_removes_private_fields_and_foreign_records ===
    # overovane chovani: overi odstraneni soukromych poli a cizich zaznamu z prostoru zamestnance.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staff_workspace_removes_private_fields_and_foreign_records(self):
        # - prihlasi se testovaci pomocnou funkci
        # - email='staff@example.com': emailova adresa uctu
        self.login(email="staff@example.com")
        # - data vstupu nebo odpovedi
        data = {
            # - employees: odpovedi s udaji zamestnancu
            "employees": [
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - id: identifikator zaznamu
                    "id": "2",
                    # - name: zobrazovane jmeno
                    "name": "Staff",
                    # - email: emailova adresa uctu
                    "email": "staff@example.com",
                    # - role: role urcujici opravneni uctu
                    "role": "staff",
                    # - profession: zobrazovany nazev profese
                    "profession": "Doctor",
                    # - professiontype: kategorie lekar nebo sestra
                    "professionType": "doctor",
                    # - active: priznak aktivniho uctu
                    "active": True,
                    # - qualifications: nazvy kvalifikaci zamestnance
                    "qualifications": [],
                    # - blockedids: identifikatory zakazanych kolegu
                    "blockedIds": ["1"],
                    # - maxhours: nejvetsi pocet pracovnich hodin
                    "maxHours": 60,
                }
            ],
            # - schedules: odpovedi s udaji rozpisu
            "schedules": [
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - id: identifikator zaznamu
                    "id": "1",
                    # - month: klic planovaneho mesice
                    "month": "2027-01",
                    # - name: zobrazovane jmeno
                    "name": "Draft",
                    # - status: aktualni stav zaznamu
                    "status": "draft",
                    # - textova hodnota zapsana primo v kodu
                    "shifts": [],
                }
            ],
            # - requests: planovaci pozadavky zamestnancu
            "requests": [
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - id: identifikator zaznamu
                    "id": "1",
                    # - employeeid: identifikator uctu zamestnance
                    "employeeId": "1",
                    # - textova hodnota zapsana primo v kodu
                    "type": "Dovolená",
                    # - from: prvni datum intervalu vcetne
                    "from": "2027-01-01",
                    # - to: posledni datum intervalu vcetne
                    "to": "2027-01-01",
                    # - status: aktualni stav zaznamu
                    "status": "draft",
                }
            ],
            # - swaps: nabidky vymeny smen
            "swaps": [],
            # - settings: sdilene nastaveni planovani
            "settings": None,
            # - job: aktualni uloha generovani
            "job": None,
            # - planning: zvolene obdobi a uzaverka
            "planning": {"month": "2027-01", "cutoff": "2026-12-25", "closed": False},
        }
        # - docasne nahradi chovani vybrane metody
        # - return_value: hodnota vracena nahradni metodou
        with patch.object(workspace, "get_workspace", return_value=data):
            # - vysledek operace pro dalsi kontroly
            result = self.client.get("/api/workspace")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 200, result.text)
        # - data pozadavku nebo rozebrana odpoved
        body = result.json()
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("email", body["employees"][0])
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("blockedIds", body["employees"][0])
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("maxHours", body["employees"][0])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(body["requests"], [])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(body["schedules"], [])

    # === Method: test_validation_does_not_echo_password ===
    # overovane chovani: overi, ze validacni chyba nevraci heslo.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_validation_does_not_echo_password(self):
        # - vysledek operace pro dalsi kontroly
        result = self.client.post(
            # - json: telo pozadavku ve formatu json
            "/api/auth/login", json={"email": "invalid", "password": self.password}
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result.status_code, 422)
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn(self.password, result.text)

    # === Method: test_referrer_fallback_rejects_malformed_headers ===
    # overovane chovani: overi odmitnuti chybne hlavicky pri zaloznim urceni puvodu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_referrer_fallback_rejects_malformed_headers(self):
        # - odstrani hlavicku puvodu pro overeni zalozniho chovani
        self.client.headers.pop("Origin")
        # - data pozadavku nebo rozebrana odpoved
        body = {"email": "manager@example.com", "password": self.password}
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - json: telo pozadavku ve formatu json
                # - headers: metadata pozadavku nebo odpovedi
                "/api/auth/login", json=body, headers={"Referer": "http://["}
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            403,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - json: telo pozadavku ve formatu json
            self.client.post("/api/auth/login", json=body).status_code, 403
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/login",
                # - json: telo pozadavku ve formatu json
                json=body,
                # - headers: metadata pozadavku nebo odpovedi
                headers={"Referer": "https://testserver/docs"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            200,
        )

    # === Method: test_employee_creation_rejects_role_escalation_and_short_passwords ===
    # overovane chovani: overi, ze vytvoreni zamestnance odmitne zvyseni opravneni a kratke heslo.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_employee_creation_rejects_role_escalation_and_short_passwords(self):
        # - prihlasi se testovaci pomocnou funkci
        self.login()
        # - data pozadavku nebo rozebrana odpoved
        body = {
            # - name: zobrazovane jmeno
            "name": "New Staff",
            # - email: emailova adresa uctu
            "email": "new@example.com",
            # - password: odeslane heslo k uctu
            "password": "12345678",
            # - profession: zobrazovany nazev profese
            "profession": "Doctor",
            # - professiontype: kategorie lekar nebo sestra
            "professionType": "doctor",
        }
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - json: telo pozadavku ve formatu json
                # - headers: metadata pozadavku nebo odpovedi
                # - **mapping: slouci existujici hodnoty slovniku
                "/api/employees", json={**body, "role": "admin"}, headers=self.csrf()
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            422,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/employees",
                # - json: telo pozadavku ve formatu json
                # - **mapping: slouci existujici hodnoty slovniku
                json={**body, "password": "1234567"},
                # - headers: metadata pozadavku nebo odpovedi
                headers=self.csrf(),
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            422,
        )
        # - porovna skutecnou a ocekavanou hodnotu
        # - platny vstup dorazi do hotove sluzby.
        with patch.object(employees, "create_employee", return_value=employee_fixture()) as operation:
            # - odesle zalozeni zamestnance vcetne csrf hlavicky
            response = self.client.post("/api/employees", json=body, headers=self.csrf())
        # - vyzaduje stav 201 potvrzujici vytvoreni zaznamu
        self.assertEqual(response.status_code, 201)
        # - overi prave jedno zavolani nahrady sluzby
        operation.assert_called_once()

    # === Method: test_login_throttle ===
    # overovane chovani: overi omezeni cetnosti prihlasovani.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_login_throttle(self):
        # - projde jednotlive polozky nebo podminky
        for _ in range(5):
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                self.client.post(
                    # - hodnota porovnavana v tomto overeni testu
                    "/api/auth/login",
                    # - json: telo pozadavku ve formatu json
                    json={"email": "manager@example.com", "password": "wrong"},
                # - hodnota porovnavana v tomto overeni testu
                ).status_code,
                # - hodnota porovnavana v tomto overeni testu
                401,
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - hodnota porovnavana v tomto overeni testu
            self.client.post(
                # - hodnota porovnavana v tomto overeni testu
                "/api/auth/login",
                # - json: telo pozadavku ve formatu json
                json={"email": "manager@example.com", "password": "wrong"},
            # - hodnota porovnavana v tomto overeni testu
            ).status_code,
            # - hodnota porovnavana v tomto overeni testu
            429,
        )

    # === Method: test_secure_configuration_and_payload_normalization ===
    # overovane chovani: overi bezpecne nastaveni a sjednoceni vstupnich dat.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_secure_configuration_and_payload_normalization(self):
        # - po bloku uzavre testovaciho klienta
        # - base_url='http://testserver': adresa serveru testovaciho klienta
        with TestClient(self.app, base_url="http://testserver") as plain:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(plain.get("/api/auth/me").status_code, 400)
        # - ocekava a zachyti tuto vyjimku
        with self.assertRaises(ValueError):
            # - cookie_secure=false: povoli mistni http cookie
            # - allowed_origins: povolene adresy zdrojovych stranek
            # - carka: jednoprvkova n-tice, nikoli text
            # - public.example: zamerne neplatne nastaveni http cookie
            ApiConfig(cookie_secure=False, allowed_origins=("https://public.example",))
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(EmployeePatch.model_validate({"password": ""}).password)
        # - konfigurace aplikace nebo testu
        config = GenerationStart.model_validate(
            # - slovnik s pojmenovanymi hodnotami
            {
                # - month: klic planovaneho mesice
                "month": "2027-01",
                # - processes: pozadovany pocet pracovnich procesu
                "processes": 2,
                # - mode: rezim zpracovani nebo generovani
                "mode": "LIMIT",
                # - limit: nejvyssi pozadovany pocet reseni
                "limit": 3,
                # - timeout: casovy limit generovani
                "timeout": 10,
            }
        )
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(config.timeout)


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - pri primem spusteni spusti testy
    unittest.main()
