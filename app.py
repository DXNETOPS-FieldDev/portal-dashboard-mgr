import re
from contextlib import contextmanager
from urllib.parse import urlparse

import paramiko
import pymysql
import pymysql.cursors
import requests
import urllib3
from flask import Flask, jsonify, render_template, request
from lxml import etree

# NetOps Portal servers commonly use self-signed certs; suppress the noisy
# InsecureRequestWarning so it doesn't spam logs when a caller disables SSL verification.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)

PAGE_ID_PATTERN = re.compile(r"pg=([^&#]+)")


def parse_netops_url(url):
    """Extract protocol, host, port, and dashboard page ID (pg=) from a NetOps Portal URL."""
    parsed = urlparse(url)
    protocol = parsed.scheme or "https"
    try:
        port = parsed.port or (443 if protocol == "https" else 80)
    except ValueError:
        return {"protocol": protocol, "host": None, "port": None, "page_id": None}

    page_id_match = PAGE_ID_PATTERN.search(url)
    page_id = page_id_match.group(1) if page_id_match else None

    return {
        "protocol": protocol,
        "host": parsed.hostname,
        "port": port,
        "page_id": page_id,
    }


def _build_auth(data):
    """Build (headers, auth) for a request based on the client-supplied auth_type."""
    headers = {}
    auth = None
    auth_type = data.get("auth_type", "none")
    if auth_type == "basic":
        auth = (data.get("username", ""), data.get("password", ""))
    elif auth_type == "token":
        headers["Authorization"] = f"Bearer {data.get('token', '')}"
    return headers, auth


def classify_portal_response(status_code, body):
    """Name what a Portal response means so the UI can react without guessing from raw codes:
    'ok' (2xx); 'unauthorized' (401, credentials rejected); 'blocked' (403 with an empty body --
    how the Portal answers a client IP it has blocked after repeated failed logins); 'forbidden'
    (403 with a message, e.g. a dashboard that can't be exported); or 'error' (anything else)."""
    if 200 <= status_code < 300:
        return "ok"
    if status_code == 401:
        return "unauthorized"
    if status_code == 403:
        return "forbidden" if (body or "").strip() else "blocked"
    return "error"


_XML_PARSER = etree.XMLParser(strip_cdata=False)


def _format_xml(raw_text):
    """Pretty-print XML for display; fall back to raw text (e.g. error pages) if it doesn't parse."""
    try:
        parsed_xml = etree.fromstring(raw_text.encode("utf-8"), parser=_XML_PARSER)
        has_declaration = raw_text.lstrip().startswith("<?xml")
        pretty = etree.tostring(parsed_xml, pretty_print=True, xml_declaration=has_declaration, encoding="UTF-8")
        return pretty.decode("utf-8")
    except etree.XMLSyntaxError:
        return raw_text


@app.route("/health")
def health():
    return {"status": "ok"}


@app.route("/api/export", methods=["POST"])
def export_dashboard():
    data = request.get_json(silent=True) or {}

    parsed = parse_netops_url(data.get("url") or "")
    host = parsed["host"]
    protocol = parsed["protocol"]
    port = data.get("port") or parsed["port"]
    page_id = data.get("page_id") or parsed["page_id"]

    if not host or not page_id:
        return jsonify({"error": "A valid Portal URL and Dashboard ID (pg=) are required."}), 400

    target_url = f"{protocol}://{host}:{port}/pc/center/webservice/dashboards/{page_id}"

    headers, auth = _build_auth(data)
    headers["Accept"] = "application/xml"

    verify_ssl = not data.get("ignore_ssl", False)

    try:
        response = requests.get(target_url, headers=headers, auth=auth, verify=verify_ssl, timeout=15)
    except requests.exceptions.RequestException as exc:
        return jsonify({"error": str(exc), "target_url": target_url}), 502

    return jsonify({
        "status_code": response.status_code,
        "kind": classify_portal_response(response.status_code, response.text),
        "target_url": target_url,
        "xml": _format_xml(response.text),
    })


# A page ID that never exists as an exportable dashboard. The Portal checks credentials
# before looking at the page, so the answer says whether the credentials were accepted
# without fetching or changing anything.
_CREDENTIAL_PROBE_PAGE_ID = "1"


@app.route("/api/test-credentials", methods=["POST"])
def test_credentials():
    """Checks whether a Portal server accepts the supplied credentials, using one read-only GET.
    401 means rejected, an empty 403 means this client is blocked; any other answer (including
    the 403/404 for the probe page itself) means the credentials were accepted."""
    data = request.get_json(silent=True) or {}

    parsed = parse_netops_url(data.get("url") or "")
    host = parsed["host"]
    port = data.get("port") or parsed["port"]
    if not host:
        return jsonify({"error": "A valid Portal URL is required."}), 400

    target_url = f"{parsed['protocol']}://{host}:{port}/pc/center/webservice/dashboards/{_CREDENTIAL_PROBE_PAGE_ID}"

    headers, auth = _build_auth(data)
    headers["Accept"] = "application/xml"
    verify_ssl = not data.get("ignore_ssl", False)

    try:
        response = requests.get(target_url, headers=headers, auth=auth, verify=verify_ssl, timeout=15)
    except requests.exceptions.RequestException as exc:
        return jsonify({"error": str(exc), "target_url": target_url}), 502

    kind = classify_portal_response(response.status_code, response.text)
    return jsonify({
        "accepted": kind in ("ok", "forbidden") or response.status_code == 404,
        "kind": kind,
        "status_code": response.status_code,
        "target_url": target_url,
    })


# Exportable dashboards are the pages under a second-level menu whose parent is the
# top-level "Performance" menu (MenuID 3) -- the same rule the Portal export endpoint
# enforces. Titles live in the *_i18n tables; the base columns are mostly NULL.
_LIST_DASHBOARDS_SQL = """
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
"""


def _query_dashboards(conn, username):
    """Return the exportable dashboards for the tenant that owns the given Portal user."""
    with conn.cursor() as cur:
        cur.execute("SELECT TenantID FROM user_definitions WHERE Name = %s", (username,))
        user_row = cur.fetchone()
        if not user_row or user_row["TenantID"] is None:
            raise ValueError(f"Portal user '{username}' was not found in the database.")
        cur.execute(_LIST_DASHBOARDS_SQL, (user_row["TenantID"],))
        return cur.fetchall()


class PortalDbError(Exception):
    """A failure reaching or logging in to the Portal database; the message says which step failed."""


@contextmanager
def _portal_db(data, host):
    """Yield an open, read-only connection to the Portal database. If SSH credentials are
    supplied the database is reached through an SSH tunnel to the Portal host; otherwise directly."""
    try:
        db_port = int(data.get("db_port") or 3306)
        ssh_port = int(data.get("ssh_port") or 22)
    except ValueError:
        raise ValueError("The database port and SSH port must be numbers.") from None
    ssh_client = None
    channel = None
    conn = None
    try:
        connect_args = dict(
            user=data.get("db_user", ""), password=data.get("db_password", ""),
            database=data.get("db_name") or "netqosportal", connect_timeout=15,
            cursorclass=pymysql.cursors.DictCursor, defer_connect=True,
        )
        if data.get("ssh_user"):
            try:
                ssh_client = paramiko.SSHClient()
                ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                ssh_client.connect(
                    host, port=ssh_port, username=data["ssh_user"],
                    password=data.get("ssh_password", ""), timeout=15, allow_agent=False, look_for_keys=False,
                )
                channel = ssh_client.get_transport().open_channel("direct-tcpip", ("127.0.0.1", db_port), ("127.0.0.1", 0))
            except (paramiko.SSHException, OSError) as exc:
                raise PortalDbError(f"SSH connection failed: {exc}") from exc
            try:
                # The SSH channel already encrypts the traffic (and can't be wrapped in TLS).
                conn = pymysql.connect(host="127.0.0.1", port=db_port, ssl_disabled=True, **connect_args)
                conn.connect(channel)
            except (pymysql.MySQLError, OSError) as exc:
                raise PortalDbError(f"Database connection failed (through the SSH tunnel): {exc}") from exc
        else:
            try:
                conn = pymysql.connect(host=host, port=db_port, **connect_args)
                conn.connect()
            except (pymysql.MySQLError, OSError) as exc:
                raise PortalDbError(f"Database connection failed: {exc}") from exc
        yield conn
    finally:
        for resource in (conn, channel, ssh_client):
            if resource:
                try:
                    resource.close()
                except Exception:
                    pass


@app.route("/api/list-dashboards", methods=["POST"])
def list_dashboards():
    """Lists every exportable dashboard (ID, title, menu) by querying the Portal database
    read-only. The Portal REST API has no list endpoint."""
    data = request.get_json(silent=True) or {}

    host = parse_netops_url(data.get("url") or "")["host"]
    username = data.get("username")
    if not host or not username:
        return jsonify({"error": "A valid Portal URL and a Basic-auth username are required."}), 400

    try:
        with _portal_db(data, host) as conn:
            dashboards = _query_dashboards(conn, username)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except (PortalDbError, pymysql.MySQLError, OSError) as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({"dashboards": dashboards})


# The tables the dashboard listing reads.
_LISTING_TABLES = ("page_info2", "page_info2_i18n", "menus", "menus_i18n", "user_definitions")


@app.route("/api/test-database", methods=["POST"])
def test_database():
    """Checks the database settings used by 'Load All Dashboards' without listing anything:
    connects (directly or through the SSH tunnel), confirms the tables the listing reads are
    readable, and -- if a Portal username is given -- that the user exists."""
    data = request.get_json(silent=True) or {}

    host = parse_netops_url(data.get("url") or "")["host"]
    if not host:
        return jsonify({"error": "A valid Portal URL is required."}), 400

    try:
        with _portal_db(data, host) as conn:
            with conn.cursor() as cur:
                for table in _LISTING_TABLES:
                    try:
                        cur.execute(f"SELECT 1 FROM {table} LIMIT 1")
                    except pymysql.MySQLError as exc:
                        raise PortalDbError(f"Connected, but the database user cannot read '{table}': {exc}") from exc
            username = data.get("username")
            tenant_note = ""
            if username:
                with conn.cursor() as cur:
                    cur.execute("SELECT TenantID FROM user_definitions WHERE Name = %s", (username,))
                    user_row = cur.fetchone()
                if not user_row or user_row["TenantID"] is None:
                    raise ValueError(f"Connected, but the Portal user '{username}' was not found in the database.")
                tenant_note = f" Portal user '{username}' found (tenant {user_row['TenantID']})."
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except (PortalDbError, pymysql.MySQLError, OSError) as exc:
        return jsonify({"error": str(exc)}), 502

    route = "through the SSH tunnel" if data.get("ssh_user") else "directly"
    return jsonify({"message": f"Connected {route}; the dashboard tables are readable.{tenant_note}"})


@app.route("/api/format-xml", methods=["POST"])
def format_xml():
    """Pretty-prints client-supplied XML (e.g. an uploaded dashboard file) for display."""
    data = request.get_json(silent=True) or {}
    return jsonify({"xml": _format_xml(data.get("xml") or "")})


def _post_dashboard_xml(data, path_suffix):
    """POST the client-supplied dashboard XML to a dashboards/<path_suffix> endpoint
    and relay the target server's status/reason/body back to the caller."""
    parsed = parse_netops_url(data.get("url") or "")
    host = parsed["host"]
    protocol = parsed["protocol"]
    port = data.get("port") or parsed["port"]
    xml = data.get("xml") or ""

    if not host or not xml:
        return jsonify({"error": "A valid target URL and an XML file are required."}), 400

    target_url = f"{protocol}://{host}:{port}/pc/center/webservice/dashboards/{path_suffix}"

    headers, auth = _build_auth(data)
    headers["Content-Type"] = "application/xml"

    verify_ssl = not data.get("ignore_ssl", False)

    try:
        response = requests.post(
            target_url, data=xml.encode("utf-8"), headers=headers, auth=auth, verify=verify_ssl, timeout=15
        )
    except requests.exceptions.RequestException as exc:
        return jsonify({"error": str(exc), "target_url": target_url}), 502

    return jsonify({
        "status_code": response.status_code,
        "kind": classify_portal_response(response.status_code, response.text),
        "reason": response.reason,
        "target_url": target_url,
        "response_body": response.text,
    })


@app.route("/api/import", methods=["POST"])
def import_dashboard():
    data = request.get_json(silent=True) or {}
    return _post_dashboard_xml(data, "import")


@app.route("/api/test-import", methods=["POST"])
def test_import_dashboard():
    """Validates a dashboard import against the target server without committing it --
    the Portal test endpoint checks for menuItem/dashboardTitle collisions up front."""
    data = request.get_json(silent=True) or {}
    return _post_dashboard_xml(data, "test/")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/app/url")
def url_tab():
    return render_template("url.html")


@app.route("/app/database")
def database_tab():
    return render_template("database.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
