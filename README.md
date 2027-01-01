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
- Autor: Matyáš Rusnák.
- Kontakt: rusnak@spsejecna.cz.
- Datum: 1. 1. 2027.
- Škola: SPŠE Ječná.
- Projekt: Programování (PV), 4. ročník, školní rok 2026/2027.
- Cílová URL: https://facerec.dev.spsejecna.net/smeny.

| Část | Autorství / původ |
| --- | --- |
| Aplikační kód v backend/ a frontend/src/ | Projekt Matyáše Rusnáka; při tvorbě a úpravách byla použita AI asistence Codex. |
| start.ps1, stop.ps1, SQL, Docker a konfigurace proxy | Součást projektu; úpravy s AI asistencí. |
| README a sjednocené PDF | Dokumentace projektu sestavená s AI asistencí z dodaných podkladů a zdrojů. |
| Diagramy a wireframe v DESCRIPTION/ | Dodané podklady projektu; samostatný autor grafiky není v souborech doložen. |
| frontend/src/assets/hero.png, vlastní favicon a ikony | Součást dodaného projektu; původ a licence nejsou doloženy. |
| frontend/src/assets/react.svg a vite.svg | Loga React a Vite z výchozího projektu; zachovat práva k ochranným známkám. |
| Knihovny třetích stran | Samostatné balíčky jejich autorů; přehled verzí a licencí níže. |

## 2. Podklady a modely

- [Specifikace uživatelských požadavků, v2 kontrola](DESCRIPTION/PLANOVANI_SMEN_FUNKCE_V2_KONTROLA.pdf).
- [Role a oprávnění](DESCRIPTION/PLANOVANI_SMEN_ROLE_A_OPRAVNENI.pdf).
- [Workflow uživatelů](DESCRIPTION/PLANOVANI_SMEN_WORKFLOW.pdf).
- [Workflow systému](DESCRIPTION/PLANOVANI_SMEN_WORKFLOW_SYSTEMU.pdf).
- [UML Activity: přihlášení, generování, výměna](DESCRIPTION/shift_system_uml_activity.pdf).
- [UML State, UML Sequence a diagram nasazení](output/pdf/PLANOVANI_SMEN_DOKUMENTACE.pdf#page=30).
- [E-R model](DESCRIPTION/shift_database_model_crows_foot.pdf).
- [Síťové schéma](DESCRIPTION/PLANOVANI_SMEN_SITOVE_SCHEMA.pdf).
- [Wireframe](DESCRIPTION/PLANOVANI_SMEN_KOMPLETNI_WIREFRAME.svg).
- [SQL DDL v transakci](backend/schema.sql).
- [Změny existující databáze](backend/migrations/001_planning_dates.sql).
- [Vytvoření tabulek](backend/init_db.py), [migrace](backend/migrate_db.py), [první účet vedení](backend/create_manager.py).
- Samostatný DML se vzorovými daty není potřeba; účty a provozní data vznikají přes aplikaci nebo create_manager.py.
- Síťový podklad má nevyplněné porty a rozsahy; skutečná konfigurace pro nasazení je v části 8.

## 3. Architektura, rozhraní a technologie

- Prohlížeč → reverse proxy → frontend Nginx → FastAPI → PostgreSQL.
- Frontend: React, Vite, Tailwind CSS; obraz pro VPS používá statické sestavení.
- Backend: Python, FastAPI, SQLAlchemy, psycopg; jeden Uvicorn worker vlastní výpočetní procesy.
- Výpočet: multiprocessing se startem spawn; koordinační vlákno, fronty, události, dělení nepřekrývajících se úloh.
- Databáze: PostgreSQL 17, perzistentní svazek postgres_data.
- Protokoly: HTTPS/TLS a HTTP, JSON přes REST API; PostgreSQL protokol uvnitř Docker sítě.
- Přihlášení: Argon2, neprůhledné přístupové a obnovovací tokeny, HttpOnly cookie, CSRF a kontrola Origin.
- Přístupový token: standardně 300 s. Obnovovací token rotuje; přihlášení má pevný limit 604800 s.
- Databáze ukládá otisky tokenů. Změna účtu ruší jeho relace; opakované použití obnovovacího tokenu ruší rodinu tokenů.
- HTTPS cookie zůstávají na cestě /; proxy přepisuje cestu obnovovací cookie na /smeny/api/auth.
- Externí aplikační služby: žádné. Pro instalaci jsou potřeba Docker registry, npm a PyPI; pro zveřejnění školní DNS a HTTPS reverse proxy.

### Verze knihoven

- Frontend: přesné verze z frontend/package-lock.json.
- Backend: přesné verze z metadat backend/.venv; rozsahy instalace určuje backend/requirements.txt. Nové sestavení může u neuzamčených závislostí vybrat jinou verzi.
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

- 21 tabulek; přesné DDL a názvy všech omezení jsou v backend/schema.sql.
- PK = primární klíč, FK = cizí klíč, UQ = unikátní omezení, NN = NOT NULL; ostatní atributy připouštějí NULL.
- SERIAL = automaticky přidělované celé číslo; TIMESTAMP WITH TIME ZONE = čas s časovým pásmem.
- FK propojují účty, zaměstnance, pravidla, požadavky, rozpisy, přiřazení a výměny.
- Výměna a přiřazení se potvrzují v jedné transakci; backend používá řádkové a advisory zámky a znovu kontroluje pravidla.

### users

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| email | VARCHAR(254) NN |
| password_hash | VARCHAR(255) NN |
| full_name | VARCHAR(150) NN |
| role | VARCHAR(20) DEFAULT 'staff' NN |
| is_active | BOOLEAN DEFAULT true NN |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |

- CHECK (role IN ('staff', 'manager')).
- UQ index uq_users_email_lower: (lower(email)).

### qualifications

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| name | VARCHAR(150) NN |
| UNIQUE | (name) |

- CHECK (length(btrim(name)) > 0).

### planning_periods

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| month | DATE NN; PK |
| cutoff_date | DATE NN |
| from_date | DATE |
| to_date | DATE |
| is_selected | BOOLEAN DEFAULT false NN |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |

- CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date AND to_date - from_date < 366 AND date_trunc('month', from_date)::date = month)).
- CHECK (EXTRACT(DAY FROM month) = 1).
- CHECK (cutoff_date <= COALESCE(from_date, month)).
- UQ index uq_planning_periods_selected: (is_selected) WHERE is_selected.

### employees

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| user_id | INTEGER NN; PK, FK → users.id |
| profession | VARCHAR(100) NN |
| profession_type | VARCHAR(10) NN |
| min_shifts | INTEGER |
| max_shifts | INTEGER |
| max_hours | NUMERIC(6, 2) |

- CHECK (profession_type IN ('doctor', 'nurse')).
- CHECK (min_shifts >= 0 AND max_shifts >= 0 AND max_hours >= 0).
- CHECK (min_shifts <= max_shifts).

### settings

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | INTEGER DEFAULT '1' NN; PK |
| day_total | INTEGER NN |
| night_total | INTEGER NN |
| day_doctors | INTEGER NN |
| night_doctors | INTEGER NN |
| day_nurses | INTEGER NN |
| night_nurses | INTEGER NN |
| cutoff_days | INTEGER NN |
| coverage | VARCHAR(8) NN |
| limit_scope | VARCHAR(6) NN |
| min_day | INTEGER NN |
| max_day | INTEGER NN |
| min_night | INTEGER NN |
| max_night | INTEGER NN |
| min_total | INTEGER NN |
| max_total | INTEGER NN |
| max_hours | NUMERIC(6, 2) NN |
| max_consecutive_days | INTEGER NN |
| max_consecutive_nights | INTEGER NN |
| rest_enabled | BOOLEAN NN |
| rest_hours | NUMERIC(5, 2) NN |
| no_double | BOOLEAN NN |
| no_day_after_night | BOOLEAN NN |
| qualification_id | INTEGER; FK → qualifications.id |
| qualification_day | INTEGER NN |
| qualification_night | INTEGER NN |
| updated_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |

- CHECK (id = 1).
- CHECK (coverage IN ('weekdays', 'weekends')).
- CHECK (limit_scope IN ('week', 'period')).
- CHECK (day_total BETWEEN 0 AND 100 AND night_total BETWEEN 0 AND 100 AND day_doctors BETWEEN 0 AND 100 AND night_doctors BETWEEN 0 AND 100 AND day_nurses BETWEEN 0 AND 100 AND night_nurses BETWEEN 0 AND 100).
- CHECK (cutoff_days BETWEEN 0 AND 60).
- CHECK (min_day BETWEEN 0 AND 31 AND max_day BETWEEN min_day AND 31 AND min_night BETWEEN 0 AND 31 AND max_night BETWEEN min_night AND 31 AND min_total BETWEEN 0 AND 62 AND max_total BETWEEN min_total AND 62).
- CHECK (max_hours BETWEEN 0 AND 744).
- CHECK (max_consecutive_days BETWEEN 1 AND 31 AND max_consecutive_nights BETWEEN 1 AND 31).
- CHECK (rest_hours BETWEEN 0 AND 72 AND (NOT rest_enabled OR rest_hours >= 12)).
- CHECK (qualification_day BETWEEN 0 AND 100 AND qualification_night BETWEEN 0 AND 100).
- CHECK (qualification_id IS NOT NULL OR (qualification_day = 0 AND qualification_night = 0)).

### generation_jobs

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| period_month | DATE NN; FK → planning_periods.month |
| created_by | INTEGER NN; FK → users.id |
| mode | VARCHAR(10) NN |
| processes | INTEGER NN |
| solution_limit | INTEGER |
| timeout_seconds | INTEGER |
| status | VARCHAR(10) DEFAULT 'running' NN |
| stale | BOOLEAN DEFAULT false NN |
| input_snapshot | JSONB NN |
| reason | TEXT |
| elapsed_ms | BIGINT DEFAULT '0' NN |
| resumed_at | TIMESTAMP WITH TIME ZONE |
| started_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |
| finished_at | TIMESTAMP WITH TIME ZONE |

- CHECK (mode IN ('UNLIMITED', 'LIMIT', 'TIMEOUT')).
- CHECK (processes BETWEEN 1 AND 32).
- CHECK ((mode = 'UNLIMITED' AND solution_limit IS NULL AND timeout_seconds IS NULL) OR (mode = 'LIMIT' AND solution_limit IS NOT NULL AND solution_limit BETWEEN 1 AND 100 AND timeout_seconds IS NULL) OR (mode = 'TIMEOUT' AND timeout_seconds IS NOT NULL AND timeout_seconds BETWEEN 1 AND 3600 AND solution_limit IS NULL)).
- CHECK (status IN ('running', 'paused', 'completed', 'stopped', 'failed')).
- CHECK (jsonb_typeof(input_snapshot) = 'object').
- CHECK (elapsed_ms >= 0).
- CHECK (finished_at IS NULL OR finished_at >= started_at).
- UQ index uq_generation_jobs_active: ((true)) WHERE status IN ('running', 'paused').

### auth_sessions

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| token_hash | VARCHAR(64) NN; PK |
| user_id | INTEGER NN; FK → users.id |
| csrf_hash | VARCHAR(64) NN |
| credential_hash | VARCHAR(64) NN |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |
| expires_at | TIMESTAMP WITH TIME ZONE NN |

- CHECK (expires_at > created_at).

### refresh_tokens

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| token_hash | VARCHAR(64) NN; PK |
| family_id | VARCHAR(32) NN |
| user_id | INTEGER NN; FK → users.id |
| access_token_hash | VARCHAR(64) NN |
| csrf_hash | VARCHAR(64) NN |
| credential_hash | VARCHAR(64) NN |
| created_at | TIMESTAMP WITH TIME ZONE NN |
| expires_at | TIMESTAMP WITH TIME ZONE NN |
| used_at | TIMESTAMP WITH TIME ZONE |

- CHECK (expires_at > created_at).
- CHECK (used_at IS NULL OR used_at >= created_at).
- UQ index uq_refresh_tokens_active_family: (family_id) WHERE used_at IS NULL.

### coverage_profiles

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| day_kind | VARCHAR(8) NN; PK |
| shift_type | VARCHAR(5) NN; PK |
| total | INTEGER NN |
| doctors | INTEGER NN |
| nurses | INTEGER NN |
| qualification_id | INTEGER; FK → qualifications.id |
| qualification_count | INTEGER DEFAULT '0' NN |

- CHECK (day_kind IN ('weekdays', 'weekends') AND shift_type IN ('day', 'night')).
- CHECK (total BETWEEN 0 AND 100 AND doctors >= 0 AND nurses >= 0 AND doctors + nurses <= total AND qualification_count BETWEEN 0 AND total AND qualification_count + nurses <= total).
- CHECK (qualification_id IS NOT NULL OR qualification_count = 0).

### employee_qualifications

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| employee_id | INTEGER NN; PK, FK → employees.user_id |
| qualification_id | INTEGER NN; PK, FK → qualifications.id |


### employee_links

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| employee_id | INTEGER NN; PK, FK → employees.user_id |
| colleague_id | INTEGER NN; PK, FK → employees.user_id |
| relation_type | VARCHAR(8) NN |

- CHECK (employee_id <> colleague_id).
- CHECK (relation_type IN ('blocked', 'required')).

### requests

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| employee_id | INTEGER NN; FK → employees.user_id |
| kind | VARCHAR(20) NN |
| from_date | DATE NN |
| to_date | DATE NN |
| shift_type | VARCHAR(5) DEFAULT 'both' NN |
| status | VARCHAR(8) DEFAULT 'draft' NN |
| colleague_id | INTEGER; FK → employees.user_id |
| recurring | BOOLEAN DEFAULT false NN |
| recurring_days | INTEGER[] DEFAULT '{}'::integer[] NN |
| reviewed_by | INTEGER; FK → users.id |
| reviewed_at | TIMESTAMP WITH TIME ZONE |
| submitted_at | TIMESTAMP WITH TIME ZONE |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |
| updated_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |

- CHECK (kind IN ('vacation', 'available', 'unavailable', 'prefer_day', 'prefer_night', 'prefer_colleague')).
- CHECK (from_date <= to_date).
- CHECK (shift_type IN ('day', 'night', 'both')).
- CHECK (status IN ('draft', 'pending', 'recorded', 'approved', 'rejected')).
- CHECK ((kind = 'prefer_colleague' AND colleague_id IS NOT NULL) OR (kind <> 'prefer_colleague' AND colleague_id IS NULL)).
- CHECK (colleague_id IS NULL OR colleague_id <> employee_id).
- CHECK (array_position(recurring_days, NULL) IS NULL AND recurring_days <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::integer[]).
- CHECK ((recurring AND cardinality(recurring_days) > 0) OR (NOT recurring AND cardinality(recurring_days) = 0)).

### generation_workers

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| job_id | INTEGER NN; FK → generation_jobs.id |
| worker_no | INTEGER NN |
| status | VARCHAR(12) DEFAULT 'queued' NN |
| found | INTEGER DEFAULT '0' NN |

- UNIQUE (job_id, worker_no).
- CHECK (worker_no BETWEEN 1 AND 32).
- CHECK (status IN ('queued', 'running', 'paused', 'completed', 'stopped', 'failed')).
- CHECK (found >= 0).

### schedules

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| period_month | DATE NN; FK → planning_periods.month |
| job_id | INTEGER; FK → generation_jobs.id |
| name | VARCHAR(150) NN |
| status | VARCHAR(9) DEFAULT 'draft' NN |
| created_by | INTEGER NN; FK → users.id |
| published_by | INTEGER; FK → users.id |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |
| published_at | TIMESTAMP WITH TIME ZONE |

- CHECK (length(btrim(name)) > 0).
- CHECK (status IN ('draft', 'published')).
- CHECK ((status = 'draft' AND published_by IS NULL AND published_at IS NULL) OR (status = 'published' AND published_by IS NOT NULL AND published_at IS NOT NULL)).
- CHECK (published_at IS NULL OR published_at >= created_at).
- UQ index uq_schedules_published_period: (period_month) WHERE status = 'published'.

### limit_rules

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| employee_id | INTEGER; FK → employees.user_id |
| scope | VARCHAR(6) NN |
| from_date | DATE |
| to_date | DATE |
| min_day | INTEGER |
| max_day | INTEGER |
| min_night | INTEGER |
| max_night | INTEGER |
| min_total | INTEGER |
| max_total | INTEGER |
| max_consecutive_days | INTEGER |
| max_consecutive_nights | INTEGER |
| max_hours | NUMERIC(8, 2) |
| rest_hours | NUMERIC(8, 2) |
| rest_enabled | BOOLEAN |
| no_double | BOOLEAN |
| no_day_after_night | BOOLEAN |

- CHECK (scope IN ('week', 'period')).
- CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)).
- CHECK (min_day >= 0 AND max_day >= 0 AND min_night >= 0 AND max_night >= 0 AND min_total >= 0 AND max_total >= 0 AND max_hours >= 0).
- CHECK (min_day <= max_day AND min_night <= max_night AND min_total <= max_total).
- CHECK (COALESCE(min_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_hours, 0) <= CASE WHEN scope = 'week' THEN 168 ELSE 8784 END).
- CHECK (max_consecutive_days BETWEEN 1 AND 366 AND max_consecutive_nights BETWEEN 1 AND 366).
- CHECK (rest_hours BETWEEN 0 AND 72 AND (rest_enabled IS NOT TRUE OR (rest_hours IS NOT NULL AND rest_hours >= 12))).

### cooperation_rules

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| employee_id | INTEGER NN; FK → employees.user_id |
| relation_type | VARCHAR(8) NN |
| enabled | BOOLEAN DEFAULT true NN |
| from_date | DATE |
| to_date | DATE |
| shift_type | VARCHAR(5) DEFAULT 'both' NN |
| weekdays_mask | INTEGER DEFAULT '127' NN |

- CHECK (relation_type IN ('blocked', 'required') AND shift_type IN ('day', 'night', 'both')).
- CHECK (weekdays_mask BETWEEN 1 AND 127).
- CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)).
- CHECK (enabled OR from_date IS NOT NULL).

### shifts

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| schedule_id | INTEGER NN; FK → schedules.id |
| shift_date | DATE NN |
| type | VARCHAR(5) NN |

- UNIQUE (schedule_id, shift_date, type).
- CHECK (type IN ('day', 'night')).

### cooperation_members

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| rule_id | INTEGER NN; PK, FK → cooperation_rules.id ON DELETE CASCADE |
| colleague_id | INTEGER NN; PK, FK → employees.user_id |


### assignments

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| shift_id | INTEGER NN; FK → shifts.id |
| employee_id | INTEGER NN; FK → employees.user_id |
| assigned_by | INTEGER NN; FK → users.id |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |

- UNIQUE (shift_id, employee_id).

### swaps

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| sender_id | INTEGER NN; FK → employees.user_id |
| offered_shift_id | INTEGER NN; FK → shifts.id |
| status | VARCHAR(9) DEFAULT 'pending' NN |
| created_at | TIMESTAMP WITH TIME ZONE DEFAULT now() NN |
| resolved_at | TIMESTAMP WITH TIME ZONE |

- CHECK (status IN ('pending', 'accepted', 'rejected', 'cancelled')).
- CHECK ((status = 'pending' AND resolved_at IS NULL) OR (status <> 'pending' AND resolved_at IS NOT NULL)).
- CHECK (resolved_at IS NULL OR resolved_at >= created_at).

### swap_candidates

| Atribut | Typ, výchozí hodnota, klíče |
| --- | --- |
| id | SERIAL NN; PK |
| swap_id | INTEGER NN; FK → swaps.id |
| position | INTEGER NN |
| recipient_id | INTEGER NN; FK → employees.user_id |
| target_shift_id | INTEGER NN; FK → shifts.id |
| status | VARCHAR(9) DEFAULT 'pending' NN |
| responded_at | TIMESTAMP WITH TIME ZONE |

- UNIQUE (swap_id, recipient_id).
- UNIQUE (swap_id, position).
- CHECK (position >= 0).
- CHECK (status IN ('pending', 'accepted', 'rejected', 'cancelled')).
- CHECK (status NOT IN ('accepted', 'rejected') OR responded_at IS NOT NULL).
- CHECK (status <> 'pending' OR responded_at IS NULL).
- UQ index uq_swap_candidates_accepted: (swap_id) WHERE status = 'accepted'.

## 5. Konfigurace

### Proměnné prostředí

| Proměnná | Hodnoty a význam |
| --- | --- |
| POSTGRES_PASSWORD | Neprázdné vlastní heslo; předává se i jako DB_PASSWORD. Změna .env nemění heslo existující DB. |
| APP_PORT | Volný TCP port 1–65535 na 127.0.0.1; konkrétní hodnota zatím neurčena. Pouze VPS Compose. |
| DB_HOST / DB_PORT | Název serveru / TCP port; Compose db / 5432. |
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
- Doporučení pro malé školní vstupy: 4 vCPU, 4 GB RAM, 20 GB SSD; náročné hledání vyžaduje více prostředků. Nejde o výsledek měření.
- CPU hledání roste kombinatoricky; použít LIMIT/TIMEOUT podle dostupných prostředků.

### Místní spuštění ve Windows

- Nainstalovat a spustit Docker Desktop s Linux kontejnery.
- V kořeni vytvořit .env s POSTGRES_PASSWORD.

```powershell
powershell -File .\start.ps1
docker compose exec backend python create_manager.py
```

- Frontend http://localhost:5173, API http://localhost:8000/docs.
- start.ps1 vytvoří chybějící tabulky a spustí migraci; nevytváří účty.
- Bez skriptu použít docker compose up -d --build, potom init_db.py a migrate_db.py jako níže.

### VPS Debian 13

1. Na Debianu připravit [Docker Engine a Compose plugin](https://docs.docker.com/engine/install/debian/); existující weby a jejich server bloky zachovat.
2. Nahrát projekt do vlastního adresáře, např. /opt/smeny; vynechat .git, .env, .venv, node_modules, dist, cache a místní logy.
3. V adresáři projektu připravit konfiguraci:

```bash
cp .env.vps.example .env
chmod 600 .env
nano .env
```

- Vyplnit POSTGRES_PASSWORD a APP_PORT; APP_PORT je konfigurovatelný volný interní port, zatím neurčený.

4. Sestavit a spustit všechny tři služby, vytvořit databázové tabulky a první účet:

```bash
docker compose -f docker-compose.vps.yml up -d --build
docker compose -f docker-compose.vps.yml exec backend python init_db.py
docker compose -f docker-compose.vps.yml exec backend python migrate_db.py
docker compose -f docker-compose.vps.yml exec backend python create_manager.py
```

5. Do existujícího HTTPS server bloku pro facerec.dev.spsejecna.net doplnit pouze tyto cesty. APP_PORT v ukázce nahradit hodnotou z .env:

```nginx
location = /smeny {
    return 301 /smeny/;
}
location /smeny/ {
    proxy_pass http://127.0.0.1:APP_PORT;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

6. Správce serveru načte upravenou konfiguraci reverse proxy. HTTPS a certifikát zajišťuje existující proxy.
7. Otevřít https://facerec.dev.spsejecna.net/smeny a přihlásit se vytvořeným účtem.

- Diagram nasazení: [vykreslené schéma v jednotném PDF](output/pdf/PLANOVANI_SMEN_DOKUMENTACE.pdf#page=30).
- docker-compose.vps.yml se používá samostatně, neslučuje se s vývojovým souborem.
- Port 8000 patří internímu backendu a 80 internímu Nginx; nejsou to přidělené porty na VPS.

### Síť a data

| Spojení | Adresa / rozsah | Port |
| --- | --- | --- |
| Klient → školní reverse proxy | facerec.dev.spsejecna.net; IP dle školního DNS | TCP 443, HTTPS |
| HTTP přesměrování | Spravuje existující proxy | TCP 80, pokud je povoleno |
| Reverse proxy → frontend | 127.0.0.1, loopback 127.0.0.0/8 | TCP APP_PORT, konfigurovatelný |
| Frontend → backend | Docker DNS backend; soukromá síť Compose | TCP 8000 |
| Backend → databáze | Docker DNS db; soukromá síť Compose | TCP 5432 |
| SSH/SFTP pro nahrání | Adresa VPS, konfigurace správce | Konfigurovatelný, běžně TCP 22 |

- Docker CIDR přiděluje Docker IPAM; projekt pevný rozsah neurčuje. Síť nesmí kolidovat se školní/VPS sítí.
- Rozsah klientské a školní sítě nebyl dodán; projekt jej nenastavuje. Síťový podklad v DESCRIPTION zůstává beze změny.
- Publikovaný je jen APP_PORT na loopbacku. Databáze a backend nemají ve VPS Compose veřejné porty.
- postgres_data uchovává DB; backend_logs uchovává logy i po odstranění kontejnerů.
- Logy běžící instalace: docker compose -f docker-compose.vps.yml logs; podrobné logy vedení na /smeny/logs.
- SQL konzole: docker compose -f docker-compose.vps.yml exec db psql -U smeny -d smeny; ukončení pomocí \q.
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
- Zastavení generování ani odhlášení neukončuje celou aplikaci. Samostatné tlačítko pro vypnutí celé sestavy v UI není implementováno.

## 10. Právní a licenční aspekty

- Školní projekt; pro vlastní aplikační kód není udělena samostatná veřejná licence.
- Převzaté knihovny zůstávají v samostatných balíčcích. Zachovat jejich licenční texty a autorská oznámení při další distribuci.
- React, Vite, Tailwind a většina knihoven: MIT; Uvicorn a Starlette: BSD-3-Clause; psycopg: LGPL-3.0-only; PostgreSQL: PostgreSQL License; Nginx: BSD-2-Clause.
- Práva k hero.png a části dodané grafiky nejsou doložena; jejich veřejné použití nelze označit za licenčně vyřešené.
- Osobní údaje: jméno, e-mail, profese, kvalifikace a dostupnost. Používat školní/fiktivní data; neukládat zdravotní údaje pacientů.
- U reálného provozu musí správce určit účel, oprávnění, dobu uchování a pravidla nakládání s daty a exporty.
- .env, hesla a tokeny nepatří do repozitáře; exporty a logy mohou obsahovat osobní/provozní údaje.
- Za odevzdaný kód a porozumění AI výstupům odpovídá autor.

## 11. Verze, chyby a omezení

| Verze / commit | Datum | Změna |
| --- | --- | --- |
| 9e316fa | 1. 1. 2027 | Úpravy paralelního zpracování. |
| b1c2183 | 1. 1. 2027 | Obnovení nastavení vedení a validace plánování. |
| 2030d75 | 1. 1. 2027 | Automatický výběr kapacity a dynamické rozdělování práce. |
| 29acea7 | 1. 1. 2027 | Úpravy komentářů a dokumentace. |
| Příprava odevzdání | 1. 1. 2027 | Jedno README, finální PDF, úklid a konfigurace Debian VPS pod /smeny. |

- Frontend package.json uvádí 0.0.0; backend nemá samostatnou vydanou verzi.
- Současný dynamický plánovač, změny pravidel a VPS konfigurace nejsou funkčně ověřené; výsledky se doplní až ručně.
- Viditelnost profesních údajů: personál dostává profesi a kvalifikace kolegů; není plně sladěna s dokumentem oprávnění.
- Chybí vypnutí celé sestavy z UI; použít stop.ps1 nebo Compose down.
- Běží jeden API worker. Více workerů/instancí vyžaduje společnou správu výpočtů a sdílené omezení přihlašování.
- Hledání je kombinatorické. Zaparkované procesy nepoužívají CPU pro hledání, ale ponechávají cache v RAM; účinnost nebyla měřena.
- Nula řešení po TIMEOUT nedokazuje nesplnitelnost. Tu lze určit až po vyčerpání celého prostoru.
- Po pádu serveru se rozpracovaný výpočet neobnovuje z paměti; uložený běh se označí jako neúspěšný.
- Bez Web Locks může současná obnova tokenů ve více kartách vyžadovat nové přihlášení.
- Docker tagy a neuzamčené backend závislosti se mohou měnit; skutečné nové verze závisejí na sestavení.
- VPS nasazení, školní provoz a schválení vzdáleného výpočtu zatím nejsou doloženy.

### Zjištěné problémy a řešení

- Ukládání nastavení: formulář po uložení přebírá uložené hodnoty, rozlišuje neuložené změny; souběžné editace zůstávají návrhem.
- Pevné dělení práce: nahrazeno předáváním nepřekrývajících se rozsahů a omezenými frontami; správnost poslední změny neověřena.
- Nadbytečné hledání v LIMIT: rezervace dle zbývajících výsledků, potvrzování pod databázovým zámkem; poslední změna neověřena.
- Překryvy období a výměny: validace pracuje i se sousedními zveřejněnými směnami; poslední změna neověřena.
- Dvojí přijetí výměny: transakční zámky a unikátní přijatý kandidát.
- Chyba přihlášení: zkontrolovat účet; při 401 se znovu přihlásit. Při 403 zkontrolovat oprávnění, CSRF a origin.
- Nedostupná DB: zkontrolovat konfiguraci, běh DB a inicializaci; změna hesla v .env neupravuje již existující roli.
- Neuložené období: nejprve uložit nastavení a vybrat období. Pro jiné období se nezakládají náhradní demo data.

## 12. Testování

| Oblast | Postup | Výsledek |
| --- | --- | --- |
| Správnost a úplnost výsledků | | |
| Režimy a paralelismus | | |
| Ovládání a chyby | | |
| Spuštění na cílovém zařízení | | |
