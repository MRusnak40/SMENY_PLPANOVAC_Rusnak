# Hospital shift planning

The project contains an interactive React/Vite frontend styled with Tailwind CSS and a minimal FastAPI backend. Project specifications and the source wireframe are in `DESCRIPTION/`.

## Prerequisites

- Node.js 22.12 or newer and npm, compatible with the installed Vite version.
- Python 3.12, matching the existing development environment.

## Frontend

Dependencies are declared in `frontend/package.json`; `frontend/package-lock.json` records the resolved versions. Keep both files in Git.

From the project root in PowerShell:

```powershell
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite, usually `http://localhost:5173`.

The frontend starts in demo mode and does not require the backend. Select an example account on the login screen; all seeded accounts use `demo123`. The account switcher lets you compare management and staff views. Demo changes are in memory and reset on a full page reload. Generation is a visual simulation, not a scheduling algorithm.

See [frontend setup](frontend/README.md) and the [proposed backend API contract](frontend/API.md) for integration.

## Backend

`backend/requirements.txt` declares FastAPI with its standard server and CLI dependencies. The FastAPI version matches the existing local installation.

Open a second PowerShell terminal at the project root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\fastapi.exe dev main.py
```

If the Python launcher cannot find Python 3.12, replace the environment creation command with the actual interpreter path. On the current development machine:

```powershell
& "C:\Users\matya\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv
```

The backend is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

Install dependencies during initial setup and after dependency changes. On subsequent runs, use `npm run dev` in `frontend/` and `.\.venv\Scripts\fastapi.exe dev main.py` in `backend/`. Stop each development server with `Ctrl+C`.

The backend currently exposes only the starter route. The frontend HTTP adapter and development proxy are prepared, but the API contract, authentication, scheduling engine, and database still need to be implemented manually in the backend.
