# Business service exercises

Routers, request/response schemas, authentication, sessions and access guards are
implemented. Functions in this directory deliberately raise `NotImplementedError`:
the API reports HTTP 501 with the exact missing function. They do not simulate
success or return demo data.

## Suggested order

1. `workspace.get_workspace`: load real data and build `WorkspaceResponse` so the
   frontend can render after login. This is the first blocker for API mode.
2. `settings.save_settings`: save the singleton settings and qualification FK.
3. `employees.create_employee` and `update_employee`: accounts, shared IDs,
   qualifications, nullable weekly limits and cooperation links.
4. `requests`: persistence, cutoff checks, draft submission and approval metadata.
5. `planning`: one common set of rule checks used by every schedule mutation.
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
  sessions in the same transaction. If using bulk/raw SQL for those fields,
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
- The current form has one coverage profile and one limit scope. Separate
  weekday/weekend and week/period profiles require a future UI/API expansion.
