# Frontend API contract

This contract is used by `src/services/api.js`. Its routes, schemas, authentication and authorization boundary are implemented in `backend/routers/`. Business operations delegate to implemented database-backed services in `backend/services/`. Generation uses real spawned processes. All JSON field names below use camelCase.

## Current implementation

GET `/auth/accounts` returns `{ enabled, accounts }` for the optional test picker.
It is disabled by default. `DEV_ACCOUNT_PICKER=true` enables metadata and readable
test-password copies for trusted Origin/Referer requests, including HTTPS staging.
POST `/auth/accounts/password` verifies `{ email, password }` against the normal
hash, saves a copy in `dev_login_credentials`, and returns 204 without creating a
login session. Ordinary successful login also saves a copy while the flag is on.
Wrong passwords are never saved. These operations share the login rate limiter.
Copies from an earlier password hash are not offered after the real password changes.
Authentication always uses `users.password_hash`; test copies are not credentials
for any separate authentication mechanism. All responses have `Cache-Control: no-store`.
Run `init_db.py` with the flag enabled to create the separate optional table.
Disable the flag and run `python dev_login.py --purge` to remove its copies.

Authentication and business routes are implemented with validated inputs, access
guards, typed responses and actual database operations. Login is handled separately:
the signed-in state survives workspace failures and offers retry and logout.
No fixture workspace is substituted. Missing initial settings remain null;
the UI offers a settings form and a closed, unsaved next-month planning preview.

Access and refresh tokens are random opaque values, not JWTs. Only their SHA-256
digests are stored in `auth_sessions` and `refresh_tokens`. Access tokens expire
after 300 seconds by default (`ACCESS_TOKEN_TTL_SECONDS`). Refresh tokens share
an absolute 604800-second/7-day login lifetime (`REFRESH_TOKEN_TTL_SECONDS`):
refreshing never extends that deadline. Login creates a new token family.

POST `/auth/refresh` atomically consumes the current refresh token and issues a
new access/refresh/CSRF pair, invalidating the previous access token. Spent refresh
records remain until absolute expiry so replay with the corresponding CSRF token
revokes the entire family, including its latest access token. Other devices'
families remain valid. User-row locking and a conditional update serialize token
rotation; a partial unique index allows one unspent refresh token per family.
Logout revokes the family, including when its access token has expired. Changes
to password, email, role or activation revoke all account tokens in the same ORM
transaction; bulk/raw updates must call `security.revoke_user_sessions` too.

Both authentication cookies use HttpOnly, SameSite=Strict and no Domain. Access
uses Path=/; refresh uses Path=/api/auth and is not sent to business endpoints.
HTTPS configuration additionally enables Secure and the __Host- access / __Secure-
refresh prefixes. A separate readable CSRF cookie supplies X-CSRF-Token for
state-changing requests, including refresh and logout. The server binds that
token to the login family and checks the exact Origin (or Referer if absent).
JavaScript reads only the CSRF cookie; neither authentication token is exposed
to the frontend or stored in localStorage. Switching from old session cookies
requires signing in again.

The HTTP adapter retries a protected request once after a successful refresh on
401, including `/auth/me` during startup. Login/logout/refresh never trigger this
retry. Concurrent requests share one pending refresh. Web Locks and the changed
CSRF cookie coordinate rotation across tabs; browsers without Web Locks only
coordinate within a tab, so simultaneous refresh in multiple tabs may require
signing in again under the strict replay policy. A failed refresh propagates
the error rather than repeating the business operation.

The application defaults to secure HTTPS cookies. The supplied loopback-only
Docker development stack explicitly sets SESSION_COOKIE_SECURE=false. For HTTPS,
set it to true, configure APP_ALLOWED_ORIGINS to your actual trusted origins and
configure forwarded HTTPS information only through trusted reverse proxies.
HTTP-cookie configuration rejects non-loopback allowed origins. Browser cookies
reduce theft risks but cannot guarantee protection from every compromise.

The existing initializer creates missing auth_sessions and refresh_tokens tables:

```powershell
docker compose up -d --build backend frontend
docker compose exec backend python init_db.py
```

No live database migrations or table creation were performed while implementing
the HTTP layer. The initializer creates missing tables and does not alter existing
tables. Authentication throttling is bounded and per process; a deployment with
multiple workers/instances also needs a shared/proxy login rate limit.

## Connection

API mode is the default in source code, `.env.example` and Compose. An optional `.env.local` can select an explicit mode for host development. Restart Vite after configuration changes. `VITE_API_BASE_URL=/api` uses the Vite development proxy: host development defaults to `http://127.0.0.1:8000`, and Compose sets `API_PROXY_TARGET=http://backend:8000`. Keep the `/api` prefix in FastAPI routes. In production, configure an equivalent reverse proxy or set an explicit API URL.

Requests use JSON and `credentials: include`. Successful login/refresh sets HttpOnly access and refresh cookies. The frontend does not persist passwords or authentication tokens. The server must enforce roles, ownership, cutoff dates, validation, and token expiry. Cookie authentication requires the application's trusted Origin and CSRF header. Prefer serving the frontend and API through the same origin; a separate API must remain same-site with this SameSite=Strict policy and use explicit credentialed CORS. The readable CSRF cookie must also be available on the frontend host.

Return `200` with JSON, `201` with the created entity, or `204` with no body. Errors may return `{ "detail": "A user-readable error message" }`; the frontend also handles FastAPI status codes. Network failures are shown and never replaced with demo data.

## Endpoints

Paths below are relative to `/api`.

| Method | Path                           | JSON request                                                | JSON response                            | Access                                           |
| ------ | ------------------------------ | ----------------------------------------------------------- | ---------------------------------------- | ------------------------------------------------ |
| POST   | `/auth/login`                  | `{ email, password }`                                       | User                                     | Public                                           |
| POST   | `/auth/refresh`                | None; refresh cookie and CSRF header                        | User; rotated cookies                    | Valid refresh token                              |
| GET    | `/auth/me`                     | None                                                        | User                                     | Signed in                                        |
| POST   | `/auth/logout`                 | None; CSRF header when tokens exist                         | None                                     | Idempotent; also accepts expired access           |
| GET    | `/logs`                        | Optional `limit` query, 1..500                               | Recent log records and file status       | Management                                       |
| GET    | `/workspace`                   | None                                                        | Workspace                                | Signed in, filtered by role                      |
| POST   | `/employees`                   | Employee fields plus initial `password`                     | Employee                                 | Management                                       |
| PATCH  | `/employees/{id}`              | Changed employee fields; optional new `password`            | Employee                                 | Management                                       |
| POST   | `/requests`                    | Request fields, without `id`                                | Request                                  | Own requests; management may edit staff requests |
| PATCH  | `/requests/{id}`               | Changed request fields                                      | Request                                  | Owner before cutoff, or management               |
| POST   | `/requests/{id}/decision`      | `{ status: "approved" or "rejected" }`                      | Optional                                 | Management                                       |
| POST   | `/requests/submit`             | None                                                        | Optional                                 | Staff, own drafts                                |
| PUT    | `/settings`                    | Settings                                                    | Optional                                 | Management                                       |
| PUT    | `/planning`                    | `{ month, from?, to? }`                                      | Planning                                 | Management                                       |
| POST   | `/generation`                  | `{ month, processes, mode, limit, timeout }`                | Job                                      | Management                                       |
| POST   | `/generation/control`          | `{ action: "pause" or "resume" or "stop" }`                 | Optional                                 | Management                                       |
| POST   | `/schedules/{id}/publish`      | None                                                        | Optional                                 | Management                                       |
| PATCH  | `/shifts/{id}`                 | `{ employeeIds: string[] }`                                 | Optional                                 | Management                                       |
| GET    | `/shifts/{id}/swap-candidates` | None                                                        | `{ employee: Employee, shift: Shift }[]` | Owner of offered published shift                 |
| POST   | `/swaps`                       | `{ offeredShiftId, candidates: [{ employeeId, shiftId }] }` | Optional                                 | Owner of offered shift                           |
| POST   | `/swaps/{id}/respond`          | `{ action: "accept" or "reject" or "cancel" }`              | Optional                                 | Recipient, or sender for cancel                  |

The planning endpoint `PUT /api/planning` accepts `{month, from?, to?}` and
returns the selected planning period/cutoff before calculation starts. It is
management-only. Generation also accepts from/to; supply both or neither.
Without them, the month expands to its actual dates, including leap days.
Custom periods start in the supplied month and contain at most 366 days.
Planning and schedule responses can include from/to; calendars list every month
containing their shifts. Staff changes still need service-side cutoff checks.

Settings accept `coverageProfiles` (empty or all four weekday/weekend x day/night
objects with total, doctors, nurses, qualification and qualificationCount) and
`limitRules` (week/period, optional from/to, nullable shift/hour/rest limits).
Employee inputs and private management responses additionally accept limitRules
and cooperationRules. Public employee responses expose neither. Cooperation rows
contain relationType, colleagueIds, shiftType, weekdays, enabled and optional
from/to. See `backend/planning_schemas.py` for bounds and the service description
for precedence. Explicit 0/False values must be preserved.

Shift assignments may be empty in an edit; the service decides whether current
staffing permits it. Management sees completed swaps only; finding candidates,
creating offers and responding are staff-only operations.

After mutations, the frontend reloads `/workspace`. While the generation page is open with a running job, it reloads once per second. Restart stops the current job and submits a new generation configuration; it is not an implicit change to a running job.

Generation accepts `processes: null`, or omission, for automatic server selection.
An integer 1..32 requests a manual maximum. The job's `processes` is the saved
pool cap; `activeProcesses` is the granted search count and can be smaller.
`processSelection` is null for old history without selection metadata. The frozen
snapshot records the resource decision without additional database columns.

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
  processSelection?: 'auto' | 'manual' | null
  activeProcesses?: number // Granted reservations, not hardware CPU utilization
  status: 'running' | 'paused' | 'completed' | 'stopped' | 'failed'
  found: number
  target: number | null
  timeout?: number | null // Saved TIMEOUT seconds; null in other modes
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

## Live log viewer

The unprefixed `/logs` URL serves a standalone log viewer/login shell, with no
embedded log data. Its `/api/logs` polling API is management-only and rechecks the
session on each request. Responses contain `{entries: [{file, text}], files,
truncated, unavailable}`; file values are basenames, never arbitrary paths.
The Vite development proxy forwards `/logs` and its assets to the backend.
Use the real management account even when the main frontend is in demo mode.
