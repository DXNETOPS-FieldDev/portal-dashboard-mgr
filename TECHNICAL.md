# NetOps Portal Dashboard Manager — Technical Reference

This document describes how the NetOps Portal Dashboard Manager works, what it needs in order to run, and the Portal behaviours it was built around. It's for the people who deploy, secure, troubleshoot, or extend it. For day-to-day use, see [USER_GUIDE.md](USER_GUIDE.md); for deployment steps and the API summary, see [README.md](README.md).

## Contents

1. [Overview](#1-overview)
2. [Requirements](#2-requirements)
3. [Architecture](#3-architecture)
4. [How dashboards are discovered](#4-how-dashboards-are-discovered)
5. [Request flows](#5-request-flows)
6. [Portal behaviours the tool is built around](#6-portal-behaviours-the-tool-is-built-around)
7. [Credential handling and security](#7-credential-handling-and-security)
8. [Frontend design](#8-frontend-design)
9. [Deployment](#9-deployment)
10. [Limits and known constraints](#10-limits-and-known-constraints)
11. [Verifying changes](#11-verifying-changes)

## 1. Overview

A small Flask web application that lets a user find every dashboard on a DX NetOps Portal server, export them (as XML) to a file or to another Portal server, and import them. It has no database or state of its own: it is a browser UI plus a thin backend that relays requests to the Portal and, for dashboard discovery, reads the Portal's MySQL database.

The tool talks to a Portal in two different ways:

| Purpose | Mechanism | Why |
|---|---|---|
| **Listing** dashboards | Read-only SQL against the Portal's MySQL database (optionally through an SSH tunnel) | The Portal's dashboards web service can fetch a dashboard by ID but has **no operation that lists them**. |
| **Exporting / importing / validating** dashboards | The Portal's REST dashboards web service (`/pc/center/webservice/dashboards/...`) | This is the supported interface for reading and writing dashboard definitions. The database is never written to. |

## 2. Requirements

### 2.1 The server that runs this tool

| Item | Requirement |
|---|---|
| Operating system | Any host that runs Docker. `deploy.sh` targets RHEL-family hosts (RHEL, Rocky Linux, CentOS Stream, AlmaLinux 8/9). |
| Container runtime | Docker Engine and the Docker Compose plugin. |
| Image | `python:3.11-slim`, built from the repo's `Dockerfile`; no other base image or build tooling. |
| Resources | Light: the running container used about 40 MB of memory and effectively no CPU at idle. Each request handles one dashboard's XML (the largest seen on the test Portal is about 411 KB). |
| Host port | One TCP port exposed to browsers (default `5000`, set with `HOST_PORT` or `deploy.sh --port`). The container always listens on `5000` internally. |
| Outbound network | To each Portal's web port; to the source Portal's database port or SSH port (see 2.3). |

Without Docker the tool also runs directly: `pip install -r requirements.txt && python app.py` (Python 3.11 is the tested version).

### 2.2 Python dependencies

Listed in `requirements.txt`; versions are not pinned, so a build picks the newest releases. The versions in the tested build:

| Package | Tested version | Used for |
|---|---|---|
| Flask | 3.1.3 | Web framework and routes |
| requests | 2.34.2 | Outbound calls to the Portal REST API |
| urllib3 | 2.8.0 | HTTP transport (also suppresses the self-signed-certificate warning) |
| lxml | 6.1.3 | Pretty-printing XML while preserving CDATA |
| PyMySQL | 1.2.3 | Reading the Portal database |
| paramiko | 5.0.0 | SSH tunnel to the Portal host (also installs `cryptography`) |
| cryptography | 50.0.2 | Needed by PyMySQL for MySQL 8's default `caching_sha2_password` login, and by paramiko |

If you pin versions for reproducible builds, keep `cryptography` available: in SSH tunnel mode the database connection runs without TLS (the tunnel encrypts it), and PyMySQL then needs `cryptography` to log in to a MySQL 8 account that uses the default `caching_sha2_password` plugin.

### 2.3 Network paths and ports

```
 Browser ──(HTTP, app port)──► Dashboard Manager ──(HTTP/HTTPS, 8181 or 443)──► Source Portal  (export)
                                      │            ──(HTTP/HTTPS, 8181 or 443)──► Target Portal  (test import, import)
                                      │
                                      ├─(TCP 3306)──────────────────────────────► Source Portal MySQL   [direct]
                                      └─(TCP 22, then forwarded to 127.0.0.1:3306)► Source Portal host    [SSH tunnel]
```

| From | To | Port | When |
|---|---|---|---|
| User's browser | Dashboard Manager | the exposed app port (default 5000) | Always |
| User's browser | `cdn.tailwindcss.com`, `fonts.googleapis.com` / `fonts.gstatic.com`, `cdn.jsdelivr.net` | 443 | Always — page styling, font, and the zip library are loaded from these CDNs. **Offline use isn't supported**: without them the page is unstyled and *Save Dashboards to File* can't build a zip. |
| Dashboard Manager | Source Portal | the Portal web port (8181, or 443) | Test Credentials, export |
| Dashboard Manager | Target Portal | the Portal web port | Test Credentials, test import, import |
| Dashboard Manager | Source Portal host | 3306 (MySQL) | Listing and Test Database, **direct** mode |
| Dashboard Manager | Source Portal host | 22 (SSH) | Listing and Test Database, **SSH tunnel** mode; the tunnel then reaches MySQL on `127.0.0.1:3306` *on the Portal host*, so 3306 doesn't need to be open to the network |

The database is always assumed to run on the same host as the Portal URL entered for the source server.

### 2.4 The NetOps Portal

| Item | Requirement |
|---|---|
| Product | DX NetOps Performance Management Portal 25.4. Developed and tested against **Portal 25.4.9.8** (dashboard XML `dbSchemaVersion` 25.4.9.0) with **MySQL Enterprise Server 8.4.8**. |
| Web service | The dashboards web service (`/pc/center/webservice/dashboards`) must be reachable on the Portal's web port. |
| Portal accounts | Administrative or designer rights on each server the tool exports from or imports to. The source account must use **Basic** authentication to list dashboards (its username selects the tenant). |
| Database account | A read-only MySQL account on the source Portal: `SELECT` on five tables of the `netqosportal` database and nothing else (section 2.5). |
| SSH (optional) | Only for tunnel mode: an SSH account on the Portal host with password login, and `AllowTcpForwarding` enabled in `sshd_config` (the default). Key-based login isn't supported. |

Other Portal versions may work, since the REST calls are standard, but the listing depends on the database schema and the menu layout described in section 4. Re-verify section 4 before relying on a different version.

### 2.5 The read-only database account

The tool reads exactly five tables. `SELECT` on each is **necessary and sufficient** — confirmed by revoking each grant in turn (listing and Test Database fail, and Test Database names the missing table) and by attempting writes and reads of unrelated tables (all refused).

```sql
CREATE USER 'dashboard_ro'@'<ALLOWED_HOST>' IDENTIFIED BY '<STRONG_PASSWORD>';
GRANT SELECT ON netqosportal.page_info2        TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.page_info2_i18n   TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.menus             TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.menus_i18n        TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.user_definitions  TO 'dashboard_ro'@'<ALLOWED_HOST>';
```

`<ALLOWED_HOST>` is the address MySQL sees the connection come from:

- **Direct mode:** the address of the machine running the tool. For the Docker deployment this is the **Docker host's** address (outbound container traffic is NAT-ed), not the container's.
- **SSH tunnel mode:** `localhost`, because the connection originates on the Portal host itself.

The step-by-step version for administrators is in the [User Guide](USER_GUIDE.md#setting-up-a-read-only-database-account).

## 3. Architecture

```
app.py                  Flask app (~370 lines): routes, URL parsing, Portal calls, database access
templates/index.html    Page shell: header and the URL / Database tabs; each tab is an iframe, so the two pages keep separate scripts and state
templates/url.html      "URL" tab: HTML, Tailwind (CDN), plain JavaScript, and the in-app guide for the URL workflow
templates/database.html "Database" tab: the same for the database-discovery workflow
```

There is no build step, no frontend framework, and no server-side session or storage. Every request carries everything it needs (the connection details are re-sent by the browser each time).

### 3.1 Backend routes

| Method and path | Purpose |
|---|---|
| `GET /` | Serves the UI. |
| `GET /health` | Returns `{"status": "ok"}`; used by `deploy.sh` to confirm startup. |
| `POST /api/list-dashboards` | Reads the exportable dashboards from the Portal database. |
| `POST /api/test-database` | Checks the database/SSH settings without listing anything. |
| `POST /api/test-credentials` | One read-only Portal request that reveals whether credentials are accepted. |
| `POST /api/export` | `GET`s one dashboard's XML from a Portal. |
| `POST /api/test-import` | `POST`s XML to the Portal's validation endpoint (nothing is imported). |
| `POST /api/import` | `POST`s XML to the Portal's import endpoint. |
| `POST /api/format-xml` | Pretty-prints uploaded XML for display. |

Request and response shapes are in the README's [API reference](README.md#api-reference).

### 3.2 Key functions in `app.py`

| Function | Role |
|---|---|
| `parse_netops_url` | Splits a pasted URL into protocol, host, port, and an optional `pg=` page ID. |
| `_build_auth` | Turns `auth_type` (`none`, `basic`, `token`) into request headers/auth. |
| `classify_portal_response` | The single place that decides what a Portal response *means* (section 6.2). |
| `_portal_db` | Context manager yielding a read-only MySQL connection, directly or through an SSH tunnel, and closing everything afterwards. Failures are raised as `PortalDbError` with a message naming the failed step. |
| `_query_dashboards` | Looks up the Portal user's tenant, then runs the listing query. |
| `_post_dashboard_xml` | Shared `POST` used by import and test import. |
| `_format_xml` | Pretty-prints XML with lxml while keeping CDATA and the XML declaration. |

### 3.3 Timeouts

Every outbound call has a 15-second timeout: Portal REST calls, SSH connect, and database connect. They aren't configurable.

## 4. How dashboards are discovered

The listing query (`_LIST_DASHBOARDS_SQL` in `app.py`) joins pages to their place in the menu tree:

```sql
SELECT p.PageID AS page_id,
       IFNULL(NULLIF(p.PageTitle, ''), pi.PageTitle) AS title,
       IFNULL(NULLIF(pm.Name, ''), pmi.Name) AS menu
FROM page_info2 p
JOIN menus m ON m.PageID = p.PageID
JOIN menus pm ON pm.MenuID = m.ParentID
LEFT JOIN page_info2_i18n pi ON pi.PageID = p.PageID AND pi.CultureID = 'en-US'
LEFT JOIN menus_i18n pmi ON pmi.MenuID = pm.MenuID AND pmi.CultureID = 'en-US'
WHERE pm.ParentID = 3 AND p.TenantID = %s
ORDER BY menu, p.PageID
```

How to read it:

- **Tenant.** `%s` is the `TenantID` of the Portal user whose name was entered (`SELECT TenantID FROM user_definitions WHERE Name = %s`). A page in another tenant is not listed, because the Portal would refuse to export it.
- **Exportable pages.** The Portal export endpoint only returns pages under the **Performance** top-level menu. In the menu tree each dashboard has a menu entry (`m`) whose parent (`pm`) is a menu group; the group's parent is the top-level Performance menu, which has `MenuID = 3`. `pm.ParentID = 3` selects exactly those dashboards.
- **Names.** The base columns `PageTitle` and `Name` are often `NULL`; the displayed names live in the `_i18n` tables, so the query falls back to them. Only the `en-US` culture is read, so a Portal that stores names under another culture shows blank titles (a dashboard with no title at all is listed as "(untitled)").
- **Why not scan IDs.** An early alternative — calling the export endpoint for a range of IDs — was rejected: the Portal answers `403` for every ID that is missing, in another tenant, or not under the Performance menu, so absent and forbidden pages can't be told apart, and IDs aren't contiguous.

**Verification.** On the test Portal the query returns 42 dashboards, identical to the 42 found by exhaustively probing the REST endpoint, and the approach follows Broadcom's knowledge-base article on listing reports and dashboards (article 382586, which targets 23.x). It was also exercised against a throwaway MySQL 8.4 with stub tables and the five-table grant (section 2.5).

**Assumptions to re-check on other Portal versions:** table and column names; `MenuID = 3` for the Performance menu; the `en-US` culture ID.

## 5. Request flows

### 5.1 Listing

1. The browser posts the Portal URL, the Portal username, and the database (and optional SSH) details to `/api/list-dashboards`.
2. `_portal_db` connects: **direct** to `<portal host>:<db port>`, or — if an SSH user was given — logs in over SSH to the Portal host, opens a forwarded channel to `127.0.0.1:<db port>`, and runs MySQL over that channel. TLS is turned off on the tunneled connection (the channel is already encrypted, and can't be wrapped in TLS).
3. `_query_dashboards` runs the tenant lookup and the listing query. The response is `{"dashboards": [{page_id, title, menu}, ...]}`.

`/api/test-database` performs the same connection, then runs `SELECT 1 … LIMIT 1` against each of the five tables, and (if a Portal username was given) the tenant lookup. Each failure names its step: SSH connection, database connection (directly or through the tunnel), a specific unreadable table, or an unknown Portal user.

### 5.2 Export

For each ticked dashboard the browser calls `/api/export`, which does `GET {protocol}://{host}:{port}/pc/center/webservice/dashboards/{page_id}` with `Accept: application/xml` and returns the Portal's status code, a `kind` (section 6.2), and the pretty-printed XML. The browser runs these **strictly one at a time** (section 6.1).

Successful exports are staged client-side as import cards; **Save Dashboards to File** assembles a zip in the browser (JSZip) from the same XML: one file per dashboard named `<title>_<id>.xml` (or `dashboard_<id>.xml` if untitled) and a `manifest.json` recording the source URL, export time, and each dashboard's page ID, title, menu item, dashboard menu and file name.

### 5.3 Import

`/api/test-import` and `/api/import` both post the XML body (`Content-Type: application/xml`) to `…/dashboards/test/` and `…/dashboards/import`. The browser sends the full, possibly edited XML. Editing only rewrites the text of `<dashboardMenu>`, `<menuItem>` and `<dashboardTitle>` in place (regular expressions on the text, not an XML parse and re-serialise, which can drop the declaration or reformat tags the Portal rejects).

### 5.4 Testing credentials

`/api/test-credentials` sends one `GET` for dashboard ID `1`, which never exists as an exportable dashboard. The Portal checks credentials before the page, so the answer shows whether the login was accepted without fetching or changing anything: 401 means rejected, an empty 403 means the caller is blocked, and anything else (including the 403 or 404 for the probe page itself) means accepted. For a target server this proves the login only, not import permission.

## 6. Portal behaviours the tool is built around

These were found by testing a live Portal. They explain several design choices; check them again before changing the related code.

### 6.1 The export endpoint is not safe for concurrent requests

Asked for several dashboards at the same time, the Portal returns `200` but with another dashboard's content mixed into the XML (28 of 42 responses were wrong with six requests in flight; sequential requests were all correct). The failure is silent. **Keep exports sequential** — every loop in the UI `await`s each request. Don't parallelise export or import without re-testing.

### 6.2 What the status codes mean

`classify_portal_response` is the one place that interprets a response; every route that talks to a Portal returns its result as `kind`:

| Response | `kind` | Meaning |
|---|---|---|
| 2xx | `ok` | Success. |
| 401 | `unauthorized` | Credentials missing or wrong. |
| 403 with an empty body | `blocked` | The Portal has blocked the caller's address (see 6.3). |
| 403 with a message in the body | `forbidden` | The credentials are fine, but the Portal refuses this request — for example a dashboard outside the Performance menu or in another tenant. |
| anything else | `error` | Reported as-is. |

### 6.3 Failed-login blocking

The Portal counts failed logins and, past a threshold within a time window, blocks the **client IP address** (it logs `HTTP 403: BLOCKED login attempt from IP: <address>` and answers every request from that address with an empty `403`, even with correct credentials). The threshold, window and block duration are set in the Portal's Password Security settings (the Portal's guidance recommends 6 attempts within 3 minutes); a block on the test Portal had cleared on its own by about 18 minutes later (the exact moment wasn't measured).

Because the tool is typically the only client from its address, one bad password across a large batch would lock the tool itself out. The UI therefore:

- refuses to send anything if the Basic username/password or token box is empty;
- stops an export, test import, or import batch at the first `unauthorized` or `blocked` response, and reports how many dashboards weren't attempted;
- won't offer a partial zip from a batch that was stopped.

Test Credentials and Test Database also count as a login each; repeated clicking with wrong details can contribute to a block.

## 7. Credential handling and security

| Topic | Behaviour |
|---|---|
| Storage | The backend stores nothing: credentials are sent with each request, used for that request and discarded, and request bodies are not logged. In the browser, the non-secret connection fields (server URLs, ports, authentication type, usernames, database name/port/user, SSH user/port, Ignore SSL) are saved in `localStorage` under `portalDashMgr.connection` so a refresh doesn't mean retyping them. Passwords and tokens are never written to storage; the list of saved fields is `REMEMBERED_FIELDS` in `index.html`, so adding a field there is the only way something new gets stored. Usernames are plain text in the browser profile of whoever uses the page. |
| Page refresh | Browsers don't restore password fields, so passwords must be re-entered after a refresh. On every page show the UI restores the saved non-secret fields, then re-syncs the credential boxes with the Authentication dropdown (browsers restore the dropdown but not the dependent boxes). A `beforeunload` prompt warns if staged dashboards haven't been imported. |
| App authentication | None. Anyone who can reach the app's port can use it, and can use it to make requests *as whoever's credentials they type*. Run it on a trusted network, or behind a reverse proxy that adds authentication and TLS. |
| Transport to the app | Plain HTTP by default, so credentials typed into the UI cross the network unencrypted. Put it behind a TLS-terminating proxy if the browser is not on the same host or a trusted segment. |
| Transport to the Portal | HTTP or HTTPS as entered. **Ignore SSL Verification** disables certificate checking for that server only. |
| Database | Read-only account, `SELECT` on five tables. The tool never writes to the Portal database. A direct connection is encrypted with TLS when the server offers it (confirmed against MySQL 8.4; the server certificate is not verified); a tunneled connection runs without TLS because SSH encrypts it. |
| SSH | Password login only. Unknown host keys are accepted automatically (`AutoAddPolicy`), so the first connection isn't protected against an impostor. The tunnel only forwards the database port; no commands are run on the Portal host. |
| Network exposure | The Flask process listens on all interfaces of the container (`0.0.0.0:5000`). |

Recommended hardening: restrict who can reach the app's port (firewall or reverse proxy), terminate TLS in front of it, use the database account's host restriction, and drop the database account when it's not in use.

## 8. Frontend design

A single page with plain JavaScript. State is kept in a few maps in the page, not on the server:

| State | Holds |
|---|---|
| `discoveredDashboards` | The list returned by `/api/list-dashboards`. |
| `bulkExportRows` | One entry per ticked dashboard that has been (or is being) exported: page ID, status, `kind`, XML. |
| `bulkImportRows` | One entry per staged dashboard: the exported XML, the edited XML payload, the three editable fields, and import status. |

Design points worth knowing before changing the page:

- **The XML preview is built on demand.** Each staged card used to render its full XML as syntax-highlighted HTML, which for 42 dashboards was about 240,000 page elements and made expanding, collapsing and typing visibly slow (the Tailwind CDN script, which re-scans the page as it changes, roughly doubled the cost). The preview is now created only while its card's preview is open, discarded on close, re-rendered on edit only if open, and limited to the first 50 KB (one real dashboard is 411 KB). The import payload is never truncated. Measured on a 42-dashboard export: 240,794 → 1,949 page elements, export-and-stage 12.7 s → 1.5 s, expand-all 1,545 → 34 ms.
- **Template-syntax collision.** `url.html`, `database.html` and `index.html` are served through Flask's template engine, so the JavaScript must never contain `{{` or `{%` (for example `${{ ... }}` inside a template literal). Use a named constant instead; such a sequence turns the whole page into a server error.
- **Guarded loops.** `credentialProblem` (blank-credential check) and `isFatalKind` (stop on `unauthorized`/`blocked`) are shared by the export, test-import and import loops.
- **Import is gated on Test Import.** Each staged dashboard has a `testState` (`untested`, `passed`, `failed`). `updateBulkImportAllButtonState` unlocks Import All only when none is untested and at least one passed; `importableRowIds` (passed and not yet imported) is what `bulkImportAll` actually sends. Editing a dashboard (`onBulkImportMetadataInput`) or any target-server field (`onPanelEdit` → `invalidateTestResults`) resets the state to `untested`.
- **One edit listener.** `onPanelEdit` is attached to the form for `input` and `change`: it saves the remembered fields, clears results that went stale (a credentials result for a server whose fields just changed, and any message flagged `transient` through `setSummary`'s options), and refreshes the stepper.
- **Friendly errors.** `friendlyError` rewrites the `requests` connection-pool exceptions the backend passes through (refused, DNS, timeout, SSL, unreachable) into plain advice and leaves every other message untouched; the raw text goes on the element's hover title.
- **Filter and stepper.** The discovery filter hides non-matching rows with the `hidden` class; Select all and the menu checkboxes act on visible rows only, while the selected count includes hidden ones. The top stepper is derived from page state in `updateStepper` and enforces nothing.
- **In-app guide.** The *Documentation* panel is hand-maintained HTML that mirrors `USER_GUIDE.md`; keep the two in step.

## 9. Deployment

| Piece | Behaviour |
|---|---|
| `Dockerfile` | `python:3.11-slim`; installs `requirements.txt`; runs `python app.py` (the Flask built-in server) on port 5000. |
| `docker-compose.yml` | One service; maps `${HOST_PORT:-5000}` to container port 5000. No volumes or persistent state. |
| `deploy.sh` | For RHEL-family hosts: verifies Docker, the Compose plugin and `curl` (it prints install commands for anything missing but installs nothing), asks for or accepts `--port`, writes `HOST_PORT` to `.env`, runs `docker compose up -d --build`, and polls `/health` for up to 15 seconds. |
| `package.sh` | Bundles the app, container files, `deploy.sh` and the README into `dist/portal-dash-mgr-<branch>.tar.gz`. `CHANGELOG.md`, `USER_GUIDE.md`, `TECHNICAL.md` and the install PDF are deliberately left out as reference documents. |

Rebuild after any code change: `docker compose up -d --build`. To run beside another instance, choose a different host port (`HOST_PORT=5001 docker compose up -d --build`).

## 10. Limits and known constraints

- **Server.** The built-in Flask server is used, not a production WSGI server. That is adequate for the small number of concurrent users this tool expects.
- **Throughput.** Export and import are deliberately sequential (section 6.1); a 42-dashboard export takes seconds on a local network.
- **One database host.** The database must be on the Portal URL's host. A database on a separate server isn't supported.
- **Culture.** Titles and menu names are read for `en-US` only.
- **SSH.** Password login only; no key files or agent; host keys not verified.
- **Listing scope.** Only dashboards in the Portal user's tenant and under the Performance menu are listed. Custom dashboards only are supported for export; out-of-the-box system dashboards may return 404.
- **No pagination or size limits.** Everything is returned in one response; the Portal's own limits apply to individual calls.
- **Offline.** The UI needs internet access from the browser for its CDN assets (section 2.3).
- **No automated tests.** The repository has no test suite (section 11).

## 11. Verifying changes

The repository doesn't contain automated tests. Changes so far were verified with throwaway fixtures rather than against a production Portal; the same approaches work for future changes:

- **A fake Portal** (a few dozen lines of Python serving the dashboards paths) that returns `401` for bad credentials, an empty `403` to simulate a blocked address, `200` XML for good credentials, and counts the requests it receives. This makes it possible to prove, for example, that a batch with a wrong password sends exactly one request. Use it instead of the real Portal for anything that sends bad credentials, because wrong logins against a real Portal can get this tool's address blocked.
- **A throwaway MySQL 8.4** container with stub copies of the five tables, used to check the account SQL and the listing query without touching a Portal database.
- **A headless browser** (Playwright with Chromium) to drive the UI end to end: load the list, tick groups, export, save the zip, test and import, and measure responsiveness.
- **Read-only checks on a real Portal:** list, Test Database, Test Credentials with correct credentials, and exports, one at a time.

Whatever you change, re-check: sequential exports (6.1), the stop-on-401/blocked behaviour (6.3), that the import payload is the full XML, and that `index.html` still renders (`GET /` returns 200) — a template-syntax mistake in the script breaks the entire page.
