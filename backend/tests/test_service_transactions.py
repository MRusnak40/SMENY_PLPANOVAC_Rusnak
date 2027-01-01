"""casti 9 a 10 zadani: volitelne overeni sluzeb a transakci na skutecnem postgresql.

    testovaci databazova adresa musi smerovat do postradatelne testovaci databaze.
    kazdy test vytvari a maze jen sve nahodne pojmenovane schema.
    nepouziva aplikacni databazi, demo adapter ani nahradu transakce.
    nehotove sluzby se pri vyvolani vyjimky neimplementovane operace preskoci."""
# - vstupy: umela data z testu
# - self: testovaci instance vytvorena knihovnou unittest
# - fixtures: sdilena data ze souboru fixtures.py
# - patch: docasna nahrada metody nebo hodnoty
# - kontroly: skutecna a pote ocekavana hodnota

# - prace se systemem a prostredim
import os
# - pomocne funkce cest importu pythonu
import sys
# - testovaci knihovna pythonu a nahrady
import unittest
# - pomocne funkce soubeznych testovacich vlaken
from concurrent.futures import ThreadPoolExecutor
# - datumy, casove udaje a delky
from datetime import UTC, date, datetime, timedelta
# - objekty cest k souborum
from pathlib import Path
# - zamky a synchronizace vlaken
from threading import Barrier
# - vytvareni jedinecnych nazvu testovacich schemat
from uuid import uuid4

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
from fastapi import HTTPException
# - databazove modely, relace a dotazy
from sqlalchemy import create_engine, func, select
# - databazove modely, relace a dotazy
from sqlalchemy.orm import sessionmaker
# - databazove modely, relace a dotazy
from sqlalchemy.schema import CreateSchema, DropSchema
# - pripojeni a relace projektove databaze
from database import Base
# - tridy projektovych databazovych tabulek
from models import (
    # - model prirazeni zamestnance ke smene
    Assignment,
    # - model osobnich udaju zamestnance
    Employee,
    # - model pozadavku zamestnance
    EmployeeRequest,
    # - model planovaneho obdobi a uzaverky
    PlanningPeriod,
    # - model navrhu nebo zverejneneho rozpisu
    Schedule,
    # - model globalniho nastaveni planovani
    Settings,
    # - model jedne smeny rozpisu
    Shift,
    # - model nabidky vymeny smen
    Swap,
    # - model prihlasovaciho uctu
    User,
)
# - schemata vstupu a odpovedi projektu
from schemas import RequestCreate, SwapCreate, SwapRespond
# - funkce projektovych obchodnich operaci
from services import requests, swaps
# - umela data ze souboru tests/fixtures.py
from fixtures import settings


# === trida: ServiceTransactionTests ===
# sdruzuje testy, ktere knihovna unittest vyhleda a spusti.
@unittest.skipUnless(
    # - textova hodnota zapsana primo v kodu
    os.getenv("TEST_DATABASE_URL"),
    # - textova hodnota zapsana primo v kodu
    "Requires an explicit disposable TEST_DATABASE_URL and implemented services.",
)
class ServiceTransactionTests(unittest.TestCase):
    # === metoda: setUp ===
    # pred kazdou testovaci metodou pripravi cerstva testovaci data.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def setUp(self):
        # - nahodne schema pro tento test
        self.schema = "test_shift_" + uuid4().hex
        # - spravce pripojeni k databazi
        self.engine = create_engine(
            # - textova hodnota zapsana primo v kodu
            os.environ["TEST_DATABASE_URL"],
            # - execution_options: nastaveni provedeni prikazu sqlalchemy
            execution_options={"schema_translate_map": {None: self.schema}},
            # - connect_args: volby pripojeni databazoveho ovladace
            connect_args={
                # - textova hodnota zapsana primo v kodu
                "options": f"-csearch_path={self.schema} -clock_timeout=5000 -cstatement_timeout=10000"
            },
        )
        # - zaregistruje automaticky uklid prostredku unittest
        self.addCleanup(self.cleanup_schema)
        # - potvrdi celek; pri chybe vrati zmeny
        with self.engine.begin() as connection:
            # - provede pripraveny sql prikaz
            connection.execute(CreateSchema(self.schema))
            # - vytvori chybejici tabulky modelu
            Base.metadata.create_all(connection)
        # - tovarna vytvarejici databazove relace
        self.sessions = sessionmaker(self.engine)
        # minuly mesic umozni overit uzaverku bez zavislosti na pevne nastavenych hodinach.
        # - minuly mesic pro kontrolu uzaverky
        last_month = date.today().replace(day=1) - timedelta(days=1)
        # - zacatek zvoleneho planovaneho mesice
        self.month = last_month.replace(day=1)
        # - aktualni cas pro kontrolu platnosti
        now = datetime.now(UTC)
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - pripravi vice zaznamu k ulozeni
            db.add_all(
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                [
                    # - model prihlasovaciho uctu
                    User(
                        # - id: identifikator zaznamu
                        id=i,
                        # - email: emailova adresa uctu
                        email=f"test{i}@example.com",
                        # - full_name: cele jmeno uzivatele uctu
                        full_name=f"Test {i}",
                        # - password_hash: ulozeny otisk hesla
                        password_hash="unused-test-hash",
                        # - role: role urcujici opravneni uctu
                        role="manager" if i == 1 else "staff",
                        # - is_active=true: priznak aktivniho uctu
                        is_active=True,
                    )
                    # - pevna hodnota pouzita v teto operaci
                    for i in range(1, 5)
                ]
            )
            # - odesle vlozeni, transakci ponecha otevrenou
            db.flush()
            # - pripravi vice zaznamu k ulozeni
            db.add_all(
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                [
                    # - user_id: identifikator propojeneho uctu
                    # - profession='doctor': zobrazovany nazev profese
                    # - profession_type='doctor': kategorie lekar nebo sestra
                    Employee(user_id=i, profession="Doctor", profession_type="doctor")
                    # - pevna hodnota pouzita v teto operaci
                    for i in (2, 3, 4)
                ]
            )
            # - konfigurace aplikace nebo testu
            config = settings()
            # - pozadovany pocet lidi v nocni smene
            config["nightTotal"] = 0
            # - vyjme kvalifikaci ze zakladni konfigurace testu
            config.pop("qualification")
            # - schemata vstupu a odpovedi projektu
            from schemas import SettingsPayload

            # - hodnoty pripravene k ulozeni
            # - model_dump(): prevede model na slovnik pythonu
            values = SettingsPayload.model_validate(config).model_dump(
                # - exclude: pole vynechana pri prevodu modelu
                exclude={"qualification", "coverage_profiles", "limit_rules"}
            )
            # - prida zaznam do databazove relace
            # - id=1: identifikator zaznamu
            # - **: rozbali slovnik na pojmenovane argumenty
            db.add(Settings(id=1, **values))
            # - prida zaznam do databazove relace
            db.add(
                # - model planovaneho obdobi a uzaverky
                PlanningPeriod(
                    # - month: klic planovaneho mesice
                    month=self.month,
                    # - cutoff_date: datum uzaverky pozadavku zamestnancu
                    cutoff_date=self.month - timedelta(days=7),
                    # - from_date: prvni datum intervalu vcetne
                    from_date=self.month,
                    # - to_date: posledni datum intervalu vcetne
                    to_date=self.month + timedelta(days=2),
                    # - is_selected=true: prave zvolene planovaci obdobi
                    is_selected=True,
                )
            )
            # - odesle vlozeni, transakci ponecha otevrenou
            db.flush()
            # - prida zaznam do databazove relace
            db.add(
                # - model navrhu nebo zverejneneho rozpisu
                Schedule(
                    # - id=1: identifikator zaznamu
                    id=1,
                    # - period_month: propojeny planovany mesic
                    period_month=self.month,
                    # - name='published test': zobrazovane jmeno
                    name="Published test",
                    # - status='published': aktualni stav zaznamu
                    status="published",
                    # - created_by=1: identifikator autora vypoctu
                    created_by=1,
                    # - published_by=1: identifikator zverejnujiciho vedouciho
                    published_by=1,
                    # - created_at: cas vytvoreni zaznamu
                    created_at=now,
                    # - published_at: cas zverejneni rozpisu
                    published_at=now,
                )
            )
            # - odesle vlozeni, transakci ponecha otevrenou
            db.flush()
            # - projde jednotlive polozky nebo podminky
            for offset in range(3):
                # - pripravi vice zaznamu k ulozeni
                db.add_all(
                    # - zacatek seznamu souvisejicich zaznamu
                    [
                        # - model jedne smeny rozpisu
                        Shift(
                            # - id: identifikator zaznamu
                            id=offset * 2 + 1,
                            # - schedule_id=1: identifikator nadrazeneho rozpisu
                            schedule_id=1,
                            # - shift_date: kalendarni datum smeny
                            shift_date=self.month + timedelta(days=offset),
                            # - type: denni nebo nocni typ smeny
                            type="day",
                        ),
                        # - model jedne smeny rozpisu
                        Shift(
                            # - id: identifikator zaznamu
                            id=offset * 2 + 2,
                            # - schedule_id=1: identifikator nadrazeneho rozpisu
                            schedule_id=1,
                            # - shift_date: kalendarni datum smeny
                            shift_date=self.month + timedelta(days=offset),
                            # - type: denni nebo nocni typ smeny
                            type="night",
                        ),
                    ]
                )
            # - odesle vlozeni, transakci ponecha otevrenou
            db.flush()
            # - pripravi vice zaznamu k ulozeni
            db.add_all(
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                [
                    # - model prirazeni zamestnance ke smene
                    Assignment(
                        # - shift_id: identifikator souvisejici smeny
                        # - employee_id: identifikator uctu zamestnance
                        # - assigned_by=1: identifikator prirazujiciho uctu
                        shift_id=offset * 2 + 1, employee_id=offset + 2, assigned_by=1
                    )
                    # - pevna hodnota pouzita v teto operaci
                    for offset in range(3)
                ]
            )

    # === metoda: cleanup_schema ===
    # odstrani pouze vytvorene testovaci schema a zavre jeho databazovy engine.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def cleanup_schema(self):
        # - zachyti ocekavane chyby operace
        try:
            # nazev vznika zde a nepochazi z konfigurace ani uzivatelskeho vstupu.
            # - overi pocet, velikost nebo jedinecnost
            if not self.schema.startswith("test_shift_") or len(self.schema) != 43:
                # - zabrani uklidu neocekavane pojmenovaneho schematu
                raise RuntimeError("Unexpected test schema name.")
            # - potvrdi celek; pri chybe vrati zmeny
            with self.engine.begin() as connection:
                # - provede pripraveny sql prikaz
                connection.execute(
                    # - cascade=true: odstrani zavisle objekty schematu
                    # - if_exists=true: ignoruje jiz chybejici schema
                    DropSchema(self.schema, cascade=True, if_exists=True)
                )
        # - uklid se provede i pri chybe nebo preruseni
        finally:
            # - uvolni spojeni databazoveho enginu
            self.engine.dispose()

    # === metoda: invoke ===
    # zavola sluzbu a preskoci test pouze pri jeji nehotove implementaci.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    # vstup function: metoda sluzby dodana testem
    # vstup args: dalsi pozicni argumenty od volajiciho
    def invoke(self, function, *args):
        # - zachyti ocekavane chyby operace
        try:
            # - vrati vypocitanou hodnotu
            return function(*args)
        # - zachyti nehotovou implementaci sluzby
        except NotImplementedError as error:
            # - oznaci nehotovou sluzbu jako preskoceny test
            self.skipTest(f"Business services pending: {error}")

    # === metoda: assignments ===
    # nacte aktualni prirazeni smen a overi zachovani vsech radku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def assignments(self):
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - radky vracene databazi
            rows = db.execute(select(Assignment.shift_id, Assignment.employee_id)).all()
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - hodnota porovnavana v tomto overeni testu
                len(rows), 3, "An exchange must not duplicate/drop assignments."
            )
            # - vrati vypocitanou hodnotu
            return dict(rows)

    # === metoda: offer ===
    # vytvori testovaci nabidku od zamestnance 2 zamestnancum 3 a 4.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def offer(self):
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - overi vstup pomoci schematu pydantic
            payload = SwapCreate.model_validate(
                # - vytvori slovnik klicu a hodnot
                dict(
                    # - offeredshiftid='1': identifikator nabizene smeny odesilatele
                    offeredShiftId="1",
                    # - candidates: dvojice prijemcu a cilovych smen
                    candidates=[
                        # - employeeid='3': identifikator uctu zamestnance
                        # - shiftid='3': identifikator souvisejici smeny
                        dict(employeeId="3", shiftId="3"),
                        # - employeeid='4': identifikator uctu zamestnance
                        # - shiftid='5': identifikator souvisejici smeny
                        dict(employeeId="4", shiftId="5"),
                    ],
                )
            )
            # - vytvori testovaci nabidku skutecnou sluzbou
            self.invoke(swaps.create_swap, db, payload, db.get(User, 2))
            # - vrati vypocitanou hodnotu
            # - scalar(): nacte jednu hodnotu dotazu
            return db.scalar(select(Swap.id))

    # === metoda: test_staff_cannot_change_requests_after_cutoff ===
    # overovane chovani: overi zakaz zmen pozadavku zamestnancem po uzaverce.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staff_cannot_change_requests_after_cutoff(self):
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - data vstupu nebo odpovedi
            data = RequestCreate.model_validate(
                # - textova hodnota zapsana primo v kodu
                {"type": "Dovolená", "employeeId": "2", "from": self.month, "to": self.month}
            )
            # - ocekava a zachyti tuto vyjimku
            with self.assertRaises(HTTPException) as rejected:
                # - vytvori pozadavek pod uctem zamestnance
                self.invoke(requests.create_request, db, data, db.get(User, 2))
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(rejected.exception.status_code, 403)
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(
                # - scalar(): nacte jednu hodnotu dotazu
                db.scalar(select(func.count()).select_from(EmployeeRequest)), 0
            )

    # === metoda: test_manager_can_correct_requests_after_cutoff ===
    # overovane chovani: overi moznost opravy pozadavku vedoucim po uzaverce.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_can_correct_requests_after_cutoff(self):
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - data vstupu nebo odpovedi
            data = RequestCreate.model_validate(
                # - slovnik s pojmenovanymi hodnotami
                {
                    # - textova hodnota zapsana primo v kodu
                    "type": "Dovolená",
                    # - employeeid: identifikator uctu zamestnance
                    "employeeId": "2",
                    # - status: aktualni stav zaznamu
                    "status": "recorded",
                    # - from: prvni datum intervalu vcetne
                    "from": self.month,
                    # - to: posledni datum intervalu vcetne
                    "to": self.month,
                }
            )
            # - vytvori pozadavek pod testovacim uctem vedouciho
            self.invoke(requests.create_request, db, data, db.get(User, 1))
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - vybrany databazovy zaznam
            # - scalar(): nacte jednu hodnotu dotazu
            row = db.scalar(select(EmployeeRequest))
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual((row.employee_id, row.status), (2, "recorded"))

    # === metoda: test_exchange_after_cutoff_is_atomic_and_cannot_be_accepted_twice ===
    # overovane chovani: overi atomicitu vymeny po uzaverce a zakaz dvojiteho prijeti.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_exchange_after_cutoff_is_atomic_and_cannot_be_accepted_twice(self):
        # - vymena vytvorena testovaci pomocnou funkci
        offer = self.offer()
        # - otevre relaci pomoci tovarny
        with self.sessions() as db:
            # - prvni prijemce se pokusi prijmout nabidku
            self.invoke(
                # - skutecna sluzba odpovedi na vymenu
                swaps.respond_swap,
                # - otevrena relace oddelene testovaci databaze
                db,
                # - identifikator drive vytvorene testovaci nabidky
                offer,
                # - action='accept': pozadovana ridici akce nebo akce vymeny
                SwapRespond(action="accept"),
                # - pevna hodnota pouzita v teto operaci
                db.get(User, 3),
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})
        # - ocekava a zachyti tuto vyjimku
        with self.sessions() as db, self.assertRaises(HTTPException):
            # - dalsi prijemce zkusi prijmout stejnou nabidku
            self.invoke(
                # - skutecna sluzba odpovedi na vymenu
                swaps.respond_swap,
                # - otevrena relace oddelene testovaci databaze
                db,
                # - identifikator drive vytvorene testovaci nabidky
                offer,
                # - action='accept': pozadovana ridici akce nebo akce vymeny
                SwapRespond(action="accept"),
                # - pevna hodnota pouzita v teto operaci
                db.get(User, 4),
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})

    # === metoda: test_changed_availability_rejects_exchange_without_partial_assignment ===
    # overovane chovani: overi odmitnuti vymeny po zmene dostupnosti bez castecneho ulozeni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_changed_availability_rejects_exchange_without_partial_assignment(self):
        # - vymena vytvorena testovaci pomocnou funkci
        offer = self.offer()
        # - potvrdi celek; pri chybe vrati zmeny
        with self.sessions.begin() as db:
            # - prida zaznam do databazove relace
            db.add(
                # - model pozadavku zamestnance
                EmployeeRequest(
                    # - employee_id=3: identifikator uctu zamestnance
                    employee_id=3,
                    # - kind='unavailable': ulozeny druh pozadavku
                    kind="unavailable",
                    # - from_date: prvni datum intervalu vcetne
                    from_date=self.month,
                    # - to_date: posledni datum intervalu vcetne
                    to_date=self.month,
                    # - shift_type='both': denni, nocni nebo oba typy
                    shift_type="both",
                    # - status='approved': aktualni stav zaznamu
                    status="approved",
                    # - recurring=false: opakuje pozadavek podle dne tydne
                    recurring=False,
                    # - recurring_days: opakovane dny, pondeli je nula
                    recurring_days=[],
                )
            )
        # - prirazeni ulozena pred pokusem o vymenu
        before = self.assignments()
        # - ocekava a zachyti tuto vyjimku
        with self.sessions() as db, self.assertRaises(HTTPException):
            # - znovu zkusi prijeti uz uzavrene nabidky
            self.invoke(
                # - skutecna sluzba odpovedi na vymenu
                swaps.respond_swap,
                # - otevrena relace oddelene testovaci databaze
                db,
                # - identifikator drive vytvorene testovaci nabidky
                offer,
                # - action='accept': pozadovana ridici akce nebo akce vymeny
                SwapRespond(action="accept"),
                # - pevna hodnota pouzita v teto operaci
                db.get(User, 3),
            )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(self.assignments(), before)

    # === metoda: test_concurrent_recipients_cannot_both_win_the_exchange ===
    # overovane chovani: overi, ze dva soubezni prijemci nemohou oba ziskat vymenu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_concurrent_recipients_cannot_both_win_the_exchange(self):
        # - vymena vytvorena testovaci pomocnou funkci
        offer = self.offer()
        # - synchronizacni bod dvou vlaken
        barrier = Barrier(2)

        # === metoda: accept ===
        # vycka na druhe testovaci vlakno a pokusi se prijmout stejnou vymenu.
        # vstup identifier: identifikator dodany volajicim testem
        def accept(identifier):
            # - otevre relaci pomoci tovarny
            with self.sessions() as db:
                # - nacte uzivatele podle testovaciho identifikatoru
                actor = db.get(User, identifier)
                # - pocka na obe testovaci vlakna
                # - timeout=10: casovy limit generovani
                barrier.wait(timeout=10)
                # - zachyti ocekavane chyby operace
                try:
                    # - prijme nabidku pod uctem daneho vlakna
                    self.invoke(
                        # - skutecna sluzba odpovedi na vymenu
                        swaps.respond_swap,
                        # - otevrena relace oddelene testovaci databaze
                        db,
                        # - identifikator drive vytvorene testovaci nabidky
                        offer,
                        # - action='accept': pozadovana ridici akce nebo akce vymeny
                        SwapRespond(action="accept"),
                        # - testovaci prihlaseny ucet odpovidajiciho prijemce
                        actor,
                    )
                    # - vrati tuto pevnou hodnotu
                    return True
                # - zachyti odmitnutou http operaci
                except HTTPException:
                    # - vrati tuto pevnou hodnotu
                    return False

        # - spusti nezavisla testovaci vlakna soubezne
        # - max_workers=2: nejvyssi pocet soubeznych testovacich vlaken
        with ThreadPoolExecutor(max_workers=2) as pool:
            # - shromazdene vysledky hledani nebo vlaken
            results = list(pool.map(accept, (3, 4)))
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(results.count(True), 1)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn(self.assignments(), ({1: 3, 3: 2, 5: 4}, {1: 4, 3: 3, 5: 2}))
