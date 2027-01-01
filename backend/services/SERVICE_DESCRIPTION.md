# Business services

The HTTP routers call actual database-backed operations. `data.py` holds shared
projections and transaction guards; `rules.py` is the pure rule engine used by
search, manual edits, publication, and exchanges. Services use the supplied
SQLAlchemy session and commit related changes together. PostgreSQL advisory
transaction locks serialize business mutations before validation; exchange state
and assignment changes are checked again while locked.

## Generation and process ownership

`generation.py` stores a JSON input snapshot and worker records. `processes.py`
uses the standard library `multiprocessing` spawn context. Each requested worker
is a separate OS process. A barrier starts workers together, and deterministic
prefix partitions keep their solution sets disjoint. Only frozen JSON-compatible
input and synchronization primitives cross process boundaries; no database
connection is shared with a child. A coordinator thread owns an independent
SQLAlchemy engine/session factory, validates received solutions and commits each
complete schedule together with its worker counter. Bounded queues apply
backpressure. Found counts include only committed solutions.

UNLIMITED exhausts the search tree. LIMIT N saves at most N distinct solutions and
also finishes if fewer exist. TIMEOUT stops on active elapsed time; paused time
is excluded. A timeout with zero results never proves unsatisfiability. Only
complete exhaustion without a result has that meaning. Worker exceptions or
unexpected exits mark the job failed and stop the other workers.

Pause clears a shared event, retaining generator stacks in the live processes.
Resume sets that event and keeps the original snapshot. Relevant employee,
request, settings, publication, and exchange changes mark active AND paused jobs
stale. Restart is explicitly stop followed by a new start/snapshot. FastAPI's
lifespan shutdown stops and joins owned children. A startup recovery marks jobs
whose owning API process was lost as failed; it never reports them as completed
or claims to restore a lost process stack. Run one Uvicorn application worker;
multiple API worker processes require a shared process owner, which is not part
of the current Compose configuration.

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

Generation restores the process count, mode and active solution/time limit from
the last persisted job. These options are committed when a run starts; changing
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
