# MCP / Entra / Sakai status for Ammar

> Historical snapshot. For completed service provisioning and real-token results, see [4 December handoff](live-entra-handoff-2026-12-04.md). Its updated statuses supersede pending items below.

**From:** Nausherwan
**As of:** 3 December 2026
**Branch:** `nausher`
**Repository:** `SJK159/sproj_harness`

Thanks—agreed that `e7e3ad6` is already integrated into your branch. I do have
newer **Sakai and BFF changes** beyond that commit, included alongside this
handoff in the Sakai integration commit on `nausher`. This update
separates code completion from portal provisioning and actual live acceptance.

## 1. FE / Zambeel Entra status

| Item | Current status |
|---|---|
| Tenant and API registrations | Exist; IDs below. |
| Harness delegated `mcp.access` for FE and Zambeel | Both showed **Granted for Default Directory** during today's portal work. |
| Student/instructor assignments | Previously configured: S1/S2 Student on FE and Zambeel; I1/I2 Instructor on FE. Not independently re-audited today. Instructors do not need Zambeel Student access for FE decisions. |
| FE/Zambeel issuing v2 access tokens | **Not yet verified with real issued tokens.** We must check `api.requestedAccessTokenVersion = 2` on both registrations. The server validators already require v2. Today's v2 configuration change was for the new Sakai API only. |
| Actual Entra tokens accepted by both MCPs | **Pending live acceptance.** Synthetic signed-token/local HTTP tests pass; these are not Microsoft-issued-token evidence. |

The BFF can start Microsoft sign-in and return to the local callback. An attempted
login reached the callback but was rejected as an unmapped account; we still
need a confirmed S1 session and successful resource calls. An intermittent
Microsoft metadata TLS timeout also produced an unhandled callback error during
one attempt; subsequent connectivity checks succeeded. Do not treat the redirect
or callback attempt alone as completed S1 acceptance.

## 2. Worker provisioning: still pending

The execution endpoint, atomic approval/job creation and recovery code remain
implemented and covered by tests. The **live service identity configuration is
not ready**:

- Dedicated worker app registration and private credential: pending.
- FE application role `Cases.ExecuteApproved`, allowed member type Applications:
  portal creation/grant/consent still needs completion.
- `HARNESS_MCP_WORKER_CLIENT_IDS`: needs the worker client ID allowlisted at FE.
- Worker process settings need its client ID, secret, FE `/.default` scope,
  endpoint and the agreed shared case/outbox database path.

I found no `.env.worker.local` in this checkout. Credentials must be provisioned
privately; none are included here.

## 3. FE → Zambeel service configuration: still pending

- A separate FE private credential is still needed; do not reuse the harness
  credential or worker credential.
- Zambeel application roles `Academic.Read` and `Enrollment.ExecuteApproved`
  need portal provisioning, assignment to FE and administrator consent.
- Zambeel's FE app allowlist must explicitly include the FE client ID.
- FE needs its credential, Zambeel `/.default` scope and academic MCP endpoint.

The code checks service permissions AND explicit caller-app allowlists. A valid
app token alone does not authorize arbitrary enrollment. No private FE/Zambeel
process environment files were present at this check.

## 4. MCP endpoints and acceptance boundary

| Service | Local development endpoint | Evidence |
|---|---|---|
| FE | `http://127.0.0.1:8101/mcp` | Implemented; no current real-Entra live endpoint acceptance claimed. |
| Zambeel academic mock | `http://127.0.0.1:8102/mcp` | Implemented; no current real-Entra live endpoint acceptance claimed. |
| Sakai pilot | `http://127.0.0.1:8103/mcp` | Started locally; anonymous requests return 401. Interactive Entra path remains pending. |
| FastAPI BFF | `http://localhost:8000` | Restarted with Sakai resource configuration; `/auth/status` returns 200. |
| Frontend | `http://localhost:5173` | Running in HTTP API mode; returned 200. |

These are local listeners, not public hosted MCP URLs or a deployed harness on
the Oracle VM. Loopback HTTP requires the explicit development option; hosted
service traffic requires the agreed HTTPS setup. Local processes may need
restarting when you test.

Approval ownership, student confirmation, case binding, expiry, single use,
execution-time eligibility/cap checks, audit, idempotency and recovery remain
unchanged. The worker operation is still `execute_approved_case(case_id)` and is
not exposed to the language model. The existing 24-hour approval expiry is not
silently renewed. Current storage/locks assume one VM and shared local files.

## 5. Missing instructor / notification interfaces

You are correct: these MCP contracts are **still missing**. I have not added them
as part of the Sakai increment:

- Instructor's pending case list.
- Instructor's decided case list.
- Fetching the authenticated recipient's notifications.
- Marking only that recipient's notifications as read.

The existing `notify_student` operation does not supply those dashboard APIs.
Suggested next step is to agree exact tool names, arguments, response schemas,
pagination and error codes, then implement FE-side handlers before wiring your
authenticated UI. Identity must come from the verified principal; no arbitrary
instructor/recipient override should be accepted. Instructor lists must check
section ownership, and notification updates must verify ownership of every ID.
These are proposed requirements, not newly published tool contracts.

## 6. New work beyond e7e3ad6: Sakai pilot

The Oracle-hosted Sakai instance at `https://sakai.revsoft.net` is our synthetic
test/mock LMS. It is separate from the real university LMS and from the SQLite
mock Zambeel used for registration/FE.

### Implemented in this increment

- A standalone Entra-authenticated, read-only Sakai MCP.
- `get_my_course_sites()` and `get_site_announcements(site_id, limit=10)`.
- Explicit `(tenant ID, Object ID)` → harness actor → Sakai internal ID/EID map.
- A pilot-only per-user Sakai password/session bridge, with session identity
  verification and live membership checks. No shared admin session.
- Bounded output, plain-text announcement projection, sanitized errors and no
  demo fallback. LMS content is treated as untrusted data.
- Optional Sakai resource in the BFF, separate token acquisition/URL and main
  student-orchestrator read tools. Eligibility sub-agent tools are unchanged.
- Private local configuration includes Sakai and the existing model settings.

The BFF still starts login against FE, then requests each resource's token using
the server-side MSAL cache. React holds its session cookie; passwords/tokens do
not enter model arguments or checkpoints. Sakai is enabled only when
`HARNESS_SAKAI_SCOPE` is configured.

### Sakai Entra portal: completed today

- Single-tenant `mcp-sakai-pilot` registered.
- Application ID URI and Admins-only delegated `mcp.access` scope enabled.
- `api.requestedAccessTokenVersion = 2` saved.
- Student/Instructor user roles created and assigned to S1/S2 and I1/I2.
- Harness delegated permission added; portal verified admin consent granted.
- No Sakai API secret or redirect URI created; it only validates incoming tokens.

### Verification performed

- Direct adapter calls using private Sakai credentials verified all four users:
  S1/I1 read Course A; S2/I2 read Course B. Each read its sample announcement and
  received adapter `AccessDenied` for the opposite course.
- Those cross-course refusals were enforced by our adapter before fetching the
  forbidden content. Direct authenticated cross-course calls to Sakai itself
  remain a separate test.
- Integration tests exercise BFF session/CSRF → detached orchestrator → real
  local MCP HTTP → signed synthetic Entra token → synthetic Sakai HTTP responses.
  They verify permitted reads, denial, no FE case/enrollment writes and no secrets
  in graph messages.
- **Full offline suite: 392 passed, 11 live deselected**, with one existing
  SDK/Pydantic annotation warning.
- **Still pending:** real S1 Entra → real model → Sakai MCP → hosted mock Sakai
  chat acceptance. Sakai website Entra SSO is also separate and not implemented.

### Files to review before integrating

Modified:

- `.env.example`
- `src/harness/agent.py`
- `src/harness/api/auth.py`
- `src/harness/api/bff.py`
- `src/harness/mcp/authenticated.py`

New:

- `src/harness/mcp/sakai.py`
- `src/harness/tools/sakai_tools.py`
- `seed/sakai-users.example.json`
- `tests/test_sakai_mcp.py`
- `tests/test_sakai_agent.py`
- `docs/sakai-mcp.md`

The modified shared BFF/orchestrator files are the overlap to review against your
latest branch before integration. This checkout has not merged your newer remote
changes; no claim of conflict-free integration is being made.

## 7. Non-secret identifiers

| Resource | Application/client ID |
|---|---|
| Tenant | `305b003b-4966-4335-ae28-1c377e906143` |
| harness-web | `a7baa7d9-576c-4be3-9bfe-ec5fedfd316c` |
| FE | `04ce3e46-2e44-4c4c-949f-09ce52e2a17b` |
| Zambeel | `9fd72d08-229f-4b7e-9733-7a23689c4cfa` |
| Sakai pilot MCP | `0b0bdfd1-5b46-4537-b99d-8539bd29a575` |
| Worker | Not provisioned/confirmed yet |

- Local Web callback: `http://localhost:8000/auth/callback`.
- Local frontend origin: `http://localhost:5173`.
- Delegated scopes: `api://<receiving API client ID>/mcp.access`.
- Worker → FE app scope: `api://04ce3e46-2e44-4c4c-949f-09ce52e2a17b/.default`.
- FE → Zambeel app scope: `api://9fd72d08-229f-4b7e-9733-7a23689c4cfa/.default`.
- Existing harness secret was previously shared privately; recorded expiry is
  15 May 2027. It is locally configured, but not reproduced here.

| Actor | Entra user Object ID | Sakai internal user ID | Pilot membership |
|---|---|---|---|
| S1 | `38ab6ffb-e8b5-424a-8cdd-c88e594cbba8` | `db6426cb-ad9c-4c3d-ab21-3b65d704963d` | `sproj-test-course-a` / Student |
| S2 | `0b72871b-7ceb-48d4-a121-c915557646e6` | `136cc0f6-0ced-44e3-a037-b23c5228acf1` | `sproj-test-course-b` / Student |
| I1 | `3c2490bf-3444-491e-ac0d-322ed7f12520` | `da972dcc-32f7-4fbb-8c30-cb778e3c7415` | `sproj-test-course-a` / Instructor |
| I2 | `49d392b9-fdd0-45a3-b29c-b1f336404eec` | `1e5a20e7-e78c-459f-92a3-c6d1aba04f95` | `sproj-test-course-b` / Instructor |

Sakai EIDs are lowercase `s1`, `s2`, `i1`, `i2`; Entra usernames use the
`@nausher13gmail.onmicrosoft.com` domain. These names are labels, not trusted join
keys. The IDs come from our mapping/handoff; live Entra identity acceptance must
still verify the intended accounts.

Private local files are Git-ignored: `.env.bff.local`, `.env.sakai.local`,
`data/sakai-users.local.json` and `data/sakai-credentials.local.json`. Only the
Sakai service needs Sakai passwords. Share necessary credentials privately;
do not send entire environment files containing unrelated keys.

## 8. Proposed order to unblock the full FE flow

1. Review the newer Sakai changes on `nausher`, then compare the shared
   files with your latest `ammar`. No push or merge to `main`.
2. Verify FE/Zambeel v2 manifests and obtain real delegated tokens for S1/I1.
3. Provision worker and FE application credentials, permissions, consent and
   server allowlists; verify actual service tokens at both MCPs.
4. Agree and implement the missing instructor-list/notification MCP interfaces.
5. Run student login → confirmation → owning instructor approval → enrollment.
6. Test student offline, response loss, restart/lease recovery, wrong instructor,
   expired approval and duplicate execution; assert exactly one enrollment with
   the full audit trail. Preserve the shared single-VM storage assumption.
7. Repeat the now-wired Sakai chat test with real S1 Entra login and verify A/B
   isolation. Sakai can be tested independently of FE worker provisioning.

Publication note: this handoff is included with the Sakai/BFF implementation
commit on `nausher`, whose parent is `e7e3ad6`. No changes are pushed to `main`.
The live acceptance limits above remain in effect after publication.
