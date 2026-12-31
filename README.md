# Hospital shift planning

The project contains an interactive React/Vite frontend styled with Tailwind CSS, a FastAPI HTTP API with SQLAlchemy models and server-side sessions, and PostgreSQL 17. Docker Compose runs them as three separate services. Business operations remain exercises in `backend/services/`. Project specifications and the source wireframe are in `DESCRIPTION/`.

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
  services/           Business-layer exercises; unimplemented functions return 501
  schemas.py          Validated API inputs and response DTOs
  security.py         Password hashing, session tokens, cookies, and revocation
  init_db.py          Explicit creation of missing tables
  database.py         SQLAlchemy engine, session factory, and model base
  requirements.txt    FastAPI, SQLAlchemy, and psycopg dependencies
DESCRIPTION/          Project specifications and source wireframe
```

## Run with Docker Compose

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

The backend receives `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` from Compose. `backend/database.py` configures SQLAlchemy with the psycopg driver and provides `get_db`. `backend/models.py` defines 16 tables, including `auth_sessions`. Run `docker compose exec backend python init_db.py` to create missing tables explicitly; this does not migrate existing table definitions or seed accounts. The root route does not query the database.

## Frontend and API status

The frontend starts in demo mode and does not require the backend. Select an example account on the login screen; all seeded accounts use `demo123`. The account switcher lets you compare management and staff views. Demo changes are in memory and reset on a full page reload. Generation is a visual simulation, not a scheduling algorithm.

The backend exposes the routes in the [API contract](frontend/API.md), including working session login, current-account lookup, and logout. Business endpoints validate inputs and enforce access boundaries, then call functions in `backend/services/`. Those functions deliberately return HTTP 501 until implemented. Start with [the service exercises](backend/services/README.md) and `workspace.get_workspace`, which blocks rendering in API mode while unfinished.

Compose configures the Vite proxy target as `http://backend:8000`; host development keeps `http://127.0.0.1:8000`. The HTTP adapter sends session cookies and CSRF headers and can restore authentication after reload. API mode still requires implemented services. Vite environment variables are public browser configuration; never put database credentials in them. Local Compose explicitly permits loopback HTTP cookies; HTTPS deployment must set `SESSION_COOKIE_SECURE=true` and the real `APP_ALLOWED_ORIGINS`.

See [frontend setup](frontend/README.md) for demo accounts, source layout, and API mode configuration.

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

## VPS deployment

The current Dockerfiles and Compose configuration are for development: Vite runs with `npm run dev`, Uvicorn uses `--reload`, and source directories are bind-mounted. Production deployment still requires a frontend build served by a web server such as Nginx, backend execution without reload, and public routing with HTTPS. Keep PostgreSQL on the internal network and configure database backups for the VPS.
