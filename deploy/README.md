# Fall-Final hosted test deployment

Public URL: https://app.revsoft.net. Existing Sakai: https://sakai.revsoft.net.
This is a test deployment with synthetic academic data, not university enrollment.

## Layout

- `/opt/sproj/releases/20261206-01`: initial release, installed from tracked source plus deployment files and locally built frontend.
- `/opt/sproj/current`: release symlink. `.venv` is release-specific, Python 3.12.16 installed under `/var/lib/sproj/runtime`; OS Python unchanged.
- `/etc/sproj/{bff,fe,zambeel,sakai,worker}.env`: private dotenv configuration (root:sproj, 0640).
- `/etc/sproj/`: private identity maps, Sakai credentials and fresh session encryption key. Never add to Git or print in logs.
- `/var/lib/sproj/data/`: shared harness SQLite DB, auth DB, checkpoints and memory store. Fresh hosted seed; local acceptance cases were not copied.
- `sproj-{bff,fe,zambeel,sakai,worker}.service`: unprivileged service account, restart-on-failure, boot enabled, read-only filesystem except `/var/lib/sproj`.
- Apache `sproj-http` and `sproj-https`: TLS, static frontend, `/auth/` and `/api/` proxy to loopback BFF, extended proxy timeout for streaming. Access format omits query strings.
- MCP ports 8101–8103 and BFF 8000 bind loopback only. Worker runs continuously; no manual `--once` needed.
- Certbot webroot `/var/www/sproj-acme`, certificate `app.revsoft.net`, renewal reload hook `/etc/letsencrypt/renewal-hooks/deploy/sproj-apache-reload`.

## Identity configuration

Entra application `harness-web` must have Web redirect URI `https://app.revsoft.net/auth/callback`. Keep localhost registration for local development. Server uses hosted frontend origin and secure cookies. Do not change app secrets merely to deploy. Ammar confirmed the Authentication screen lists the hosted callback alongside localhost. Signed-in login still requires verification; a redirect to Microsoft does not prove sign-in succeeds.

## Build and release

```sh
VITE_USE_MOCK=false VITE_API_BASE_URL=https://app.revsoft.net npm run build --prefix frontend
# On VM, in a NEW release directory owned by sproj:
sudo -u sproj env UV_PYTHON_INSTALL_DIR=/var/lib/sproj/runtime /opt/sproj/bin/uv sync --frozen --no-dev --python 3.12
```

Copy only tracked code and frontend/dist; never copy local `.env`, databases, logs or node_modules. Set `HARNESS_DB`, `HARNESS_AUTH_DB`, `HARNESS_STORE`, `HARNESS_CHECKPOINT_DB` to persistent `/var/lib/sproj/data` paths and `HARNESS_RESOURCE_ROOT=/opt/sproj/current`. The checkpoint env setting is supported by this deployment change; resource-root override ensures rules/skills resolve independently of Python installation layout.

First initialization only: seed a nonexistent hosted DB using `scripts/seed.py` with the FE dotenv file. **Never use `--reset` on retained state.** Existing signing/encryption keys must stay paired with retained state.

## Operations and rollback

```sh
sudo systemctl status sproj-bff sproj-fe sproj-zambeel sproj-sakai sproj-worker
sudo journalctl -u sproj-bff -u sproj-worker --since '10 minutes ago'
sudo apache2ctl configtest
curl -fsS https://app.revsoft.net/auth/status
```

Treat journal output as private; sanitize before sharing. Do not display environment variables or token-bearing URLs. On release updates, stop harness services during the state backup/symlink switch, take a consistent SQLite backup (including all auth/checkpoint/store state), preserve `/etc/sproj`, switch `current` to the tested new release, restart and verify. Never mix a database restore with different signing/encryption keys. Roll back the symlink only when schema compatibility is confirmed; restore coordinated state backups if migrations require it. This first deployment has no older hosted release to roll back to: stop the five services and disable only the `sproj-*` Apache sites to withdraw it; preserve storage. Do not stop Sakai/Tomcat/MariaDB.

## Initial evidence and remaining gates

Verified 6 December 2026: all five services active; loopback binds; unauthenticated `/auth/status` returns BFF mode; frontend and Sakai `/portal` return 200 over valid HTTPS. Certificate expires 5 March 2027. VM startup and Apache syntax checks passed. These checks do not prove authenticated streaming, Microsoft callback acceptance, model calls, worker enrollment or failure recovery.

Next: complete Entra callback registration, real hosted sign-in/streaming, notifications/read persistence, approval and rejection, direct cross-course/unauthorized-decision checks, cancellation, and controlled restart/retry/ambiguous-response tests with no duplicate enrollment. Record results in `docs/FALL-FINAL-CONTEXT.md`.
