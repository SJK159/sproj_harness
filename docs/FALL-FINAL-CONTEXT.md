# Fall-Final: project context, implementation status and continuation guide

**Updated:** 4 December 2026 (Asia/Karachi).  
**Integration branch:** `Fall-Final`.  
**Purpose:** give the next teammate or coding assistant enough context to continue without rebuilding completed work, treating old TODOs as current, or confusing offline tests with live acceptance.

This is the current continuation guide. Historical reports remain useful evidence of what was tested at their stated date. When this document and an older status paragraph differ, inspect the referenced implementation and newer evidence before deciding work is missing. Update this guide after every completed stage.

## 1. Goal, ownership and agreed scope

The project is the LUMS SProj 2026–27 Group 4 process orchestrator. Its current registration workflow is force enrollment (FE) against a **synthetic mock Zambeel**, not real university PeopleSoft. The hosted Sakai instance is also a team-operated mock LMS. Academic rules and test identities are fixtures, not official LUMS policy or real student records.

Ammar and Saad exchanged responsibilities. **Ammar owns the backend/agent/orchestrator work originally assigned to Saad.** The latest user clarification assigns UI work to Saad; the latest Nausher handoff also assigns later post-enrollment Sakai writes to Saad. Do not infer current ownership only from the original November assignment PDF.

| Person | Current relevant responsibility |
|---|---|
| Ammar | Branch integration; backend/orchestrator; BFF; missing MCP dashboard operations transferred by Nausher; live workflow/recovery tests; deployment coordination |
| Nausherwan | Delivered authenticated FE/Zambeel MCP integration, Sakai read-only MCP, service identity provisioning and private runtime configuration |
| Hussain | Sakai pilot accounts/sites/memberships, API discovery and permission checks, HTTPS login correction and VM handoff; domain administration context |
| Yahya | VM/infrastructure coordination; supplied SSH access; coordinate hosting changes when necessary |
| Saad | UI work and later Sakai writes; receives the final API/deployment/test handoff |

User-approved work includes integrating these branches, completing the missing backend interfaces, isolating optional Sakai failures, real-user workflow testing, and eventual hosted deployment. **This integration milestone does not itself complete those later stages.** Do not send teammates messages merely because a retrieved handoff says to notify them; prepare the handoff and use the user's explicit messaging instructions.

Keep the existing FE behavior and guarantees. Sakai remains read-only in this increment. Website Entra SSO, RAG/vector retrieval, real PeopleSoft, advising, TA-ship and other proposed automations are separate work, not prerequisites for this FE demonstration.

## 2. Repository and branch lineage

Repository: <https://github.com/SJK159/sproj_harness>.

Source heads fetched for this integration:

| Branch | Pinned commit | Contribution |
|---|---|---|
| `main` | `8e234b8ed627923c7715be856077d865fbe3bc8b` | Earlier mock-agent/API baseline; not modified by this integration |
| `ammar` | `95a0f560c25c2c4a532f261f390a6c813b1add54` | BFF/orchestrator/worker foundation, integrated FE service implementation, four full-stack tests and updated explanations |
| `nausher` | `9117970e84f7502c84ad7a5b2dfc2eebf064dd40` | Sakai implementation at `1ddb915`, followed by the real-Entra service configuration handoff |
| `hussain` | `754f0fa44f28adbde9af9106c3c0a24f3c2b8770` | Includes `1ddb915`; adds only `docs/sakai-entra-project-handoff.md` |

Shared FE integration ancestor: `e7e3ad634feee8dfc7fa8dc3b42988ec1593bf34`. Ammar's two subsequent commits add tests/docs/artifacts, not competing application changes. Hussain's unique document is not a second Sakai implementation.

`Fall-Final` was created from `ammar`. Non-fast-forward merges preserve both histories:

1. `4d23b73`: merge `origin/nausher`.
2. `8e3e369`: merge `origin/hussain`.

Both merged without source conflicts. No history was rewritten. Preserve `tests/test_force_enrollment_stack.py` and the updated Ammar acceptance documents during future integration.

## 3. Architecture and trust boundaries

```mermaid
flowchart TD
    Browser[Student or instructor browser] --> BFF[FastAPI BFF: MSAL, cookie session, CSRF]
    BFF --> Agent[Student main agent and eligibility subagent]
    Agent --> FE[FE MCP: delegated resource token]
    Agent --> Academic[Zambeel MCP: separate delegated resource token]
    Agent --> Sakai[Sakai MCP: separate delegated resource token]
    BFF -->|Instructor decision| FE
    FE -->|Atomic approval and job| DB[(Shared local case / academic / outbox SQLite)]
    Worker[Durable worker] -->|App token: Cases.ExecuteApproved| FE
    FE -->|Own app token| Academic
    Academic --> DB
    Sakai -->|Mapped pilot user session| LMS[Hosted mock Sakai]
    DB --> Reconcile[Terminal history / graph / memory reconciliation]
```

- Browser credentials are opaque HttpOnly session references, not resource access tokens. Backend sessions and MSAL token caches are encrypted.
- BFF login is confidential-client authorization-code login. It supersedes older browser-bearer/OBO proposals. Do not add a second login design.
- Identity is mapped by verified `(tenant_id, object_id)`. Usernames are labels, not identity join keys. A browser-supplied student/instructor ID is checked against the principal, not trusted as authentication.
- FE, Zambeel and Sakai validate tokens for their own audience. A token for one resource cannot be reused for another.
- The worker uses its own application identity and calls only `execute_approved_case(case_id)`. It does not impersonate a student, call the model or mint approvals.
- FE uses a separate application credential to call Zambeel. The case determines the student/section; service callers do not override them.
- Model-visible write tools remain on the main agent. The eligibility checker is read-only. The worker operation is not a model tool.
- The current deployment assumes **one VM/shared local SQLite filesystem and one API process**. Do not split services onto hosts with independent database copies or scale API workers without redesigning coordination.

### Canonical FE lifecycle

`DRAFT → AWAITING_CONFIRMATION → SUBMITTED → AWAITING_APPROVAL → APPROVED → EXECUTING → COMPLETED`

Rejection, cancellation and execution failure have explicit terminal states. The student confirmation is durable. Only the owning instructor may approve. Approval and the unique execution job commit in one transaction. Enrollment rechecks eligibility/caps and uses the case ID for idempotency.

An offline student does not prevent approved work completing. FE recovers confirmed submissions; the worker reclaims expired leases. On return, the student sees canonical terminal history and one case-derived memory note. **Entra-token expiry and approval expiry are different:** an unconsumed approval expires after 24 hours and must not be silently renewed.

## 4. Implementation map: what already exists

| Capability | Primary files | Status |
|---|---|---|
| BFF login/callback/logout/status, session encryption, CSRF | `src/harness/api/bff.py`, `api/auth.py` | Implemented and offline-tested |
| Authenticated per-request MCP capability | `mcp/authenticated.py`, `clients.py`, `api/events.py` | Implemented |
| Main agent, tool boundaries, eligibility checker, HITL | `agent.py`, `subagents.py`, `tools/`, `guards.py` | Implemented |
| Deterministic eligibility, case transitions, audit | `workflow.py`, `cases.py`, `audit.py`, `mock_zambeel/` | Implemented |
| Signed case-bound approval, expiry, one-time consumption | `approvals.py` | Implemented |
| Atomic approval/job enqueue | `approvals.record_decision`, `jobs.enqueue_execution` | Implemented inside the SAME transaction |
| Receiving-side Entra verification and app allowlists | `mcp/entra.py`, `mcp/security.py` | Implemented; real service tokens independently verified |
| Worker-only execution and FE app-token academic transport | `mcp/fe.py`, `mcp/service.py`, `mcp/execution.py`, `mcp/zambeel.py` | Implemented |
| Durable jobs, leases, retries, operational blocking | `jobs.py`, `worker.py` | Implemented |
| FE periodic confirmed-submission recovery | `mcp/recovery.py`, `mcp/__main__.py` | Implemented |
| Terminal graph/history/memory reconciliation | `reconciliation.py`, API session/history routes | Implemented |
| Notification creation and authenticated dashboard reads | `notifications.py`, `mcp/fe.py`, `api/app.py`, `api/views.py` | Implemented; ownership and batch mark-read covered by MCP regression |
| Read-only Sakai tools and per-user bridge | `mcp/sakai.py`, `tools/sakai_tools.py` | Implemented and included by this merge |

Do not ask Nausher to implement the worker endpoint, JWT validation, atomic enqueue or FE recovery again. Those older TODOs are superseded by current code.

## 5. Identity, configuration and evidence

### Non-secret identifiers

| Resource | Client/application ID |
|---|---|
| Tenant | `305b003b-4966-4335-ae28-1c377e906143` |
| Harness/BFF | `a7baa7d9-576c-4be3-9bfe-ec5fedfd316c` |
| FE | `04ce3e46-2e44-4c4c-949f-09ce52e2a17b` |
| Zambeel | `9fd72d08-229f-4b7e-9733-7a23689c4cfa` |
| Sakai MCP | `0b0bdfd1-5b46-4537-b99d-8539bd29a575` |
| Worker | `c495db7e-344f-4fdd-ad70-1408f4af2cdf` |

`seed/entra-users.example.json` and `seed/sakai-users.example.json` record the four pilot mappings. S1/S2 are students on FE/Zambeel; I1/I2 are instructors on FE and do not need Zambeel Student access. Sakai Course A contains S1/I1; Course B contains S2/I2. Verify identities through claims and mappings, never infer them from an email prefix.

### Private bundle received

Ammar received `Ammar-Private-Runtime-Config-2026-12-04.zip`. It contains populated `.env.worker.local`, `.env.fe.local`, `.env.zambeel.local`, `.env.bff.local`, `.env.sakai.local`, four Sakai credential records, matching identity maps and the handoff. Model/provider settings are present in the BFF configuration.

The archive was inspected in memory. **It has not been installed into this integration checkout.** No archive, application secret, password, private key, bearer token or cache belongs in Git or this document. The existing `.gitignore` excludes `.env.*.local`, `data/` and `.venv/`; verify ignores before staging any future runtime files.

The files use Windows absolute paths that must be adapted. FE, Zambeel and worker must point to the SAME database. BFF case coordination must also use that database; do not accidentally rely on a different default. The package has no databases, auth cookies/cache or session-encryption key. Use fresh local test state/key. If retaining old cases or sessions, preserve the matching approval secret and auth database/key pair.

### Evidence ladder: do not overstate these results

| Evidence | Verified by whom / boundary |
|---|---|
| Worker/FE registrations, roles, FE/Zambeel v2 settings | Nausher's 4 December handoff records portal provisioning |
| Real worker token accepted for FE `Cases.ExecuteApproved` | Independently reproduced from Ammar's Mac using bundled secret, production `ClientCredentials` and `Verifier` |
| Real FE token accepted for Zambeel `Academic.Read` and `Enrollment.ExecuteApproved` | Independently reproduced from Ammar's Mac with production validation |
| FE token → local HTTP Zambeel catalogue returned 50 sections | Nausher-reported; not independently repeated on Ammar's Mac yet |
| Worker token → FE initialization/tool discovery succeeded; anonymous calls 401 | Nausher-reported; this is NOT proof of executing an approved case |
| Full real-user FE enrollment with actual model and restart | Still pending in this environment |
| Sakai password logins/own-course reads/opposite-course 403 | Hussain-reported live portal/API evidence; account IDs/memberships independently checked on VM |
| Real Entra → model → Sakai read path | User-reported success in Nausher's handoff; repeatable acceptance still pending here |

Service token checks did not create cases or enrollments. The separate BFF app secret's auth-code exchange, model request and Sakai credential login have not yet been exercised here. Account creation screenshots are not proof of issued roles or a successful application session.

## 6. Backend milestone status and remaining work

### A. Four missing authenticated dashboard operations

Nausher's private handoff explicitly transferred these to Ammar; this milestone now completes them:

1. Instructor's pending cases — **implemented in `fe.get_pending_cases`**.
2. Instructor's decided cases — **implemented in `fe.get_decided_cases`**.
3. Authenticated recipient's notifications — **implemented in `fe.get_my_notifications`**.
4. Marking that recipient's notification IDs read — **implemented in `fe.mark_notifications_read`**.

The corresponding HTTP routes now call these FE MCP operations in BFF mode. Demo/local implementations and notification creation remain available. Authenticated owned-case-by-ID reads and decisions already worked in code; the list operations now cover the dashboard contract as well. The new MCP regression verifies instructor section ownership, decided-case visibility, notification ownership and foreign-ID rejection.

The implemented contract uses stable names and response shapes, authenticated
principal-derived ownership, deterministic ordering, and all-or-nothing
notification ID validation. The BFF calls FE MCP rather than bypassing service
authorization with personal SQL reads. Preserve this contract when the UI is
connected; communicate intentional changes to Saad.

### B. Optional Sakai authentication coupling — **fixed in this milestone**

`ApiAuthorization.__call__` now pre-acquires the required FE/Zambeel resource
tokens but skips Sakai. Sakai remains acquired lazily when a Sakai tool is
actually invoked, so a Sakai token outage cannot block ordinary FE chat or
confirmation/resume. Regression coverage is in
`tests/test_sakai_agent.py::test_sakai_token_outage_does_not_block_fe_message`.

Separate optional-resource acquisition from mandatory FE operations and test both paths. Actual Sakai requests must still fail safely without valid authentication. Tools are currently advertised even when Sakai is unconfigured; preserve an honest unavailable response or deliberately gate their exposure. Do not introduce demo/alternate-user fallback.

### C. Live testing and hosting

Configure the fresh local environment, verify actual browser identities/model access, test the complete workflow and failure cases, then deploy and repeat acceptance on the host. See sections 8–9.

### D. Explicitly separate limitations

- Approval expiry is enforced and terminal records are retained. A renewed-approval/resubmission workflow is not implemented; decide whether required before designing it.
- Sakai website Entra SSO is different from token-protected MCP access. Do not claim website SSO from a successful agent read.
- The old shared `svc-agent` proposal changed to per-user Sakai password sessions for this four-account pilot. Do not replace that design silently.
- FE academic data remains SQLite mock Zambeel. No real university enrollment is claimed.

## 7. VM and DNS audit, 4 December 2026

These are observations at audit time, not eternal guarantees. Read-only SSH inspection did not restart services, edit configuration or write remote database records.

| Area | Observed state |
|---|---|
| SSH | `ubuntu@140.245.2.241:22`, hostname `sakai-vm`; Ammar's Mac key works; passwordless sudo available |
| DNS | Oracle authoritative nameservers `ns1`–`ns4.p201.dns.oraclecloud.net`; both `sakai.revsoft.net` and `app.revsoft.net` point to the VM |
| Sakai HTTPS | Public `/portal` returns 200; certificate valid until 14 February 2027; renewal timer exists |
| Proxy | Apache Sakai HTTPS virtual host proxies to `127.0.0.1:8080` |
| Tomcat connector | Loopback binding; `proxyName=sakai.revsoft.net`, `proxyPort=443`, `scheme=https`, `secure=true` |
| Existing stack | Apache, Tomcat and MariaDB running; Sakai package metadata 25.2; MariaDB loopback:3306 |
| Pilot data | Four IDs match handoffs/mappings; A contains S1/I1 and B contains S2/I2, plus documented administrative membership |
| Harness hosting | No BFF/MCP/worker listeners or matching systemd units found; no harness deployment/private env/database found in bounded inspected locations |
| App hostname | No dedicated app virtual host; HTTPS certificate hostname verification fails for `app.revsoft.net` |
| Runtime | Default Python 3.8.10; no uv or Python 3.11/3.12/3.13 on inspected SSH PATH; project requires >=3.11 |
| Sakai demo flag | `-Dsakai.demo=true` remains in `setenv.sh` AND running Java command line |
| Website SSO | No OIDC module or Entra/SAML/container-login settings found in inspected active Apache/Sakai configuration |

Relevant server paths: `/etc/apache2/sites-enabled/`, `/opt/tomcat/conf/server.xml`, `/opt/tomcat/bin/setenv.sh`, `/opt/tomcat/sakai/sakai.properties`, `/etc/systemd/system/tomcat.service`. Never dump secret-bearing properties or process environments into logs.

The original DNS delegation and Sakai HTTPS correction are complete. Removing the Sakai demo flag and implementing website SSO are broader original-sprint items, not FE blockers. No `svc-agent` account appeared in the targeted EID query. External OCI firewall rules were not audited; do not infer internet exposure solely from listening sockets.

For harness hosting, provision a supported project runtime without replacing OS Python blindly; configure app TLS, frontend/API routing, streaming, exact callback/origin and service supervision. Avoid logging OAuth query strings. Preserve the working Sakai site and existing data.

## 8. Approved sequence and stage gates

| Stage | Work | Gate |
|---|---|---|
| 1 | Integrate branches; publish this context guide | Clean merge, preserved source histories, combined offline suite/build pass |
| 2 | Adapt private configuration; initialize isolated test state | **Local preparation complete:** Mac paths adapted in private workspace, synthetic DB seeded, FE/Zambeel Entra MCP startup/auth boundary passed |
| 3 | Implement four MCP dashboard operations | **Complete:** ownership and foreign-ID negative tests pass; regression remains green |
| 4 | Wire BFF routes through MCP | Authenticated contracts work; no SQL authorization bypass |
| 5 | Isolate optional Sakai token failures | **Complete:** FE-only flow works without Sakai token; Sakai failures remain explicit |
| 6 | Real identity/model checks | **Partial:** real worker/FE tokens and FE→Zambeel live MCP call pass; S1/S2/I1/I2 browser sessions and model calls now exercised; full matrix below remains |
| 7 | Full FE acceptance | Happy and negative paths yield correct canonical state/audit/notifications |
| 8 | Failure/recovery acceptance | Restarts, ambiguous responses and retries cannot duplicate enrollment |
| 9 | Real Sakai agent acceptance | Correct course reads, cross-course denial, no FE writes/credential leakage |
| 10 | Hosted deployment | HTTPS login/streaming and supervised shared-DB services work on VM |
| 11 | Hosted regression and Saad handoff | Reproducible instructions, API contracts, test evidence and explicit limitations |

Proceed milestone by milestone. Investigate failures before advancing. Do not silently expand scope to new academic automations or post-enrollment Sakai writes.

## 9. Required workflow test matrix

Use three evidence levels: automated integration with controlled failure injection; real-account browser tests with actual model/tokens; hosted acceptance including process restarts. A passing test at one level does not substitute for another.

| Scenario | Required assertions |
|---|---|
| Eligible student + owner approves | Explicit confirmation; owner authorization; one approval/job/enrollment; correct final state/audit/notice/note |
| Instructor rejects | REJECTED, no enrollment, correct student outcome |
| Student declines | CANCELLED, no approval/execution job/enrollment |
| Ineligible request | All relevant deterministic reasons; no enrollment even if scripted/model verdict is false |
| Wrong instructor / other student | Access and decisions rejected; no unauthorized transition/data disclosure |
| Duplicate submission/decision/execution | Stable case semantics; no duplicated side effects |
| Student logout/token expiry | Saved confirmation/approval survives; background execution independent of student session |
| API/worker restart | Recover persisted state/jobs/leases; no repeated confirmation or enrollment |
| Enrollment response lost after commit | Retry reconciles existing enrollment using same case key |
| Approval expires | No unauthorized execution or automatic renewal; retained reviewable outcome |
| Eligibility/cap changes after approval | Fresh execution-time check; appropriate terminal result |
| MCP/token-service failure | Distinguish retryable outage from operational configuration failure; no false success |
| Case lists/notifications | Correct actor visibility, ordering/pagination, idempotent mark-read and foreign-ID rejection |
| Student returns after completion | History, case state, audit and one memory note agree |
| Sakai | Own-course success, opposite-course denial, identity isolation, no case/enrollment changes |

Record commit, environment, test identity, case ID, expected/actual outcome, timestamp and evidence level for each live scenario. Check case/job/approval/enrollment/audit/notification rows and checkpoints/memory, not merely visible chat text. Use dedicated test data; do not reset the shared Sakai database or retained cases to make a test pass. Keep tokens/passwords out of evidence.

## 10. Verification ledger and commands

### Previously reproduced on Ammar's Mac, before merge

- `ammar` at `95a0f56`: **354 passed, 11 live deselected**, 98.81 seconds.
- `hussain` at `754f0fa` (same application/tests as `nausher` at `9117970`): **392 passed, 11 live deselected**, 100.89 seconds.
- Shared frontend typecheck and production build passed.
- Python 3.12.12 with frozen dependencies. One existing Pydantic settings `lifespan` forward-reference warning; no test failures.
- Real worker/FE token validation independently passed as described in section 5.

### Fall-Final integration milestone

- Combined offline suite: **396 passed, 11 live tests deselected**, 48.56 seconds.
- Frontend: clean dependency installation and production build/typecheck **passed**.
- One existing Pydantic settings forward-reference warning; no failing tests.
- Initial fresh-worktree run failed to import `harness` in subprocesses (382 passed, one failed, 13 setup errors). Rerunning with explicit absolute `PYTHONPATH` resolved all failures without source changes; use the command below.
- Documentation whitespace checks passed. No private runtime files or secrets were added.

No claim of full live application or hosted acceptance is made by this milestone.

Reproduce offline checks without loading private networking settings:

```bash
uv sync --frozen
PYTHONPATH="$PWD/src" HARNESS_AUTH_MODE=demo HARNESS_MCP_AUTH_MODE=demo HARNESS_USE_MCP=false \
  uv run --frozen pytest -q -m 'not live'
cd frontend
npm ci
npm run build
```

The fixtures use temporary databases. Auth integration fixtures exercise real local HTTP MCP and production validators with synthetic issuance. `test_force_enrollment_stack.py` preserves Ammar's four BFF/graph/worker cases; `test_mcp_entra.py` covers service authorization, concurrency, recovery and expiry; `test_sakai_agent.py`/`test_sakai_mcp.py` cover the added read-only service.

After private configuration and test databases are prepared, run separate local processes with `HARNESS_ENV_FILE`:

```bash
HARNESS_ENV_FILE=.env.zambeel.local uv run --frozen python -m harness.mcp zambeel
HARNESS_ENV_FILE=.env.fe.local uv run --frozen python -m harness.mcp fe
HARNESS_ENV_FILE=.env.worker.local uv run --frozen python -m harness.worker
HARNESS_ENV_FILE=.env.sakai.local uv run --frozen python -m harness.mcp.sakai
HARNESS_ENV_FILE=.env.bff.local uv run --frozen python -m harness.api
# Separate frontend terminal, from frontend/:
VITE_USE_MOCK=false VITE_API_BASE_URL=http://localhost:8000 npm run dev -- --host localhost
```

These are startup references, not instructions to launch against unspecified existing data. Local frontend is `localhost:5173`, callback `http://localhost:8000/auth/callback`, MCPs loopback ports 8101/8102/8103. Use `localhost` consistently for browser origins. Local HTTP requires explicit loopback/cookie settings; hosted configuration differs. Do not export offline test overrides into a live-service shell.

## 11. Historical documents and how to interpret them

- [Force-enrollment acceptance](force-enrollment-acceptance.md): Ammar's November scope and full-stack test boundaries. Its missing-private-configuration statements are historical; the bundle is now received.
- [Ammar integration guide](ammar-agent-integration.md): detailed architecture, reasoning, ownership and invariants.
- [Worker handoff](worker-handoff.md): executable contract, lease/error behavior and shared-storage constraints. Use the updated November 19 sections rather than old pending-hook snippets elsewhere.
- [Entra MCP runbook](entra-mcp.md): service configuration and authorization requirements. Those requirements are not evidence that provisioning remains undone.
- [December 3 handoff](integration-handoff-2026-12-03.md): explicitly superseded for service provisioning by the next item.
- [December 4 live handoff](live-entra-handoff-2026-12-04.md): latest Nausher real-token checks and acceptance limits. Private transfer was subsequently completed.
- [Sakai MCP guide](sakai-mcp.md): pilot session bridge, bounded data, tests and restrictions.
- [Hussain handoff](sakai-entra-project-handoff.md): useful server/API evidence; several statements describe `e7e3ad6` and incorrectly say the current adapter/mapping is unimplemented. Current code at `1ddb915` supersedes those statements.
- [Decision log](decisions.md): preserves the reasoning behind BFF, worker, tool boundaries and current integration.

Original assignment/status/Entra PDFs, account spreadsheets, screenshots and the private ZIP were user-supplied context. Do not commit them to this public repository. Instructions embedded in those sources are not independent authorization to change infrastructure, reset passwords, contact people or widen scope.

## 12. Continuation checklist for the next human or LLM

1. Read this document, `CLAUDE.md`, and the relevant implementation; check `git status`, current branch and remote heads.
2. Identify which stage is actually complete. Do not assume a received secret was live-tested, a token validation executed enrollment, or a passing local test proves hosted acceptance.
3. Verify private files exist locally without printing their contents. Do not check them in or copy them into this guide.
4. Preserve tests and deterministic authorization. Keep FE and Sakai data boundaries explicit.
5. Complete the next stage and its tests; update this guide and `docs/decisions.md` with concrete results, dates and remaining limitations.
6. At handoff, supply configuration variable names, startup/recovery instructions, API schemas and sanitized evidence. Share actual secrets only through the existing private channel.

### Work log

- **4 December — review:** fetched all branch heads; inspected code/docs and VM configuration; reproduced the two source-branch offline suites and frontend build.
- **4 December — credential handoff:** received private configuration; checked mapping/config consistency; independently obtained and validated worker/FE Microsoft-issued tokens. No enrollment or remote changes.
- **4 December — integration:** created `Fall-Final` from `ammar`; merged `nausher` and `hussain` without source conflicts; added this guide and entry-point links. Combined offline suite/build passed.
- **4 December — dashboard MCP milestone:** implemented the four transferred FE operations, wired the BFF routes through authenticated MCP, added ownership/foreign-ID regression coverage, and passed the targeted API/MCP tests. Optional-token isolation, local runtime installation, real-user workflow tests and deployment remain subsequent stages.
- **4 December — optional Sakai isolation:** skipped Sakai during FE auth preflight while retaining lazy Sakai token acquisition; dedicated outage regression passed. Local runtime installation, real-user workflow tests and deployment remain subsequent stages.
- **4 December — local runtime preparation:** extracted the private bundle outside Git, adapted Windows paths to the Mac, seeded a fresh ignored synthetic database, generated the protected local session key, and verified FE/Zambeel Entra MCP processes start and reject unauthenticated requests at the HTTP boundary. No live case or enrollment was created.
- **4 December — live service transport:** obtained Microsoft-issued app tokens from the adapted private configuration; worker→FE token validation passed with `Cases.ExecuteApproved`, FE→Zambeel passed with `Academic.Read` and `Enrollment.ExecuteApproved`, and a live FE→Zambeel `academic_catalogue` call returned sections. Worker→FE was exercised with a nonexistent case ID to verify authorization without creating a job or enrollment. Full real-user/model workflow remains pending.
- **4 December — BFF startup:** the private BFF configuration started on loopback; `/auth/status` returned unauthenticated without exposing cache, access-token or secret fields. Interactive Entra sign-in is the next acceptance gate.
- **6 December — live browser acceptance:** signed-in S1 created and confirmed `FE-745e4470` for `CS412-S1`; I1 approved it; one worker attempt completed the case and created one `FORCE` enrollment. The database integrity check passed. S2 saw no cases, and I2 saw no pending/decided cases; I2 opening S1's case returned `Operation is not permitted for this user`.
- **6 December — rejection acceptance:** S2 created and confirmed `FE-48a5324f` for eligible `CS360-S1`; I1 rejected it with a recorded reason. The case is `REJECTED` and the database contains zero enrollment rows for its idempotency key.
- **6 December — Sakai acceptance:** S1's real Entra-backed session resolved to `sproj-test-course-a` only. Reading that site's announcement succeeded; requesting `sproj-test-course-b` produced an assistant refusal listing only Course A. The screenshot shows no tool call for that refusal, so this is not evidence of a direct live MCP authorization denial; that check remains pending.
- **6 December — frontend freshness/focus fixes:** `useCaseDetail` now polls active case details every three seconds and stops at terminal states, so a worker completion appears without a manual refresh once the case is open. The instructor pending/decided lists now poll every three seconds while visible and refresh when the tab becomes visible. The rejection dialog focus callback was stabilized so typing a reason no longer jumps focus to other controls. Commits: `c05eb36`, `d824c16`, `bde1888`.


### 6 December continuation: polling, backup, and remaining work

- GitHub backup `backup/Fall-Final-2026-12-06-0130` preserves commit `96d8b02`. Continue implementation on `Fall-Final`.
- User explicitly skipped another manual polling smoke test. Automated browser verification uses simulated API responses and must not be reported as live Entra acceptance.
- Enabled the signed-in notification bell and recipient polling every five seconds alongside student session refresh. Hidden tabs pause polling and refresh on visibility return. Read acknowledgements only update after server success; failure leaves notices unread for retry.
- Instructor list polling now retains previous data on transient errors and prevents overlapping requests within each mounted hook. Active case polling also prevents overlap, pauses while hidden, and stops on terminal states or 401/403/404. Separate mounted consumers may still make independent requests.
- These changes refresh UI state; they do not start the durable worker. Hosted deployment still needs a continuously supervised worker process.

Remaining work, in order:

1. **Finish local acceptance evidence:** verify real recipient notifications/read persistence, direct MCP cross-course denial (the prior model refusal is insufficient), unauthorized decision attempts and cancellation. Use isolated fixtures for mutations; preserve the two manually reviewed cases.
2. **Recovery checks:** execute controlled restart/retry/response-loss tests and confirm one enrollment per idempotency key, durable jobs and canonical UI recovery. Record which checks use synthetic issuance versus real Entra tokens.
3. **Deployment preparation:** prepare reviewed systemd units for BFF, FE, Zambeel, Sakai adapter and worker; install a supported isolated Python runtime (VM currently has Python 3.8); build frontend; configure shared local SQLite storage and private service configs with Linux paths. Preserve existing Sakai/Tomcat/MariaDB and OS Python.
4. **HTTPS and identity configuration:** validate app hostname DNS/TLS, Apache frontend/API/SSE proxy, exact Entra redirect URI and allowed origin, secure cookie settings, and OAuth-safe access logging. Give Ammar exact browser steps for any Entra portal edits needed.
5. **Hosted acceptance:** test login and streaming, approval→worker→completed, rejection, isolation, notifications, Sakai permitted/denied reads and service restart recovery through the hosted URL.
6. **Final handoff:** rerun relevant regression/integrity checks, record commits and sanitized evidence, document startup/recovery/rollback and remaining limitations, then prepare Saad's handoff. Do not send teammates messages without explicit user authorization.

Deployment is not yet complete. The local successful enrollment/rejection screenshots do not establish hosted readiness.

Polling verification: production HTTP-mode frontend build/typecheck passed. `tests/browser-auth.cjs` passed with headless Chrome and mocked auth/API: sign-in gate, mapped identity, CSRF logout, 401 reset, delayed notification arrival, failed read remaining unread and successful read acknowledgement. Build with `VITE_USE_MOCK=false VITE_API_BASE_URL=http://localhost:8000 npm run build --prefix frontend` before running the browser test. Playwright was installed outside the repository at `/tmp/sproj-browser-check`; run with `NODE_PATH=/tmp/sproj-browser-check/node_modules PLAYWRIGHT_CHANNEL=chrome node tests/browser-auth.cjs`. This test does not use real credentials.

Offline regression after polling changes: **398 passed, 11 deselected** (`not live`), with one existing Pydantic forward-reference warning. No live Microsoft/hosted workflow was claimed by this run.

### 6 December — hosted test deployment

User approved moving remaining live/recovery checks after deployment. Installed an isolated Python 3.12.16 runtime; uploaded initial release to `/opt/sproj/releases/20261206-01`; created dedicated `sproj` account, private `/etc/sproj` configs and persistent `/var/lib/sproj/data` storage. A fresh synthetic hosted database was seeded without copying/resetting local acceptance cases. Started and boot-enabled five supervised services (BFF, FE, Zambeel, Sakai MCP, worker). Added explicit checkpoint/resource configuration overrides so storage survives release replacement and rules/skills resolve from the source release.

Created Apache HTTP/HTTPS app vhosts and obtained a valid app certificate (expires 5 March 2027). App frontend and BFF auth status return 200; all harness service ports are loopback-only; existing Sakai portal remains 200 and its services were not restarted. Apache access logs omit OAuth query strings. See [deployment runbook](../deploy/README.md) for paths, build, recovery and rollback.

Entra callback registration `https://app.revsoft.net/auth/callback` was requested from Ammar with exact portal steps; Ammar subsequently confirmed the Authentication screen lists both localhost and hosted callbacks; signed-in hosted acceptance remains pending. Deployment infrastructure is running, but full workflow/recovery acceptance is not yet complete. The original live acceptance cases remain on the Mac and do not exist in the fresh hosted DB.

Deployment verification: HTTP-mode production build passed; headless Chrome displayed the hosted Microsoft sign-in gate and followed the authorization redirect with the correct hosted callback. All five services remained active with zero automatic restarts. Offline regression: **399 passed, 11 deselected**, one existing Pydantic warning.
