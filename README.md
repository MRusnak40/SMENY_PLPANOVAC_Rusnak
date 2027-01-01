# Hospital shift planning

The project contains an interactive React/Vite frontend styled with Tailwind CSS, a FastAPI HTTP API with SQLAlchemy models and server-side sessions, and PostgreSQL 17. Docker Compose runs them as three separate services. Database-backed business operations and real multiprocessing search are implemented in `backend/services/`. Project specifications and the source wireframe are in `DESCRIPTION/`.

## Project structure

```text
docker-compose.yml    Service configuration, networking, and persistent volumes
frontend/
  dockerfile          Node.js 22 image running the Vite development server
  src/                React screens, components, and demo/API adapters
  API.md              HTTP contract and implementation status
backend/
  dockerfile          Python 3.12 image running Uvicorn with reload
  main.py             FastAPI application, router registration, and HTTP guards
  routers/            Authentication and typed business API endpoints
  services/           Business operations, shared rules, and spawned search workers
  schemas.py          Validated API inputs and response DTOs
  security.py         Password hashing, session tokens, cookies, and revocation
  init_db.py          Explicit creation of missing tables
  database.py         SQLAlchemy engine, session factory, and model base
  requirements.txt    FastAPI, SQLAlchemy, and psycopg dependencies
DESCRIPTION/          Project specifications and source wireframe
```

## Run with Docker Compose

Project documentation has one entry point: this root `README.md`. Detailed
descriptions are in [frontend setup](frontend/FRONTEND_SETUP.md),
[business services](backend/services/SERVICE_DESCRIPTION.md),
[development issues and corrections](DEVELOPMENT_ISSUES.md), and
[project status](STATUS.md).

Install and start Docker Desktop with Linux containers on Windows, or use Docker Engine with the Compose plugin on Linux. Host installations of Python, Node.js, and PostgreSQL are not required for this workflow.

Run all Compose commands from the project root. Before the first start, create a `.env` file next to `docker-compose.yml` and set your own database password:

```dotenv
POSTGRES_PASSWORD=replace_with_your_own_password
```

Keep an existing password when the database has already been initialized. The `.env` file is ignored by Git; do not commit it. Changing this variable does not change the password stored in an existing PostgreSQL data volume.

Build and start all three services in the background:

```powershell
docker compose up -d --build
docker compose ps
```

| Service | Purpose | Address |
| --- | --- | --- |
| `frontend` | React/Vite development server | http://localhost:5173 |
| `backend` | FastAPI | http://localhost:8000 |
| `db` | PostgreSQL 17 | `db:5432` inside the Compose network |

Interactive API documentation is at http://localhost:8000/docs. The backend waits for the database health check to pass before starting. Frontend and backend ports are bound to `127.0.0.1`; the database port is not published to the host.

View service logs:

```powershell
docker compose logs -f
```

Stop and remove the containers and their network:

```powershell
docker compose down
```

Named volumes remain available for the next start. `postgres_data` stores the database; `frontend_node_modules` stores frontend dependencies. Source directories are mounted into the application containers for development. Run `docker compose up -d --build` again after changing Dockerfiles or Python dependencies.

## Local launcher and shutdown

Run `powershell -File .\start.ps1` from the project root to build/start containers,
create missing tables and apply the additive planning-range upgrade. An existing
`.env` and running Docker Desktop are required. The script does not seed accounts.
Run `powershell -File .\stop.ps1` to stop the whole Compose application, including
container child processes. Database and log volumes remain intact.

For an already running stack, explicitly update it with:

```powershell
docker compose up -d --build backend frontend
docker compose exec backend python init_db.py
docker compose exec backend python migrate_db.py
```

The upgrade adds optional planning dates/selection and relaxes the cutoff check
for custom ranges; it does not delete data. New installations include these fields
already. The additive upgrade has been applied and the local database structure verified against the 21 current model tables. This does not verify unfinished business operations.
Persistent per-process logs live in the `backend_logs` volume. New worker processes
must call `logging_config.configure_logging()` before recording their activity.

## Database

Compose initializes a database named `smeny` with a user named `smeny`. Open its SQL console:

```powershell
docker compose exec db psql -U smeny -d smeny
```

Check the current database and user:

```sql
SELECT current_database(), current_user;
```

Exit with `\q`. Use the configured `smeny` user; this setup does not create a database role named `postgres`.

The backend receives `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` from Compose. `backend/database.py` configures SQLAlchemy with the psycopg driver and provides `get_db`. `backend/models.py` defines 21 tables, including authentication, coverage profiles and dated planning rules. Run `docker compose exec backend python init_db.py` to create missing tables explicitly; this does not migrate existing table definitions or seed accounts. The root route does not query the database.

## Frontend and API status

The frontend and Compose now default to the real API. Use an account created in
PostgreSQL to sign in. The application preserves a successful login even when
workspace loading fails: it shows retry/logout controls and a management log
link. Workspace loads actual database records with role-based privacy. On a new
installation, management first saves settings and selects a planning period.
Until selection, the next calendar month is shown as a closed, unsaved preview;
no settings, requests, employees, or schedules are seeded or substituted.

Management rules are persisted with **Uložit nastavení** and restored from
PostgreSQL after reopening the application. Unsaved form edits are identified.
Generation defaults to automatic server CPU/RAM sizing, with an optional manual
process cap. Workers follow remaining work and result reservations; idle workers
wait without searching, and unfinished work can move between them. The selection,
mode and active limit are stored when a run starts. These changes have not been
retested because testing is paused by user instruction.

Standalone demo mode remains available for host UI development by explicitly
setting `VITE_DATA_SOURCE=demo`. Its sample accounts use `demo123`, changes reset
on reload, and generation is a visual simulation. Compose selects API mode.

The backend exposes the routes in the [API contract](frontend/API.md), including login, rotating access/refresh tokens, current-account lookup, and logout. Business endpoints validate inputs and enforce access boundaries before calling database-backed services. See [business services](backend/services/SERVICE_DESCRIPTION.md) for rule policies, transactions, and process ownership.

Compose selects `VITE_DATA_SOURCE=api`, `VITE_API_BASE_URL=/api` and the Vite proxy target `http://backend:8000`; host development keeps `http://127.0.0.1:8000`. Polling is enabled in Compose for Windows bind mounts, following [Vite's file-watching configuration](https://vite.dev/config/server-options#server-watch). The HTTP adapter sends session cookies and CSRF headers and restores authentication after reload. Access tokens last 5 minutes by default; refresh tokens rotate without extending the original 7-day login deadline. A protected request that receives 401 is refreshed and retried once. API mode uses these database-backed services. Vite environment variables are public browser configuration; never put database credentials in them. Local Compose explicitly permits loopback HTTP cookies; HTTPS deployment must set `SESSION_COOKIE_SECURE=true` and the real `APP_ALLOWED_ORIGINS`.

Compose also enables `DEV_ACCOUNT_PICKER` for testing. It stores verified readable
password copies in a separate `dev_login_credentials` table and offers them in the
login picker without a session. Normal authentication still checks the hash in
`users`. The panel is optional for HTTPS staging; disable the flag and purge the
separate table when testing ends. Setup and removal commands are in
[frontend/FRONTEND_SETUP.md](frontend/FRONTEND_SETUP.md#api-mode-default).

See [frontend setup](frontend/FRONTEND_SETUP.md) for demo accounts, source layout, and API mode configuration.

## Run without application containers

For host-based frontend development, use Node.js 22.12 or newer and npm. Dependencies and their resolved versions are recorded in `frontend/package.json` and `frontend/package-lock.json`.

From the project root, in a separate terminal:

```powershell
cd frontend
npm ci
npm run dev
```

For the backend, use Python 3.12:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\fastapi.exe dev main.py
```

If the Python launcher cannot find Python 3.12, use the actual interpreter path to create the environment. Host-based backend startup requires the `DB_*` environment variables and a reachable PostgreSQL server; the current Compose configuration does not expose PostgreSQL to the host. HTTP-only host development also needs `SESSION_COOKIE_SECURE=false` and loopback allowed origins; the application defaults to secure HTTPS cookies.

Stop the corresponding application container before starting a host process on the same port. Install dependencies during initial setup and after dependency changes. Stop host development servers with `Ctrl+C`.

## Live logs

Open `http://localhost:5173/logs` or `http://localhost:8000/logs`. The standalone
page signs in through the real authentication API, independently of unfinished
workspace services. Only management can read `/api/logs`; staff receive 403.
The viewer polls once per second, automatically refreshes authentication and
shows the latest 200 records from backend/worker logs and rotations. Pause and
automatic scrolling are available. Reads are bounded to 64 recent regular files,
32 KiB per file and 262,144 characters of record text per response. No arbitrary file paths
are accepted. The page inserts records as plain text, never HTML.

Run `node --test backend/tests/logs_client.test.mjs` from the root to check the
standalone viewer's authentication, polling, revocation and text rendering.
The full backend suite also checks log access, rotation and read bounds.

## Code checks

**Current instruction:** tests are paused until the user explicitly authorizes
them again. The commands below are reference instructions. The last complete
backend run passed 110 tests and the frontend run passed 24, before subsequent
code changes. These historical results do not verify the latest working tree;
see [development issues](DEVELOPMENT_ISSUES.md) for individual verification states.

From the root with backend dependencies installed:

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

From `frontend`, run `npm test`, `npm run test:ui`, `npm run lint`, and `npm run build`.
The UI tests reuse Vite and Node's test runner without a new dependency. Backend
checks cover HTTP roles, CSRF, tokens, schemas, configuration and isolated database
constraints. Solver acceptance tests enumerate actual solutions. PostgreSQL
integration tests exercise real spawned workers, complete enumeration, LIMIT,
TIMEOUT, pause/resume/stop, process failure, launch failure, HTTP CRUD and atomic
exchanges. A coordinator thread writes results; CPU search runs in separate
spawned processes with distinct PIDs and disjoint search partitions.

PostgreSQL acceptance tests are opt-in via `TEST_DATABASE_URL` pointing to
a disposable test database. Each uses its own temporary schema. Without this
explicit configuration they are skipped. They have been run successfully against
a separate disposable PostgreSQL 17 database in Docker. Do not use the application
database as a test database. Execution on the school PC remains a separate check.

The checked-in `backend/schema.sql` creates a fresh PostgreSQL schema in a
transaction. Regenerate it with `python init_db.py --sql` inside the configured
backend environment; export does not connect to a database. Existing installations
use `init_db.py` and `migrate_db.py`, not the fresh-schema SQL script.

## VPS deployment

The current Dockerfiles and Compose configuration are for development: Vite runs with `npm run dev`, Uvicorn uses `--reload`, and source directories are bind-mounted. Production deployment still requires a frontend build served by a web server such as Nginx, backend execution without reload, and public routing with HTTPS. Keep PostgreSQL on the internal network and configure database backups for the VPS.
