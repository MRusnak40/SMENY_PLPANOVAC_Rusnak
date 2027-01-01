# Development issues and corrections

This document records issues encountered or identified during development on
2027-01-01. It separates incomplete features, code defects, test fixture problems
and tooling failures. Intended negative test cases are not application bugs.

## Verification boundary

Before testing was paused, one complete backend run passed **110 tests** against
a separate disposable PostgreSQL 17 database in Docker. A separate frontend run
passed **24 tests**. Earlier runs passed 13 solver tests and then 98 backend tests.
These are historical results for those code versions, not a claim that later
changes have passed.

The user subsequently requested no further test creation or execution until
authorized. Later boundary-rule, publication, logging and documentation edits
have therefore **not been retested**. Existing test files are retained. The final
interactive browser walkthrough and execution on a school PC are also unverified.

## Application defects and implementation gaps

| ID | Area | Symptom or review finding | Cause and correction | Verification |
| --- | --- | --- | --- | --- |
| APP-01 | Workspace | Workspace loading could not complete; the initial employee block also contained undefined names. | Missing imports included qualification models, response schemas and `defaultdict`; `employees`, `employee_rows` and `empolyee_rows` were inconsistent. Replaced the partial block with real database projections. | PostgreSQL employee/workspace roundtrip passed. A later full HTTP scenario has not run. |
| APP-02 | Employee fields | `profesion` and `profesion_type` did not match the response schema. | Corrected the names to `profession` and `profession_type`; employee output now uses validated DTOs. | Roundtrip passed before the pause. |
| APP-03 | Business services | Most methods raised `NotImplementedError`, producing HTTP 501. | Implemented workspace, employees, settings, requests, planning, schedules, shifts, exchanges and generation. These were implementation gaps, not completed features. | The 110-test run covered the first implementation; later edits are unverified. |
| APP-04 | Shared rules | No common implementation enforced the same rules during search, publication, manual edits and exchanges. | Added `Rules` and shared database-backed validation for staffing, qualifications, availability, limits, rest and cooperation. | Solver and real exchange cases passed; later boundary extensions have not run. |
| APP-05 | Multiprocessing | A `processes` input existed without calculation processes. `ThreadPoolExecutor` was used only in an exchange test. | Added spawned OS processes, startup synchronization, disjoint prefix partitions, bounded result queues and an independent persistence coordinator. | Distinct worker PIDs, 27 expected schedules, LIMIT, TIMEOUT and pause/resume/stop were verified. |
| APP-06 | Job ownership | A gap between committing a job and registering its runtime could let another start classify it as orphaned. | Reserve ownership before releasing the transaction lock; launch the coordinator after commit. | Included in the successful 110-test version; the exact race was not separately reproduced. |
| APP-07 | Launch failure | A failed coordinator launch could leave a reserved runtime with an unstarted thread; shutdown could then try to join it. | Roll back failed transactions, discard reserved controls and mark an already-persisted job failed. | The injected thread-launch-failure case passed. |
| APP-08 | Pause/startup | A late worker-ready message could overwrite a paused worker state with `running`. | Resolve readiness status from the current stored job state. | Pause/resume passed; this precise ordering was not separately reproduced. |
| APP-09 | Worker transport | Queue flushing could block after cancellation or parent loss. | Cancellation-aware writes, cancellation-safe transport cleanup, queue draining and termination of unresponsive owned children. | Normal stop and actual worker-termination cases passed. Abrupt OS-level parent loss remains unverified. |
| APP-10 | Interrupted jobs | Persisted jobs could outlive their owning API process and still appear active. | Startup/start/control recovery marks lost jobs failed; it never claims to restore a lost generator stack. | Implemented; a dedicated restart/crash-recovery run remains pending. |
| APP-11 | Staff cutoff | Checking only new dates could let staff move an old closed request into an open period. | Validate the original request's ownership and period before merging, then validate the merged request. | Original cutoff checks passed; the specific date-moving case has not run separately. |
| APP-12 | Symmetric blocks | Mirrored legacy DTO links could keep a reverse block active after temporary suspension. | Preserve stored ownership in projections; enforce symmetry and bounded suspensions in the shared rule engine. | The symmetric suspension solver case passed in the 110-test run. |
| APP-13 | Overlapping rules | Conflicting limit rows could produce insertion-order-dependent behavior. | Reject conflicting overlaps; combine global rules sharing an interval. Different bounded intervals within one scope may not overlap. Cooperation validation preserves ANY-of alternatives. | Implemented; comprehensive overlap cases remain unverified. |
| APP-14 | Disabled numeric limits | Consecutive limits were initially treated like inherited flags, so a scope-only global rule did not disable all numeric limits. | Moved consecutive-day/night limits into the nullable numeric group; explicit employee zero/False values are preserved. | Corrected after the last complete run; not retested. |
| APP-15 | Period boundaries | Only in-period shifts were considered, missing neighboring published shifts for rest and calendar-week totals. | Include bounded neighboring history in the frozen snapshot and shared timeline/week checks. Unrelated historical sequences do not invalidate a new period. | Implemented after tests were paused; not executed or retested. |
| APP-16 | Cross-period exchange | Simulating only each period's candidate could leave the other changed shift unchanged in its validation context. | Simulate both changes in neighboring-period context and affected schedules. | Implemented after tests were paused; not executed or retested. |
| APP-17 | Overlapping publication | Separate month keys could allow custom periods to publish overlapping dates. | Publication rejects overlap with another independently published period. Same-period publication replacement remains supported. | Implemented after tests were paused; not executed or retested. |
| APP-18 | Lifecycle logging | Pause/resume transitions were not explicitly included in every worker/task log path. | Added manager action logs and worker checkpoint pause/resume logs without credentials or raw bodies. | Added after tests were paused; the new persistent records are unverified. |
| APP-19 | Selected period | Starting generation for an existing but unselected period could leave workspace pointing at the old selected period. | Generation explicitly selects the requested existing period before launching. Used ranges and stored cutoffs remain protected. | Corrected after tests were paused; not executed or retested. |
| APP-20 | Request service boundary | The HTTP router rejected a foreign staff owner ID, but the service itself normalized it to the caller instead of rejecting explicit misuse. | The service now rejects an explicitly different employee ID before assigning the current staff owner. | Corrected after tests were paused; not executed or retested. |
| APP-21 | Restored generation options | Reopening Generation always selected four processes, LIMIT mode, three solutions and ten seconds instead of the manager's last persisted run. | Initialize mode, process count and active limit from the saved job. Expose its stored timeout as an optional API field; no database migration is needed. | Corrected during the testing pause; not executed or retested. |
| APP-22 | Saved settings form | Saving refreshed workspace data, but the mounted form retained its previous values instead of using the canonical saved response. The form did not identify unsaved edits. | Return the refreshed workspace from the existing action helper, adopt saved settings after success, preserve newer in-flight edits, and show an unsaved-changes notice. | Corrected during the testing pause; not executed or retested. |
| APP-23 | Fixed process defaults | Restoring a previous count did not size a new pool for CPU, container quotas or available memory. | Added affinity/quota/RAM-aware automatic sizing, headroom, a worker-memory estimate and an optional manual cap. The decision is saved in execution metadata. | Implemented during the testing pause; no functional run or benchmark. This is a conservative heuristic, not a proven optimum. |
| APP-24 | Uneven fixed partitions | A process could finish while another retained a larger subtree, without transferring work. | Added bounded DFS batches and transferable, disjoint combination-rank ranges. Idle workers receive split remaining ranges without losing progress. | Implemented during the testing pause; completeness, uniqueness and failure behavior need later verification. |
| APP-25 | LIMIT surplus work | Workers could keep looking beyond the remaining requested results. | Each batch returns at most one result. Reservations follow the remaining target for all supported pool sizes and targets. Surplus work yields to the queue. Exhausted/stalled branches recruit bounded helpers; progress reduces the extra budget. Commits enforce the global limit. | Implemented during the testing pause; no functional run. Eventual branch success cannot be predicted in advance. |
| APP-26 | Search/persistence overhead | Rule values were recomputed, full result signatures stayed in memory, and each persisted shift required a separate flush. | Added bounded snapshot-local caches, direct combination unranking, compact duplicate digests and batched inserts. | Implemented during the testing pause; no measured performance claim. |
| APP-27 | Process-selector labels | The first selector draft placed both a select and numeric input inside one Field label. | Put manual capacity in its own labeled Field and use the existing hint component. | Static source review only; no browser or UI test was run. |
| DOC-01 | Stale descriptions | Comments and Markdown still described implemented services as unfinished exercises. Some early generated field comments had the wrong context. | Updated descriptions, student comments and status notes, separating implementation from verification. | Documentation review only. |
| DOC-02 | Multiple entry points | Nested `README.md` files conflicted with the requested single entry point. | Keep root `README.md`; rename other documents to `FRONTEND_SETUP.md` and `SERVICE_DESCRIPTION.md` and update links. | File/reference review only. |
| DOC-03 | Incomplete and misleading teaching comments | Business-service blocks and continuation lines lacked explanations. Some comments described `set.add()` as a database write, text `join()` as a SQL join, and snapshot data as database query results. | Corrected those contexts, expanded parameter meanings and sources, and annotated missing statements and continuation lines across all 48 Python source files. Explanatory comments and docstrings now use lowercase Czech without diacritics; Method/Class headings retain their existing form. Existing frontend, script, configuration and SQL comments use the same style. | Static syntax and executable-structure comparison only; no application execution, test creation, test run or benchmark. The generated SQL header was translated as comment text. |

## Test development problems before the pause

| ID | Actual failure | Cause | Correction and evidence |
| --- | --- | --- | --- |
| TEST-01 | Two API tests expected HTTP 501 after service implementation; their limited SQLite schema produced HTTP 503. | The cases implicitly depended on unfinished services; their fixture intentionally lacked business tables. | The exception-mapping case now deliberately injects `NotImplementedError`; valid employee input checks service delegation and HTTP 201. Real service behavior is checked separately on PostgreSQL. The next complete run passed. |
| TEST-02 | New CRUD/generation cases failed with duplicate `users_pkey` or `schedules_pkey` IDs. | Explicit fixture IDs do not advance PostgreSQL sequences. | Advanced only sequences in each disposable fixture schema. Application IDs still use normal database allocation, not unsafe `MAX(id)+1`. The next five integration cases passed. |
| TEST-03 | Targeted discovery ran ten cases instead of five. | Importing `ServiceTransactionTests` into the new module exposed that class to discovery again. | Import the module and reuse setup helpers through its namespace. Discovery then ran the intended five cases. |

## Tooling and environment issues

| ID | Symptom | Resolution | Scope |
| --- | --- | --- | --- |
| ENV-01 | Git rejected repository ownership under the sandbox account. | Use per-command `safe.directory`; no global Git change. | Repository inspection only. |
| ENV-02 | Docker config/engine access was denied by the restricted environment. | Retry authorized Docker operations with the available escalation mechanism. Use a separate disposable test database. | Did not establish an application or PostgreSQL outage. |
| ENV-03 | The WindowsApps `python` alias could not launch; `py` found no registered interpreter. | Use the known Python 3.12 executable and project virtual environment directly. | No application interpreter installation changed. |
| ENV-04 | PDF text output raised `UnicodeEncodeError` for an arrow and rendered Czech text incorrectly. | Configure UTF-8 output. | Console output only; original PDFs were unchanged. |
| ENV-05 | PDF inspection warned that `fitz` was deprecated. | Use the installed `pymupdf` import. | Tooling warning only. |
| ENV-06 | A diff with CRLF handling disabled reported line-ending false positives as whitespace errors. | Use per-command CR-at-end-of-line handling. Pre-existing workspace whitespace was superseded by the completed implementation. | No global line-ending configuration change. |
| ENV-07 | Patches expecting adjacent code lines were rejected after teaching comments appeared between them. | Re-read current files and use smaller patches. | Rejected patches did not partly apply; intended changes were written afterward. |
| ENV-08 | The temporary comment helper stopped with `KeyError: 'mode'` while expanding test-method parameter descriptions. | Added the missing test-parameter mappings and resumed the idempotent annotation pass. Removed the temporary helper files after static verification. | Documentation tooling only; no test method or application code was executed. |
| ENV-09 | A targeted `rg` read treated `frontend/*.js` as an invalid Windows path. An earlier combined inventory also exceeded the output limit. | Used explicit file paths and bounded inventories for subsequent reads. | Read-only tooling failures; no application failure or data change. |
| ENV-10 | The whitespace check found nine indented empty lines introduced while translating multiline docstrings. | Removed the blank-line indentation and repeated the static diff check. | Comment-editing output only; no runtime behavior change. |

## Implementation decisions not fully specified by the PDFs

These are explicit policies, not quotations from the assignment:

- `pending`, `recorded` and `approved` participate in planning; `draft` and
  `rejected` do not. Recorded and approved remain distinct states.
- Existing period cutoff dates remain stored. A changed offset affects new
  periods and changed, unused ranges.
- A saved cutoff closes at the start of its Prague calendar date.
- Specific non-recurring availability overrides standing repeated restrictions
  for its dates. Preferences affect ordering without removing valid solutions.

They can be changed deliberately if the teacher or project owner requires
different semantics. They are also described in the service document.

## Remaining verification and limits

The scheduler implementation review parsed and compiled its six changed backend
files. The later teaching-comment pass parsed and compiled all 48 Python source
files and compared their executable syntax trees with the pre-comment-edit
versions, excluding docstrings and the translated generated SQL comment header.
It also checked comment placement/style and whitespace. No application or test
code was imported or executed. These checks do not verify enumeration, IPC,
resource detection, UI behavior, or runtime performance. No functional tests or
benchmarks were executed after the testing pause.

- Do not write or run further tests without a new user instruction.
- Changes after the recorded 110-test backend result are unverified.
- School-PC execution without an IDE has not been demonstrated.
- A complete interactive browser walkthrough has not been completed.
- Exhaustive search grows exponentially; large real-world performance is unmeasured.
- The new scheduler replaces the scheduler used by the earlier recorded tests.
  Those results do not validate its task transfer, tail behavior, resource
  detection or memory estimate. No new tests were created or run.
- Parked processes release CPU time while retaining caches. An indivisible task
  cannot use extra cores until useful work can be split.
- One Uvicorn API worker owns calculation processes. Multiple API workers require
  shared ownership beyond the current Compose configuration.
- Final submission documentation, authorship, licensing and school-specific
  acceptance need separate completion/review. Implemented services alone do not
  prove every submission requirement has been met.
