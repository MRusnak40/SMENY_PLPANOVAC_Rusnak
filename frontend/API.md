# Frontend API contract

This contract is used by `src/services/api.js`. Its routes, schemas, authentication and authorization boundary are implemented in `backend/routers/`. Business operations delegate to the exercises in `backend/services/` and return HTTP 501 until the corresponding function is implemented. All JSON field names below use camelCase.

## Current implementation

Login, current-account lookup and logout are implemented. The other routes have
validated inputs, access guards and typed response contracts. Complete
`backend/services/workspace.py` first: API-mode login also loads the workspace,
so the UI cannot finish signing in while that service still returns 501.

Sessions are server-side records in `auth_sessions`; the browser receives a
random opaque token and the database stores only its digest. Login rotates the
current session; logout revokes it on the server. Sessions expire after 1800
seconds by default, without automatic extension. Changes to password, email,
role or account activation invalidate existing sessions on their next use.

Authentication cookies use HttpOnly, SameSite=Strict, Path=/ and no Domain. HTTPS
configuration additionally enables Secure and the __Host- prefix. A separate
readable CSRF cookie supplies X-CSRF-Token for state-changing requests; the
server binds that token to the authenticated session and also checks the exact
Origin (or Referer when Origin is absent). The HTTP adapter sends the header.

The application defaults to secure HTTPS cookies. The supplied loopback-only
Docker development stack explicitly sets SESSION_COOKIE_SECURE=false. For HTTPS,
set it to true, configure APP_ALLOWED_ORIGINS to your actual trusted origins and
configure forwarded HTTPS information only through trusted reverse proxies.
HTTP-cookie configuration rejects non-loopback allowed origins. Browser cookies
reduce theft risks but cannot guarantee protection from every compromise.

The new auth_sessions table is created by the existing initializer:

```powershell
docker compose up -d --build backend
docker compose exec backend python init_db.py
```

No live database migrations or table creation were performed while implementing
the HTTP layer. The initializer creates missing tables and does not alter existing
tables. Authentication throttling is bounded and per process; a deployment with
multiple workers/instances also needs a shared/proxy login rate limit.

## Connection

Copy `.env.example` to `.env.local`, set `VITE_DATA_SOURCE=api`, and restart Vite after implementing the workspace service. `VITE_API_BASE_URL=/api` uses the Vite development proxy: host development defaults to `http://127.0.0.1:8000`, and Compose sets `API_PROXY_TARGET=http://backend:8000`. Keep the `/api` prefix in FastAPI routes. In production, configure an equivalent reverse proxy or set an explicit API URL.

Requests use JSON and `credentials: include`. A successful login should set an HttpOnly session cookie; the frontend does not persist passwords or tokens. The server must enforce roles, ownership, cutoff dates, validation, and session expiry. For cookie authentication, protect state changes against CSRF (for example, enforce the application's allowed Origin and a suitable SameSite cookie policy). If using a separate API origin, configure explicit allowed frontend origins and credentialed CORS.

Return `200` with JSON, `201` with the created entity, or `204` with no body. Errors may return `{ "detail": "A user-readable error message" }`; the frontend also handles FastAPI status codes. Network failures are shown and never replaced with demo data.

## Endpoints

Paths below are relative to `/api`.

| Method | Path                           | JSON request                                                | JSON response                            | Access                                           |
| ------ | ------------------------------ | ----------------------------------------------------------- | ---------------------------------------- | ------------------------------------------------ |
| POST   | `/auth/login`                  | `{ email, password }`                                       | User                                     | Public                                           |
| GET    | `/auth/me`                     | None                                                        | User                                     | Signed in                                        |
| POST   | `/auth/logout`                 | None                                                        | None                                     | Signed in                                        |
| GET    | `/workspace`                   | None                                                        | Workspace                                | Signed in, filtered by role                      |
| POST   | `/employees`                   | Employee fields plus initial `password`                     | Employee                                 | Management                                       |
| PATCH  | `/employees/{id}`              | Changed employee fields; optional new `password`            | Employee                                 | Management                                       |
| POST   | `/requests`                    | Request fields, without `id`                                | Request                                  | Own requests; management may edit staff requests |
| PATCH  | `/requests/{id}`               | Changed request fields                                      | Request                                  | Owner before cutoff, or management               |
| POST   | `/requests/{id}/decision`      | `{ status: "approved" or "rejected" }`                      | Optional                                 | Management                                       |
| POST   | `/requests/submit`             | None                                                        | Optional                                 | Staff, own drafts                                |
| PUT    | `/settings`                    | Settings                                                    | Optional                                 | Management                                       |
| POST   | `/generation`                  | `{ month, processes, mode, limit, timeout }`                | Job                                      | Management                                       |
| POST   | `/generation/control`          | `{ action: "pause" or "resume" or "stop" }`                 | Optional                                 | Management                                       |
| POST   | `/schedules/{id}/publish`      | None                                                        | Optional                                 | Management                                       |
| PATCH  | `/shifts/{id}`                 | `{ employeeIds: string[] }`                                 | Optional                                 | Management                                       |
| GET    | `/shifts/{id}/swap-candidates` | None                                                        | `{ employee: Employee, shift: Shift }[]` | Owner of offered published shift                 |
| POST   | `/swaps`                       | `{ offeredShiftId, candidates: [{ employeeId, shiftId }] }` | Optional                                 | Owner of offered shift                           |
| POST   | `/swaps/{id}/respond`          | `{ action: "accept" or "reject" or "cancel" }`              | Optional                                 | Recipient, or sender for cancel                  |

After mutations, the frontend reloads `/workspace`. While the generation page is open with a running job, it reloads once per second. Restart stops the current job and submits a new generation configuration; it is not an implicit change to a running job.

## Response shapes

The following TypeScript-style notation describes JSON; the implementation remains JavaScript.

```ts
type User = {
  id: string
  name: string
  email: string
  role: 'admin' | 'staff'
  profession: string
  professionType?: 'doctor' | 'nurse'
  qualifications?: string[]
}

type Employee = User & {
  active: boolean
  qualifications: string[]
  // Management only; omit these from staff workspace responses:
  blockedIds?: string[]
  requiredIds?: string[]
  minShifts?: number | null
  maxShifts?: number | null
  maxHours?: number | null
}

type Shift = {
  id: string
  date: string // YYYY-MM-DD, start date; night shift ends the next day
  type: 'day' | 'night'
  employeeIds: string[]
}

type Schedule = {
  id: string
  month: string // YYYY-MM
  name: string
  status: 'draft' | 'published'
  shifts: Shift[]
}

type Request = {
  id: string
  employeeId: string
  type:
    | 'Dovolená'
    | 'Dostupnost'
    | 'Nedostupnost'
    | 'Preference denní'
    | 'Preference noční'
    | 'Preferovaná spolupráce'
  from: string // YYYY-MM-DD, inclusive
  to: string // YYYY-MM-DD, inclusive
  shiftType: 'day' | 'night' | 'both'
  status: 'draft' | 'pending' | 'recorded' | 'approved' | 'rejected'
  colleagueId?: string
  recurring?: boolean
  recurringDays?: number[] // Monday = 0, Sunday = 6
}

type Swap = {
  id: string
  senderId: string
  recipientIds: string[]
  offeredShiftId: string
  targetShiftIds: string[] // Same order as recipientIds
  declinedIds?: string[] // Recipients who already declined
  status: 'pending' | 'accepted' | 'rejected' | 'cancelled'
}

type Job = {
  id: string
  month: string
  mode: 'UNLIMITED' | 'LIMIT' | 'TIMEOUT'
  processes: number
  status: 'running' | 'paused' | 'completed' | 'stopped' | 'failed'
  found: number
  target: number | null
  stale: boolean // Inputs changed after this job's configuration snapshot
  reason?: string // Distinguish timeout, exhaustion, failure, and manual stop
  workers: { id: string | number; status: string; found: number }[]
}

type Workspace = {
  employees: Employee[]
  schedules: Schedule[]
  requests: Request[]
  swaps: Swap[]
  settings: Settings | null
  job: Job | null
  planning: { month: string; cutoff: string; closed: boolean }
  referenceDate?: string // YYYY-MM-DD; fixed only for demo fixtures
}
```

`Settings` uses the fields edited by `src/pages/Settings.jsx`: `dayTotal`, `nightTotal`, `dayDoctors`, `nightDoctors`, `dayNurses`, `nightNurses`, `cutoffDays`, `coverage` (`weekdays` or `weekends`), `limitScope` (`week` or `period`), `minDay`, `maxDay`, `minNight`, `maxNight`, `minTotal`, `maxTotal`, `maxHours`, `maxConsecutiveDays`, `maxConsecutiveNights`, `restEnabled`, `restHours`, `noDouble`, `noDayAfterNight`, `qualification`, `qualificationDay`, `qualificationNight`. Counts and limits are numbers; toggles are booleans. This is the current frontend form model, not the complete final database design. Expand it when implementing separate weekday/weekend and weekly/period rule sets.

Return only published schedules to staff. Employee entries visible to staff contain public colleague identity/profession/qualifications, not login details or internal limits. Return only the signed-in employee's own requests and relevant swap requests. Management sees all requests, draft schedules, internal settings, and completed swaps. Never rely on hidden frontend controls to enforce these restrictions.

Accepting a swap must revalidate current rules and commit the assignment change and request status in one database transaction. Concurrent acceptance of the same request must not succeed twice. Keep declined recipients aligned with their original target shifts. Publication and manual shift changes require server validation too.

## Demo boundary

`src/services/demo.js` contains fictional fixtures and in-memory UI interactions. It does not authenticate real users, validate complete schedules, enforce all constraints, run parallel processes, or persist records. Generation completes with illustrative fixtures, including in UNLIMITED mode. Worker counters in demo mode are illustrative; in API mode they come from the server. PDF export uses the browser print dialog and does not call an export endpoint.
