# Read-only Sakai pilot MCP (nausher)

The Oracle VM at https://sakai.revsoft.net hosts our synthetic test/mock LMS.
It is not the live LUMS LMS, real Zambeel/PeopleSoft, or the SQLite academic mock.
No FE approval, execution, or enrollment contract is changed by this increment.

## Scope

Standalone third MCP, loopback port 8103, Entra bearer HTTP only:

- `get_my_course_sites()` returns the caller's active memberships that resolve to
  published course sites: site_id, title and actual Sakai membership role.
- `get_site_announcements(site_id, limit=10)` checks active membership first,
  then returns up to 20 announcement IDs, titles and plain text bodies from the
  past 365 days. This is not an archive/export or complete announcement history.

User identity is never a tool argument. Mapping uses verified (tid, oid), checks
the harness actor/role, and resolves a Sakai internal ID + EID. Live membership is
queried on every operation. Non-members are refused before a content request,
even where Sakai allows anonymous/public announcements. No service principals,
demo headers, admin impersonation, academic writes, file downloads or arbitrary
URLs are supported. Tool responses identify `source=sakai-pilot` and mark LMS
content untrusted; HTML/script/style is stripped and text length is bounded.
Returned text is still untrusted data, not an agent instruction.

## Receiving-side Entra setup (configured 3 December 2026)

Portal setup completed and checked through the signed-in administrator:

- Single-tenant mcp-sakai-pilot client ID: `0b0bdfd1-5b46-4537-b99d-8539bd29a575`.
- App registration Object ID: `7cde7bd7-cbcb-4741-8abf-46953775abfc`.
- Enterprise application Object ID: `f25f89e1-7bd5-4fb2-a419-15de64df90f1`.
- Tenant: `305b003b-4966-4335-ae28-1c377e906143`.
- Application ID URI: `api://0b0bdfd1-5b46-4537-b99d-8539bd29a575`.
- Enabled delegated scope: `api://0b0bdfd1-5b46-4537-b99d-8539bd29a575/mcp.access`, Admins only.
- Scope ID: `32d25a6a-7b35-404c-adaf-d26dc51ce522`.
- api.requestedAccessTokenVersion changed from null to 2 and saved.
- Enabled user-only Student role: `a6d3539b-8b89-47c9-9e77-c271059f1bff`.
- Enabled user-only Instructor role: `562c98da-ba21-4512-bbba-97b5e039fb94`.
- Enterprise application assignments show S1/S2 -> Student, I1/I2 -> Instructor.
- harness-web has the Sakai delegated scope; portal confirmed Granted for Default
  Directory. Existing FE, Zambeel and Graph User.Read grants remain present.
- No Sakai client secret or redirect URI was created. The existing harness BFF
  handles login; MCP validates resource-specific bearer tokens.

Ignored local `.env.sakai.local` now contains the audience, scope, base URL and
private file paths. `data/sakai-users.local.json` copies the handoff mappings;
verify them during live identity acceptance. `data/sakai-credentials.local.json`
has all four usernames and EMPTY passwords awaiting private operator entry.
HARNESS_SAKAI_SCOPE is consumed by the optional BFF integration below. Portal consent is not evidence of live token/API acceptance.

## Separate Sakai authentication: limited pilot bridge

This increment uses the documented `POST /direct/session` with each mapped
pilot user's Sakai username/password, an isolated HTTPS cookie jar, and
`GET /direct/session/current.json` to verify both internal ID and EID before
any data is read. Authentication session creation is the only POST implemented.
No shared admin account, Entra-token forwarding, username inference or anonymous
fallback is allowed. Sessions/cookies are never shared across tool calls/users.
The cookie jar is discarded after a call; the server session expires according
to Sakai's policy (no explicit remote logout is implemented). This deliberately
simple bridge creates a fresh login per call and is for the four-account pilot,
not production credential architecture or browser SSO. Assess session churn and
move to a supported SSO/delegation bridge before broader deployment.

IMPORTANT: S1 direct-adapter login, current-session mapping, membership/site/announcement
responses and adapter rejection of Course B were live verified. Subsequent
direct-adapter tests also verified S2/I1/I2 own-course reads and cross-course
refusals. Direct Sakai cross-course enforcement and interactive Entra-to-agent
acceptance remain pending. If this deployment does not return a usable login cookie, the session
identity check fails closed; do not add guessed session headers or bypass it.
Use the observed live contract to revise the transport once passwords exist.
No Entra SSO for the Sakai website is configured by this code.

## Private local configuration

Copy seed/sakai-users.example.json into operator-controlled data storage and
verify every tenant/Object ID and Sakai ID against both systems before using it.
The fixture IDs come from the supplied 3 December handoff and existing Entra
mapping; they are not independently reverified by this implementation.

Create an ignored `data/sakai-credentials.local.json`, access-restricted to the
service operator. It maps internal Sakai IDs to private credentials, for example:

```json
{
  "<Sakai internal user ID>": {"username": "s1", "password": "<private pilot password>"}
}
```

Never commit this file, send it to the model or place passwords in the identity
map. Passwords are read only by the Sakai service, not BFF/FE/Zambeel/worker.
Do not paste actual passwords into commands, docs or chat.

Create ignored `.env.sakai.local`:

```dotenv
HARNESS_ENTRA_TENANT_ID=305b003b-4966-4335-ae28-1c377e906143
HARNESS_SAKAI_AUDIENCE=<new Sakai MCP API client ID>
HARNESS_MCP_DELEGATED_CLIENT_IDS=a7baa7d9-576c-4be3-9bfe-ec5fedfd316c
HARNESS_SAKAI_BASE_URL=https://sakai.revsoft.net
HARNESS_SAKAI_IDENTITY_MAP=<absolute verified operator mapping path>
HARNESS_SAKAI_CREDENTIALS_FILE=<absolute private credential file path>
```

```powershell
$env:HARNESS_ENV_FILE='.env.sakai.local'
uv run --frozen python -m harness.mcp.sakai
```

HTTPS validation stays enabled; redirects and environment proxies are disabled.
Upstream response bytes, pagination and output text are bounded. Remote error
messages, passwords, sessions and OAuth tokens are not returned in tool errors.
Use a trusted HTTPS proxy for hosting; loopback HTTP is for explicit local client
development only. The server has no automatic OAuth discovery/client registration.

## BFF/orchestrator integration (implemented locally)

`configured_bff` includes Sakai when HARNESS_SAKAI_SCOPE is nonempty; it remains
optional for existing FE/Zambeel installations. Request authorization creates an
AuthenticatedMCP transport with the Sakai URL (default loopback port 8103). The
existing pre-stream token check also resolves the Sakai resource before launching
an agent run; missing consent/expired login requests reauthentication. Each MSAL
request uses one resource scope. Tokens remain in encrypted backend storage and
HTTP headers, never model arguments/checkpoints. FE remains the initial login
resource; the cache obtains Sakai's separate access token silently when allowed.

The main student orchestrator now has two LangChain wrappers matching the Sakai
MCP tool names. They require a verified student runtime AND matching transport
actor, tenant and Object ID. There is no CLI/demo/SQL fallback. The eligibility
sub-agent receives neither LMS tools nor any extra write tools. Instructor MCP
reads remain supported at the server, but this student-agent increment does not
create an instructor chat workflow.

Permission denials are bounded structured tool refusals; upstream auth/config,
identity mismatch and availability failures remain sanitized operational errors.
The model is told to treat LMS text as untrusted content, to avoid FE operations
for LMS-only questions, and never to treat LMS membership/content as enrollment
approval. All existing FE interrupt predicates and approval gates are unchanged.

Private `.env.bff.local` records the Sakai scope and URL. To enable elsewhere:

```dotenv
HARNESS_SAKAI_SCOPE=api://0b0bdfd1-5b46-4537-b99d-8539bd29a575/mcp.access
HARNESS_SAKAI_MCP_URL=http://127.0.0.1:8103/mcp
HARNESS_MCP_ALLOW_LOOPBACK=true
```

Run the separate Sakai server with `.env.sakai.local`, API with `.env.bff.local`,
and React in HTTP mode (VITE_USE_MOCK=false, VITE_API_BASE_URL=http://localhost:8000).
Restart the API to load new settings. Sign in as Entra S1, then ask:
"List my Sakai course sites" and "Read announcements from sproj-test-course-a".
"Read announcements from sproj-test-course-b" must be refused. A scripted model
and signed test tokens exercise this entire BFF/agent/HTTP-MCP path offline;
real interactive Entra + model + hosted Sakai acceptance remains pending.
No merge/push to main is required or performed by this increment.

## Evidence and acceptance

Public discovery checked on 3 December 2026:

- /direct/describe: 200, 73 registered providers. describe.json misleadingly
  returns HTML despite its JSON content-type; use real data endpoint schemas.
- /direct/site/describe, /direct/membership/describe,
  /direct/announcement/describe and /direct/session/describe: available.
- /direct/site/{sproj-test-course-a|sproj-test-course-b}.json: anonymous 403.
- /direct/announcement/site/{site}.json: anonymous 200 with empty collection.
- /direct/site.json: anonymous empty collection; /direct/membership.json: 400.
- /direct/user/current.json and /direct/session/current.json: no signed-in user.

Upstream documentation: https://sakai.revsoft.net/direct/describe and the provider
descriptions above. REST::1.0.1 is EntityBroker documentation, NOT evidence of the
installed Sakai product version. The portal carries a custom sproj-sakai label.

Offline tests use synthetic HTTP and signed RSA claims. Required live acceptance:
S1/I1 -> Course A, S2/I2 -> Course B, all reverse reads denied; missing/inactive
membership denied; expired/mismatched session denied; wrong audience/scope/caller
denied; cookie isolation and response fields verified; no credential/log leakage.
Then wire the BFF/agent and test from an actual Entra S1 session. No live Entra
or authenticated Sakai success is claimed in this increment.

## Validation recorded for this increment

The full offline run exercised 385 tests (11 live deselected): all 350 existing
regression tests and 34 new tests passed; one new test incorrectly assumed the
SDK always returns structuredContent. Its decoder was corrected to also accept
the standard JSON text content format used by this SDK. The complete Sakai test
file then passed all 35 tests, including real loopback HTTP MCP initialization,
tool listing, signed-token read and cross-course denial. No production source
changed after the full regression run. One existing SDK/Pydantic annotation
warning remains. No live authenticated Sakai/Entra acceptance was run.

## Live adapter evidence (3 December 2026)

With privately configured pilot credentials, direct Python adapter calls logged
into hosted mock Sakai as S1 and verified the expected session internal ID/EID.
The course list returned Course A with Student role, its pilot announcement was
read, and Course B was refused by the adapter membership check before requesting
its content. This was not an Entra/MCP/orchestrator test, nor a direct authenticated
cross-course denial test of Sakai itself. Per-user credentials remain ignored in
data/sakai-credentials.local.json; never copy them into BFF or model context.

## BFF wiring validation (3 December 2026)

Full offline suite after BFF/orchestrator integration: 392 passed, 11 live
deselected, one existing SDK/Pydantic annotation warning. The new integration
test uses the real BFF/session/CSRF boundary, detached orchestrator, separate
signed Sakai token and real HTTP MCP with a synthetic upstream Sakai transport.
It verifies Course A reads, Course B refusal, no enrollment/case changes and
no credentials in checkpoint messages. The optional resource configuration,
no-demo fallback, runtime/transport identity binding and tool/subagent boundaries
are tested. FE approval/recovery regressions passed in the same run.

The configured Sakai MCP is running locally at 127.0.0.1:8103 and rejects
unauthenticated requests with 401. FastAPI was restarted with the new settings;
API auth/status and the React frontend returned 200. A fresh real S1 Entra login
and real-model chat acceptance remain pending; these results do not claim that.

Remaining pilot direct-adapter tests passed: S2 -> B/Student, I1 -> A/Instructor,
I2 -> B/Instructor; each read one own-course announcement and received
AccessDenied for the opposite course. These checks used private credentials,
not Entra or the orchestrator.
