# NetOps Portal Dashboard Manager

> **Beta:** this branch (`feature/db-bulk-operations`) is in testing and not yet released. For production use, take the latest release from [Releases](https://github.com/DXNETOPS-FieldDev/portal-dashboard-mgr/releases) or the `main` branch.

A lightweight web tool for exporting dashboards from one DX NetOps Portal server and importing them into another, without needing to hand-craft REST calls. It wraps the Portal's dashboard web service in a simple browser UI: list **all** the dashboards on a source server, tick the ones you want, export their XML to a file or to a target server, and import them — with authentication, SSL, and menu-hierarchy checks built in throughout. The same workflow handles a single dashboard or the whole server.

Copying a dashboard between NetOps Portal servers (e.g. dev to prod, or between two independently-managed Portal instances) normally means hand-crafting authenticated `curl`/Postman calls against the dashboard web service, then manually tracking down and editing the XML's menu-placement and title fields to avoid collisions on the target server. This tool exists so anyone with Portal admin/designer rights — not just someone comfortable scripting REST calls — can do that migration from a browser: export, review, edit the pieces that need to change per-environment, and import, with the collision-prone fields called out at every step.

See [Documentation](#documentation) below for the user guide and technical reference, and [CHANGELOG.md](CHANGELOG.md) for a history of notable changes.

## Requirements at a Glance

- **To run it:** a host with Docker and the Docker Compose plugin (`deploy.sh` targets RHEL-family hosts), and one free TCP port.
- **To use it:** a NetOps Portal 25.4 account with administrative or designer rights on each server; and, on the source Portal, a **read-only MySQL account** (`SELECT` on five tables) used only to list dashboards — the Portal has no list web service. Setup instructions are in the [User Guide](USER_GUIDE.md#setting-up-a-read-only-database-account).
- **Network:** this tool must reach each Portal's web port (8181 or 443) and the source Portal's database (3306) — or its SSH port (22) to tunnel to the database. Browsers need internet access for the page's CDN assets (styling, font, zip library).

The full list, with tested versions and port tables, is in [TECHNICAL.md](TECHNICAL.md#2-requirements).

## Features

- Two tabs: **URL** (name each dashboard by pasting its Portal URL, or upload XML files; needs only a Portal login) and **Database** (list every dashboard on the source Portal and tick the ones to copy; needs a read-only database account). Each tab keeps its own settings and staged dashboards, and a refresh stays on the same tab
- Shared source-server URL/port/auth/SSL settings: port is editable (dropdown: `8181`, `443`, or Custom), authentication supports None, Basic (username/password), or Token (bearer), with an optional "Ignore SSL Verification" for self-signed Portal certificates
- "Export Selected" fetches every ticked dashboard sequentially, with a live status per row and an overall progress summary; failed rows can be retried individually via "Retry" without re-running the whole batch, and every successful export (from either) is automatically staged into a per-dashboard import editor
- "Test Credentials" (on both the Source and Target server cards) makes one read-only request to check whether the server accepts the entered credentials
- "Test Database" checks the database (and optional SSH tunnel) settings without listing anything, and says which step failed if something is wrong
- Credential safeguards: Export, Save, Test Import and Import refuse to start if the Basic username/password (or token) is blank, and stop the whole batch at the first 401 (credentials rejected) or empty 403 (address blocked) instead of sending a failed login for every dashboard — the Portal blocks an address after repeated failed logins
- "Load All Dashboards" lists every exportable dashboard on the source server (the Portal REST API has no list endpoint, so this queries the Portal database read-only, optionally through an SSH tunnel) in a checklist grouped by menu into collapsible accordions (click a menu name to select or deselect all its dashboards); the ticked dashboards are what "Export Selected" and "Save Dashboards to File" act on
- "Save Dashboards to File" exports the ticked dashboards (skipping any already exported) and bundles them into a single `dashboards.zip` (one file per dashboard, named after its title, plus a `manifest.json`) — one download, regardless of batch size
- "Upload Dashboard XML" stages one or more previously-exported (or otherwise obtained) dashboard XML files for import directly, without needing to re-export them from a source server first
- Each staged dashboard's `<dashboardMenu>`, `<menuItem>`, and `<dashboardTitle>` are extracted into editable fields with a pretty-printed, syntax-highlighted XML preview a click away (built only while open, and capped at the first 50 KB for very large dashboards, so the page stays responsive with dozens of dashboards — the full XML is always what's imported); a "Copy to all" link under Dashboard Menu applies that row's value to every other staged dashboard at once, and a "Copy to Dashboard Title" link under Menu Item copies it into that same row's title
- "Test Import" validates every staged dashboard against the target server (checking for `menuItem`/`dashboardTitle` collisions) without importing anything, showing a pass/fail result per row and an aggregate summary
- "Import All" posts each staged dashboard to a shared target server sequentially, with the same per-row status/retry and aggregate summary as the export side
- Reset clears the whole batch (rows, staged imports, and connection fields), after a confirmation if there is work to lose, with an optional "Keep authentication" checkbox; the browser also warns before leaving the page with un-imported dashboards
- A step bar across the top (Source, Select, Target, Export & edit, Test & import) shows where you are and jumps to each part of the page; the Target Server card sits above the export buttons so both connections are set up before any dashboards move
- A filter box over the discovered list (title, menu, or page ID) and a live "n of m selected" count; Select all then acts on just the matches
- "Import All" unlocks only after Test Import has run on every staged dashboard, and imports just the ones that passed (failed ones are marked skipped); editing a dashboard or the target server asks for a new test
- Connection errors are translated into plain advice (e.g. "connection refused. Check the Portal URL and port") with the raw error on hover; validation messages clear as soon as you fix the field
- Non-secret connection settings (addresses, ports, usernames, database and SSH user) are remembered in the browser across refreshes; passwords and tokens never are
- "Documentation" button in the header opens a full in-app user guide for the active tab (quick start, step-by-step workflow, how to create the read-only database account, authentication options, troubleshooting, and menu setup steps); small "i" info icons on the trickier fields (Authentication, Ignore SSL Verification, Dashboard Menu/Menu Item/Dashboard Title, Test Import) give a one-line explanation on hover

## Technical Stack

- **Backend:** Python 3 / Flask, using `requests` for outbound HTTP calls, `lxml` for XML pretty-printing, `PyMySQL` to read the Portal database, and `paramiko` for the optional SSH tunnel
- **Frontend:** Server-rendered HTML (`templates/index.html` is the tab shell; `url.html` and `database.html` are the two tab pages) styled with Tailwind CSS (via CDN) and plain JavaScript (no build step, no frontend framework); JSZip (via CDN) bundles bulk-export downloads into a single zip
- **Packaging:** Docker, orchestrated with Docker Compose

## Project Structure

```
app.py                  Flask app: routes, URL parsing, and Portal API proxy logic
templates/index.html    Page shell: header and the URL / Database tabs (each tab is an iframe)
templates/url.html      "URL" tab: export/import by dashboard URL (the original workflow)
templates/database.html "Database" tab: discover dashboards from the Portal database, then export/import
requirements.txt        Python dependencies
Dockerfile              Container image definition
docker-compose.yml      Local/deployment orchestration (host port configurable via $HOST_PORT, default 5000)
deploy.sh               One-command deployment script: checks dependencies, sets the port, builds and starts the container
package.sh              Bundles everything needed to deploy into a single downloadable tarball (dist/portal-dash-mgr-<branch>.tar.gz)
DESIGN.md               Product/UI design summary
CHANGELOG.md            Notable changes, newest first
USER_GUIDE.md           End-user instructions -- editable source for the in-app "Documentation" panel
TECHNICAL.md            Technical reference: requirements, architecture, Portal behaviours, security, deployment
```

## Deployment

### Download (new users — start here)

Grab the latest packaged release from [Releases](https://github.com/DXNETOPS-FieldDev/portal-dashboard-mgr/releases) and download its `portal-dash-mgr-<version>.tar.gz` asset — no `git clone` needed. Then, on the target host:

```bash
tar xzf portal-dash-mgr-<version>.tar.gz
cd portal-dash-mgr
./deploy.sh
```

That's the entire process — `deploy.sh` checks dependencies, asks for a port, and builds and starts the container (see [Quick start](#quick-start) below for details).

### Packaging a new release (maintainers)

To rebuild the tarball after making changes (e.g. before publishing a new release):

```bash
./package.sh
```

This creates `dist/portal-dash-mgr-<branch>.tar.gz` containing the app code, `Dockerfile`, `docker-compose.yml`, `deploy.sh`, and the README — nothing else (`CHANGELOG.md`, `USER_GUIDE.md`, and `TECHNICAL.md` are reference/dev docs, not deployment requirements, so they're deliberately left out). Upload the result as an asset on a new GitHub Release so it's downloadable per above.

### Quick start

On a fresh RHEL-family host (RHEL, Rocky Linux, CentOS Stream, AlmaLinux 8/9):

```bash
./deploy.sh              # prompts for a port (default 5000)
./deploy.sh --port 8080  # non-interactive
```

This checks for Docker, the Docker Compose plugin, and `curl` (printing exact install commands for anything missing, without installing them for you), lets you pick the host port, then builds and starts the container and waits for it to report healthy.

### Manual

Requires Docker and Docker Compose.

```bash
docker compose up -d --build
```

This uses host port 5000 by default; set `HOST_PORT` to use a different one, e.g. `HOST_PORT=8080 docker compose up -d --build`. The container always listens on port 5000 internally regardless of the host port chosen.

The app is then available at `http://localhost:<port>`. Check container health with:

```bash
curl http://localhost:<port>/health
```

To stop it:

```bash
docker compose down
```

### Running locally without Docker

```bash
pip install -r requirements.txt
python app.py
```

## API Reference

### App endpoints (this service)

The UI has no dedicated endpoints of its own — the browser calls these routes directly, and calls `/api/export`, `/api/test-import` and `/api/import` once per dashboard, sequentially (the Portal's export endpoint isn't safe for concurrent requests; see [TECHNICAL.md](TECHNICAL.md#61-the-export-endpoint-is-not-safe-for-concurrent-requests)).

| Method | Path              | Description                                                        |
|--------|-------------------|----------------------------------------------------------------------|
| GET    | `/health`         | Health check, returns `{"status": "ok"}`                             |
| GET    | `/`                | Serves the UI                                                       |
| POST   | `/api/export`      | Fetches a dashboard's XML from a NetOps Portal server               |
| POST   | `/api/list-dashboards` | Lists exportable dashboards by querying the Portal database (read-only), optionally via SSH tunnel |
| POST   | `/api/test-credentials` | Checks, with one read-only request, whether a Portal server accepts the supplied credentials |
| POST   | `/api/test-database` | Checks the database/SSH settings used by `/api/list-dashboards` without listing anything |
| POST   | `/api/import`       | Posts a dashboard's XML to a target NetOps Portal server            |
| POST   | `/api/test-import`  | Validates a dashboard's XML against a target server without importing it |
| POST   | `/api/format-xml`  | Pretty-prints arbitrary XML (used for the Upload Dashboard XML preview) |

`/api/export` request body:
```json
{
  "url": "https://netops.example.com:8181/dashboard/content/index.html#/dashboard?pg=42",
  "port": "8181",
  "page_id": "42",
  "auth_type": "basic | token | none",
  "username": "...",
  "password": "...",
  "token": "...",
  "ignore_ssl": false
}
```
`port` and `page_id` are optional — if omitted they're derived from `url`. Response: `{"status_code": 200, "target_url": "...", "xml": "..."}`.

`/api/list-dashboards` request body:
```json
{
  "url": "https://netops.example.com:8181/",
  "username": "...",
  "db_name": "netqosportal",
  "db_port": "3306",
  "db_user": "...",
  "db_password": "...",
  "ssh_user": "...",
  "ssh_port": "22",
  "ssh_password": "..."
}
```
`username` is the Portal (Basic-auth) user, used to look up the tenant. The `ssh_*` fields are optional — when `ssh_user` is set, the database is reached through an SSH tunnel to the host in `url`; otherwise it's contacted directly on `db_port`. Response: `{"dashboards": [{"page_id": 2000065, "title": "AQ Webpath", "menu": "AppNeta"}, ...]}`.

`/api/test-database` takes the same request body as `/api/list-dashboards` (`username` is optional here) and returns `{"message": "Connected directly; the dashboard tables are readable. Portal user 'admin' found (tenant 8)."}`, or `{"error": "..."}` naming the step that failed (SSH connection, database connection, table access, or unknown Portal user).

`/api/import` request body:
```json
{
  "url": "https://netops.example.com:8181/",
  "port": "8181",
  "auth_type": "basic | token | none",
  "username": "...",
  "password": "...",
  "token": "...",
  "ignore_ssl": false,
  "xml": "<dashboardMenu>...</dashboardMenu>"
}
```
Response: `{"status_code": 200, "reason": "OK", "target_url": "..."}`.

`/api/test-credentials` takes the connection fields of `/api/export` (`url`, `port`, `auth_type`, `username`, `password`, `token`, `ignore_ssl`) and returns `{"accepted": true, "kind": "forbidden", "status_code": 403, "target_url": "..."}`. It GETs a dashboard ID that can't exist as an exportable dashboard; the Portal checks credentials before the page, so `accepted` is false only for a 401 or an empty 403 (blocked).

`/api/export`, `/api/import` and `/api/test-import` responses also include `kind`: `ok` (2xx), `unauthorized` (401), `blocked` (403 with an empty body, how the Portal answers an address it has blocked), `forbidden` (403 with a message) or `error`. The UI stops a batch on `unauthorized` or `blocked`.

`/api/test-import` takes the same request body as `/api/import` and returns the same response shape; it's the same call routed to the Portal's dashboard validation endpoint instead of the import endpoint, so nothing is actually imported.

### Underlying NetOps Portal REST calls

Exporting, importing and validating dashboards uses the Portal's dashboard web service. **Listing** dashboards is not a REST call — the web service has no list operation — so it reads the Portal database instead (see [TECHNICAL.md](TECHNICAL.md#4-how-dashboards-are-discovered)). The web service calls are ([full documentation](https://techdocs.broadcom.com/us/en/ca-enterprise-software/it-operations-management/dx-netops/25-4/Performance-Monitoring-with-DX-Performance-Management/apis/performance-center-rest-web-services/dashboards-web-service.html)):

**Export** — `GET {protocol}://{host}:{port}/pc/center/webservice/dashboards/{page_id}`
Header: `Accept: application/xml`

**Import** — `POST {protocol}://{host}:{port}/pc/center/webservice/dashboards/import`
Header: `Content-Type: application/xml`
Body: the dashboard XML document

**Test import** — `POST {protocol}://{host}:{port}/pc/center/webservice/dashboards/test/`
Header: `Content-Type: application/xml`
Body: the dashboard XML document
Validates the `menuItem`/`dashboardTitle` uniqueness that a real import would enforce, returning `<msg>Validation successful.</msg>` on success, without creating or modifying anything on the target server.

Both calls support HTTP Basic Auth or a Bearer token in the `Authorization` header, and can skip TLS certificate verification for servers using self-signed certificates.

## User Permissions & Menu Setup in NetOps Portal

Exporting and importing dashboards via this API requires a NetOps Portal account with **administrative or designer rights** on both the source and target servers.

Importing a dashboard XML file does **not** automatically place it in a menu that users can see. Before importing, check the file's `<menuItem>` and `<dashboardTitle>` values (the app surfaces these to you at export- and import-time) and, on the target server:

1. **Create the menu** (if it doesn't already exist): *Administration > User Settings > Menus > New*, give it a name, and add the relevant dashboards to it.
2. **Associate the menu with a user role**: *Administration > User Settings > Roles*, edit the target role, and move the new menu into its Selected Menus. This step is required — a menu isn't visible to any user until it's assigned to their role.

The in-app Documentation panel (step 8 of the workflow) repeats both steps.

## Security Notes

- This tool has no built-in authentication of its own — it's intended for trusted, internal use.
- The "Ignore SSL Verification" option disables TLS certificate checking for the target Portal request; only use it against servers you trust (e.g. internal servers with self-signed certs).
- Credentials entered in the UI are sent directly to the target Portal server and are not persisted by this app. The browser remembers the non-secret connection fields (addresses, ports, usernames) in its local storage so a refresh doesn't mean retyping them; passwords and tokens are never stored.
- Database and SSH credentials (used only by "Load All Dashboards" and "Test Database") are sent to this app in each request over plain HTTP and are not persisted; use the dedicated read-only database account described in the [User Guide](USER_GUIDE.md#setting-up-a-read-only-database-account) and only run this on a trusted network. SSH host keys are not verified.
- The Portal blocks an address after repeated failed logins. The UI refuses to send blank credentials and stops a batch at the first rejected login so one wrong password can't lock this tool out; see [TECHNICAL.md](TECHNICAL.md#63-failed-login-blocking).
- More on credentials, transport, and recommended hardening: [TECHNICAL.md](TECHNICAL.md#7-credential-handling-and-security).

## Documentation

| Document | Audience | What's in it |
|---|---|---|
| [USER_GUIDE.md](USER_GUIDE.md) | Portal administrators and designers | Quick start, step-by-step workflow, setting up the read-only database account, authentication options, troubleshooting. Also shown in the app under **Documentation**. |
| [TECHNICAL.md](TECHNICAL.md) | Deployers, security reviewers, developers | Requirements (software, network ports, Portal and database accounts), architecture, how dashboards are discovered, request flows, Portal behaviours the tool is built around, security, deployment, limits. |
| [CHANGELOG.md](CHANGELOG.md) | Everyone | Notable changes, newest first. |
