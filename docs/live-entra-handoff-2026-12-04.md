# Live Entra service authentication handoff — 4 December 2026

This update supersedes the pending service-provisioning statements in integration-handoff-2026-12-03.md. The existing Sakai/BFF code is in commit 1ddb915 on nausher. This update documents portal and private local configuration; no enrollment or approval logic changed.

## Configured and verified

Tenant: 305b003b-4966-4335-ae28-1c377e906143.

| Caller | Target | Granted application permissions |
|---|---|---|
| harness-worker: c495db7e-344f-4fdd-ad70-1408f4af2cdf | FE: 04ce3e46-2e44-4c4c-949f-09ce52e2a17b | Cases.ExecuteApproved |
| FE: 04ce3e46-2e44-4c4c-949f-09ce52e2a17b | Zambeel: 9fd72d08-229f-4b7e-9733-7a23689c4cfa | Academic.Read, Enrollment.ExecuteApproved |

FE and Zambeel api.requestedAccessTokenVersion were changed from null to 2. Complete saved manifests were compared with their originals; only that setting changed during that edit. Subsequent application-role provisioning was performed by Nausherwan.

Real Microsoft-issued client-credentials tokens were obtained through the production MSAL ClientCredentials implementation. Production configured_verifier accepted signature, tenant, issuer, v2 audience, lifetime, application identity, roles and caller allowlist for both connections. This verifies effective service grants, beyond merely listing requested permissions in the portal.

Actual local HTTP MCP acceptance passed:
- FE service token -> Zambeel academic_catalogue: success, 50 sections.
- Worker token -> FE initialize/list_tools: success; execute_approved_case advertised.
- Requests without bearer tokens to FE and Zambeel: HTTP 401.

Worker authentication/discovery does not by itself prove execution of an approved case. No live test case was created during these checks.

Offline regression: 392 passed, 11 live tests deselected; one existing SDK/Pydantic lifespan annotation warning.

## Private configuration transfer required

Credentials and runtime state are NOT in this commit. Obtain the private files through a private channel; do not commit them:
- .env.worker.local: worker client ID/secret, FE /.default scope and URL, shared database path.
- .env.fe.local: FE client ID/secret, Zambeel /.default scope and URL, worker caller allowlist, existing APPROVAL_SECRET.
- .env.zambeel.local: FE caller allowlist, tenant/audience and identity mapping.
- .env.bff.local and .env.sakai.local, plus private Sakai mappings/credentials, as needed for the integrated environment.

Local files are Git-ignored. Preserve the existing approval secret. Adjust absolute paths on another machine and use one shared local database for FE, Zambeel and worker. Never copy this laptop's paths blindly. FE alone owns the approval-signing secret in the integrated setup.

## Start locally

Use a separate PowerShell terminal per process, from the repository root unless noted:

```powershell
$env:HARNESS_ENV_FILE='.env.zambeel.local'
.\.venv\Scripts\python.exe -m harness.mcp zambeel
```
```powershell
$env:HARNESS_ENV_FILE='.env.fe.local'
.\.venv\Scripts\python.exe -m harness.mcp fe
```
```powershell
$env:HARNESS_ENV_FILE='.env.worker.local'
.\.venv\Scripts\python.exe -m harness.worker
```
```powershell
$env:HARNESS_ENV_FILE='.env.sakai.local'
.\.venv\Scripts\python.exe -m harness.mcp.sakai
```
```powershell
$env:HARNESS_ENV_FILE='.env.bff.local'
.\.venv\Scripts\python.exe -m harness.api
```
```powershell
cd frontend
$env:VITE_USE_MOCK='false'
$env:VITE_API_BASE_URL='http://localhost:8000'
npm run dev -- --host localhost
```

Endpoints: frontend localhost:5173; BFF localhost:8000; FE 127.0.0.1:8101/mcp; Zambeel 127.0.0.1:8102/mcp; Sakai 127.0.0.1:8103/mcp. Browser callback remains http://localhost:8000/auth/callback. Use localhost consistently for browser login.

## Remaining acceptance and integration work

1. Integrate nausher with Ammar's latest branch, preserving both sets of tests; do not overwrite conflicts.
2. Test real S1 login -> agent preparation -> explicit confirmation -> owning instructor approval -> worker completion. Verify final case, notification and audit records and exactly one enrollment.
3. Test student offline/token expiry, process restart, lost response and duplicate execution; verify recovery without renewed student confirmation. Test wrong instructor and expired approval denial.
4. Instructor pending/decided case lists and own-notification fetch/mark-read MCP contracts remain pending; agree interfaces before wiring dashboard.
5. Coordinate Ammar's optional Sakai-token acquisition handling: a Sakai failure must not block FE-only chat/approval resume. This branch has not claimed that fix.
6. Capture repeatable BFF -> Sakai MCP -> hosted mock Sakai evidence: permitted course read succeeds, cross-course read denied. Earlier adapter membership tests passed and user reported signed-in Sakai chat success; this service-auth check did not repeat that full user path.

Sakai remains read-only and points to the Oracle-hosted mock LMS. Post-enrollment Sakai writes belong to Saad and are outside this handoff. Full live application acceptance and hosted deployment are not claimed complete.
