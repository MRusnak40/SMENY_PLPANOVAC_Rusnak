# Shift planning frontend

React, Vite, and Tailwind CSS. The supplied SVG in `../DESCRIPTION/PLANOVANI_SMEN_KOMPLETNI_WIREFRAME.svg` defines the visual reference. Styling uses Tailwind utility classes; `src/index.css` contains only the Tailwind import and theme tokens.

## Install and run

Use Node.js 22.12 or newer. From this directory:

```powershell
npm ci
npm run dev
```

Open the address printed by Vite. `npm run build` creates `dist/`; `npm run lint` checks the source. Dependencies and their resolved versions are recorded in `package.json` and `package-lock.json`.

## API mode (default)

The Compose stack enables an optional test-account picker beside login.
Each card has a password input below its email. Enter the correct password once,
then click its name (or press Enter in that input). The server verifies and stores
a readable copy without signing in; the main form receives both credentials.
Future visits load that copy from the database, show it as plain text in the card
and fill both inputs on click. Selection never submits login. Regular successful
login also updates the test copy while the picker is enabled. The secure hash in
`users` remains the only source used for authentication.
Enter your credentials manually for the first successful login and accept the
browser's save-password prompt. Supporting browsers use the Credential Management
API to fill saved credentials on the next visit, or after selecting the matching
account. Selection never submits login. The browser may require confirmation;
unsupported browsers retain ordinary password-manager autofill and manual entry.
The app does not put passwords in localStorage or sessionStorage. Browser password
management also remains available when the test picker is removed. A failed login
never calls the browser credential store.

For HTTPS staging, explicitly enable `DEV_ACCOUNT_PICKER=true`, configure the real
HTTPS `APP_ALLOWED_ORIGINS`, and run `docker compose exec backend python init_db.py`.
Everyone who can open the test panel can read its stored test passwords.

To remove the panel and all readable database copies later, set
`DEV_ACCOUNT_PICKER=false` in the Compose environment, then run:

```powershell
docker compose up -d --no-deps --force-recreate backend
docker compose exec backend python dev_login.py --purge
```

This drops only `dev_login_credentials`; normal users, password hashes, sessions,
the login form and browser password-manager integration remain. The optional table
is excluded from the normal schema export and ER model. Existing database backups
may still contain historical test copies.

The frontend uses the real FastAPI backend by default. Sign in with an account
created in PostgreSQL, for example through `backend/create_manager.py`.
Requests use `/api`, HttpOnly authentication cookies and CSRF headers. Expired
access tokens are refreshed automatically. Compose supplies the internal proxy
target `http://backend:8000`; host development uses `http://127.0.0.1:8000`.

Authentication and workspace loading are separate: successful login remains
active if `/workspace` reports an unfinished service or temporary error. The
screen offers retry, logout and a management-only link to `/logs`. No demo
records are substituted. Implement `backend/services/workspace.py` to load data
and render the normal application, then complete the other business services.

## Optional demo accounts

For standalone host UI development, explicitly set `VITE_DATA_SOURCE=demo` in
`.env.local` and restart Vite. Compose intentionally selects API mode. In demo
mode, pick an account at login or use the account switcher after signing in.

| Role       | Account           | Password  |
| ---------- | ----------------- | --------- |
| Management | `jan@smeny.demo`  | `demo123` |
| Staff      | `anna@smeny.demo` | `demo123` |
| Staff      | `petr@smeny.demo` | `demo123` |
| Staff      | `eva@smeny.demo`  | `demo123` |

Additional seeded staff accounts are in `src/services/demo.js`. All people and shifts are fictional. Changes remain in memory until a full page reload. January 2027 contains a sample published schedule; February contains example requests and is the default generation period. The generator is a visual simulation and does not validate scheduling constraints.

Management can explore schedules, personnel, request decisions, generation controls/results, completed swaps, print/PDF export, and settings. Staff can explore their calendar, own requests, swap candidates and decisions, public colleague profiles, and their own profile. The mobile navigation, hover/focus/pressed states, loading feedback, dialogs, and reduced-motion behavior are included.

To save a PDF, open Export PDF, choose a schedule, and use the browser's print dialog with a PDF destination. The full monthly table is printed.

## Connect your backend

```powershell
Copy-Item .env.example .env.local
```

The example selects `VITE_DATA_SOURCE=api` and `VITE_API_BASE_URL=/api`. These are also the defaults when no local environment file exists. Restart Vite after changing public configuration. Vite environment variables are public browser configuration; never put secrets in them.

HTTP routes and DTOs follow [API.md](API.md). `src/services/http-api.js` maps operations to backend routes; `src/services/http.js` handles cookies, CSRF, refresh and errors. The unfinished Python business functions remain in `backend/services/` and return 501 until implemented. Docker enables polling for Windows bind mounts so Vite notices source edits.

## Source layout

- `src/App.jsx`: login, session state, navigation, shared feedback.
- `src/components/`: reusable Tailwind controls and calendar components.
- `src/pages/`: screens and forms grouped by task.
- `src/services/api.js`: real API by default, with explicit optional demo mode.
- `src/services/http-api.js`: frontend operations mapped to FastAPI routes.
- `src/services/http.js`: authenticated requests and automatic token refresh.
- `src/components/WorkspaceConnection.jsx`: signed-in loading/error state with retry and logout.
- `src/services/demo.js`: fictional fixtures and UI-only demo interactions.
- `src/lib/dates.js`: calendar and Czech date formatting helpers.

Tailwind is integrated using its [official Vite plugin](https://tailwindcss.com/docs/installation/using-vite).
