# NetOps Portal Dashboard Manager — User Guide

*This content is shipped in the app itself — click **Documentation** in the header to view it there. This file is the editable source; when updating the instructions, update both this file and the corresponding section in `templates/database.html` (inside the `#docs-panel` element; the **URL** tab has its own guide in `templates/url.html`). The **Documentation** button in the header opens the guide for the tab you are on. For architecture, requirements, and internals, see [TECHNICAL.md](TECHNICAL.md).*

This guide explains how to use the NetOps Portal Dashboard Manager to find the dashboards on a DX NetOps Portal server, save them to a file, and copy them to another Portal server. It's written for NetOps Portal administrators and designers — no scripting or REST API knowledge required.

## Two Tabs: URL and Database

The page has two tabs under the header. Both copy dashboards between Portal servers and finish the same way; they differ in how you choose the dashboards to export.

| Tab | Choose dashboards by | Needs |
| --- | --- | --- |
| **URL** | Pasting each dashboard's URL (or uploading XML files you already have) | Only the Portal login |
| **Database** | Ticking them in a list of **all** the dashboards on the source server | The Portal login plus a read-only MySQL account (optionally an SSH login) |

Use **URL** for a handful of known dashboards, or if you can't get database access. Use **Database** to browse everything on a server or to copy a large batch. Each tab keeps its own settings and staged dashboards, so you can switch back and forth without losing anything, and a refresh returns you to the tab you were on. The **Documentation** button opens the guide for the tab you're on.

The rest of this guide describes the **Database** tab. The **URL** tab is summarized in [Using the URL Tab](#using-the-url-tab), and its in-app guide has the full detail.

## What This Tool Does

Copying a dashboard between two Portal servers (for example, dev to prod) normally means hand-crafting authenticated API calls and manually editing the dashboard's XML to avoid naming conflicts on the target server. This tool does that from a browser instead: you point it at a source server, pick the dashboards you want from a list of **all** the dashboards on it, **export** them, review and adjust a few fields per dashboard, then point it at a target server to **import** them.

Along the way, you can also **download the exported dashboards to a file** — a single `.zip` containing one XML file per dashboard plus a `manifest.json` — for safe-keeping or backup, whether or not you go on to import them anywhere.

You can use it for a single dashboard or the whole server — the steps are the same either way.

## Before You Start

You'll need:

- **A NetOps Portal account with administrative or designer rights** on both the source and target servers. Exporting and importing dashboards requires these permissions. Use a **Basic** (username and password) account on the source server — the username decides which tenant's dashboards are listed.
- **A read-only MySQL account on the source Portal server**, used only to list the dashboards (the Portal has no "list dashboards" web service). If you don't have one, follow [Setting Up a Read-Only Database Account](#setting-up-a-read-only-database-account) below — it takes a few minutes and your Portal administrator can do it.
- **Network access** from the server running this tool to the source Portal (its web port, normally `8181`) and to the Portal's database (port `3306`) — or SSH access to the Portal server as an alternative to opening the database port. The target Portal needs only its web port.
- **Credentials** for both Portal servers, if they require authentication (see [Authentication Options](#authentication-options) below).

## Quick Start

1. Enter the **Source Server** address and login, then click **Test Credentials**.
2. Under **Discover All Dashboards**, enter the database user and password and click **Test Database**, then **Load All Dashboards**.
3. Tick the dashboards you want (type in the filter box to narrow the list, or click a menu name to tick everything in it).
4. Enter the **Target Server** address and login, then click **Test Credentials**.
5. Click **Export Selected** — or **Save Dashboards to File** to download them as a zip.
6. Review the **Dashboards to Import**: check each dashboard's menu and title.
7. Click **Test Import** to catch naming collisions, then **Import All** (it unlocks once the test has run).
8. In the target Portal, add the imported dashboards to a menu and assign it to a user role.

Each step is explained in detail below. The bar across the top of the page shows the same stages and ticks them off as you go; click one to jump to it. Your connection settings (never passwords or tokens) are remembered in this browser, so a refresh doesn't mean retyping them.

## Step-by-Step Workflow

### 1. Fill in the Source Server

At the top of the page, enter the connection details for the server you're exporting **from**:

| Field | What to enter |
|---|---|
| **Portal URL** | The base address of the source server, e.g. `https://netops.example.com:8181/`. If you paste a full dashboard URL here by mistake, it's automatically trimmed down to just the server address when you click away. |
| **Port** | Defaults to `8181`. Choose `443` or pick **Custom** to type a different port. If you've entered a full URL with a port in it, this fills in automatically. |
| **Authentication** | `None`, `Basic` (username/password), or `Token` (bearer token). See [Authentication Options](#authentication-options). Choose **Basic** to list dashboards. |
| **Ignore SSL Verification** | Check this only if the source server uses a self-signed certificate you trust. |

Click **Test Credentials** to check the login before you start. It makes one read-only request and tells you whether the server accepted the credentials. Wrong credentials count as a failed login, and the Portal blocks an address that fails several times in a short while, so test once and fix the details rather than clicking repeatedly.

### 2. Choose the Dashboard(s) to Export

Under **Discover All Dashboards**, enter the details of the read-only database account (see [Setting Up a Read-Only Database Account](#setting-up-a-read-only-database-account)):

| Field | What to enter |
|---|---|
| **Database name** | `netqosportal` (the Portal's database; already filled in). |
| **Database port** | `3306` (already filled in). |
| **Database user / password** | The read-only account you created, e.g. `dashboard_ro`. |

The database is on the same server as the Portal URL you entered above. Click **Test Database** to check these settings, then **Load All Dashboards**. The list needs Basic authentication above, because the username identifies which tenant's dashboards to show.

The dashboards are grouped by menu. Click a menu name to tick or untick everything in it, or click the arrow or the empty part of its row to expand it and pick individual dashboards. **Select all**, **Expand all** and **Collapse all** sit above the list, with a running count of how many dashboards are ticked. Everything starts out ticked. Type in the filter box to show only dashboards whose title, menu, or page ID matches; **Select all** then becomes **Select all matching** and ticks or unticks just those (dashboards hidden by the filter keep their tick, and the count still includes them).

**Test Database** connects, confirms the dashboard tables can be read, and (if you've entered the Basic username) that the Portal user exists. If something is wrong it tells you which step failed: the SSH login, the database login, table access, or the Portal user. As with the Portal credentials, wrong logins count as failed attempts, so test once and fix the details.

**If the database port isn't reachable directly** from this tool (for example a firewall allows SSH but blocks port 3306), expand **SSH tunnel (optional)** and fill in the SSH user and password for the Portal server. The tool then logs in over SSH and reaches the database through that connection; the SSH account is only used as a network path and no commands are run. Leave it collapsed and empty to connect directly.

### 3. Export

Click **Export Selected** to export the dashboards you ticked. Each one gets a row showing its own status as it's fetched — a status code (like `Status: 200`) if it succeeded, or a message if it didn't. If a row fails, fix the connection details and click that row's **Retry** button — you don't have to re-run the whole batch.

Every dashboard that exports successfully is automatically picked up by the next step.

If the Portal rejects the credentials, the export **stops at the first rejection** instead of sending a failed login for every dashboard, and tells you how many were not attempted. The tool also refuses to start if the password or token box is empty.

Two things are available at this point regardless of how the export went:

- **Save Dashboards to File** exports the dashboards you ticked (skipping any already exported) and downloads them as a single `dashboards.zip` (one XML file per dashboard, named after its title, plus a `manifest.json` listing what's inside).
- **Reset** clears everything and starts over (it asks you to confirm first if you have a loaded list or staged dashboards). Check **Keep authentication** first if you want your login details to carry over into the new attempt. The browser also warns you before you close or refresh the page while dashboards are staged but not yet imported.

> **Already have the XML file?** You don't need a Source Server or an export at all — click **Upload Dashboard XML** (just below the Export Selected row) and select one or more `.xml` files. They're staged exactly the same way an export would stage them, ready for the same review, test, and import steps below.

### 4. Review and Adjust Each Dashboard

Once at least one dashboard exports successfully, a **Dashboards to Import** section appears below, with one entry per dashboard. Click an entry's title bar to expand or collapse it (or use **Expand All** / **Collapse All** to do it for every dashboard at once).

For each dashboard, you can see and edit three fields that control how it lands on the target server:

| Field | What it controls |
|---|---|
| **Dashboard Menu** | The top-level menu group the dashboard will be filed under. |
| **Menu Item** | Which menu group the dashboard attaches to. |
| **Dashboard Title** | The display name of the imported dashboard. |

Click **Show XML preview** under the fields to see a read-only preview of the exact XML that will be sent (click **Hide XML preview** to close it). The preview is built only while it's open, which keeps the page fast with dozens of dashboards, and for a very large dashboard it shows just the first 50 KB; the full XML is always what gets imported.

**Why this matters:** if a dashboard with the exact same title already exists on the target server, the import will fail with a naming collision. Check the title (and menu placement) before importing, and rename it here if needed — this doesn't touch the original dashboard, only the copy you're about to create.

Two shortcuts make this faster across a batch:

- **Copy to all** (under Dashboard Menu) copies that one dashboard's menu into the Dashboard Menu field of every other dashboard in the batch — handy when they're all going to the same place.
- **Copy to Dashboard Title** (under Menu Item) copies that dashboard's own Menu Item into its own Dashboard Title, for the (common) case where you want them to match. This only affects that one dashboard.

### 5. Fill in the Target Server

Enter the connection details for the server you're importing **to** — same fields as the Source Server (Portal URL, Port, Authentication, Ignore SSL Verification), and click **Test Credentials** to check the login. The Target Server card sits just above the export buttons, so you can fill it in before exporting (to check the login early) or any time before Test Import. The target needs only its Portal web login; no database access is required. Note that Test Credentials confirms the login only — whether the account is allowed to import is checked by Test Import in the next step.

### 6. Test Import

Click **Test Import** to check every staged dashboard against the target server *without actually importing anything*. This catches naming collisions (a dashboard with the same title or menu placement already exists) before you commit to the real import, so you can fix problems up front instead of after a failed batch. **Import All** stays greyed out until every dashboard has been tested and at least one passed; changing a dashboard, or the target server details, clears the results so you test again.

Each dashboard shows its own test result, and a summary tells you how many passed. If something fails, expand that dashboard, adjust its Dashboard Menu / Menu Item / Dashboard Title, and test again.

### 7. Import

Click **Import All**. It imports the dashboards that passed Test Import (and haven't already been imported); any that failed the test are marked **Skipped** and left in place so you can fix and retest them. Each dashboard is sent to the target server one at a time, with its own status shown as it completes. If one fails, fix the fields for that dashboard and use its **Retry** button — the rest of the batch is unaffected. As with export, the batch stops at the first rejected login.

### 8. Finish Up on the Target Server

Importing a dashboard does **not** automatically make it visible to users — it still needs to be added to a menu that a user role can see. See the short version:

1. In NetOps Portal, go to **Administration > User Settings > Menus** and create (or reuse) a menu, adding your imported dashboard(s) to it.
2. Go to **Administration > User Settings > Roles**, edit the relevant role, and add that menu to it. This step is required — a menu isn't visible to anyone until it's assigned to their role.

Once saved, users with that role see the new menu and its dashboards under the **Performance** tab in the Portal header.

## Using the URL Tab

1. **Source Server:** enter the Portal URL, port, authentication, and Ignore SSL Verification if needed.
2. **Add dashboards:** click **+ Add dashboard** and paste the full dashboard URL (copy it from your browser's address bar while viewing the dashboard in Portal); the dashboard ID is picked out automatically. Add a row per dashboard. Alternatively, click **Upload Dashboard XML** to stage `.xml` files you already have, with no source server needed.
3. **Export All:** each row shows its own status, with a **Retry** button if it fails. **Save Dashboards to File** downloads what has been exported as `dashboards.zip`, and **Reset** starts over (tick **Keep authentication** to carry your login over).
4. **Review and adjust** each dashboard's Dashboard Menu, Menu Item and Dashboard Title, then fill in the **Target Server**, **Test Import**, and **Import All**.
5. **Finish up on the target server** exactly as in [step 8 below](#8-finish-up-on-the-target-server).

Steps 4 onward work the same way as on the Database tab, so the detailed descriptions of reviewing, testing and importing below apply to both. The URL tab does not have the Database tab's Test Credentials/Test Database buttons, step bar, or remembered settings.

## Setting Up a Read-Only Database Account

The Portal's web service can export a dashboard if you know its ID, but it has no way to list what dashboards exist. To show you the list, this tool reads the dashboard names and IDs straight from the Portal's MySQL database. It **only ever reads**, and it needs very little access, so the safe approach is a dedicated account that can do nothing else. This is a one-time job for a Portal administrator, done on the **source** Portal server.

### What access the account needs

`SELECT` (read) permission on exactly five tables in the Portal's `netqosportal` database, and nothing more:

| Table | Used for |
|---|---|
| `page_info2` | Dashboard IDs and titles |
| `page_info2_i18n` | Dashboard titles in the display language |
| `menus` | Where each dashboard sits in the menu tree |
| `menus_i18n` | Menu names in the display language |
| `user_definitions` | Looking up which tenant the Portal user belongs to |

Don't reuse the Portal's own database account or `root` for this — a dedicated read-only account limits the damage if its password is ever exposed, and can be removed when you're done.

### Step 1 — Decide where the account may connect from

MySQL accounts are tied to the address the connection comes from. Pick the one that matches how you'll use the tool:

| How the tool reaches the database | Use this as `<ALLOWED_HOST>` |
|---|---|
| **Directly over the network** (the usual case) | The IP address or hostname of the **server running this tool**. If the tool runs in Docker (the normal deployment), use the address of the Docker **host** server, not the container — the database sees the host's address. |
| **Through the SSH tunnel** | `localhost` — the connection then comes from the Portal server itself. |
| Not sure, or the address changes | `%` allows any address. This is the least secure choice; prefer a specific address if you can. |

### Step 2 — Log in to MySQL on the Portal server

Log in to the Portal server (for example over SSH) and open the MySQL command line as an administrator who is allowed to create accounts — typically `root`:

```bash
mysql -u root -p
```

### Step 3 — Create the account and grant read-only access

Replace `<ALLOWED_HOST>` with your choice from Step 1 and `<STRONG_PASSWORD>` with a new password (MySQL may enforce a minimum strength — use a mix of upper and lower case, digits, and symbols). Run the statements exactly as shown otherwise:

```sql
CREATE USER 'dashboard_ro'@'<ALLOWED_HOST>' IDENTIFIED BY '<STRONG_PASSWORD>';

GRANT SELECT ON netqosportal.page_info2        TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.page_info2_i18n   TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.menus             TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.menus_i18n        TO 'dashboard_ro'@'<ALLOWED_HOST>';
GRANT SELECT ON netqosportal.user_definitions  TO 'dashboard_ro'@'<ALLOWED_HOST>';
```

You can use a different account name than `dashboard_ro`; just enter that name in the tool.

### Step 4 — Check the result

Still in the MySQL command line:

```sql
SHOW GRANTS FOR 'dashboard_ro'@'<ALLOWED_HOST>';
```

You should see `GRANT USAGE ON *.*` and five lines starting `GRANT SELECT ON netqosportal...` — and nothing else. Then type `exit`.

### Step 5 — Make sure the tool can reach the database

**Direct connection.** The Portal server's firewall must allow the tool's server to reach TCP port `3306`. On a server using `firewalld`, for example (replace the address with the tool server's):

```bash
sudo firewall-cmd --permanent --add-rich-rule='rule family="ipv4" source address="<TOOL_SERVER_IP>" port protocol="tcp" port="3306" accept'
sudo firewall-cmd --reload
```

**SSH tunnel instead.** If you'd rather not open port 3306, skip the firewall change and use the **SSH tunnel** section in the tool with an SSH account on the Portal server. The server's SSH settings must allow TCP forwarding (the default; it's the `AllowTcpForwarding` setting in `sshd_config`).

### Step 6 — Check it in the tool

Enter the account's name and password under **Discover All Dashboards** and click **Test Database**. A message like *"Connected directly; the dashboard tables are readable. Portal user 'admin' found (tenant 8)."* means you're done. If it names a table, that grant is missing — repeat Step 3 for it.

### Removing the account

When you no longer need it:

```sql
DROP USER 'dashboard_ro'@'<ALLOWED_HOST>';
```

## Good to Know

- **Which dashboards are listed.** The list shows the dashboards that belong to the **Portal user you entered** (their tenant) and that sit under the **Performance** menu — exactly the ones the Portal allows to be exported. Dashboards from other tenants, or outside that menu, don't appear.
- **Export one at a time.** Dashboards are exported one after another, never in parallel: the Portal can return the wrong dashboard's content when it's asked for several at once.
- **Failed logins are counted.** The Portal blocks an address that fails to log in several times in a short while (its Password Security settings control how many and for how long). The tool's safeguards — refusing to send a blank password, and stopping a batch at the first rejection — exist to keep you clear of that.
- **Nothing is changed on the source.** Exporting and listing only read. The only server that is ever modified is the target, and only by **Import All**.

## Authentication Options

| Option | When to use it |
|---|---|
| **None** | The Portal server doesn't require authentication for this request. |
| **Basic** | Enter a username and password. Sent as standard HTTP Basic Auth. Required on the source server to list dashboards. |
| **Token** | Enter a bearer token. Sent as an `Authorization: Bearer` header. |

Passwords and tokens — including the database and SSH passwords — are sent only to the servers you specify and are never saved by this tool, so enter them again after a page refresh. Everything else in the connection cards (server addresses, ports, authentication type, usernames, the database name, port and user, and the SSH user and port) is remembered in this browser's local storage so a refresh doesn't mean retyping it. **Reset** clears the server addresses, and the logins too unless you check **Keep authentication**.

## Troubleshooting

| Problem | Likely cause / fix |
|---|---|
| Export fails with a 404 | The dashboard may be an out-of-the-box system dashboard — this tool only supports custom dashboards. Confirm it was created manually in Portal. |
| Import fails with a naming/title error | A dashboard with that exact title (or menu placement) already exists on the target server. Rename it in the **Dashboard Title** field and try again, or run **Test Import** first to catch this before importing. |
| "Certificate" or SSL-related errors | The Portal server likely uses a self-signed certificate. If you trust the server, check **Ignore SSL Verification** for that server. |
| Imported dashboard doesn't show up for anyone | It imported successfully but hasn't been added to a menu/role yet — see [Step 8](#8-finish-up-on-the-target-server) above. |
| "The Portal rejected the credentials (401)" | The username and password (or token) for that server were not accepted. Check the Authentication type and credentials, use **Test Credentials**, and confirm the account has administrative or designer rights in Portal. The tool stops the batch at the first rejection so it doesn't keep sending bad logins. |
| "The Portal blocked this request (403 with no message)" | The Portal blocks an address after too many failed logins (its Password Security settings control how many and for how long). Wait for the block to expire, or ask a Portal administrator to lift it, then use **Test Credentials** before trying again. |
| A dashboard shows "Status: 403" while others export | That dashboard can't be exported (for example it isn't under the Dashboards menu or belongs to another tenant). Hover over the status to read the Portal's message. |
| "Couldn't connect to host:port: connection refused" (or "didn't respond in time", "Couldn't find…") | The address or port is wrong, the Portal isn't running, or a firewall is in the way. Check the Portal URL and port. Hover over the message to see the technical detail. The same applies to the Discover and Target messages. |
| **Import All** is greyed out | Run **Test Import** first. It unlocks once every staged dashboard has been tested and at least one passed. Editing a dashboard, or changing the target server details, clears the test results and locks it again. |
| "Enter the Basic authentication password" | The password box is empty. Browsers don't restore passwords after a page refresh, so enter it again. Nothing is sent to the Portal until the credentials are filled in. |
| Test Database: "Database connection failed: (1045, Access denied…)" | The database user or password is wrong, or the account isn't allowed to connect from the tool's address. Check the account name and password, and that `<ALLOWED_HOST>` (Setting Up a Read-Only Database Account, Step 1) matches the address the Portal server sees — for a Docker deployment, the Docker host's address. |
| Test Database: "Database connection failed: (2003, Can't connect…)" | The database port isn't reachable from the tool's server — a firewall, or the wrong port. Open port 3306 to the tool's server (Step 5), or use the **SSH tunnel** instead. |
| Test Database: "SSH connection failed" | The SSH user, password, or port is wrong, or SSH isn't reachable on the Portal server. If the login works but the connection still fails, check the server allows TCP forwarding (`AllowTcpForwarding` in `sshd_config`). |
| Test Database: "Connected, but the database user cannot read '…'" | The read-only account is missing the `SELECT` permission on that table. Run the matching `GRANT` from Step 3. |
| Test Database: "Connected, but the Portal user '…' was not found" | The Basic username above isn't a Portal user on this server. Enter the Portal login you use to sign in to the Portal. |
| The list has fewer dashboards than I expect | Only dashboards in the Portal user's tenant and under the **Performance** menu are listed (see Good to Know). Check you're using the right Portal user. |
