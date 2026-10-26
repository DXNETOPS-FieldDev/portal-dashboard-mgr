# NetOps Portal Dashboard Manager

A lightweight web tool for exporting dashboards from one DX NetOps Portal server and importing them into another, without needing to hand-craft REST calls. It wraps the Portal's dashboard web service in a simple browser UI: add one or more dashboard URLs to export their XML, then transfer them to a target server to import — with authentication, SSL, and menu-hierarchy checks built in throughout. The same workflow handles a single dashboard or a whole batch.

Copying a dashboard between NetOps Portal servers (e.g. dev to prod, or between two independently-managed Portal instances) normally means hand-crafting authenticated `curl`/Postman calls against the dashboard web service, then manually tracking down and editing the XML's menu-placement and title fields to avoid collisions on the target server. This tool exists so anyone with Portal admin/designer rights — not just someone comfortable scripting REST calls — can do that migration from a browser: export, review, edit the pieces that need to change per-environment, and import, with the collision-prone fields called out at every step.

See [CHANGELOG.md](CHANGELOG.md) for a history of notable changes.

## Features

- Add one or more dashboard URLs to export; the app auto-extracts the host, port, and dashboard ID (`pg=`) from each one
- Shared source-server URL/port/auth/SSL settings: port is editable (dropdown: `8181`, `443`, or Custom), authentication supports None, Basic (username/password), or Token (bearer), with an optional "Ignore SSL Verification" for self-signed Portal certificates
- "Export All" fetches every dashboard sequentially, with a live status per row and an overall progress summary; failed rows can be retried individually via "Retry" without re-running the whole batch, and every successful export (from either) is automatically staged into a per-dashboard import editor
- "Save Dashboards to File" bundles every successfully-exported dashboard into a single `dashboards.zip` (one file per dashboard) — one download, regardless of batch size; available at any time, even before anything has exported successfully
- "Upload Dashboard XML" stages one or more previously-exported (or otherwise obtained) dashboard XML files for import directly, without needing to re-export them from a source server first
- Each staged dashboard's `<dashboardMenu>`, `<menuItem>`, and `<dashboardTitle>` are extracted into editable fields above a pretty-printed, syntax-highlighted preview; a "Copy to all" link under Dashboard Menu applies that row's value to every other staged dashboard at once, and a "Copy to Dashboard Title" link under Menu Item copies it into that same row's title
- "Test Import" validates every staged dashboard against the target server (checking for `menuItem`/`dashboardTitle` collisions) without importing anything, showing a pass/fail result per row and an aggregate summary
- "Import All" posts each staged dashboard to a shared target server sequentially, with the same per-row status/retry and aggregate summary as the export side
- Reset clears the whole batch (rows, staged imports, and connection fields), with an optional "Keep authentication" checkbox
- "Documentation" button in the header opens a full in-app user guide (workflow walkthrough, field reference, authentication options, troubleshooting, and menu setup steps); small "i" info icons on the trickier fields (Authentication, Ignore SSL Verification, Dashboard Menu/Menu Item/Dashboard Title, Test Import) give a one-line explanation on hover

## Technical Stack

- **Backend:** Python 3 / Flask, using `requests` for outbound HTTP calls and `lxml` for XML pretty-printing
- **Frontend:** Server-rendered HTML (`templates/index.html`) styled with Tailwind CSS (via CDN) and plain JavaScript (no build step, no frontend framework); JSZip (via CDN) bundles bulk-export downloads into a single zip
- **Packaging:** Docker, orchestrated with Docker Compose

## Project Structure

```
app.py                  Flask app: routes, URL parsing, and Portal API proxy logic
templates/index.html    Single-page UI (bulk export/import workflow)
requirements.txt        Python dependencies
Dockerfile              Container image definition
docker-compose.yml      Local/deployment orchestration (host port configurable via $HOST_PORT, default 5000)
deploy.sh               One-command deployment script: checks dependencies, sets the port, builds and starts the container
package.sh              Bundles everything needed to deploy into a single downloadable tarball (dist/portal-dash-mgr-<branch>.tar.gz)
DESIGN.md               Product/UI specification
CHANGELOG.md            Notable changes, newest first
USER_GUIDE.md           End-user instructions -- editable source for the in-app "Documentation" panel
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

This creates `dist/portal-dash-mgr-<branch>.tar.gz` containing the app code, `Dockerfile`, `docker-compose.yml`, `deploy.sh`, and the README — nothing else (`CHANGELOG.md`, `USER_GUIDE.md`, and the install PDF are reference/dev docs, not deployment requirements, so they're deliberately left out). Upload the result as an asset on a new GitHub Release so it's downloadable per above.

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

The UI has no dedicated endpoints of its own — it calls `/api/export` and `/api/import` once per dashboard from the browser, sequentially.

| Method | Path              | Description                                                        |
|--------|-------------------|----------------------------------------------------------------------|
| GET    | `/health`         | Health check, returns `{"status": "ok"}`                             |
| GET    | `/`                | Serves the UI                                                       |
| POST   | `/api/export`      | Fetches a dashboard's XML from a NetOps Portal server               |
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

`/api/test-import` takes the same request body as `/api/import` and returns the same response shape; it's the same call routed to the Portal's dashboard validation endpoint instead of the import endpoint, so nothing is actually imported.

### Underlying NetOps Portal REST calls

This tool is a thin client over the Portal's dashboard web service ([full documentation](https://techdocs.broadcom.com/us/en/ca-enterprise-software/it-operations-management/dx-netops/25-4/Performance-Monitoring-with-DX-Performance-Management/apis/performance-center-rest-web-services/dashboards-web-service.html)):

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

The in-app "NetOps Portal Menu Setup Guide" accordion walks through both steps in full detail.

## Security Notes

- This tool has no built-in authentication of its own — it's intended for trusted, internal use.
- The "Ignore SSL Verification" option disables TLS certificate checking for the target Portal request; only use it against servers you trust (e.g. internal servers with self-signed certs).
- Credentials entered in the UI are sent directly to the target Portal server and are not persisted by this app.
