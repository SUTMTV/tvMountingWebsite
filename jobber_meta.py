"""Jobber -> Meta Conversions API sync for Southern Utah TV Mounting.

Jobber webhooks (QUOTE_APPROVED, INVOICE_UPDATE; REQUEST_CREATE is accepted but ignored) are verified with
HMAC-SHA256, acknowledged immediately, and processed in a background thread that
fetches the record from Jobber's GraphQL API and sends a hashed server event to
Meta's Conversions API.

Environment variables (see SETUP.md):
  JOBBER_CLIENT_ID, JOBBER_CLIENT_SECRET, JOBBER_REDIRECT_URI, JOBBER_SETUP_KEY
  JOBBER_GRAPHQL_VERSION (optional, default 2025-04-16)
  META_PIXEL_ID (default 1713880446802417), META_CAPI_TOKEN, META_TEST_EVENT_CODE (optional)
  META_GRAPH_VERSION (optional, default v27.0)
  DATABASE_URL (Render Postgres; if unset a local SQLite file is used, which does NOT
  survive Render restarts)
"""
import base64
import hashlib
import hmac
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from datetime import datetime

import requests
from flask import Blueprint, jsonify, redirect, request, session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jobber_meta")
log.setLevel(logging.INFO)

bp = Blueprint("jobber_meta", __name__)

JOBBER_AUTHORIZE_URL = "https://api.getjobber.com/api/oauth/authorize"
JOBBER_TOKEN_URL = "https://api.getjobber.com/api/oauth/token"
JOBBER_GRAPHQL_URL = "https://api.getjobber.com/api/graphql"

# topic -> (Meta event name, Jobber object)
TOPIC_EVENTS = {
    # REQUEST_CREATE is intentionally not mapped: the browser pixel fires Lead on
    # /thank-you, so a server-side Lead would double-count website leads.
    "QUOTE_APPROVED": "QuoteApproved",
    "INVOICE_UPDATE": "Purchase",
    "INVOICE_PAID": "Purchase",  # handled too, in case this topic exists on the app
}

US_STATES = {
    "alabama": "al", "alaska": "ak", "arizona": "az", "arkansas": "ar", "california": "ca",
    "colorado": "co", "connecticut": "ct", "delaware": "de", "district of columbia": "dc",
    "florida": "fl", "georgia": "ga", "hawaii": "hi", "idaho": "id", "illinois": "il",
    "indiana": "in", "iowa": "ia", "kansas": "ks", "kentucky": "ky", "louisiana": "la",
    "maine": "me", "maryland": "md", "massachusetts": "ma", "michigan": "mi", "minnesota": "mn",
    "mississippi": "ms", "missouri": "mo", "montana": "mt", "nebraska": "ne", "nevada": "nv",
    "new hampshire": "nh", "new jersey": "nj", "new mexico": "nm", "new york": "ny",
    "north carolina": "nc", "north dakota": "nd", "ohio": "oh", "oklahoma": "ok", "oregon": "or",
    "pennsylvania": "pa", "rhode island": "ri", "south carolina": "sc", "south dakota": "sd",
    "tennessee": "tn", "texas": "tx", "utah": "ut", "vermont": "vt", "virginia": "va",
    "washington": "wa", "west virginia": "wv", "wisconsin": "wi", "wyoming": "wy",
}
COUNTRIES = {"united states": "us", "united states of america": "us", "usa": "us", "u.s.a.": "us",
             "u.s.": "us", "canada": "ca"}


def env(name, default=None):
    value = os.environ.get(name)
    return value if value not in (None, "") else default


# --------------------------------------------------------------------------
# Storage (tokens + processed-event dedupe). Postgres if DATABASE_URL is set.
# --------------------------------------------------------------------------
class Store:
    def __init__(self, database_url=None, sqlite_path=None):
        self.database_url = database_url if database_url is not None else env("DATABASE_URL")
        self.sqlite_path = sqlite_path or env("JOBBER_TOKEN_DB", "/tmp/jobber_tokens.sqlite3")
        self.pg = bool(self.database_url)
        self._lock = threading.Lock()
        self._init()

    def _connect(self):
        if self.pg:
            import psycopg  # only needed when DATABASE_URL is set
            url = self.database_url.replace("postgres://", "postgresql://", 1)
            return psycopg.connect(url)
        return sqlite3.connect(self.sqlite_path, timeout=10)

    def _q(self, sql):
        return sql.replace("?", "%s") if self.pg else sql

    def _init(self):
        with self._lock, self._connect() as conn:
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS jobber_kv (k TEXT PRIMARY KEY, v TEXT)")
            cur.execute("CREATE TABLE IF NOT EXISTS meta_sent (event_key TEXT PRIMARY KEY, sent_at BIGINT)")
            conn.commit()

    def get(self, key):
        with self._lock, self._connect() as conn:
            cur = conn.cursor()
            cur.execute(self._q("SELECT v FROM jobber_kv WHERE k = ?"), (key,))
            row = cur.fetchone()
            return row[0] if row else None

    def set_many(self, mapping):
        with self._lock, self._connect() as conn:
            cur = conn.cursor()
            for k, v in mapping.items():
                cur.execute(self._q("DELETE FROM jobber_kv WHERE k = ?"), (k,))
                if v is not None:
                    cur.execute(self._q("INSERT INTO jobber_kv (k, v) VALUES (?, ?)"), (k, v))
            conn.commit()

    def claim(self, event_key):
        """Return True the first time an event_key is claimed, False afterwards."""
        with self._lock, self._connect() as conn:
            cur = conn.cursor()
            cur.execute(self._q("SELECT 1 FROM meta_sent WHERE event_key = ?"), (event_key,))
            if cur.fetchone():
                return False
            cur.execute(self._q("INSERT INTO meta_sent (event_key, sent_at) VALUES (?, ?)"),
                        (event_key, int(time.time())))
            conn.commit()
            return True

    def release(self, event_key):
        with self._lock, self._connect() as conn:
            cur = conn.cursor()
            cur.execute(self._q("DELETE FROM meta_sent WHERE event_key = ?"), (event_key,))
            conn.commit()


_store = None


def store():
    global _store
    if _store is None:
        _store = Store()
    return _store


# --------------------------------------------------------------------------
# Webhook signature
# --------------------------------------------------------------------------
def verify_signature(raw_body: bytes, header_value: str, secret: str) -> bool:
    if not header_value or not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, header_value.strip())


# --------------------------------------------------------------------------
# Normalization + hashing (Meta customer information rules)
# --------------------------------------------------------------------------
def _sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _ascii_lower(value):
    value = unicodedata.normalize("NFKD", value)
    return value.lower().strip()


def norm_email(v):
    v = (v or "").strip().lower()
    return v if "@" in v else None


def norm_phone(v, country="us"):
    digits = re.sub(r"\D", "", v or "").lstrip("0")
    if not digits:
        return None
    if country == "us" and len(digits) == 10:
        digits = "1" + digits
    return digits if len(digits) >= 8 else None


def norm_name(v):
    v = _ascii_lower(v or "")
    v = "".join(ch for ch in v if ch.isalpha())
    return v or None


def norm_city(v):
    v = _ascii_lower(v or "")
    v = "".join(ch for ch in v if ch.isalpha())
    return v or None


def norm_state(v):
    v = _ascii_lower(v or "")
    if not v:
        return None
    if v in US_STATES:
        return US_STATES[v]
    v = "".join(ch for ch in v if ch.isalpha())
    return v or None


def norm_zip(v):
    v = re.sub(r"[\s-]", "", (v or "").lower())
    if re.match(r"^\d{5}", v):
        return v[:5]
    return v or None


def norm_country(v):
    v = _ascii_lower(v or "")
    if not v:
        return None
    if v in COUNTRIES:
        return COUNTRIES[v]
    return v if len(v) == 2 and v.isalpha() else None


def build_user_data(person):
    """person: dict with email, phone, first_name, last_name, city, state, zip, country.
    Returns hashed user_data; missing values are omitted."""
    country = norm_country(person.get("country")) or "us"
    fields = {
        "em": norm_email(person.get("email")),
        "ph": norm_phone(person.get("phone"), country),
        "fn": norm_name(person.get("first_name")),
        "ln": norm_name(person.get("last_name")),
        "ct": norm_city(person.get("city")),
        "st": norm_state(person.get("state")),
        "zp": norm_zip(person.get("zip")),
        "country": country,
    }
    return {k: [_sha(v)] for k, v in fields.items() if v}


# --------------------------------------------------------------------------
# Jobber OAuth + GraphQL
# --------------------------------------------------------------------------
class JobberError(Exception):
    pass


def _save_tokens(data):
    mapping = {"access_token": data.get("access_token")}
    if data.get("refresh_token"):  # rotation on: new refresh token; keep old if omitted
        mapping["refresh_token"] = data["refresh_token"]
    mapping["expires_at"] = str(int(time.time()) + int(data.get("expires_in") or 3600))
    store().set_many(mapping)


def exchange_code(code, code_verifier):
    resp = requests.post(JOBBER_TOKEN_URL, data={
        "client_id": env("JOBBER_CLIENT_ID", ""),
        "client_secret": env("JOBBER_CLIENT_SECRET", ""),
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": env("JOBBER_REDIRECT_URI", ""),
        "code_verifier": code_verifier,
    }, timeout=15)
    if resp.status_code != 200:
        raise JobberError(f"token exchange failed: HTTP {resp.status_code}")
    _save_tokens(resp.json())


_refresh_lock = threading.Lock()


def refresh_access_token():
    with _refresh_lock:
        refresh = store().get("refresh_token")
        if not refresh:
            raise JobberError("no Jobber refresh token stored; visit /jobber/connect")
        resp = requests.post(JOBBER_TOKEN_URL, data={
            "client_id": env("JOBBER_CLIENT_ID", ""),
            "client_secret": env("JOBBER_CLIENT_SECRET", ""),
            "grant_type": "refresh_token",
            "refresh_token": refresh,
        }, timeout=15)
        if resp.status_code != 200:
            raise JobberError(f"token refresh failed: HTTP {resp.status_code}")
        data = resp.json()
        if data.get("warning"):
            log.warning("Jobber token refresh returned a warning")
        _save_tokens(data)  # persist rotated tokens before any further API call
        return data["access_token"]


def get_access_token():
    token = store().get("access_token")
    expires_at = int(store().get("expires_at") or 0)
    if not token or expires_at - 120 < time.time():
        token = refresh_access_token()
    return token


def graphql(query, variables):
    token = get_access_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "X-JOBBER-GRAPHQL-VERSION": env("JOBBER_GRAPHQL_VERSION", "2025-04-16"),
        "Content-Type": "application/json",
    }
    resp = requests.post(JOBBER_GRAPHQL_URL, json={"query": query, "variables": variables},
                         headers=headers, timeout=15)
    if resp.status_code == 401:
        headers["Authorization"] = f"Bearer {refresh_access_token()}"
        resp = requests.post(JOBBER_GRAPHQL_URL, json={"query": query, "variables": variables},
                             headers=headers, timeout=15)
    if resp.status_code != 200:
        raise JobberError(f"GraphQL HTTP {resp.status_code}")
    body = resp.json()
    if body.get("errors"):
        parts = []
        for err in body["errors"]:
            message = err.get("message") or "error"
            path = err.get("path")
            problems = (err.get("extensions") or {}).get("problems") or []
            detail = message
            if path:
                detail += " path=" + ".".join(str(p) for p in path)
            if problems:
                detail += " problems=" + "; ".join(
                    (p.get("explanation") or p.get("message") or "") for p in problems
                )
            parts.append(detail)
        raise JobberError("GraphQL errors: " + " | ".join(parts))
    return body.get("data") or {}


CLIENT_FIELDS = """
    id firstName lastName email phone
    emails { address }
    phones { number }
    billingAddress { city province postalCode country }
"""
ADDRESS_FIELDS = "city province postalCode country"

QUERIES = {
    "REQUEST_CREATE": f"""
      query($id: EncodedId!) {{
        request(id: $id) {{
          id email phone contactName
          client {{ {CLIENT_FIELDS} }}
          property {{ address {{ {ADDRESS_FIELDS} }} }}
        }}
      }}""",
    "QUOTE_APPROVED": f"""
      query($id: EncodedId!) {{
        quote(id: $id) {{
          id quoteStatus amounts {{ total }}
          client {{ {CLIENT_FIELDS} }}
          property {{ address {{ {ADDRESS_FIELDS} }} }}
        }}
      }}""",
    "INVOICE": f"""
      query($id: EncodedId!) {{
        invoice(id: $id) {{
          id invoiceStatus amounts {{ total paymentsTotal invoiceBalance }}
          client {{ {CLIENT_FIELDS} }}
          billingAddress {{ {ADDRESS_FIELDS} }}
        }}
      }}""",
}


def _first(seq, key):
    for item in seq or []:
        if item and item.get(key):
            return item[key]
    return None


def person_from_record(topic, record):
    client = record.get("client") or {}
    address = ((record.get("property") or {}).get("address")
               or record.get("billingAddress")
               or client.get("billingAddress") or {})
    first = client.get("firstName")
    last = client.get("lastName")
    if not first and not last and record.get("contactName"):
        parts = record["contactName"].split()
        first, last = parts[0], (parts[-1] if len(parts) > 1 else None)
    return {
        "email": record.get("email") or client.get("email") or _first(client.get("emails"), "address"),
        "phone": record.get("phone") or client.get("phone") or _first(client.get("phones"), "number"),
        "first_name": first,
        "last_name": last,
        "city": address.get("city"),
        "state": address.get("province"),
        "zip": address.get("postalCode"),
        "country": address.get("country"),
    }


def _event_time(occurred_at):
    try:
        ts = int(datetime.fromisoformat(occurred_at).timestamp())
    except Exception:
        ts = int(time.time())
    now = int(time.time())
    if ts > now or ts < now - 6 * 86400:
        ts = now
    return ts


def _invoice_is_paid(record):
    status = str(record.get("invoiceStatus") or "").strip().upper()
    if status == "PAID":
        return True
    amounts = record.get("amounts") or {}
    try:
        balance = float(amounts.get("invoiceBalance"))
        paid = float(amounts.get("paymentsTotal") or 0)
    except (TypeError, ValueError):
        return False
    return paid > 0 and balance <= 0 and status not in ("DRAFT", "BAD_DEBT")


def build_event(topic, item_id, occurred_at, record):
    """Return (dedupe_key, event dict) or (None, None) if nothing should be sent."""
    name = TOPIC_EVENTS.get(topic)
    if not name or not record:
        return None, None
    if name == "Purchase" and not _invoice_is_paid(record):
        return None, None

    user_data = build_user_data(person_from_record(topic, record))
    if not any(k in user_data for k in ("em", "ph")):
        # country alone can't match anyone
        if not any(k in user_data for k in ("fn", "ln", "zp")):
            return None, None

    event = {
        "event_name": name,
        "event_time": _event_time(occurred_at),
        "event_id": f"jobber-{topic.lower()}-{item_id}",
        "action_source": "system_generated",
        "user_data": user_data,
        "custom_data": {"lead_event_source": "Jobber", "event_source": "crm"},
    }
    amounts = record.get("amounts") or {}
    if name == "QuoteApproved" and amounts.get("total") is not None:
        event["custom_data"].update({"value": float(amounts["total"]), "currency": "USD"})
    if name == "Purchase":
        value = amounts.get("total")
        if value is None:
            value = amounts.get("paymentsTotal")
        event["custom_data"].update({"value": float(value or 0), "currency": "USD"})
    # One Purchase per invoice, even if Jobber sends several updates.
    key = f"Purchase:{item_id}" if name == "Purchase" else f"{topic}:{item_id}"
    return key, event


def send_to_meta(event):
    token = env("META_CAPI_TOKEN")
    if not token:
        raise RuntimeError("META_CAPI_TOKEN not set")
    pixel = env("META_PIXEL_ID", "1713880446802417")
    version = env("META_GRAPH_VERSION", "v27.0")
    payload = {"data": [event], "access_token": token}
    if env("META_TEST_EVENT_CODE"):
        payload["test_event_code"] = env("META_TEST_EVENT_CODE")
    resp = requests.post(f"https://graph.facebook.com/{version}/{pixel}/events", json=payload, timeout=15)
    if resp.status_code != 200:
        # Meta error bodies can echo input; log status and error code only.
        code = None
        try:
            code = resp.json().get("error", {}).get("code")
        except Exception:
            pass
        raise RuntimeError(f"Meta CAPI HTTP {resp.status_code} code={code}")
    return resp.json()


def process_webhook(event):
    topic = event.get("topic")
    item_id = event.get("itemId")
    log.info("Jobber webhook received: topic=%s item=%s", topic, item_id)
    if topic == "APP_DISCONNECT":
        store().set_many({"access_token": None, "refresh_token": None, "expires_at": None})
        log.info("Jobber app disconnected; stored tokens cleared")
        return
    if topic not in TOPIC_EVENTS or not item_id:
        return
    query_key = "INVOICE" if topic in ("INVOICE_UPDATE", "INVOICE_PAID") else topic
    field = {"REQUEST_CREATE": "request", "QUOTE_APPROVED": "quote", "INVOICE": "invoice"}[query_key]
    key = None
    try:
        record = None
        for attempt in range(4):
            data = graphql(QUERIES[query_key], {"id": item_id})
            record = data.get(field)
            if query_key != "INVOICE" or not record or _invoice_is_paid(record) or attempt == 3:
                break
            time.sleep(5 * (attempt + 1))
        key, meta_event = build_event(topic, item_id, event.get("occurredAt"), record)
        if not meta_event:
            status = (record or {}).get("invoiceStatus")
            amounts = (record or {}).get("amounts") or {}
            log.warning("Jobber %s %s: nothing to send (record_found=%s invoiceStatus=%s "
                        "paymentsTotal=%s invoiceBalance=%s)", topic, item_id, bool(record), status,
                        amounts.get("paymentsTotal"), amounts.get("invoiceBalance"))
            return
        if not store().claim(key):
            log.info("Jobber %s %s: already sent, skipping", topic, item_id)
            return
        try:
            send_to_meta(meta_event)
        except Exception:
            store().release(key)
            raise
        log.info("Sent Meta %s for Jobber %s %s", meta_event["event_name"], topic, item_id)
    except Exception as exc:  # never include record data in logs
        log.error("Jobber %s %s failed: %s", topic, item_id, exc)


def _run_async(event):
    threading.Thread(target=process_webhook, args=(event,), daemon=True).start()


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@bp.route("/webhooks/jobber", methods=["POST"])
def jobber_webhook():
    raw = request.get_data()
    signature = request.headers.get("X-Jobber-Hmac-SHA256", "")
    if not verify_signature(raw, signature, env("JOBBER_CLIENT_SECRET", "")):
        return jsonify({"error": "invalid signature"}), 401
    try:
        payload = request.get_json(force=True, silent=True) or {}
        event = (payload.get("data") or {}).get("webHookEvent") or {}
    except Exception:
        event = {}
    if event.get("topic") in TOPIC_EVENTS or event.get("topic") == "APP_DISCONNECT":
        _run_async(event)
    return jsonify({"ok": True}), 200


def _setup_allowed():
    key = env("JOBBER_SETUP_KEY")
    supplied = request.args.get("key") or session.get("jobber_setup_ok")
    return bool(key) and bool(supplied) and hmac.compare_digest(key, supplied)


@bp.route("/jobber/connect")
def jobber_connect():
    if not _setup_allowed():
        return "Not found", 404
    if not env("JOBBER_CLIENT_ID") or not env("JOBBER_REDIRECT_URI"):
        return "JOBBER_CLIENT_ID / JOBBER_REDIRECT_URI not configured", 500
    session["jobber_setup_ok"] = request.args.get("key") or session.get("jobber_setup_ok")
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    session["jobber_oauth_state"] = state
    session["jobber_pkce_verifier"] = verifier
    from urllib.parse import urlencode
    params = urlencode({
        "response_type": "code",
        "client_id": env("JOBBER_CLIENT_ID"),
        "redirect_uri": env("JOBBER_REDIRECT_URI"),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    return redirect(f"{JOBBER_AUTHORIZE_URL}?{params}")


@bp.route("/jobber/callback")
def jobber_callback():
    if not _setup_allowed():
        return "Not found", 404
    state = request.args.get("state")
    expected = session.pop("jobber_oauth_state", None)
    verifier = session.pop("jobber_pkce_verifier", None)
    if not state or not expected or not hmac.compare_digest(state, expected) or not verifier:
        return "Invalid OAuth state. Start again at /jobber/connect.", 400
    code = request.args.get("code")
    if not code:
        return "No authorization code returned.", 400
    try:
        exchange_code(code, verifier)
    except Exception as exc:
        log.error("Jobber OAuth callback failed: %s", exc)
        return "Could not connect to Jobber. Check the server logs.", 502
    session.pop("jobber_setup_ok", None)
    return "Jobber connected. Tokens stored. You can close this tab."


@bp.route("/jobber/status")
def jobber_status():
    if not _setup_allowed():
        return "Not found", 404
    try:
        connected = bool(store().get("refresh_token"))
        storage = "postgres" if store().pg else "sqlite (not persistent on Render)"
    except Exception:
        return jsonify({"error": "storage unavailable"}), 500
    return jsonify({"jobber_connected": connected, "storage": storage,
                    "meta_token_set": bool(env("META_CAPI_TOKEN"))})


def init_app(app):
    secret = env("FLASK_SECRET_KEY") or env("JOBBER_CLIENT_SECRET") or "southern-utah-tv-quote"
    app.secret_key = hashlib.sha256(("flask-session:" + secret).encode()).hexdigest()
    # Render terminates TLS; local HTTP testing still needs the session cookie.
    app.config.update(SESSION_COOKIE_SECURE=bool(env("RENDER")), SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_HTTPONLY=True)
    app.register_blueprint(bp)
