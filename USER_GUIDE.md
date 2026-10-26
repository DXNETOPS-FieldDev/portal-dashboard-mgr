# NetOps Portal Dashboard Manager — User Guide

*This content is shipped in the app itself — click **Documentation** in the header to view it there. This file is the editable source; when updating the instructions, update both this file and the corresponding section in `templates/index.html` (inside the `#docs-panel` element).*

This guide explains how to use the NetOps Portal Dashboard Manager to copy dashboards from one DX NetOps Portal server to another. It's written for NetOps Portal administrators and designers — no scripting or REST API knowledge required.

## What This Tool Does

Copying a dashboard between two Portal servers (for example, dev to prod) normally means hand-crafting authenticated API calls and manually editing the dashboard's XML to avoid naming conflicts on the target server. This tool does that from a browser instead: you point it at a source server to **export** one or more dashboards, review and adjust a few fields per dashboard, then point it at a target server to **import** them.

Along the way, you can also **download the exported dashboards to a file** — a single `.zip` containing one XML file per dashboard — for safe-keeping or backup, whether or not you go on to import them anywhere.

You can use it for a single dashboard or a whole batch — the steps are the same either way.

## Before You Start

You'll need:

- **A NetOps Portal account with administrative or designer rights** on both the source and target servers. Exporting and importing dashboards requires these permissions.
- **The dashboard URL(s)** you want to copy, from the source server. You can copy these straight from your browser's address bar while viewing a dashboard in NetOps Portal.
- **Credentials** for both servers, if they require authentication (see [Authentication Options](#authentication-options) below).

## Step-by-Step Workflow

### 1. Fill in the Source Server

At the top of the page, enter the connection details for the server you're exporting **from**:

| Field | What to enter |
|---|---|
| **Portal URL** | The base address of the source server, e.g. `https://netops.example.com:8181/`. If you paste a full dashboard URL here by mistake, it's automatically trimmed down to just the server address when you click away. |
| **Port** | Defaults to `8181`. Choose `443` or pick **Custom** to type a different port. If you've entered a full URL with a port in it, this fills in automatically. |
| **Authentication** | `None`, `Basic` (username/password), or `Token` (bearer token). See [Authentication Options](#authentication-options). |
| **Ignore SSL Verification** | Check this only if the source server uses a self-signed certificate you trust. |

### 2. Add the Dashboard(s) to Export

Click **+ Add dashboard** to add a row, then paste the full dashboard URL into it (the one you copied from your browser while viewing the dashboard in Portal). The tool automatically picks out the dashboard's ID from the URL — you don't need to edit anything else in that row.

Repeat **+ Add dashboard** for as many dashboards as you want to copy in this batch. Use **Remove** next to a row to take it back out.

### 3. Export

Click **Export All**. Each row shows its own status as it's fetched — a status code (like `Status: 200`) if it succeeded, or an error message if it didn't. If a row fails, fix the URL or connection details and click that row's **Retry** button — you don't have to re-run the whole batch.

Every dashboard that exports successfully is automatically picked up by the next step.

Two things are available at this point regardless of how the export went:

- **Save Dashboards to File** downloads everything that's exported successfully so far as a single `dashboards.zip` (one XML file per dashboard).
- **Reset** clears everything and starts over. Check **Keep authentication** first if you want your login details to carry over into the new attempt.

> **Already have the XML file?** You don't need a Source Server or an export at all — click **Upload Dashboard XML** (just below the Export All row) and select one or more `.xml` files. They're staged exactly the same way an export would stage them, ready for the same review, test, and import steps below.

### 4. Review and Adjust Each Dashboard

Once at least one dashboard exports successfully, a **Dashboards to Import** section appears below, with one entry per dashboard. Click an entry's title bar to expand or collapse it (or use **Expand All** / **Collapse All** to do it for every dashboard at once).

For each dashboard, you can see and edit three fields that control how it lands on the target server:

| Field | What it controls |
|---|---|
| **Dashboard Menu** | The top-level menu group the dashboard will be filed under. |
| **Menu Item** | Which menu group the dashboard attaches to. |
| **Dashboard Title** | The display name of the imported dashboard. |

Below the fields is a read-only preview of the exact XML that will be sent.

**Why this matters:** if a dashboard with the exact same title already exists on the target server, the import will fail with a naming collision. Check the title (and menu placement) before importing, and rename it here if needed — this doesn't touch the original dashboard, only the copy you're about to create.

Two shortcuts make this faster across a batch:

- **Copy to all** (under Dashboard Menu) copies that one dashboard's menu into the Dashboard Menu field of every other dashboard in the batch — handy when they're all going to the same place.
- **Copy to Dashboard Title** (under Menu Item) copies that dashboard's own Menu Item into its own Dashboard Title, for the (common) case where you want them to match. This only affects that one dashboard.

### 5. Fill in the Target Server

Enter the connection details for the server you're importing **to** — same fields as the Source Server (Portal URL, Port, Authentication, Ignore SSL Verification).

### 6. Test Import (Recommended)

Click **Test Import** to check every staged dashboard against the target server *without actually importing anything*. This catches naming collisions (a dashboard with the same title or menu placement already exists) before you commit to the real import, so you can fix problems up front instead of after a failed batch.

Each dashboard shows its own test result, and a summary tells you how many passed. If something fails, expand that dashboard, adjust its Dashboard Menu / Menu Item / Dashboard Title, and test again.

### 7. Import

Click **Import All**. Each dashboard is sent to the target server one at a time, with its own status shown as it completes. If one fails, fix the fields for that dashboard and use its **Retry** button — the rest of the batch is unaffected.

### 8. Finish Up on the Target Server

Importing a dashboard does **not** automatically make it visible to users — it still needs to be added to a menu that a user role can see. Expand the **NetOps Portal Menu Setup Guide** at the bottom of the page for the full walkthrough, or see the short version:

1. In NetOps Portal, go to **Administration > User Settings > Menus** and create (or reuse) a menu, adding your imported dashboard(s) to it.
2. Go to **Administration > User Settings > Roles**, edit the relevant role, and add that menu to it. This step is required — a menu isn't visible to anyone until it's assigned to their role.

## Authentication Options

| Option | When to use it |
|---|---|
| **None** | The Portal server doesn't require authentication for this request. |
| **Basic** | Enter a username and password. Sent as standard HTTP Basic Auth. |
| **Token** | Enter a bearer token. Sent as an `Authorization: Bearer` header. |

Credentials are sent directly to the Portal server you specify and are never saved by this tool — they're cleared on reset unless you check **Keep authentication**, and they don't persist if you close the browser tab.

## Troubleshooting

| Problem | Likely cause / fix |
|---|---|
| Export fails with a 404 | The dashboard may be an out-of-the-box system dashboard — this tool only supports custom dashboards. Confirm it was created manually in Portal. |
| Import fails with a naming/title error | A dashboard with that exact title (or menu placement) already exists on the target server. Rename it in the **Dashboard Title** field and try again, or run **Test Import** first to catch this before importing. |
| "Certificate" or SSL-related errors | The Portal server likely uses a self-signed certificate. If you trust the server, check **Ignore SSL Verification** for that server. |
| Imported dashboard doesn't show up for anyone | It imported successfully but hasn't been added to a menu/role yet — see [Step 8](#8-finish-up-on-the-target-server) above. |
| Authentication errors (401/403) | Double check the Authentication type and credentials for that server, and confirm the account has administrative or designer rights in Portal. |
