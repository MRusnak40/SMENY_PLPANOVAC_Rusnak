# Business service exercises

Routers, request/response schemas, authentication, sessions and access guards are
implemented. Functions in this directory deliberately raise `NotImplementedError`:
the API reports HTTP 501 with the exact missing function. They do not simulate
success or return demo data.

## Suggested order

1. `workspace.get_workspace`: load real data and build `WorkspaceResponse` so the
   frontend can render after login. This is the first blocker for API mode.
2. `settings.save_settings`: save base settings, four coverage profiles and global limit rules.
3. `employees.create_employee` and `update_employee`: accounts, shared IDs,
   qualifications, nullable weekly limits and cooperation links.
4. `requests`: persistence, cutoff checks, draft submission and approval metadata.
5. `planning.select_period`: save the chosen range and cutoff; reuse validators for every schedule mutation.
6. `schedules.publish_schedule` and `shifts.update_shift`: validate then commit.
7. `shifts.find_swap_candidates` and `swaps`: validate both sides and accept once.
8. `solver.generate_schedules` and `generation`: solution search and worker control.

Each function has a typed signature and a docstring describing its responsibility.
The actor is the authenticated ORM `User`, whose role is `manager` or `staff`.

## Database and API conventions

- Use the supplied SQLAlchemy session. Do not create sessions inside services,
  except independent sessions in worker processes. Commit each mutation once
  after all checks; errors must leave no partial writes. `get_db` closes the
  session and rolls back any uncommitted transaction.
- Authentication queries already start a transaction. Use that transaction;
  do not call `db.begin()` blindly on the supplied session. For swaps/publication,
  acquire row locks before checking current state and commit related changes
  together. Do not hold database locks throughout an entire generation job.
- IDs in the database are integers; DTO IDs are strings. Employee IDs equal
  `users.id` through `employees.user_id`. API role `admin` maps to DB `manager`.
- `schemas.py` accepts camelCase JSON and provides snake_case Python attributes.
  `RequestCreate.request_type` contains the UI label. Map it to model kinds:
  `Dovolená -> vacation`, `Dostupnost -> available`, `Nedostupnost -> unavailable`,
  `Preference denní -> prefer_day`, `Preference noční -> prefer_night`,
  `Preferovaná spolupráce -> prefer_colleague`.
- PATCH handlers must merge `model_dump(exclude_unset=True)` with stored data.
  An omitted field stays unchanged; null employee limits remove an override.
  An empty/None password keeps the existing hash. New passwords must use
  `security.hash_password`, unwrapping `SecretStr.get_secret_value()` first.
- ORM changes to a user's password, email, role or activation revoke their
  access tokens and refresh history in the same transaction. If using bulk/raw SQL for those fields,
  also call `security.revoke_user_sessions(db, user_id)` before committing.
- After merging request changes, validate the full request, normalize irrelevant
  colleague/recurrence fields and preserve distinct `recorded`/`approved` states.
- Build the declared response DTOs, not raw ORM objects. Return private employee
  fields only to management. The workspace router additionally strips staff data.
- Raise a clear `fastapi.HTTPException` (400/403/404/409 as appropriate) for a
  rejected operation. Do not catch a validation failure and return success.
- Relevant employee/request/settings edits must mark running AND paused jobs
  stale; never change a job's stored input snapshot.
- `generation` modes already have inactive options normalized to None. Worker
  counters must count committed solutions. `Job.found` is their sum, not another
  stored column. `Job.target` is the LIMIT solution count or null.
- Preserve candidate order and recipient/target pairs. A completed swap's
  management DTO contains the accepted pair; staff history retains all outcomes.

## Policies to confirm later

- Which pending/recorded requests impose hard constraints during generation?
- Does editing `cutoffDays` recalculate cutoffs of already-created periods?


## Extended configuration contract

- `coverageProfiles` is empty for shared base staffing or contains all four
  weekday/weekend x day/night profiles. Resolve qualification names to FKs in
  `CoverageProfile`; qualification minima count qualified doctors.
- Global `limitRules` replace the legacy single-scope limits when nonempty.
  Week and period rules apply together. In global rules, null numeric limits
  are inactive; a scope-only global rule disables numeric limits. Nullable
  rest/no-double/no-day-after-night flags inherit the base settings.
- Employee `limitRules` override global values only where non-null, retaining
  legacy weekly overrides when no advanced rule applies. Bounded rules override
  undated rules for their interval. Reject conflicting overlapping rules rather
  than depending on insertion order. Do not lose explicit 0/False values.
- Store `cooperationRules` in `CooperationRule` + `CooperationMember`, preserving
  ANY-of required groups. Encode weekday 0..6 as `sum(1 << d for d in weekdays)`.
  Blocks are symmetric. A bounded `enabled=false` row suspends the matching
  standing relation during that range; reject self references and conflicts.
- `planning.select_period` selects one `PlanningPeriod.is_selected` row in an
  atomic transaction. Its optional from/to range contains at most 366 days and
  starts in the month key. Never change a range referenced by existing jobs or
  schedules silently. Workspace must expose this range before generation.
- Return period from/to in planning and schedule DTOs. Build solver snapshots
  as documented in `tests/test_solver_acceptance.py`: JSON period, dates,
  private employee DTOs, settings and request DTOs. The solver yields every
  (date, shift type) key, including empty shifts, using integer employee IDs.
- Call `logging_config.configure_logging()` in each worker before logging.
  Record task start/end, pause/resume, errors and process/thread identity;
  never log passwords, tokens or raw request bodies. Compose persists these
  per-process rotating logs in `backend_logs`. The application stop script stops
  all containers and their child processes; host-only worker lifecycle,
  graceful pause/resume and crash recovery remain generation-service work.

## Checks

Run `python -m unittest discover -s tests -v` from backend. HTTP tests mock
business return values only to verify routing and privacy; they do not prove
planning correctness. The 13 solver acceptance tests skip only while a service
raises `NotImplementedError`, then exercise real enumeration. After implementing
services, additionally verify real PostgreSQL transactions, concurrent swap
acceptance, LIMIT/UNLIMITED/TIMEOUT, physical parallel workers, failure recovery,
pause/resume/restart and shutdown on the school PC. Those live checks have not
been performed and are not represented as passing mock tests.

`tests/test_service_transactions.py` additionally prepares five real PostgreSQL
acceptance scenarios: staff cutoff, management correction, post-cutoff exchange,
rollback after changed availability, and simultaneous recipients. Set an explicit
`TEST_DATABASE_URL` for a disposable database to enable them after implementing
services. They create/drop only randomly named test schemas; production data is
not a test fixture. With no test URL these cases are explicitly skipped.
