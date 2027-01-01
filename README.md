# Plánování směn v nemocnici

## Obsah

- [1. Projekt a autorství](#1-projekt-a-autorství)
- [2. Podklady a modely](#2-podklady-a-modely)
- [3. Architektura, rozhraní a technologie](#3-architektura-rozhraní-a-technologie)
- [4. Databáze](#4-databáze)
- [5. Konfigurace](#5-konfigurace)
- [6. Použití aplikace](#6-použití-aplikace)
- [7. Export dat](#7-export-dat)
- [8. Instalace a nasazení](#8-instalace-a-nasazení)
- [9. Ukončení celé aplikace](#9-ukončení-celé-aplikace)
- [10. Právní a licenční aspekty](#10-právní-a-licenční-aspekty)
- [11. Verze, chyby a omezení](#11-verze-chyby-a-omezení)
- [12. Testování](#12-testování)

## 1. Projekt a autorství

- Název: Plánování směn v nemocnici.
- Jmenuji se Matyáš Rusnák.
- Kontakt: rusnak@spsejecna.cz.
- Datum: 2. 1. 2027.
- Studuji na SPŠE Ječná.
- Svůj projekt jsem vytvořil pro Programování (PV), 4. ročník, školní rok 2026/2027.
- Cílová URL: https://facerec.dev.spsejecna.net/smeny/.

| Část | Autorství / původ |
| --- | --- |
| Aplikační kód v backend/ a frontend/src/ | Můj aplikační kód; při tvorbě a úpravách jsem použil AI asistenci Codex. |
| start.ps1, stop.ps1, SQL, Docker a konfigurace proxy | Připravil a upravil jsem je s AI asistencí. |
| README a sjednocené PDF | Dokumentaci jsem sestavil s AI asistencí z podkladů a zdrojového kódu. |
| Workflow, E-R model a wireframe v DESCRIPTION/ | Moje podklady k projektu. |
| SVG ikony a favicon | Součást mého aplikačního kódu, na kterém jsem pracoval s AI asistencí. |
| Knihovny třetích stran | Použil jsem samostatné balíčky třetích stran; jejich verze a licence uvádím níže. |

## 2. Podklady a modely

- [Specifikace uživatelských požadavků, v2 kontrola](DESCRIPTION/PLANOVANI_SMEN_FUNKCE_V2_KONTROLA.pdf).
- [Role a oprávnění](DESCRIPTION/PLANOVANI_SMEN_ROLE_A_OPRAVNENI.pdf).
- [Workflow uživatelů](DESCRIPTION/PLANOVANI_SMEN_WORKFLOW.pdf).
- [Workflow systému](DESCRIPTION/PLANOVANI_SMEN_WORKFLOW_SYSTEMU.pdf).
- [UML Activity: přihlášení, generování, výměna](DESCRIPTION/shift_system_uml_activity.pdf).
- [E-R model](DESCRIPTION/shift_database_model_crows_foot.pdf).
- [Síťové schéma](DESCRIPTION/PLANOVANI_SMEN_SITOVE_SCHEMA.pdf).
- [Wireframe](DESCRIPTION/PLANOVANI_SMEN_KOMPLETNI_WIREFRAME.svg).
- [SQL DDL v transakci](backend/schema.sql).
- [Změny existující databáze](backend/migrations/001_planning_dates.sql).
- [Vytvoření tabulek](backend/init_db.py), [migrace](backend/migrate_db.py), [první účet vedení](backend/create_manager.py).
- Samostatný DML se vzorovými daty není potřeba; účty a provozní data vznikají přes aplikaci nebo create_manager.py.
- Porty a adresy nasazení určuje část 8; síťový PDF podklad je pouze původní obecný přehled.

## 3. Architektura, rozhraní a technologie

- Prohlížeč → reverse proxy → frontend Nginx → FastAPI → PostgreSQL.
- Ve frontendu používám React, Vite a Tailwind CSS; pro VPS připravuji statické sestavení.
- Tailwind CSS 4.3.5 používám přes utility v className. Vlastní barvy a fonty mám v frontend/src/index.css v @theme; zpracování zajišťuje @tailwindcss/vite ve frontend/vite.config.js.
- V backendu používám Python, FastAPI, SQLAlchemy a psycopg; výpočetní procesy spravuje jeden Uvicorn worker.
- Pro výpočet používám multiprocessing se startem spawn, koordinační vlákno, fronty, události a dělení nepřekrývajících se úloh.
- Data ukládám do PostgreSQL 17, v perzistentním svazku postgres_data.
- Používám HTTPS/TLS, HTTP a JSON přes REST API; protokol PostgreSQL na VPS komunikuje po loopbacku.
- Pro přihlášení používám Argon2, neprůhledné přístupové a obnovovací tokeny, HttpOnly cookie, CSRF a kontrolu Origin.
- Přístupový token: standardně 300 s. Obnovovací token rotuje; přihlášení má pevný limit 604800 s.
- Databáze ukládá otisky tokenů. Změna účtu ruší jeho relace; opakované použití obnovovacího tokenu ruší rodinu tokenů.
- HTTPS cookie zůstávají na cestě /; proxy přepisuje cestu obnovovací cookie na /smeny/api/auth.
- Externí aplikační služby nepoužívám. K instalaci využívám Docker registry, npm a PyPI; pro zveřejnění počítám se školním DNS a HTTPS reverse proxy.

### Verze knihoven

- Přesné verze frontendových knihoven uvádím podle frontend/package-lock.json.
- U backendu uvádím verze z výchozího prostředí mého projektu; požadavky instalace mám v backend/requirements.txt.
- Obrazy: python:3.12-slim, node:22-alpine, postgres:17, nginx:stable-alpine; tagy neurčují přesnou opravnou verzi.

| Knihovna | Verze | Licence |
| --- | --- | --- |
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| @eslint/js | 10.0.1 | MIT |
| @tailwindcss/vite | 4.3.5 | MIT |
| @types/react | 19.3.4 | MIT |
| @types/react-dom | 19.3.0 | MIT |
| @vitejs/devtools | 0.9.2 | MIT |
| @vitejs/devtools-rolldown | 0.9.2 | MIT |
| @vitejs/devtools-vite | 0.9.2 | MIT |
| @vitejs/plugin-react | 6.4.0 | MIT |
| eslint | 10.17.0 | MIT |
| eslint-plugin-react-hooks | 7.1.1 | MIT |
| eslint-plugin-react-refresh | 0.5.8 | MIT |
| globals | 17.15.1 | MIT |
| tailwindcss | 4.3.5 | MIT |
| vite | 8.4.6 | MIT |
| FastAPI | 0.170.1 | MIT |
| SQLAlchemy | 2.0.59 | MIT |
| psycopg | 3.3.11 | LGPL-3.0-only |
| pwdlib | 0.4.2 | MIT |
| Uvicorn | 0.58.0 | BSD-3-Clause |
| Pydantic | 2.14.4 | MIT |
| Starlette | 1.11.2 | BSD-3-Clause |
| argon2-cffi | 25.1.0 | MIT |

### HTTP API

- Cesty níže jsou relativní vůči /api lokálně, /smeny/api na VPS.
- Požadavky používají JSON a cookie; změny vyžadují X-CSRF-Token. Po 401 klient jednou obnoví relaci a zopakuje požadavek.
- Identifikátory v JSON jsou řetězce; datum YYYY-MM-DD, měsíc YYYY-MM. V DB role manager odpovídá roli admin v API.

| Metoda | Cesta | Účel / přístup |
| --- | --- | --- |
| POST | /auth/login, /auth/refresh, /auth/logout | Přihlášení, obnova, odhlášení. |
| GET | /auth/me, /workspace | Přihlášený účet a data filtrovaná podle role. |
| GET | /logs?limit=200 | Vedení; limit 1–500 záznamů. |
| POST | /logs/clear | Vedení; vyčištění aktuálních a rotovaných aplikačních logů. |
| POST / PATCH | /employees / /employees/{id} | Vedení; vytvoření, úprava, deaktivace zaměstnance. |
| POST / PATCH | /requests / /requests/{id} | Vlastní požadavky do uzávěrky; vedení i po uzávěrce. |
| POST | /requests/submit, /requests/{id}/decision | Odeslání; rozhodnutí approved/rejected provádí vedení. |
| PUT | /settings, /planning | Vedení; pravidla a výběr období. |
| POST | /generation, /generation/control | Vedení; start, pause/resume/stop. |
| POST | /schedules/{id}/publish | Vedení; zveřejnění po validaci. |
| PATCH | /shifts/{id} | Vedení; přiřazení employeeIds po validaci. |
| GET | /shifts/{id}/swap-candidates | Vlastník zveřejněné směny. |
| POST | /swaps, /swaps/{id}/respond | Nabídka a accept/reject/cancel podle vlastníka a příjemce. |

- Datové vstupy a výstupy: backend/schemas.py a backend/planning_schemas.py; obsluha v backend/routers/ a backend/services/.
- Chyby: 401 přihlášení; 403 oprávnění/CSRF/uzávěrka; 409 konflikt; 422 chybný vstup; 429 omezení přihlašování; 503 nedostupná databáze/služba.
- Chyba načtení workspace: opakovat načtení, případně odhlásit; vedení může otevřít /smeny/logs. API nepřepíná na demo data.

## 4. Databáze

- V databázi používám 21 tabulek. Jejich atributy, datové typy a vazby uvádím v přiloženém E-R modelu.
- Přesné délky, výchozí hodnoty a úplná omezení jsem zapsal do [backend/schema.sql](backend/schema.sql).
- PK = primární klíč, FK = cizí klíč, UQ = unikátní omezení, NN = NOT NULL.
- Typy modelu: int = INTEGER/SERIAL, varchar = VARCHAR, bool = BOOLEAN, date = DATE, datetime = TIMESTAMP WITH TIME ZONE, decimal = NUMERIC; opakované dny používají INTEGER[].

| Tabulka | Účel | Primární klíč a vazby |
| --- | --- | --- |
| users | Účty a role | PK id |
| qualifications | Kvalifikace | PK id |
| planning_periods | Období a uzávěrka | PK month |
| employees | Profesní údaje zaměstnance | PK user_id; user_id → users.id |
| settings | Základní nastavení | PK id; qualification_id → qualifications.id |
| generation_jobs | Běhy generování a zmrazené vstupy | PK id; period_month → planning_periods.month, created_by → users.id |
| auth_sessions | Přístupové tokeny | PK token_hash; user_id → users.id |
| refresh_tokens | Obnovovací tokeny | PK token_hash; user_id → users.id |
| coverage_profiles | Obsazení podle dne a typu směny | PK day_kind, shift_type; qualification_id → qualifications.id |
| employee_qualifications | Kvalifikace zaměstnanců | PK employee_id, qualification_id; employee_id → employees.user_id, qualification_id → qualifications.id |
| employee_links | Stálá pravidla spolupráce | PK employee_id, colleague_id; employee_id → employees.user_id, colleague_id → employees.user_id |
| requests | Dostupnost, dovolená a preference | PK id; employee_id → employees.user_id, colleague_id → employees.user_id, reviewed_by → users.id |
| generation_workers | Stavy výpočetních procesů | PK id; job_id → generation_jobs.id |
| schedules | Návrhy a zveřejněné rozpisy | PK id; period_month → planning_periods.month, job_id → generation_jobs.id, created_by → users.id, published_by → users.id |
| limit_rules | Globální a individuální limity | PK id; employee_id → employees.user_id |
| cooperation_rules | Časová pravidla spolupráce | PK id; employee_id → employees.user_id |
| shifts | Denní a noční směny | PK id; schedule_id → schedules.id |
| cooperation_members | Členové požadované spolupráce | PK rule_id, colleague_id; rule_id → cooperation_rules.id, colleague_id → employees.user_id |
| assignments | Přiřazení zaměstnanců | PK id; shift_id → shifts.id, employee_id → employees.user_id, assigned_by → users.id |
| swaps | Žádosti o výměnu | PK id; sender_id → employees.user_id, offered_shift_id → shifts.id |
| swap_candidates | Příjemci a konkrétní nabízené protisměny | PK id; swap_id → swaps.id, recipient_id → employees.user_id, target_shift_id → shifts.id |

### Integritní omezení

- FK vyžadují existující účet, zaměstnance, období, rozpis, směnu a související pravidla. Členové pravidla spolupráce se mažou s pravidlem.
- UQ: e-mail bez rozlišení velikosti písmen, název kvalifikace, číslo procesu v běhu, datum a typ směny v rozpisu, zaměstnanec ve směně, příjemce a pořadí kandidáta výměny.
- Částečné UQ indexy: jedno vybrané období, jeden aktivní výpočet, jeden zveřejněný rozpis na období, jeden nepoužitý obnovovací token v rodině a jeden přijatý kandidát výměny.
- CHECK: povolené role, profese a stavy; nezáporné počty, minima nejvýše maxima, limity procesů a režimů, odpočinek při zapnutí nejméně 12 hodin.
- CHECK: začátek měsíce, správné pořadí dat, období nejvýše 366 dní, uzávěrka nejpozději na začátku období, čas ukončení nejdříve po vytvoření.
- CHECK: profesní a kvalifikační minima nepřekračují obsazení; opakované dny jsou 0–6; spolupracující zaměstnanci se liší; stavy zveřejnění a vyřízení odpovídají časovým údajům.
- Výměna a přiřazení se potvrzují v jedné transakci. Řádkové a advisory zámky chrání souběžné změny; aplikace znovu kontroluje plánovací pravidla.

## 5. Konfigurace

### Proměnné prostředí

| Proměnná | Hodnoty a význam |
| --- | --- |
| POSTGRES_PASSWORD | Neprázdné vlastní heslo; předává se i jako DB_PASSWORD. Změna .env nemění heslo existující DB. |
| BACKEND_PORT | Interní TCP port backendu na 127.0.0.1; výchozí 18085. |
| DB_HOST / DB_PORT | Vývoj db / 5432; VPS 127.0.0.1 / 55435. DB_PORT lze na VPS změnit v .env. |
| DB_NAME / DB_USER / DB_PASSWORD | Název DB, uživatel a heslo; Compose smeny / smeny / POSTGRES_PASSWORD. |
| LOG_DIR | Adresář logů; Compose /app/logs, jinak logs. |
| SESSION_COOKIE_SECURE | true/false; VPS pevně true, místní HTTP false. false smí mít jen loopback origins. |
| DEV_ACCOUNT_PICKER | true/false; místní vývoj true, VPS pevně false. |
| ACCESS_TOKEN_TTL_SECONDS | Celé číslo 60–3600; výchozí 300. |
| SESSION_TTL_SECONDS | Starší náhradní název pro platnost access tokenu; použije se jen bez ACCESS_TOKEN_TTL_SECONDS. |
| REFRESH_TOKEN_TTL_SECONDS | Celé číslo větší než access TTL, nejvýše 2592000; výchozí 604800. |
| APP_ALLOWED_ORIGINS | HTTP(S) origins oddělené čárkou, bez cesty; VPS https://facerec.dev.spsejecna.net. |
| VITE_DATA_SOURCE | api/demo; VPS api. demo má pouze ukázková data a heslo demo123. |
| VITE_API_BASE_URL | URL API; lokálně /api, sestavení pro VPS /smeny/api. Veřejná hodnota, bez hesel. |
| API_PROXY_TARGET | URL backendu pro Vite; host http://127.0.0.1:8000, vývojový Compose http://backend:8000. |
| CHOKIDAR_USEPOLLING | true zapíná polling Vite, jinak vypnutý; pro VPS se nepoužívá. |

- .env se neodevzdává ani nenahrává z místního PC; na VPS vznikne vlastní kopie z .env.vps.example.
- Proměnné VITE se zapisují do sestavení a nesmějí obsahovat tajné údaje.
- VPS Compose nastavuje bezpečné cookie, vypnutý vývojový výběr účtů a školní origin přímo.

### Pravidla plánování

| Nastavení | Povolené hodnoty / význam |
| --- | --- |
| Období | month YYYY-MM; volitelné from/to společně, nejvýše 366 dní, začátek v daném měsíci. |
| Obsazení | 0–100 osob, lékařů, sester; součet profesních minim nepřesáhne celkový počet. |
| Profily obsazení | Prázdné nebo všechny 4 kombinace weekdays/weekends × day/night. |
| Kvalifikace | Název do 150 znaků, minimum 0–100; bez kvalifikace je minimum 0. |
| Uzávěrka | cutoffDays 0–60 dní před začátkem období. |
| Základní počty | Denní/noční min/max 0–31, celkové 0–62; minimum nepřesáhne maximum. |
| Základní hodiny | maxHours 0–744; řada denních/nočních směn 1–31. |
| Odpočinek | restEnabled true/false, restHours 0–72; při zapnutí nejméně 12 h. |
| Další zákazy | noDouble a noDayAfterNight true/false. |
| Pokročilé limity | scope week/period; denní/noční 0–7 / 0–366, celkem 0–14 / 0–732, hodiny 0–168 / 0–8784; řady 1–366. |
| Výjimky | Volitelný zaměstnanec a společné from/to; individuální NULL dědí, globální číselné NULL vypíná limit. 0 a false jsou skutečné hodnoty. |
| Spolupráce | blocked/required, day/night/both, dny 0–6 (pondělí–neděle), volitelný interval a enabled. |
| Požadavky | vacation, available, unavailable, prefer_day, prefer_night, prefer_colleague; draft/pending/recorded/approved/rejected. |
| Procesy | Automaticky null nebo ruční maximum 1–32; omezení dle CPU/RAM. |
| Režim | UNLIMITED všechna řešení; LIMIT 1–100 řešení; TIMEOUT 1–3600 s aktivního času. |

- pending, recorded a approved vstupují do plánování; draft a rejected ne. Evidováno neznamená schváleno.
- Nedostupnost je závazná. Preference mění pořadí hledání, ne množinu platných rozpisů.
- Konkrétní neopakovaná dostupnost přebíjí opakované omezení v daném intervalu.
- Blokovaná spolupráce je oboustranná; required vyžaduje alespoň jednoho člena skupiny.
- Denní směna 07:00–19:00, noční 19:00–07:00; obě 12 hodin.
- Uzávěrka platí od začátku uloženého data v Europe/Prague. Změna odstupu zpětně neposouvá již uložené uzávěrky.

## 6. Použití aplikace

- Vedení se přihlásí, uloží nastavení a vybere období.
- Vedení vytvoří zaměstnance, profese, kvalifikace a případné výjimky.
- Zaměstnanec vidí vlastní profil, profesi a kvalifikace. U kolegů vidí pouze jména v rozpisu a ve výměnách; vedení vidí profesní údaje všech zaměstnanců.
- Zaměstnanec zadá a odešle vlastní dostupnost, dovolenou a preference před uzávěrkou.
- Vedení zvolí režim a počet procesů, výpočet spustí; může jej pozastavit, obnovit nebo zastavit.
- Běh používá zmrazený vstup; změna nastavení jej označí jako zastaralý. Restart zastaví běh a spustí nový s aktuálními daty.
- Vedení vybere rozpis, provede povolené úpravy a zveřejní jej po validaci.
- Zaměstnanec v kalendáři nabídne vlastní zveřejněnou směnu; příjemce přijme nebo odmítne výměnu. Pravidla se ověřují znovu při přijetí.
- Výměny fungují i po uzávěrce. Vedení vidí uskutečněné výměny.
- Bez vybraného období se ukazuje uzavřený náhled dalšího měsíce; nejde o uložený rozpis.

## 7. Export dat

- Formát: tabulka v tiskovém dialogu prohlížeče, volba Uložit jako PDF; nevzniká CSV ani serverový soubor.
- Povinný vstup: existující dostupný rozpis a zvolené období. Přednost má zveřejněný rozpis, jinak první dostupný.
- Povinné sloupce: den v týdnu, datum, Denní (07:00–19:00), Noční (19:00–07:00).
- Obsah směny: jména oddělená čárkou; bez přiřazení pomlčka, nenalezené ID jako Neznámý zaměstnanec.
- Nadpis: Rozpis směn a měsíc. Řádky se řadí podle data a vznikají jen pro data směn daného rozpisu.
- Nepovinné: volba jiného rozpisu; v demo režimu poznámka Ukázková data a název rozpisu.
- Neexportují se hesla, tokeny, soukromé důvody nedostupnosti ani pravidla.
- Bez rozpisu je tiskové tlačítko vypnuté. Vedení má dostupné návrhy, personál pouze zveřejněné rozpisy.
- Tisk skrývá ovládání, opakuje hlavičku a brání dělení řádku; papír a okraje volí uživatel v prohlížeči.

## 8. Instalace a nasazení

### Software a hardware

- VPS: Debian 13, Docker Engine a Docker Compose v2 plugin; existující reverse proxy s TLS pro školní doménu.
- Pro instalaci: SSH/SFTP, přístup k registrům balíčků, oprávnění spouštět Docker.
- Python 3.12, Node.js 22, PostgreSQL 17 a Nginx běží v kontejnerech; na hostu se samostatně neinstalují.
- Prohlížeč s JavaScriptem, cookie a tiskem do PDF.
- Pro malé školní vstupy doporučuji 4 vCPU, 4 GB RAM a 20 GB SSD; náročné hledání vyžaduje více prostředků.
- CPU hledání roste kombinatoricky; použít LIMIT/TIMEOUT podle dostupných prostředků.

### Místní spuštění ve Windows

- Pro místní spuštění nainstaluji a spustím Docker Desktop s Linux kontejnery.
- V kořeni vytvořím .env s POSTGRES_PASSWORD.

```powershell
powershell -File .\start.ps1
docker compose exec backend python create_manager.py
```

- Frontend http://localhost:5173, API http://localhost:8000/docs.
- start.ps1 vytvoří chybějící tabulky a spustí migraci; nevytváří účty.
- Bez skriptu použít docker compose up -d --build, potom init_db.py a migrate_db.py jako níže.

### VPS Debian 13

- SSH: jouda@dev.spsejecna.net, port 20335.
- Veřejná URL: https://facerec.dev.spsejecna.net/smeny/.
- Samostatný Compose projekt smeny; všechny služby mají network_mode: host a restart: unless-stopped.
- Aplikace: 127.0.0.1:8085. Backend: 127.0.0.1:18085. PostgreSQL: 127.0.0.1:55435.
- Veřejné HTTPS zajišťuje školní proxy. Existující Nginx router naslouchá na portu 8080.

1. Pro nasazení se připojím a nahraji svůj projekt do /home/jouda/smeny. Vynechám .git, místní .env, .venv, node_modules a logy.

```bash
ssh jouda@dev.spsejecna.net -p 20335
cd /home/jouda/smeny
cp .env.vps.example .env
chmod 600 .env
nano .env
```

2. Vyplním vlastní POSTGRES_PASSWORD. DB_PORT=55435 a BACKEND_PORT=18085 změním jen při kolizi; port aplikace ponechám 8085.
3. Sestavím a spustím služby, vytvořím tabulky a účet vedení:

```bash
docker compose -f docker-compose.vps.yml up -d --build
docker compose -f docker-compose.vps.yml exec backend python init_db.py
docker compose -f docker-compose.vps.yml exec backend python migrate_db.py
docker compose -f docker-compose.vps.yml exec backend python create_manager.py
```

4. Zálohuji /home/jouda/web-router/nginx.conf. Do existujícího server bloku na portu 8080 vložím obsah [nginx-router-smeny.conf](nginx-router-smeny.conf):

```nginx
location = /smeny {
    absolute_redirect off;
    return 301 /smeny/;
}
location /smeny/ {
    proxy_pass http://127.0.0.1:8085/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_redirect http://127.0.0.1:8085/ /smeny/;
}
```

5. V existujícím routeru ověřím konfiguraci pomocí nginx -t a načtu ji pomocí nginx -s reload podle jeho dosavadního spuštění. Ostatní aplikace nerestartuji.
6. Otevřu veřejnou URL a přihlásím se vytvořeným účtem.

- Router odstraní prefix /smeny/ před předáním na 8085. Frontend proto servíruje soubory z kořene, ale sestavení používá base=/smeny/ a API /smeny/api.
- Frontend předává /api a /logs backendu na loopbacku. Proxy zachovává HTTPS, přepisuje cestu obnovovací cookie a adresy přesměrování pod /smeny/.
- docker-compose.vps.yml se používá samostatně. name: smeny odděluje kontejnery a datové svazky od ostatních projektů.

### Síť a data

- Síťové schéma: prohlížeč → HTTPS 443 → školní proxy → router 8080 → Nginx 127.0.0.1:8085 → FastAPI 127.0.0.1:18085 → PostgreSQL 127.0.0.1:55435.

| Spojení | Adresa / rozsah | Port |
| --- | --- | --- |
| Klient → školní proxy | facerec.dev.spsejecna.net | TCP 443, HTTPS |
| Školní proxy → existující router | Stávající školní směrování | TCP 8080 |
| Router → aplikace | 127.0.0.1, loopback 127.0.0.0/8 | TCP 8085 |
| Frontend → backend | 127.0.0.1 | TCP 18085, BACKEND_PORT |
| Backend → databáze | 127.0.0.1 | TCP 55435, DB_PORT |
| SSH/SFTP | dev.spsejecna.net, uživatel jouda | TCP 20335 |

- Host networking nepoužívá Docker bridge, kontejnerové DNS ani vlastní Docker CIDR. Všechny tři služby naslouchají jen na loopbacku.
- Ve svém projektu nenastavuji rozsah klientské a školní sítě. Původní síťový podklad ponechávám v DESCRIPTION.
- smeny_postgres_data uchovává DB; smeny_backend_logs uchovává logy i po odstranění kontejnerů.
- SQL konzole: docker compose -f docker-compose.vps.yml exec db psql -h 127.0.0.1 -p 55435 -U smeny -d smeny; použít nastavený DB_PORT. Ukončení pomocí \q.
- init_db.py vytváří chybějící tabulky, nemigruje existující. migrate_db.py provádí přídavnou migraci plánovacích dat.

## 9. Ukončení celé aplikace

- Windows, existující skript:

```powershell
powershell -File .\stop.ps1
```

- Debian 13, VPS sestava:

```bash
docker compose -f docker-compose.vps.yml down --timeout 20
```

- Vývojový Compose: docker compose down --timeout 20.
- Compose ukončí všechny tři kontejnery i jejich procesy a vlákna. Backend při ukončení volá processes.shutdown; init sbírá potomky, po limitu Docker zbývající procesy ukončí.
- Datové svazky se zachovají; nepoužívat down -v pro běžné vypnutí.
- Zastavení generování ani odhlášení neukončuje celou aplikaci; použít uvedený skript nebo Compose příkaz.

### Logování (P07.14)

- Činnost backendu, výpočetních procesů a řídicího vlákna zapisuji do backend-PID.log; záznam obsahuje čas, úroveň, název procesu, PID, název vlákna, modul a zprávu.
- Soubory ukládám do trvalého svazku backend_logs, takže zůstávají po restartu kontejnerů i serveru. Po 5 MB soubor rotuji a ponechávám 3 záložní kopie pro každý proces.
- Stav výpočtu, činnost procesů, počet výsledků a důvod ukončení zobrazuji na stránce Generování; důležité události a chyby zaznamenávám také do logu.
- Prohlížeč /smeny/logs obnovuje posledních 200 záznamů každou sekundu. Jako vedení mohu po potvrzení použít Vyčistit logy; další zápis pokračuje.
- Konzolové logy zobrazím příkazem docker compose -f docker-compose.vps.yml logs.

## 10. Právní a licenční aspekty

- Jde o můj školní projekt; pro svůj aplikační kód jsem neudělil samostatnou veřejnou licenci.
- Převzaté knihovny ponechávám v samostatných balíčcích. Při další distribuci zachovám jejich licenční texty a autorská oznámení.
- React, Vite, Tailwind a většina knihoven: MIT; Uvicorn a Starlette: BSD-3-Clause; psycopg: LGPL-3.0-only; PostgreSQL: PostgreSQL License; Nginx: BSD-2-Clause.
- Osobní údaje: jméno, e-mail, profese, kvalifikace a dostupnost. Používat školní/fiktivní data; neukládat zdravotní údaje pacientů.
- U reálného provozu musí správce určit účel, oprávnění, dobu uchování a pravidla nakládání s daty a exporty.
- .env, hesla a tokeny nepatří do repozitáře; exporty a logy mohou obsahovat osobní/provozní údaje.
- Za svůj odevzdaný kód a porozumění AI výstupům odpovídám já.

## 11. Verze, chyby a omezení

| Verze / commit | Datum | Změna |
| --- | --- | --- |
| 9e316fa | 1. 1. 2027 | Úpravy paralelního zpracování. |
| b1c2183 | 1. 1. 2027 | Obnovení nastavení vedení a validace plánování. |
| 2030d75 | 1. 1. 2027 | Automatický výběr kapacity a dynamické rozdělování práce. |
| 29acea7 | 1. 1. 2027 | Úpravy komentářů a dokumentace. |
| Příprava odevzdání | 1. 1. 2027 | Jedno README, finální PDF a konfigurace Debian VPS pod /smeny. |
| Dokončení | 2. 1. 2027 | Ochrana profesních údajů a úklid sestavení, prostředí a cache. |

- Frontend package.json uvádí 0.0.0; backend nemá samostatnou vydanou verzi.
- Chybí vypnutí celé sestavy z UI; použít stop.ps1 nebo Compose down.
- Běží jeden API worker. Více workerů/instancí vyžaduje společnou správu výpočtů a sdílené omezení přihlašování.
- Hledání je kombinatorické. Zaparkované procesy nepoužívají CPU pro hledání, ale ponechávají cache v RAM.
- Nula řešení po TIMEOUT nedokazuje nesplnitelnost. Tu lze určit až po vyčerpání celého prostoru.
- Po pádu serveru se rozpracovaný výpočet neobnovuje z paměti; uložený běh se označí jako neúspěšný.
- Bez Web Locks může současná obnova tokenů ve více kartách vyžadovat nové přihlášení.
- Docker tagy a neuzamčené backend závislosti se mohou měnit; skutečné nové verze závisejí na sestavení.

### Zjištěné problémy a řešení

- Ukládání nastavení: formulář po uložení přebírá uložené hodnoty, rozlišuje neuložené změny; souběžné editace zůstávají návrhem.
- Pevné dělení práce: nahrazeno předáváním nepřekrývajících se rozsahů a omezenými frontami.
- Nadbytečné hledání v LIMIT: rezervace dle zbývajících výsledků, potvrzování pod databázovým zámkem.
- Překryvy období a výměny: validace pracuje i se sousedními zveřejněnými směnami.
- Dvojí přijetí výměny: transakční zámky a unikátní přijatý kandidát.
- Chyba přihlášení: zkontrolovat účet; při 401 se znovu přihlásit. Při 403 zkontrolovat oprávnění, CSRF a origin.
- Nedostupná DB: zkontrolovat konfiguraci, běh DB a inicializaci; změna hesla v .env neupravuje již existující roli.
- Neuložené období: nejprve uložit nastavení a vybrat období. Pro jiné období se nezakládají náhradní demo data.

## 12. Testování

- S AI asistencí jsem provedl lokální HTTP kontrolu 15 samostatných uživatelů: přihlášení, načtení workspace, uložení vlastního požadavku, obnovu relace a odhlášení.
- Výsledek: 315 API a 30 frontend požadavků, 15 správně uložených soukromých požadavků, bez neočekávaných chyb.
- Při souběhu 15 uživatelů: 95 % načtení workspace do 187 ms, maximum 203 ms.
- Prostředí kontroly: jeden Uvicorn worker, PostgreSQL v odděleném dočasném schématu a vývojový frontend Vite.

| Oblast | Postup | Výsledek |
| --- | --- | --- |
| Správnost a úplnost výsledků | | |
| Režimy a paralelismus | | |
| Ovládání a chyby | | |
| Spuštění na cílovém zařízení | | |
