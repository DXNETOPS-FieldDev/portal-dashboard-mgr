# Changelog

All notable changes to the NetOps Portal Dashboard Manager are documented here, newest first. Update this file as part of any change to the app (features, fixes, UI/UX, or deployment-affecting changes) — add an entry under `[Unreleased]`, then fold it into a dated version section when that line of work ships.

Versioning continues from the initial `v1.0.0` release. `v1.1.0`, `v1.2.0`, `v1.3.0`, and `v1.4.0` correspond to branches of the same name, tracking incremental work on top of the original app. All branches configure the app to listen on port 5000 by default; parallel deployments (e.g. testing a branch alongside `main`) remap the host port at the container level rather than in-repo.

## [Unreleased]

### Added
- "Upload Dashboard XML" control above the Dashboards to Import list, letting one or more previously-exported (or otherwise obtained) dashboard XML files be staged for import directly, without needing to re-export them from a source server. Reinstates the `/api/format-xml` route (removed in v1.3.0) to pretty-print uploaded files for the preview.
- `deploy.sh`: one-command deployment for a fresh RHEL-family host (RHEL, Rocky Linux, CentOS Stream, AlmaLinux 8/9). Checks for Docker, the Compose plugin, and `curl` (printing install commands for anything missing, without installing them automatically), prompts for or accepts `--port`, then builds and starts the container and waits for its health check.
- `package.sh`: bundles the app code, `Dockerfile`, `docker-compose.yml`, `deploy.sh`, and the README into a single `dist/portal-dash-mgr-<branch>.tar.gz`, so the whole thing can be downloaded and deployed as one file without a `git clone`. `CHANGELOG.md`, `USER_GUIDE.md`, and the install PDF are deliberately excluded, as reference/dev docs rather than deployment requirements.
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

### Docs
- Updated the deployment/install guide to reference the Gitea server instead of GitHub.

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
