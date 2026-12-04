# Sakai VM, Entra mapping, and sproj_harness handoff

**As of:** 3 December 2026 (Asia/Karachi)  
**Scope:** What was verified in this chat, the `main` and `nausher` repository branches, and what remains to connect student Entra accounts to Sakai accounts.  
**Status convention:** **Verified** means checked on the VM or in repository code; **planned** means discussed but not implemented; **unverified** means no end-to-end check was performed.

## 1. Purpose and current status

The intended outcome is for each student to sign in with a Microsoft Entra account and reach the correct existing or newly provisioned Sakai LMS account. The [sproj_harness repository](https://github.com/SJK159/sproj_harness) is a separate force-enrollment agent prototype. The `nausher` branch now adds Entra sign-in and mapping to **harness demo actors**, but academic data remains synthetic mock Zambeel and there is still no Entra-to-Sakai mapping or live Sakai adapter. [Branch overview](https://github.com/SJK159/sproj_harness/blob/nausher/README.md) · [Integration status](https://github.com/SJK159/sproj_harness/blob/nausher/docs/entra-mcp.md)

| Item | Status | Evidence / implication |
| --- | --- | --- |
| SSH access to VM as `ubuntu` | **Verified** | Connected and ran `whoami` and `hostname`; VM identified itself as `sakai-vm`. |
| Sakai web stack | **Verified** | Apache, Tomcat, and MariaDB running; local HTTP and HTTPS returned 200. |
| Student accounts in Sakai | **Pilot created and verified** | The initial three users were `admin`, `datest`, and `postmaster`. Four synthetic S1/S2/I1/I2 accounts were subsequently created; see section 11. This is not an imported student roster. |
| Entra SSO on the VM | **Not found in checked configuration** | The active `/opt/tomcat/sakai/sakai.properties` contained database and server settings, with no Entra/SAML/OIDC authentication properties. This alone does not rule out all other integration locations. |
| Entra ↔ harness demo actors | **Implemented in `nausher` code; live acceptance pending** | Example mapping contains S1, S2, I1, and I2; this is not an LMS account map. |
| Entra ↔ Sakai mappings | **Planned** | No Sakai mapping import or SSO integration has been implemented in this chat. |
| Nausherwan VM account and supplied SSH key | **Verified present** | Account `nausherwan` exists; its `authorized_keys` fingerprint matches the public key supplied in chat. Actual login from Nausherwan's computer has not been tested. |
| Changes made by this assistant to VM | **Verified** | Corrected Tomcat's HTTPS reverse-proxy connector metadata and restarted Tomcat; created four synthetic Sakai users, two sites, four memberships, and two announcements through Sakai administration. See section 11. The collaborator account/key was already present. |

## 2. VM inventory

### Connection and host

```bash
ssh -i ~/.ssh/sproj_oci ubuntu@140.245.2.241
```

- Public IP: `140.245.2.241`.
- Hostname: `sakai-vm`.
- Apache `ServerName`: `sakai.revsoft.net`.
- OS: Ubuntu 20.04.6 LTS, x86-64, Oracle 5.15 kernel, KVM VM.
- Local SSH key path used for inspection: `~/.ssh/sproj_oci`. The private key contents were not copied into this document.
- Apache proxies `/` to `http://127.0.0.1:8080/` and uses a Let's Encrypt certificate path for `sakai.revsoft.net`.

### Applications, resources, and network

- `/opt/tomcat` points to Apache Tomcat 9.0.123. Its `webapps/` and `components/` directories contain Sakai modules, including portal, gradebook, assignment, calendar, sections, and other tools.
- Apache 2, Tomcat (`tomcat.service` described as **Tomcat 9 (Sakai)**), and MariaDB 10.3.39 were active at the last check.
- `/var/www/html/index.html` and `/var/www/sakai/index.html` exist. Apache's configured reverse proxy sends the main host to Tomcat.
- Local checks on the VM: `http://localhost/` → HTTP 200; `https://localhost/` → HTTP 200. These checks do not establish the public site's login behavior.
- Main filesystem at inspection: 97 GB total, 12 GB used, 85 GB available (13% used). Memory: 11 GiB total, 7.6 GiB available. Swap: 4 GiB.
- Listening sockets observed: SSH 22, HTTP 80, HTTPS 443; Tomcat 8080 on loopback; MariaDB 3306 on loopback; also 111, 10800, and 11211 listening. External reachability of those sockets was not tested.
- At inspection, the VM had been up about 30 days with very low load.

### Sakai account data inspected

- MariaDB database: `sakai`.
- `SAKAI_USER` stores Sakai internal `USER_ID`, email, names, type, and other user fields.
- `SAKAI_USER_ID_MAP` maps internal `USER_ID` to the unique external ID (`EID`).
- Both tables had 3 rows at the initial check. Four synthetic pilot accounts were later added through Sakai administration; their verified IDs are recorded in section 11. No real student roster was exported.
- The active Sakai properties file had 10 active settings, covering server URL/ID and database connection. Its secret values were not read into this handoff.

## 3. SSH access for Nausherwan

The supplied `ssh-ed25519` public key has fingerprint:

```text
SHA256:FNMwDDNnJw4CAq6tyuuQUw15xykGuxYYqwYsxZj8L84
```

On the VM, `nausherwan` exists with home directory `/home/nausherwan` and `/bin/bash`; its `authorized_keys` contains a key with the same fingerprint. Nausherwan should connect from the computer holding the **matching private key**:

```bash
ssh nausherwan@140.245.2.241
```

If SSH asks `Enter passphrase for key ...`, that passphrase was chosen when the private key was created; there is no server default and the public key cannot reveal it. If it is unknown, Nausherwan must create a new key pair and provide the replacement public key. If SSH instead asks for `nausherwan@140.245.2.241's password`, that is a different prompt and the matching key should be checked. A successful login by this account and any `sudo` rights are **unverified**.

## 4. Repository `main` baseline: `SJK159/sproj_harness`

**Source:** [GitHub repository](https://github.com/SJK159/sproj_harness), default branch `main` at the time of inspection. The source was read through the connected GitHub integration; its test suite was not run in this chat. This section describes the `main` baseline; section 10 describes the newer `nausher` branch.

### What it does

- Python 3.11+ application using `deepagents` / LangGraph, FastAPI, SQLite, and a React/Vite frontend. [Project configuration](https://github.com/SJK159/sproj_harness/blob/main/pyproject.toml) · [Frontend README](https://github.com/SJK159/sproj_harness/blob/main/frontend/README.md)
- A student asks for force enrollment. The agent checks deterministic mock eligibility, requests student confirmation, waits for an instructor decision, then executes a mock enrollment after a signed, single-use approval check. Case transitions are audited and paused runs use persistent checkpoints. [Repository overview](https://github.com/SJK159/sproj_harness/blob/main/CLAUDE.md) · [Build plan](https://github.com/SJK159/sproj_harness/blob/main/docs/build-plan.md)
- Mock Zambeel academic data and workflow records live in local SQLite; seeded student IDs include `S1`–`S9` and filler records. These IDs are demo identifiers, not Entra or Sakai IDs. [Mock schema](https://github.com/SJK159/sproj_harness/blob/main/src/harness/mock_zambeel/schema.sql)
- The frontend uses an in-browser mock by default. `VITE_USE_MOCK=false` switches it to the local FastAPI API. [Frontend README](https://github.com/SJK159/sproj_harness/blob/main/frontend/README.md)
- The repository has tests and an acceptance report. The report says its demo scenarios passed; this chat did **not** independently execute those tests. [Acceptance report](https://github.com/SJK159/sproj_harness/blob/main/docs/acceptance-report.md)

### Authentication and deployment limits

- The FastAPI server is explicitly a **local demo**: it trusts the student or instructor ID sent in requests, and its launcher binds to `127.0.0.1:8000`. [API identity note](https://github.com/SJK159/sproj_harness/blob/main/src/harness/api/app.py#L1-L14) · [API launcher](https://github.com/SJK159/sproj_harness/blob/main/src/harness/api/__main__.py)
- The MCP services use `X-Demo-Actor` / `X-Demo-Role` as claims, not authenticated identity, and bind to loopback. The FE-to-Zambeel service key protects internal calls but does not authenticate students. [MCP identity middleware](https://github.com/SJK159/sproj_harness/blob/main/src/harness/mcp/security.py) · [Local MCP documentation](https://github.com/SJK159/sproj_harness/blob/main/docs/local-mcp.md)
- The repository explicitly excludes live Entra, Sakai LMS, and PeopleSoft integration from its current scope. There is no evidence from the checked VM inventory that this repository is deployed on that VM. [Repository overview](https://github.com/SJK159/sproj_harness/blob/main/CLAUDE.md) · [Local MCP documentation](https://github.com/SJK159/sproj_harness/blob/main/docs/local-mcp.md)

## 5. FastAPI HTTP endpoints in the `main` baseline

These are **repository-defined local demo endpoints**, not confirmed live endpoints on `sakai-vm`. Default base URL when run locally: `http://127.0.0.1:8000`. `POST` message, resume, and instructor decision calls stream Server-Sent Events (SSE). Source: [API routes](https://github.com/SJK159/sproj_harness/blob/main/src/harness/api/app.py#L188-L338).

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/students` | List demo students. |
| GET | `/api/instructors` | List demo instructors. |
| GET | `/api/students/{student_id}/profile` | Get mock student profile. |
| GET | `/api/students/{student_id}/sessions` | List that student's chat sessions. |
| GET | `/api/students/{student_id}/cases` | List that student's force-enrollment cases. |
| GET | `/api/students/{student_id}/memory` | Get that student's case notes. |
| GET | `/api/students/{recipient_id}/notifications` | Get student or instructor notifications. |
| POST | `/api/notifications/read` | Mark notification IDs read; body: `{"ids": [1, 2]}`. |
| POST | `/api/sessions` | Create a session; body: `{"student_id": "S1"}`. |
| GET | `/api/sessions/{session_id}/messages` | Get session message history. |
| POST | `/api/sessions/{session_id}/messages` | Send a student message; body: `{"student_id": "S1", "text": "..."}`; SSE response. |
| POST | `/api/sessions/{session_id}/resume` | Resume a pause; body includes `student_id` plus `decision` (`approve` / `reject`) or `answer`; SSE response. |
| POST | `/api/sessions/{session_id}/stop` | Stop a running session. |
| GET | `/api/cases/{case_id}` | Get one case's detail. |
| GET | `/api/instructors/{instructor_id}/pending` | List cases awaiting that instructor. |
| GET | `/api/instructors/{instructor_id}/decided` | List that instructor's decided cases. |
| POST | `/api/cases/{case_id}/decision` | Record instructor decision; body includes `instructor_id`, `decision`, optional `reason`; SSE response. |

Request body models are in [app.py](https://github.com/SJK159/sproj_harness/blob/main/src/harness/api/app.py#L55-L77). The current API's ownership checks compare against **client-supplied IDs**, so they do not establish real user authentication.

## 6. Optional local MCP endpoints and tools in `main`

These are also **local prototype endpoints**, not verified services on the Sakai VM. [Local MCP documentation](https://github.com/SJK159/sproj_harness/blob/main/docs/local-mcp.md#L39-L54)

| Endpoint | Service | Tools |
| --- | --- | --- |
| `http://127.0.0.1:8101/mcp` | Force-enrollment service | `prepare_case`, `confirm_case`, `submit_case`, `execute_enrollment`, `decide_case`, `get_my_cases`, `get_case_status`, `notify_student`. |
| `http://127.0.0.1:8102/mcp` | Mock Zambeel service | Public read tools: `get_my_profile`, `get_my_enrollments`, `list_offerings`, `list_sections`, `check_my_eligibility`, `scan_my_fe_options`. Service-only tools: `get_section`, `course_details`, `eligibility_record`, `enrollment_result`, `enroll`. |

The MCP service exposes a `force_enroll(school, course, section)` prompt template. The frontend does not have a `/fe` dropdown for it. Direct calls use demo actor/role headers and must remain local until real authentication is added. [FE MCP code](https://github.com/SJK159/sproj_harness/blob/main/src/harness/mcp/fe.py) · [Zambeel MCP code](https://github.com/SJK159/sproj_harness/blob/main/src/harness/mcp/zambeel.py) · [MCP usage](https://github.com/SJK159/sproj_harness/blob/main/docs/local-mcp.md#L87-L115)

## 7. Entra account → Sakai account mapping design

**This section is a proposed Sakai design, not an implemented Sakai feature.** The `nausher` branch already implements a related `(tenant ID, Object ID) → harness actor ID` mapping for its mock workflow; see section 10.

1. Obtain the authoritative student roster with a stable institutional student number. Determine whether that same number exists on every relevant Entra account (for example, as a maintained directory attribute).
2. Export Entra **tenant ID**, **user object ID**, and student number. Microsoft describes the object ID as an immutable account identifier; email and UPN can change and should not be permanent join keys. [Microsoft ID token guidance](https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference)
3. For Sakai, decide the target account's external ID (`EID`), ideally the authoritative student number for newly provisioned accounts. Retain the correct existing Sakai account where activity already exists. Sakai distinguishes EID from its internal user ID. [Sakai SIS documentation](https://sakaiproject.atlassian.net/wiki/spaces/IMSES/pages/7148208416/Simple%2BSakai%2BSIS%2BServices)
4. Validate a one-to-one match by student number. Stop and review missing, duplicate, or conflicting records. Do not auto-link accounts by display name or email alone.
5. Persist a mapping such as `(entra_tenant_id, entra_object_id) → sakai_user_id`, with uniqueness constraints on both sides and an audit trail for corrections. Provision Sakai users through a supported Sakai integration rather than writing directly into Sakai's core tables.
6. Configure Entra sign-in for the application and make the Sakai integration validate the incoming token/assertion before resolving the mapping. Entra SAML claims can be configured in its Enterprise Application settings, but the exact claim and protocol depend on the integration selected. [Microsoft SAML claims configuration](https://learn.microsoft.com/en-us/entra/identity-platform/saml-claims-customization)
7. Test one new student, one existing Sakai student, a duplicate/mismatch, and a disabled account before bulk rollout. Ensure the authenticated identity, rather than a request body field, sets the student context in `sproj_harness` if it is connected later.

### Inputs still needed

- The authoritative roster source and the exact student-number field.
- The Entra tenant and which Entra attribute currently holds the student number, if any.
- Whether real students already have Sakai records with coursework/enrollments elsewhere. This VM initially had three user records; the four additional records are synthetic pilot accounts.
- The intended Sakai sign-in integration method and who administers Entra Enterprise Applications.
- Whether `sproj_harness` is meant to work with the Sakai LMS, the real Zambeel/PeopleSoft system, or both. Its current force-enrollment data model is Zambeel-like and separate from Sakai.

## 8. Work completed in this chat

1. Established SSH access to `140.245.2.241` as `ubuntu` using the available `sproj_oci` key and confirmed hostname `sakai-vm`.
2. Inspected VM OS, resource use, storage, active services, directories, Sakai deployment, listening ports, Apache routing, and local web responses.
3. Checked Sakai database table structure and **aggregate** user counts without exporting student identities or database secrets.
4. Explained separate SSH access for Nausherwan; later verified that the account and supplied public key fingerprint are present. Did not test login from Nausherwan's computer.
5. Explained a proposed Entra-to-Sakai mapping workflow; **did not** create or import Sakai mappings or configure Sakai SSO.
6. Inspected both `main` and `nausher` branches of `SJK159/sproj_harness`, including auth, FastAPI, MCP, worker, docs, and example mappings. **Did not** clone, edit, deploy, or run tests for the repository.
7. Repaired the public Sakai login form's HTTPS target, then created and verified the synthetic pilot described in section 11.

## 9. Immediate next steps

1. Confirm the roster and Entra student-number attribute; produce a dry-run match report with counts of exact, missing, and duplicate matches.
2. Decide whether Sakai accounts will use student number as EID and how any existing Sakai accounts will be retained.
3. Use the `nausher` branch's authenticated harness design as input, then implement the separate Entra-to-Sakai map and Sakai API/SSO integration. Keep demo-mode API and MCP endpoints on loopback.
4. Assign pilot login credentials through the private channel, obtain the verified Entra tenant and Object IDs, and create the Entra-to-Sakai mapping. Verify that each Entra sign-in lands in the intended Sakai account and that cross-course access is denied. Only then perform a bulk import.

## 10. `nausher` branch update

**Comparison checked:** [`main...nausher`](https://github.com/SJK159/sproj_harness/compare/main...nausher). At inspection, `nausher` was five commits ahead and zero behind `main`, ending at commit `e7e3ad634feee8dfc7fa8dc3b42988ec1593bf34`. This branch includes work from multiple contributors; its final commit is attributed to Nausherwan. Its `README.md` still calls itself the `ammar` branch, so the actual branch name and code are the authority for this handoff. [Branch README](https://github.com/SJK159/sproj_harness/blob/nausher/README.md)

### Added capabilities

- **Backend-managed Entra login:** MSAL authorization-code flow, backend token cache, opaque HttpOnly browser session cookie, CSRF checks, and mapped internal actor identity. The separate `entra` mode verifies a bearer access token and is not the selected browser login mode. [BFF code](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/api/bff.py) · [API authorization](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/api/auth.py)
- **Example identity map:** `seed/entra-users.example.json` contains four mappings to **mock harness actors**: students `S1` and `S2`, instructors `I1` and `I2`. Each key is `(tenant_id, object_id)` and the value is an `actor_id` and role. These are not Sakai internal IDs or EIDs. [Example map](https://github.com/SJK159/sproj_harness/blob/nausher/seed/entra-users.example.json)
- **Authenticated MCP receiving side:** FE and mock Zambeel verify resource-specific Entra bearer tokens, delegated scope/role, calling client, and service application permissions. Demo header auth remains a separate local mode. [MCP verifier](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/mcp/entra.py) · [MCP runbook](https://github.com/SJK159/sproj_harness/blob/nausher/docs/entra-mcp.md)
- **Durable approved-case worker:** a leased job runner uses an app-only FE token to call `execute_approved_case(case_id)`; it does not invoke the model or impersonate a student. Its design assumes shared local case/outbox storage on one VM. [Worker](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/worker.py) · [Worker handoff](https://github.com/SJK159/sproj_harness/blob/nausher/docs/worker-handoff.md)
- **Frontend:** authenticated mode uses backend cookies/CSRF and hides demo identity switching. [Frontend auth client](https://github.com/SJK159/sproj_harness/blob/nausher/frontend/src/api/auth.ts) · [Branch frontend README](https://github.com/SJK159/sproj_harness/blob/nausher/frontend/README.md)

### Additional HTTP routes on `nausher`

All 17 `/api/...` routes in section 5 remain in the branch, subject to its authorization mode. The branch adds these routes. In BFF mode, `/auth/status` reports session state; in demo mode, the API supplies a demo status route. [Branch API](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/api/app.py) · [BFF router](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/api/bff.py#L174-L241)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/auth/login` | Start backend-managed Microsoft sign-in. |
| GET | `/auth/callback` | Complete the Entra authorization-code callback. |
| GET | `/auth/status` | Return authenticated session/actor status or unauthenticated status. |
| POST | `/auth/logout` | End the local session; requires CSRF protection. |
| GET | `/api/me` | Return the verified harness actor and role in authenticated modes. |

### Additional MCP tools on `nausher`

- FE adds **`execute_approved_case(case_id)`**, restricted to the approved worker application permission. [FE tools](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/mcp/fe.py#L76-L91)
- Mock Zambeel adds service-only **`get_student_record(subject_id)`** and **`academic_catalogue()`**. [Zambeel tools](https://github.com/SJK159/sproj_harness/blob/nausher/src/harness/mcp/zambeel.py#L58-L76)
- MCP URLs remain `/mcp` on their configured services; any hosted public URLs were not verified in this chat. [MCP runbook](https://github.com/SJK159/sproj_harness/blob/nausher/docs/entra-mcp.md)

### Verification boundary and remaining work

- The branch documents offline/mocked authentication and worker tests. **This chat has not run those tests.** Its own runbook says a full live Microsoft sign-in, hosted acceptance, and real PeopleSoft/Sakai integration have not been completed. [Branch README](https://github.com/SJK159/sproj_harness/blob/nausher/README.md#L151-L162) · [MCP runbook](https://github.com/SJK159/sproj_harness/blob/nausher/docs/entra-mcp.md#L135-L163)
- Portal app registration permissions, consent, credentials, live callback/token issuance, and an end-to-end worker run still need acceptance evidence. [MCP prerequisites](https://github.com/SJK159/sproj_harness/blob/nausher/docs/entra-mcp.md#L8-L34)
- Sakai SSO, Sakai REST/MCP contract, and mapping to Sakai internal user IDs/EIDs are separate work. The branch crosswalk assigns Sakai preparation to Hussain and marks these milestones unverified. [Infrastructure crosswalk](https://github.com/SJK159/sproj_harness/blob/nausher/docs/infrastructure-crosswalk.md)

## 11. Sakai pilot created after branch review

The initial inventory found `admin`, `datest`, and `postmaster`. `datest` already belonged to many demo sites, so it was unsuitable for an isolated A/B permission test. After action-time approval, four new synthetic, enabled, `registered` accounts were created through Sakai's Users administration. Sakai normalized the entered EIDs to lowercase. Their verified IDs and memberships are:

| Pilot identity | Sakai EID | Sakai internal user ID | Site ID | Exact role |
| --- | --- | --- | --- | --- |
| S1 | `s1` | `db6426cb-ad9c-4c3d-ab21-3b65d704963d` | `sproj-test-course-a` | Student |
| S2 | `s2` | `136cc0f6-0ced-44e3-a037-b23c5228acf1` | `sproj-test-course-b` | Student |
| I1 | `i1` | `da972dcc-32f7-4fbb-8c30-cb778e3c7415` | `sproj-test-course-a` | Instructor |
| I2 | `i2` | `1e5a20e7-e78c-459f-92a3-c6d1aba04f95` | `sproj-test-course-b` | Instructor |

Both sites are published `course` sites, with joining disabled and public viewing disabled:

| Course | Site ID and URL | Sample announcement |
| --- | --- | --- |
| Test Course A | [`sproj-test-course-a`](https://sakai.revsoft.net/portal/site/sproj-test-course-a) | `Pilot announcement — Test Course A`; site members only; no email notification. |
| Test Course B | [`sproj-test-course-b`](https://sakai.revsoft.net/portal/site/sproj-test-course-b) | `Pilot announcement — Test Course B`; site members only; no email notification. |

The Sakai **User Membership** administration view was checked for each pilot account. It showed exactly one pilot site per account, with the roles above, `Published` site status, and `Active` user status. In particular, S2 and I2 had no membership in A, and S1 and I1 had no membership in B. Direct sign-in and cross-course API access were subsequently tested for all four accounts, as recorded below.

**Credentials were set privately by Hussain; Entra mapping remains pending.** A read-only database check on 3 December 2026 confirmed a nonempty stored password value for all four pilot accounts, without reading or displaying the values. All four portal logins and API permissions were subsequently verified as described below. No credentials are stored in this file. The Entra tenant ID and each pilot Object ID must be verified before creating any Entra-to-Sakai link; the `nausher` branch's S1/S2/I1/I2 example mapping refers to mock harness actors, not these Sakai user IDs.

### HTTPS login correction

The public portal is `https://sakai.revsoft.net/portal`. Its login form initially targeted HTTP despite the HTTPS page. Tomcat's loopback connector was updated with `proxyName="sakai.revsoft.net"`, `proxyPort="443"`, `scheme="https"`, and `secure="true"`; a backup was saved as `/opt/tomcat/conf/server.xml.bak-20261203142553`, and Tomcat was restarted. **Verified after restart:** the login form action is HTTPS, the portal returned HTTP 200, and the supplied admin login opened Administration Workspace. [Tomcat connector documentation](https://tomcat.apache.org/tomcat-9.0-doc/config/http.html)

## 12. Read-only Sakai API discovery

The deployed `portal-charon` and `direct` Maven package metadata both report **Sakai 25.2**. `/opt/tomcat/webapps/direct.war` is installed. The instance's `/direct/site/describe`, `/direct/announcement/describe`, and `/direct/session/describe` each returned HTTP 200. The [Sakai site](https://trunk-maria.nightly.sakaiproject.org/direct/site/describe), [announcement](https://trunk-maria.nightly.sakaiproject.org/direct/announcement/describe), [membership](https://trunk-maria.nightly.sakaiproject.org/direct/membership/describe), and [session](https://trunk-maria.nightly.sakaiproject.org/direct/session/describe) descriptions document these EntityBroker routes.

| Read-only request | No session | Existing admin browser session | Observed result |
| --- | --- | --- | --- |
| `GET /direct/site/sproj-test-course-a.json` | 403 | Successful JSON response | Site title, ID, published/joinable/public status, pages, and available roles. |
| `GET /direct/site/sproj-test-course-a/memberships.json` | 403 | Successful JSON response | Admin, I1 (`Instructor`), and S1 (`Student`) memberships. |
| `GET /direct/announcement/site/sproj-test-course-a.json?n=10&d=30` | 200, empty collection | Successful JSON response | Course A's sample announcement title and body. |
| `GET /direct/announcement/site/sproj-test-course-b.json?n=10&d=30` | 200, empty collection | Successful JSON response | Course B's sample announcement title and body. |

The unauthenticated checks were made over HTTPS to loopback on the VM. The initial authenticated checks used the existing logged-in Sakai administrator browser session and the public HTTPS host. Pilot-user browser sessions were then tested separately as described below. Sakai's [cURL guidance](https://sakaiproject.atlassian.net/wiki/spaces/QA/pages/32361152542/How%2Bto%2Buse%2BcURL%2Bwith%2BSakai) describes using a session cookie for subsequent `/direct` calls; the [session API description](https://trunk-maria.nightly.sakaiproject.org/direct/session/describe) also documents session creation. **A fresh machine-to-machine authentication flow has not yet been verified.** Do not put passwords in URL query strings or logs.

For the first read-only MCP, `GET /direct/site.json` is documented to list sites accessible to the *current Sakai user*, and `GET /direct/membership.json` is documented to list that user's memberships by default. If the adapter uses a service credential, those endpoints will reflect the service account's rights, not S1's; it must resolve the verified Entra identity to S1's internal Sakai ID and enforce membership before reading announcements. The response from `/direct/announcement/site/{siteId}.json` can be 200 with an empty collection for an unauthenticated caller, so that status alone is not proof of access. The exact adapter-to-Sakai authentication method and least-privilege service role still need design and verification. [Site API](https://trunk-maria.nightly.sakaiproject.org/direct/site/describe) · [Membership API](https://trunk-maria.nightly.sakaiproject.org/direct/membership/describe) · [Announcement API](https://trunk-maria.nightly.sakaiproject.org/direct/announcement/describe)

### Pilot user API checks after private sign-in

Hussain signed in through the Sakai portal as I2, S1, S2, and I1. The account identity was visible in each portal session. API requests then used that same browser session and a fresh URL for each identity:

| User | `GET /direct/membership.json` | Assigned site and announcement | Opposite site and announcement |
| --- | --- | --- | --- |
| I2 | Listed only Course B, `Instructor` | Course B site and sample announcement loaded | Course A site and announcement both returned 403 |
| S1 | Listed only Course A, `Student` on a fresh URL | Course A site and sample announcement loaded | Course B site and announcement both returned 403 |
| S2 | Listed only Course B, `Student` on a fresh URL | Course B site and sample announcement loaded | Course A site and announcement both returned 403 |
| I1 | Listed only Course A, `Instructor` on a fresh URL | Course A site and sample announcement loaded | Course B site and announcement both returned 403 |

After switching from I2 to S1, the first browser navigation to the previously visited exact `/direct/membership.json` URL displayed I2's earlier JSON. A fresh URL with a harmless query parameter returned S1's correct membership. This is an observed stale browser response, **not evidence that Sakai authorized S1 to read I2's data from the server**. An unauthenticated announcement response carried `Cache-Control: max-age=600`; the cache behavior of authenticated responses has not been measured. Use fresh requests and review cache headers in the adapter's HTTP client and test harness, especially when switching identities. Do not rely on a browser's cached page as an authorization result.

**Next acceptance check:** verify the Entra tenant and Object IDs before linking these Sakai IDs to the harness actors. Then confirm the Entra S1 harness login and design and test adapter-to-Sakai authentication before implementing the read-only Sakai MCP. These remain separate, unverified milestones.

