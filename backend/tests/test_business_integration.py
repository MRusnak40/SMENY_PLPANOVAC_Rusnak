"""integracni kontroly skutecnych operaci postgresql a spustenych pracovnich procesu."""

# - udaje operacniho systemu a promenne prostredi
import os
# - hodiny pro mereni behu a kratke cekani
import time
# - testovaci tridy standardni knihovny pythonu
import unittest
# - docasne nahrady zavislosti v testech
from unittest.mock import patch
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - datumy, casy, pasmo utc a casove rozdily
from datetime import timedelta

# - databazove dotazy a prace s tabulkami
from sqlalchemy import func, select, text

# - existujici priprava oddeleneho testovaciho schematu
import test_service_transactions as transactions
# - umela data urcena pouze pro testy
from fixtures import settings
# - tridy zaznamu projektovych databazovych tabulek
from models import GenerationJob, GenerationWorker, Schedule, User
# - typovana schemata vstupu a odpovedi api
from schemas import EmployeeCreate, EmployeePatch, GenerationControl, GenerationStart, SettingsPayload
# - projektove sluzby obchodnich operaci
from services import data, employees, generation, processes, settings as settings_service, workspace


# - textova hodnota zapsana primo v kodu
@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Requires an explicit disposable TEST_DATABASE_URL.")
class BusinessIntegrationTests(unittest.TestCase):
    # - znovu pouzije oddelene testovaci schema postgresql
    cleanup_schema = transactions.ServiceTransactionTests.cleanup_schema

    # === Method: setUp ===
    # vytvori oddelene schema a pred jeho odstranenim zaregistruje uklid procesu.
    # vstup self: testovaci instance z knihovny unittest
    def setUp(self):
        # - pripravi oddelene schema pres existujici zaklad testu
        transactions.ServiceTransactionTests.setUp(self)
        # - zaregistruje uklid procesu i pri selhani testu
        self.addCleanup(processes.shutdown)
        # - vylozene identifikatory testovacich dat obchazeji sekvence postgresql.
        from database import Base
        # - potvrdi celek; pri selhani vrati zmeny
        with self.sessions.begin() as db:
            # - projde tabulky vyzadujici navazujici cisla sekvenci
            for name in ("users", "shifts", "schedules", "assignments"):
                # - vyhleda definici tabulky v metadatech modelu
                table = Base.metadata.tables[name]
                # - dalsi nepouzita hodnota sekvence
                following = (db.scalar(select(func.max(table.c.id))) or 0) + 1
                # - provede pripraveny sql prikaz
                db.execute(text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :following, false)"),
                           # - table: testovaci nazev tabulky
                           # - following: nasledujici krok testovaneho scenare
                           dict(table=f"{self.schema}.{name}", following=following))

    # === Method: start ===
    # spusti skutecne generovani pomoci oddeleneho schematu postgresql tohoto testu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup mode: rezim generovani; vybere jej volajici test; vychozi unlimited
    # vstup days: pocet dnu testovaneho obdobi; nastavi volajici test; vychozi 3
    def start(self, mode="UNLIMITED", days=3, **extra):
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - overi datum nebo podminky intervalu
            if days != 3:
                # - pro delsi beh pouzije novy mesic.
                from models import PlanningPeriod
                # - vybrane planovaci obdobi z databaze
                period = db.get(PlanningPeriod, self.month)
                # - posune konec obdobi podle poctu testovacich dnu
                period.to_date = self.month + timedelta(days=days - 1)
                # - potvrdi vsechny souvisejici zmeny zaroven
                db.commit()
            # - sestavi overeny vstup generovani pro zvolene dny
            payload = GenerationStart(month=self.month.strftime("%Y-%m"), from_date=self.month,
                # - to_date: konec intervalu vcetne
                # - processes: zvolene maximum pracovnich procesu
                # - mode: rezim generovani nebo prevodu dat
                # - rozbali slovnik na pojmenovane argumenty
                # - days: casovy rozdil zadany ve dnech
                to_date=self.month + timedelta(days=days - 1), processes=2, mode=mode, **extra)
            # - vrati pripraveny vysledek
            return generation.start_generation(db, payload, db.get(User, 1))

    # === Method: wait ===
    # ceka na skutecne dokonceni koordinatoru nejvyse do testovaciho limitu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup job_id: identifikator ulozene ulohy; preda jej volajici
    # vstup seconds: casovy usek jedne davky v sekundach; nastavi volajici; vychozi 20
    # vstup allow_failure: zda je v testu ocekavano selhani; nastavi volajici test; vychozi false
    def wait(self, job_id, seconds=20, allow_failure=False):
        # - nejzazsi povoleny konec cekani
        deadline = time.monotonic() + seconds
        # - opakovane cte stav jen do nejzazsiho casu
        while time.monotonic() < deadline:
            # - po tomto bloku uvolni prostredek
            with self.sessions() as db:
                # - ulozena uloha generovani
                job = db.get(GenerationJob, int(job_id))
                # - overi chybejici data
                if job.status in {"completed", "stopped", "failed"} and processes.active(job.id) is None:
                    # - pripraveny vystup pro volajiciho
                    result = data.job_dto(db, job)
                    # - necekane selhani odmitne, pokud nebylo vylozene povoleno
                    if not allow_failure:
                        # - overi ocekavany vysledek testu
                        self.assertNotEqual(job.status, "failed", result.reason)
                    # - vrati pripraveny vysledek
                    return result
            # - kratce pocka pred dalsi kontrolou
            time.sleep(0.05)
        # - ohlasi prekroceni nejzazsi doby cekani
        self.fail("Calculation did not finish before the test deadline.")

    # === Method: test_employee_configuration_and_workspace_roundtrip ===
    # overi skutecne zapisy zamestnance, pokrocila pravidla a ochranu soukromi.
    # vstup self: testovaci instance z knihovny unittest
    def test_employee_configuration_and_workspace_roundtrip(self):
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - nacte testovaci ucet vedouciho s id 1
            actor = db.get(User, 1)
            # - vytvori skutecny testovaci ucet s pravidly spoluprace
            created = employees.create_employee(db, EmployeeCreate(
                # - name: zobrazovany nazev nebo jmeno
                # - email: emailova adresa uctu
                # - password: testovaci puvodni heslo
                name="New Staff", email="new@example.com", password="password-123",
                # - profession: zobrazovany nazev profese
                # - profession_type: kategorie lekar nebo sestra
                # - qualifications: seznam nazvu kvalifikaci
                profession="Doctor", profession_type="doctor", qualifications=["ICU"],
                # - blocked_ids: kolegove se zakazanou spolupraci
                # - required_ids: alternativni pozadovani kolegove
                blocked_ids=["2"], required_ids=["3"],
                # - limit_rules: pokrocila pravidla pracovnich limitu
                # - scope: rozsah tyden nebo obdobi
                # - minday: minimalni pocet dennich smen
                limit_rules=[dict(scope="week", minDay=1)],
                # - cooperation_rules: pokrocila pravidla vztahu kolegu
                # - relationtype: testovaci druh spoluprace
                # - colleagueids: testovaci identifikatory kolegu
                cooperation_rules=[dict(relationType="required", colleagueIds=["3"])],
            # - preda overena data a jednajici testovaci ucet
            ), actor)
            # - overi ocekavany vysledek testu
            self.assertEqual(created.qualifications, ["ICU"])
            # - upravi vytvoreneho zamestnance vylozenou nulou limitu
            changed = employees.update_employee(db, int(created.id), EmployeePatch(min_shifts=0, max_hours=0), actor)
            # - overi ocekavany vysledek testu
            self.assertEqual(changed.max_hours, 0)
            # - overi ocekavany vysledek testu
            self.assertEqual(changed.limit_rules[0].min_day, 1)
            # - ulozena konfigurace aplikace
            config = SettingsPayload.model_validate({**settings(), "limitRules": [dict(scope="week")]})
            # - ulozi testovaci konfiguraci skutecnou sluzbou
            settings_service.save_settings(db, config, actor)
            # - nacte pracovni prostor pro vedouciho
            loaded = workspace.get_workspace(db, actor)
            # - overi ocekavany vysledek testu
            self.assertEqual(len(loaded.employees), 4)
            # - overi ocekavany vysledek testu
            self.assertEqual(len(loaded.settings.limit_rules), 1)
            # - nacte pracovni prostor pro zamestnance
            staff = workspace.get_workspace(db, db.get(User, 2))
            # - overi ocekavany vysledek testu
            self.assertIsNone(staff.settings)
            # - overi ocekavany vysledek testu
            self.assertNotIn("email", staff.employees[0].model_dump())

    # === Method: test_two_real_processes_enumerate_all_solutions ===
    # overi odlisna cisla bezicich procesu a vsech 27 ruznych tridennich rozpisu.
    # vstup self: testovaci instance z knihovny unittest
    def test_two_real_processes_enumerate_all_solutions(self):
        # - pripraveny vystup pro volajiciho
        result = self.start()
        # - vlastnene ovladani a objekty procesu
        runtime = processes.active(int(result.id))
        # - vycka na ukonceni skutecne ulohy
        completed = self.wait(result.id)
        # - overi ocekavany vysledek testu
        self.assertEqual(len(set(runtime.ready_pids.values())), 2)
        # - overi ocekavany vysledek testu
        self.assertNotIn(os.getpid(), runtime.ready_pids.values())
        # - overi ocekavany vysledek testu
        self.assertEqual(completed.found, 27)
        # - overi ocekavany vysledek testu
        self.assertEqual(len(completed.workers), 2)
        # - overi ocekavany vysledek testu
        self.assertTrue(all(w.found > 0 for w in completed.workers))
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - overi ocekavany vysledek testu
            self.assertEqual(db.scalar(select(func.count()).select_from(Schedule).where(Schedule.job_id == int(result.id))), 27)

    # === Method: test_limit_counts_committed_solutions ===
    # overi, ze limit 1 ulozi prave jeden cely rozpis i se dvema procesy.
    # vstup self: testovaci instance z knihovny unittest
    def test_limit_counts_committed_solutions(self):
        # - pripraveny vystup pro volajiciho
        result = self.wait(self.start("LIMIT", limit=1).id)
        # - overi ocekavany vysledek testu
        self.assertEqual(result.found, 1)

    # === Method: test_pause_resume_preserves_snapshot_and_stop_joins_processes ===
    # overi skutecne pozastaveni a obnoveni, nemenny vstup a uplne ukonceni procesu.
    # vstup self: testovaci instance z knihovny unittest
    def test_pause_resume_preserves_snapshot_and_stop_joins_processes(self):
        # - spusti testovaci vypocet pro ctrnact dnu
        started = self.start(days=14)
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - nacte testovaci ucet vedouciho
            actor = db.get(User, 1)
            # - nemenne vstupni udaje pracovnich procesu
            frozen = db.get(GenerationJob, int(started.id)).input_snapshot
            # - pozada skutecnou sluzbu o pozastaveni vypoctu
            generation.control_generation(db, GenerationControl(action="pause"), actor)
        # - vlastnene ovladani a objekty procesu
        runtime = processes.active(int(started.id))
        # - overi ocekavany vysledek testu
        self.assertFalse(runtime.running.is_set())
        # - kratce pocka pred dalsi kontrolou
        time.sleep(0.25)
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - overi ocekavany vysledek testu
            self.assertEqual(db.get(GenerationJob, int(started.id)).status, "paused")
            # - pozada skutecnou sluzbu o obnoveni vypoctu
            generation.control_generation(db, GenerationControl(action="resume"), db.get(User, 1))
            # - overi ocekavany vysledek testu
            self.assertEqual(db.get(GenerationJob, int(started.id)).input_snapshot, frozen)
            # - pozada skutecnou sluzbu o zastaveni vypoctu
            generation.control_generation(db, GenerationControl(action="stop"), db.get(User, 1))
        # - overi ocekavany vysledek testu
        self.assertEqual(self.wait(started.id).status, "stopped")
        # - overi ocekavany vysledek testu
        self.assertFalse(runtime.thread.is_alive())

    # === Method: test_timeout_is_not_reported_as_unsatisfiable ===
    # overi vylozeny duvod casoveho limitu u nedokonceneho hledani.
    # vstup self: testovaci instance z knihovny unittest
    def test_timeout_is_not_reported_as_unsatisfiable(self):
        # - pripraveny vystup pro volajiciho
        result = self.wait(self.start("TIMEOUT", days=14, timeout=1).id)
        # - overi ocekavany vysledek testu
        self.assertIn("časový limit", result.reason)
        # - overi ocekavany vysledek testu
        self.assertNotIn("nesplnitelné", result.reason)

    # === Method: test_worker_failure_is_reported_and_other_processes_stop ===
    # overi skutecne ukonceni procesu, chybovy stav a uklid potomku.
    # vstup self: testovaci instance z knihovny unittest
    def test_worker_failure_is_reported_and_other_processes_stop(self):
        # - spusti testovaci vypocet pro ctrnact dnu
        started = self.start(days=14)
        # - vlastnene ovladani a objekty procesu
        runtime = processes.active(int(started.id))
        # - nejzazsi povoleny konec cekani
        deadline = time.monotonic() + 10
        # - ceka na dva pripravene procesy do casoveho limitu
        while len(runtime.ready_pids) < 2 and time.monotonic() < deadline:
            # - kratce pocka pred dalsi kontrolou
            time.sleep(0.02)
        # - overi ocekavany vysledek testu
        self.assertEqual(len(runtime.ready_pids), 2)
        # - po tomto bloku uvolni prostredek
        with self.assertLogs("services.processes", level="ERROR"):
            # - ukonci zbyvajici dceriny proces
            runtime.children[0].terminate()
            # - pripraveny vystup pro volajiciho
            result = self.wait(started.id, allow_failure=True)
        # - overi ocekavany vysledek testu
        self.assertEqual(result.status, "failed")
        # - overi ocekavany vysledek testu
        self.assertFalse(runtime.thread.is_alive())

    # === Method: test_launch_failure_releases_reserved_runtime ===
    # overi, ze neuspesny start vlakna nezanecha bezici ulohu ani zaznam evidence.
    # vstup self: testovaci instance z knihovny unittest
    def test_launch_failure_releases_reserved_runtime(self):
        # - po tomto bloku uvolni prostredek
        with self.assertLogs("services.generation", level="ERROR"):
            # - po tomto bloku uvolni prostredek
            with patch.object(processes.threading.Thread, "start", side_effect=RuntimeError("test launch failure")):
                # - po tomto bloku uvolni prostredek
                with self.assertRaises(HTTPException) as error:
                    # - spusti tento proces nebo vlakno
                    self.start("LIMIT", limit=1)
        # - overi ocekavany vysledek testu
        self.assertEqual(error.exception.status_code, 503)
        # - po tomto bloku uvolni prostredek
        with self.sessions() as db:
            # - ulozena uloha generovani
            job = db.scalar(select(GenerationJob))
            # - overi ocekavany vysledek testu
            self.assertEqual(job.status, "failed")
            # - overi ocekavany vysledek testu
            self.assertIsNone(processes.active(job.id))

    # === Method: test_limit_above_solution_count_finishes_after_exhaustion ===
    # overi, ze nedostatek existujicich reseni nezpusobi nekonecny beh rezimu limit.
    # vstup self: testovaci instance z knihovny unittest
    def test_limit_above_solution_count_finishes_after_exhaustion(self):
        # - pripraveny vystup pro volajiciho
        result = self.wait(self.start("LIMIT", limit=100).id)
        # - overi ocekavany vysledek testu
        self.assertEqual(result.found, 27)
        # - overi ocekavany vysledek testu
        self.assertIn("všechny možnosti", result.reason)

    # === Method: test_real_http_workspace_and_employee_creation ===
    # overuje prihlaseni, skutecne zapisy sluzeb a nacteni prostoru bez nahrad sluzeb.
    # vstup self: testovaci instance z knihovny unittest
    def test_real_http_workspace_and_employee_creation(self):
        # - nastaveni api a povolenych zdrojovych adres
        from config import ApiConfig
        # - poskytovani projektove databazove relace
        from database import get_db
        # - http klient volajici aplikaci pri testech
        from fastapi.testclient import TestClient
        # - tovarna vytvarejici aplikaci pro testovaciho klienta
        from main import create_app
        # - otisky hesel a prevod casu prihlasovacich relaci
        from security import hash_password
        # - potvrdi celek; pri selhani vrati zmeny
        with self.sessions.begin() as db:
            # - nastavi otisk testovaciho hesla vedouciho
            db.get(User, 1).password_hash = hash_password("test-password-123")
        # - sestavi aplikaci s duveryhodnou testovaci adresou
        app = create_app(ApiConfig(cookie_secure=True, allowed_origins=("https://testserver",)))
        # === Method: database ===
        # poskytne fastapi skutecnou oddelenou relaci postgresql tohoto testu.
        # vstupy: tovarna relaci z pripravy testu
        def database():
            # - po tomto bloku uvolni prostredek
            with self.sessions() as db:
                # - postupne vrati jeden uplny platny rozpis
                yield db
        # - nahradi databazovou zavislost testovaci relaci
        app.dependency_overrides[get_db] = database
        # - po tomto bloku uvolni prostredek
        with TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
            # - odesle testovaci prihlasovaci pozadavek
            login = client.post("/api/auth/login", json={"email": "test1@example.com", "password": "test-password-123"})
            # - overi ocekavany vysledek testu
            self.assertEqual(login.status_code, 200, login.text)
            # - nacte pracovni prostor testovacim klientem
            loaded = client.get("/api/workspace")
            # - overi ocekavany vysledek testu
            self.assertEqual(loaded.status_code, 200, loaded.text)
            # - overi ocekavany vysledek testu
            self.assertEqual(len(loaded.json()["employees"]), 3)
            # - prevezme csrf cookie prihlaseneho klienta
            token = client.cookies.get(app.state.config.csrf_cookie)
            # - zalozi zamestnance http pozadavkem s csrf tokenem
            created = client.post("/api/employees", headers={"X-CSRF-Token": token}, json=dict(
                # - name: zobrazovany nazev nebo jmeno
                # - email: emailova adresa uctu
                # - password: testovaci puvodni heslo
                name="HTTP Staff", email="http@example.com", password="new-password-123",
                # - profession: zobrazovany nazev profese
                # - professiontype: testovaci kategorie profese
                profession="Doctor", professionType="doctor"))
            # - overi ocekavany vysledek testu
            self.assertEqual(created.status_code, 201, created.text)
            # - overi ocekavany vysledek testu
            self.assertNotIn("password", created.text)
            # - overi ocekavany vysledek testu
            self.assertEqual(len(client.get("/api/workspace").json()["employees"]), 4)
