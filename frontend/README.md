# Shift planning frontend

React, Vite, and Tailwind CSS. The supplied SVG in `../DESCRIPTION/PLANOVANI_SMEN_KOMPLETNI_WIREFRAME.svg` defines the visual reference. Styling uses Tailwind utility classes; `src/index.css` contains only the Tailwind import and theme tokens.

## Install and run

Use Node.js 22.12 or newer. From this directory:

```powershell
npm ci
npm run dev
```

Open the address printed by Vite. `npm run build` creates `dist/`; `npm run lint` checks the source. Dependencies and their resolved versions are recorded in `package.json` and `package-lock.json`.

## Demo accounts

The default mode runs without FastAPI. Pick an account at login or use the account switcher after signing in.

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

Set `VITE_DATA_SOURCE=api` in `.env.local` and restart Vite. The default `/api` base URL uses Vite's proxy to `http://127.0.0.1:8000`. Vite environment variables are public browser configuration; never put secrets in them.

Implement the endpoints and response shapes in [API.md](API.md), or adapt `src/services/api.js` to your backend. This frontend work does not implement or modify the backend. API mode shows network errors instead of falling back to fixtures.

## Source layout

- `src/App.jsx`: login, session state, navigation, shared feedback.
- `src/components/`: reusable Tailwind controls and calendar components.
- `src/pages/`: screens and forms grouped by task.
- `src/services/api.js`: HTTP adapter and explicit demo/API mode selection.
- `src/services/demo.js`: fictional fixtures and UI-only demo interactions.
- `src/lib/dates.js`: calendar and Czech date formatting helpers.

Tailwind is integrated using its [official Vite plugin](https://tailwindcss.com/docs/installation/using-vite).
