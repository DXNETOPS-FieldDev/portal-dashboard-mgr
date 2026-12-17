# Changelog

All notable changes to the NetOps Portal Dashboard Manager are documented here, newest first. Update this file as part of any change to the app (features, fixes, UI/UX, or deployment-affecting changes) — add an entry under `[Unreleased]`, then fold it into a dated version section when that line of work ships.

Versioning continues from the initial `v1.0.0` release. `v1.1.0`, `v1.2.0`, `v1.3.0`, and `v1.4.0` correspond to branches of the same name, tracking incremental work on top of the original app. All branches configure the app to listen on port 5000 by default; parallel deployments (e.g. testing a branch alongside `main`) remap the host port at the container level rather than in-repo.

## [Unreleased]

These changes are in beta testing on the `feature/db-bulk-operations` branch and are not yet part of a release.

### Added
- "Beta" badge next to the app name in the page header, and a beta notice at the top of the README, while this branch is in testing.
- Step bar across the top of the page (Source, Select, Target, Export & edit, Test & import). It ticks stages off from page state, highlights the current one, and jumps to that part of the page when clicked.
- Filter box over the discovered-dashboards list (matches title, menu, or page ID, and opens the menus with matches), plus a live "n of m selected" count. While a filter is active, Select all becomes "Select all matching" and, like the menu checkboxes, acts on the visible dashboards only; hidden dashboards keep their tick and are still counted.
- Connection settings are remembered in the browser's `localStorage` (server URLs, ports, authentication type, usernames, Ignore SSL, database name/port/user, SSH user/port) and restored after a refresh. Passwords and tokens are never stored.
- Confirmation before Reset when there is a loaded list or staged dashboards, and a browser warning before leaving the page while dashboards are staged but not imported.
- Plain-language connection errors (connection refused, unknown host, timeout, untrusted SSL certificate, unreachable network) in place of the raw `requests` exception text, which stays available on hover. Messages like "Enter the Basic authentication password" and stale Test Credentials / Test Database results now clear as soon as the user edits the form. Test Credentials results now appear on their own line below the button.
- "Discover All Dashboards" card in the Source Server section: "Load All Dashboards" lists every exportable dashboard (title, menu, page ID) on the source Portal in a selectable checklist grouped into collapsible accordions by menu (clicking a menu name selects or deselects every dashboard in it; groups show a partial state and an "n of m selected" count, with Select all and Expand all / Collapse all controls), and the ticked dashboards are exactly what "Export Selected" and "Save Dashboards to File" act on, feeding the existing export → stage → import flow. The Portal REST API has no list endpoint, so the new `POST /api/list-dashboards` route queries the Portal's MySQL database read-only (approach from Broadcom KB 382586). It returns the pages under the "Performance" menu (the only ones the Portal export endpoint allows) in the tenant of the Basic-auth user. Database name/port/user/password and optional SSH user/port/password are entered in the UI; with SSH credentials the database is reached through an SSH tunnel to the Portal host, without them directly. The SSH fields live in a collapsed "SSH tunnel (optional)" accordion with a short explanation of when a tunnel is needed. Adds `pymysql` and `paramiko` to `requirements.txt`.
- "Save Dashboards to File" now exports the ticked dashboards first (skipping any already exported) and downloads them, instead of only bundling earlier exports. It names each XML after its `dashboardTitle` (e.g. `AQ_Webpath_2000065.xml`, falling back to `dashboard_<id>.xml` when untitled) and includes a `manifest.json` in the zip listing the source server, export time, and each dashboard's page ID, title, menu item, dashboard menu, and file name.

- "Test Credentials" button on both the Source and Target server cards. It calls the new `POST /api/test-credentials`, which makes one read-only GET and reports whether the server accepted the credentials (401 = rejected, empty 403 = this address is blocked, anything else = accepted). The target check confirms the login only; import permission is still checked by Test Import.
- "Test Database" button next to "Load All Dashboards", calling the new `POST /api/test-database`. It checks the database (and SSH tunnel) settings without listing anything: it connects directly or through the SSH tunnel, confirms the tables the listing reads are readable, and, if a Basic username is entered, that the Portal user exists (reporting its tenant). Failures say which step broke: SSH connection, database connection (directly or through the tunnel), table access, or an unknown Portal user. The connection code now lives in one shared helper used by both this route and `/api/list-dashboards`, whose database/SSH errors gain the same step-specific wording.
- Credential safeguards, because the Portal blocks a client address after repeated failed logins (a wrong password across a 42-dashboard batch would do exactly that). Export Selected, Save Dashboards to File, Test Import and Import now (1) refuse to start, sending nothing, if the Basic username/password or bearer token is blank; (2) stop the whole batch at the first 401 or empty 403 and say how many dashboards were not attempted; and (3) show a plain-language message instead of a bare status code, with the Portal's own message on hover for an unexportable (403) dashboard. Save Dashboards to File does not download a partial zip when the batch was stopped.
- `/api/export`, `/api/import` and `/api/test-import` responses include a `kind` field (`ok`, `unauthorized`, `blocked`, `forbidden`, `error`) from one shared classifier in `app.py`.

- `TECHNICAL.md`: a new technical reference covering requirements (software and tested versions, network paths and ports, Portal, database and SSH accounts), architecture, how dashboards are discovered (the listing SQL and its assumptions), request flows, the Portal behaviours the tool is built around (export isn't concurrency-safe, status-code meanings, failed-login blocking), credential handling and security, frontend design notes, deployment, limits, and how changes were verified.
- Instructions for creating the read-only MySQL account on the Portal server (in the User Guide and the in-app Documentation): the five tables it needs, how to choose the allowed host (including the Docker-host and SSH-tunnel cases), the `CREATE USER` / `GRANT SELECT` statements, how to check the grants, firewall/SSH notes, how to confirm with Test Database, and how to remove the account. The SQL was verified against a throwaway MySQL 8.4: the five `SELECT` grants are necessary and sufficient, and the account can't write or read other tables.
- A "Quick Start" and a "Good to Know" section in the User Guide, and new Troubleshooting rows for the database, SSH, and Portal-user errors.

### Changed
- The page is now two tabs under one header: **URL** (the original workflow from `main`, where each dashboard is named by its Portal URL) and **Database** (discover all dashboards from the Portal database, as before). Each tab is its own page loaded in an iframe (`templates/url.html`, `templates/database.html`, served at `/app/url` and `/app/database`; `templates/index.html` is now just the shell), so their scripts and entered settings never interfere and switching tabs loses nothing. The Documentation button opens the guide for the active tab, the Database tab loads on first use, and the selected tab survives a refresh (`#url` / `#database`). `package.sh` now includes the two new templates. User guide, README and in-app guides updated: a new "Two Tabs" section in `USER_GUIDE.md` compares the tabs, a short "Using the URL Tab" section summarizes that workflow, and each in-app guide now says which tab it describes.
- The Target Server card moved above the export buttons (directly after the discovery list), so both servers are set up before any dashboards move.
- **Import All is gated on Test Import.** It stays greyed out, with an explanatory hint, until every staged dashboard has been tested and at least one passed. It imports only the dashboards that passed and have not already been imported; ones that failed the test are marked "Skipped (failed Test Import)" and left for fixing. Editing a dashboard, or changing any target-server field, clears its test result. (Previously Import All re-sent every row, including ones already imported.)
- User Guide, in-app Documentation, README and `TECHNICAL.md` updated for the above, including the credentials note (non-secret fields are now remembered in the browser).
- User Guide and the in-app Documentation panel rewritten to cover the full workflow (Test Credentials, Discover All Dashboards, Test Database, grouped selection, Export Selected, safeguards) and kept identical to each other; stale instructions (pasting dashboard URLs, the removed menu-setup accordion) are gone.
- `README.md`: updated description, features, stack and security notes; new "Requirements at a Glance" and "Documentation" sections linking to the User Guide and `TECHNICAL.md`.
- `package.sh` comment updated: `TECHNICAL.md` is, like the other reference docs, left out of the deployment tarball.
- "Export All" is now "Export Selected": it exports the dashboards ticked in the Discover All Dashboards checklist (one at a time, since the Portal export endpoint returns mixed-up XML under concurrent requests). The "Dashboards to Export" section is now a read-only status list, created automatically for the ticked dashboards, with a per-row Retry.

### Fixed
- Page became slow and laggy after exporting many dashboards (expanding/collapsing "Dashboards to Import" cards, editing the Menu/Title fields, "Copy to all"). Every card rendered its full XML as syntax-highlighted HTML up front, about 240,000 page elements for a 42-dashboard export (which also slowed the Tailwind CDN script, which re-scans the page as it changes). The XML preview is now behind a per-card "Show XML preview" link: it is built only while open, removed when closed, re-rendered on edit only if open, and capped at the first 50 KB for very large dashboards (one real dashboard is 411 KB); the full XML is still what is sent on import. Measured on a 42-dashboard export: page elements 240,794 → 1,949; export-and-stage time 12.7 s → 1.5 s; expand all 1,545 ms → 34 ms; "Copy to all" 3,368 ms → 33 ms.
- After refreshing the page or navigating back/forward, the browser restored the Authentication and Port dropdowns without the matching username/password/token/custom-port boxes appearing, so the form could look like it had no credentials while still sending Basic/Token auth with a blank password (the Portal then answered 401). The boxes are now re-synced to the dropdowns every time the page is shown.

### Removed
- "+ Add dashboard" button, the per-row URL inputs and Remove buttons, and the intermediate "Add Selected to Export List" step: dashboards to export now come only from the Discover All Dashboards checklist (an explicit-URL export is no longer available in the UI; the `/api/export` route is unchanged). Uploading XML files for import is unaffected.

## [v1.4.0] - 2026-10-26

### Added
- "Upload Dashboard XML" control above the Dashboards to Import list, letting one or more previously-exported (or otherwise obtained) dashboard XML files be staged for import directly, without needing to re-export them from a source server. Reinstates the `/api/format-xml` route (removed in v1.3.0) to pretty-print uploaded files for the preview.
- `deploy.sh`: one-command deployment for a fresh RHEL-family host (RHEL, Rocky Linux, CentOS Stream, AlmaLinux 8/9). Checks for Docker, the Compose plugin, and `curl` (printing install commands for anything missing, without installing them automatically), prompts for or accepts `--port`, then builds and starts the container and waits for its health check.
- `package.sh`: bundles the app code, `Dockerfile`, `docker-compose.yml`, `deploy.sh`, and the README into a single `dist/portal-dash-mgr-<branch>.tar.gz`, so the whole thing can be downloaded and deployed as one file without a `git clone`. `CHANGELOG.md` and `USER_GUIDE.md` are deliberately excluded, as reference/dev docs rather than deployment requirements.
- Published the first packaged release ([`v1.4.0`](https://github.com/DXNETOPS-FieldDev/portal-dashboard-mgr/releases/tag/v1.4.0)) with `portal-dash-mgr-v1.4.0.tar.gz` attached, so a new user has an actual file to download instead of needing to build one from a clone.

### Changed
- The project's primary remote moved from the internal Gitea server to GitHub (`DXNETOPS-FieldDev/portal-dashboard-mgr`). The README's release-download and packaging instructions, and the `v1.4.0` release link in this file, now point to GitHub Releases. Earlier entries below that mention Gitea are left as written, as a record of what was true at the time.
- `docker-compose.yml`'s host port is now configurable via a `HOST_PORT` environment variable (`"${HOST_PORT:-5000}:5000"`), defaulting to 5000 so existing `docker compose up -d --build` usage is unaffected. The container always listens on 5000 internally.

## [v1.3.0] - 2026-08-27

### Changed
- Consolidated the UI to a single Bulk Operations workflow; removed the standalone Export Dashboard and Import Dashboard tabs, since a single row in Bulk Operations already covers the one-dashboard case.
- Dropped the "Bulk Operations" heading — the page reads as the app itself, not one tab among several.
- Moved "Dashboards to Import" (and the "Transfer All to Import" trigger) above the Target Server section, since transferring exported dashboards never depended on target-server credentials.
- Stopped auto-appending " - Copy" to each dashboard's title when staging it for import.
- "Export All" (and individual row "Retry") now automatically stages every successful export into "Dashboards to Import" directly; the separate "Transfer All to Import" button has been removed.
- "Save Dashboards to File" is no longer disabled based on export status — it's always clickable.
- Reskinned to match the DX NetOps color palette: navy header (`#376180`) and outlined "ghost" buttons (white background, colored border/text) for Export All, Save Dashboards to File, Test Import, and Import All, replacing the earlier AppNeta-blue solid-fill style.

### Added
- Pasting a full dashboard URL into the Source Server or Target Server field now trims it down to just the origin (protocol/host/port) on blur.
- "Export All" automatically stages every successful export into "Dashboards to Import" (previously required a separate "Transfer All to Import" click); the section stays hidden until there's something to show.
- "Expand All" / "Collapse All" controls for the Dashboards to Import list.
- "Copy to all" link under each row's Dashboard Menu field, to apply one dashboard's menu placement to every other staged dashboard at once.
- "Copy to Dashboard Title" link under each row's Menu Item field, copying that value into the same row's Dashboard Title — scoped to that one dashboard only.
- "Test Import" button next to "Import All", validating every staged dashboard against the target server's `/pc/center/webservice/dashboards/test/` endpoint (checks for `menuItem`/`dashboardTitle` collisions per the Portal API docs) without actually importing anything; shows a per-row pass/fail result and an aggregate summary. Backed by a new `/api/test-import` route.
- "Documentation" button in the header opens a fly-out panel with a full end-user guide (workflow walkthrough, field reference, authentication options, troubleshooting). Source content lives in `USER_GUIDE.md`.
- Contextual "i" info icons with a one-line explanation on hover, on the fields people get stuck on most: Authentication, Ignore SSL Verification, Dashboard Menu, Menu Item, Dashboard Title, and the Test Import button.

### Removed
- The `/api/format-xml` endpoint, which was only used by the removed single Import tab's file-upload preview. (Reinstated in `v1.4.0`.)
- The standalone "NetOps Portal Menu Setup Guide" accordion — its content is now the menu-setup step in the Documentation panel, so it isn't duplicated in two places.

### Chore
- Reverted the Flask listen port, Dockerfile `EXPOSE`, and compose mapping back to 5000, matching `main`/`v1.1.0`/`v1.2.0`; a parallel `v1.3.0` deployment now remaps the host port at the container level instead of in-repo.

## [v1.2.0] - 2026-08-26 – 2026-08-27

### Added
- Bulk Operations tab: export many dashboards from a shared source server, retry individual failures, bundle successful exports into a `dashboards.zip`, stage them into a per-dashboard import editor, and import them all to a shared target server.

### Changed
- Reskinned the UI to match the AppNeta color palette (blue accent replacing the original dark slate theme) and typography (Inter font), with lighter card/input borders and radii.

## [v1.1.0] - 2026-08-17 – 2026-08-20

### Added
- Inline import metadata editor (`<dashboardMenu>`/`<menuItem>`/`<dashboardTitle>`) and an export-to-import transfer bridge.
- Reset button on both tabs, with an optional "keep authentication" checkbox.
- Rocky Linux 9 install/deployment documentation.

### Changed
- Import XML payload now updates on field blur instead of on every keystroke, for responsiveness with large XML files.

### Fixed
- Hardened input validation and disabled Flask debug mode.
- Removed a broken Import Dashboard confirmation popup.

## [v1.0.0] - 2026-07-28

Initial working release of the NetOps Portal Dashboard Manager.

### Added
- Export Dashboard and Import Dashboard tabs backed by the NetOps Portal dashboard web service.
- Authentication support: None, Basic (username/password), and Token (bearer).
- SSL verification toggle, and URL-based port/dashboard-ID auto-detection.
- UI polish, XML import formatting, and an export save confirmation modal.
