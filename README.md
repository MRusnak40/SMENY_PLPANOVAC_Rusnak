# Hospital shift planning

The project currently contains a React/Vite frontend scaffold and a minimal FastAPI backend. Project specifications are in `DESCRIPTION/`.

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

The two development servers currently run independently. Frontend API integration and database setup are not implemented yet.
