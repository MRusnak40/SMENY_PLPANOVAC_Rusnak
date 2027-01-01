# Business services

The HTTP routers call actual database-backed operations. `data.py` holds shared
projections and transaction guards; `rules.py` is the pure rule engine used by
search, manual edits, publication, and exchanges. Services use the supplied
SQLAlchemy session and commit related changes together. PostgreSQL advisory
transaction locks serialize business mutations before validation; exchange state
and assignment changes are checked again while locked.

## Generation and process ownership

`generation.py` stores a frozen JSON input and worker-capacity records. Omitted
or null `processes` selects automatic sizing. `resources.py` reads usable CPU
affinity, hierarchical Linux cgroup quotas and available physical/container RAM.
It leaves CPU headroom on larger machines and applies a conservative worker-memory
estimate and reserve. The result is capped at 32 processes. A manual integer is
an explicit maximum instead. Insufficient known memory rejects startup; a manual
cap exceeding the estimated memory budget is rejected rather than silently
changed. Execution metadata records this choice without a
schema migration. This heuristic is not a measured universally optimal setting.

`processes.py` uses the standard library multiprocessing spawn context. Search
uses real OS processes. Workers are started only when useful queued work can
consume more capacity; parked workers block on queues instead of searching.
They retain their rule caches until shutdown, so parking releases CPU time
rather than promising to release all RAM. Each snapshot-local cache is bounded.
No database connection crosses process boundaries.

The coordinator owns disjoint search frames. A frame stores a validated prefix
and a remaining combination-rank interval. Direct combination unranking avoids
replaying earlier ranks. Bounded chunks return both progress and unfinished
frames. Wide ranges can split between idle workers; deep work can yield back to
the queue. This replaces fixed worker partitions and does not pickle generators.
The standalone `solver.generate_schedules` interface remains available.

In LIMIT mode, each task lease can return at most one candidate. Normal active
reservations are bounded by the remaining result count for all targets and pool
sizes. Excess reservations cooperatively yield without losing unfinished work.
An exhausted branch can increase a bounded helper allowance. A one-second
no-result interval also permits another helper and, when needed, asks a worker
to return splittable progress. A committed result resets speculative helpers.
The system cannot predict that a branch is about to find a result. Cooperative
boundaries mean a small amount of in-flight surplus work is still possible.

A single coordinator validates results and commits a complete draft plus its
worker counter atomically. Shift inserts are flushed together instead of once
per shift. A compact digest guards against duplicate results. The database job
lock enforces the global LIMIT independently of speculative searches. Bounded
queues limit transport memory. Found counts include only committed solutions.

UNLIMITED exhausts all disjoint work. LIMIT N finishes after N committed results
or complete exhaustion if fewer exist. TIMEOUT uses active elapsed time and
excludes user pauses. Only an exhausted queue with no outstanding reservations
can prove unsatisfiability; zero results at timeout cannot. An unexpected worker
exit fails the run and stops its siblings rather than reporting completeness.

Pause clears a shared event and retains local/queued progress. Resume keeps the
same snapshot. Input edits mark running AND paused jobs stale without changing
that snapshot. Restart is explicitly stop followed by a new start. Lifespan
shutdown stops and joins children. Startup recovery marks lost calculations
failed instead of pretending their process stacks were restored.

Workspace returns the saved maximum `processes`, optional `processSelection`
and live `activeProcesses` reservation count. Older jobs have unknown selection
metadata. Queued rows can represent capacity not currently doing search. Run one
Uvicorn application worker; multiple API workers need shared ownership beyond
the current Compose setup.

The new scheduler has not been run, tested or benchmarked: testing remains paused
by user request. Earlier process test results describe the previous scheduler.
Only static source/syntax review is permitted for this change.

Implementation references: [Python multiprocessing](https://docs.python.org/3.12/library/multiprocessing.html)
and [Linux cgroup v2 resource controls](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

## Request and cutoff policies

Pending, recorded, and approved requests participate in planning. Drafts and
rejected requests do not. This makes submitted unavailability binding without
requiring the optional approval workflow. `recorded` stays distinct from
`approved`. Vacation and unavailability block matching shifts; availability
restricts permitted shift types/weekdays in its range. Specific non-recurring
availability records override standing recurring restrictions for their dates.
Preferences affect search order, never the set of valid solutions.

A staff cutoff is closed from the start of its saved cutoff date in Europe/Prague.
Staff may edit only their own requests in the selected open period. Management
may correct requests after cutoff; exchanges remain available after cutoff if
all active rules pass. Changing cutoffDays preserves deadlines already stored
on existing periods. Newly created periods, and unused periods whose date range
changes, use the current setting. Used period ranges cannot silently change.

## Limits and cooperation

Coverage is exact total staffing plus profession/qualification minima. Qualified
staffing counts doctors with the named qualification. Empty profile configuration
uses shared staffing; otherwise all four weekday/weekend x day/night profiles
are stored. Shifts last 12 hours, starting at 07:00 and 19:00.

Snapshots include bounded neighboring published history for rest, consecutive
sequences and calendar-week totals across period boundaries. Cross-period
exchange validation simulates both changes in that context. Publication rejects
overlap with another independently published period.

Advanced global limit rules replace legacy numeric limits. Null global numeric
values disable that limit. Individual non-null values override global values;
null individual values inherit them. Zero and False remain explicit values.
Weekly and whole-period rules apply together. Dated rules override standing
rules in their interval. Conflicting overlapping rules are rejected on save;
different bounded limit intervals within one scope may not overlap.

Blocks are symmetric. Required groups mean ANY colleague in that group, rather
than ALL. Weekdays use Monday=0 through Sunday=6. Cooperation rows support shift
and date restrictions, including bounded suspensions. Recipient order and
recipient/target-shift pairs are preserved. Acceptance validates both changed
assignments against current data and commits once, preventing double acceptance.

## Initial state

Management saves staffing, qualification requirements, profiles and limit rules
with the existing Save settings action. They are committed to PostgreSQL and
loaded back through workspace on later visits or logins. The frontend adopts
the canonical saved values after success and identifies unsaved edits. Changes
made while a save is in flight remain editable drafts rather than being erased.

Generation restores manual/automatic selection, mode and active solution/time
limit from the last persisted job; legacy history defaults the new form to auto. These options are committed when a run starts; changing
a draft generation form alone does not start a calculation or change shared rules.
Its month/date range comes from the saved selected planning period.

Missing settings remain null. With no selected period, workspace returns a closed
next-calendar-month preview derived from the Prague server date. This is not a
persisted period or demo schedule. Management saves settings and selects dates
before creating staff requests or launching calculations.

## Checks and limits

From the project root, run:

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

Set `TEST_DATABASE_URL` to an explicitly disposable PostgreSQL database to enable
transaction and multiprocessing integration tests. Each test creates and removes
its own random schema. These tests have passed on PostgreSQL 17 in Docker,
including different worker PIDs, 27 expected schedules without loss/duplicates,
LIMIT 1 and LIMIT above the solution count, TIMEOUT, pause/resume/stop, actual
worker termination, launch failure, direct CRUD, and simultaneous exchange replies.
The HTTP tests still use service replacements where they test only routing or
privacy. They are distinct from the real service/transaction tests.

Testing is paused by explicit user instruction. The last complete backend run
passed 110 tests before later changes. A full real-HTTP scenario and the latest
boundary/publication/logging changes remain unverified. Do not write or run
further tests until authorized. [Development issues](../../DEVELOPMENT_ISSUES.md)
records failures, corrections and their individual verification states.

The search is exhaustive and its worst-case cost grows exponentially with staff
and period size. No production-scale performance claim is made. A full browser
walkthrough, final submission documentation, and running without an IDE on the
school PC remain separate verification tasks.
