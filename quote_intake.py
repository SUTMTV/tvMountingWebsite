"""Two-step website quote intake: capture a Jobber lead, then hand off to the hosted form."""
import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl

import jobber_meta
import quote_forms

log = logging.getLogger("quote_intake")

UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")
SERVICE_FORMS = {
    "tv-mounting": "tv",
    "media-walls": "media",
    "speakers": "speakers",
}
RATE_LIMIT = 5
RATE_WINDOW = 15 * 60
HONEYPOT_FIELD = "company_website"


def env(name, default=None):
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def dry_run():
    return env("QUOTE_INTAKE_DRY_RUN") == "1"


def clean(value, limit=200):
    value = re.sub(r"\s+", " ", (value or "").strip())
    return value[:limit]


def digits(phone):
    return re.sub(r"\D", "", phone or "")


def split_name(name):
    parts = clean(name, 80).split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], " ".join(parts[1:])


def parse_address(raw):
    text = clean(raw, 200)
    address = {
        "street1": "",
        "city": "",
        "province": "Utah",
        "postalCode": "",
        "country": "United States",
    }
    # "St. George, UT 84790" has no street. Do not treat the city as street1.
    city_state_zip = re.match(
        r"^([^,]+),\s*([A-Za-z]{2}|Utah)\s+(\d{5}(?:-\d{4})?)$",
        text,
        re.I,
    )
    if city_state_zip:
        address["city"] = city_state_zip.group(1).strip()
        address["province"] = city_state_zip.group(2).strip()
        address["postalCode"] = city_state_zip.group(3)
        return address
    match = re.match(
        r"^(.*?),\s*([^,]+?)(?:,\s*|\s+)([A-Za-z]{2}|Utah)?\s*(\d{5}(?:-\d{4})?)?$",
        text,
        re.I,
    )
    if match:
        address["street1"] = match.group(1).strip()
        address["city"] = match.group(2).strip()
        if match.group(3):
            address["province"] = match.group(3).strip()
        if match.group(4):
            address["postalCode"] = match.group(4)
        return address
    address["street1"] = text
    return address


def collect_utms(form):
    params = {}
    for key in UTM_KEYS:
        value = clean(form.get(key), 200)
        if value and "{{" not in value:
            params[key] = value
    if "utm_source" not in params:
        params["utm_source"] = "Website"
        params.setdefault("utm_medium", "direct")
    return params


def validate(form):
    errors = {}
    name = clean(form.get("name"), 80)
    phone = clean(form.get("phone"), 40)
    email = clean(form.get("email"), 120).lower()
    address = clean(form.get("address"), 200)
    details = clean(form.get("details"), 200)
    if len(name) < 2:
        errors["name"] = "Please enter your name."
    if len(digits(phone)) < 10:
        errors["phone"] = "Please enter a 10-digit phone number."
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = "Please enter a valid email address."
    if len(address) < 5:
        errors["address"] = "Please enter the service address."
    return {
        "name": name,
        "phone": phone,
        "email": email,
        "address": address,
        "details": details,
        "service": SERVICE_FORMS.get(clean(form.get("service"), 40), "tv"),
        "utms": collect_utms(form),
    }, errors


def csrf_token(session):
    token = session.get("quote_csrf")
    if not token:
        token = secrets.token_urlsafe(24)
        session["quote_csrf"] = token
    return token


def csrf_ok(session, supplied):
    expected = session.get("quote_csrf") or ""
    return bool(expected) and bool(supplied) and hmac.compare_digest(expected, supplied)


def client_ip(request):
    forwarded = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return forwarded or (request.remote_addr or "unknown")


def _ensure_rate_table(store):
    with store._lock, store._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS quote_rate (ip TEXT, submitted_at BIGINT)"
        )
        conn.commit()


def rate_limited(ip):
    store = jobber_meta.store()
    _ensure_rate_table(store)
    cutoff = int(time.time()) - RATE_WINDOW
    with store._lock, store._connect() as conn:
        cur = conn.cursor()
        cur.execute(store._q("DELETE FROM quote_rate WHERE submitted_at < ?"), (cutoff,))
        cur.execute(store._q("SELECT COUNT(*) FROM quote_rate WHERE ip = ?"), (ip,))
        count = cur.fetchone()[0]
        conn.commit()
    return count >= RATE_LIMIT


def record_attempt(ip):
    store = jobber_meta.store()
    _ensure_rate_table(store)
    with store._lock, store._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            store._q("INSERT INTO quote_rate (ip, submitted_at) VALUES (?, ?)"),
            (ip, int(time.time())),
        )
        conn.commit()


def _phones_match(left, right):
    a, b = digits(left), digits(right)
    if len(a) >= 10:
        a = a[-10:]
    if len(b) >= 10:
        b = b[-10:]
    return bool(a) and a == b


def _emails_match(left, right):
    return bool(left) and (left or "").strip().lower() == (right or "").strip().lower()


CLIENT_SEARCH = """
query($term: String!) {
  clients(first: 10, searchTerm: $term) {
    nodes {
      id firstName lastName
      emails { address }
      phones { number }
      clientProperties(first: 10) {
        nodes { id address { street1 city postalCode } }
      }
    }
  }
}
"""

CLIENT_CREATE = """
mutation($input: ClientCreateInput!) {
  clientCreate(input: $input) {
    client {
      id
      clientProperties(first: 1) { nodes { id } }
    }
    userErrors { message path }
  }
}
"""

PROPERTY_CREATE = """
mutation($clientId: EncodedId!, $input: PropertyCreateInput!) {
  propertyCreate(clientId: $clientId, input: $input) {
    properties { id }
    userErrors { message path }
  }
}
"""

REQUEST_CREATE = """
mutation($input: RequestCreateInput!) {
  requestCreate(input: $input) {
    request { id }
    userErrors { message path }
  }
}
"""

REQUEST_NOTE = """
mutation($requestId: EncodedId!, $input: RequestCreateNoteInput!) {
  requestCreateNote(requestId: $requestId, input: $input) {
    requestNote { id }
    userErrors { message path }
  }
}
"""

REQUEST_EDIT = """
mutation($requestId: EncodedId!, $input: RequestEditInput!) {
  requestEdit(requestId: $requestId, input: $input) {
    request { id title }
    userErrors { message path }
  }
}
"""

CUSTOM_FIELDS = """
query {
  customFieldConfigurations(first: 30) {
    nodes { id label }
  }
}
"""


def _user_errors(payload, key):
    errors = ((payload or {}).get(key) or {}).get("userErrors") or []
    if errors:
        raise jobber_meta.JobberError(errors[0].get("message") or "Jobber rejected the request")


def find_client(email, phone):
    seen = {}
    for term in (email, digits(phone)[-10:], phone):
        if not term:
            continue
        data = jobber_meta.graphql(CLIENT_SEARCH, {"term": term})
        for node in ((data.get("clients") or {}).get("nodes") or []):
            seen[node["id"]] = node
    email_match = None
    phone_match = None
    for node in seen.values():
        emails = [item.get("address") for item in (node.get("emails") or [])]
        phones = [item.get("number") for item in (node.get("phones") or [])]
        if any(_emails_match(email, item) for item in emails):
            email_match = node
            break
        if any(_phones_match(phone, item) for item in phones):
            phone_match = phone_match or node
    return email_match or phone_match


def _utm_custom_fields(utms):
    try:
        data = jobber_meta.graphql(CUSTOM_FIELDS, {})
    except Exception:
        return []
    wanted = {
        "utm_source": utms.get("utm_source"),
        "utm_medium": utms.get("utm_medium"),
        "utm_campaign": utms.get("utm_campaign"),
        "referred by": utms.get("utm_source"),
    }
    fields = []
    for node in ((data.get("customFieldConfigurations") or {}).get("nodes") or []):
        label = (node.get("label") or "").strip().lower()
        value = wanted.get(label)
        if value:
            fields.append({
                "customFieldConfigurationId": node["id"],
                "valueText": value,
            })
    return fields


def create_client(lead):
    first, last = split_name(lead["name"])
    address = parse_address(lead["address"])
    payload = {
        "firstName": first,
        "lastName": last,
        "emails": [{"address": lead["email"], "description": "MAIN", "primary": True}],
        "phones": [{
            "number": lead["phone"],
            "description": "MAIN",
            "primary": True,
            "smsAllowed": True,
        }],
        "billingAddress": address,
    }
    if address.get("street1"):
        payload["properties"] = [{"address": address}]
    else:
        payload["properties"] = [{"address": {
            "street1": lead["address"],
            "city": address.get("city") or "",
            "province": address.get("province") or "Utah",
            "postalCode": address.get("postalCode") or "",
            "country": "United States",
        }}]
    custom = _utm_custom_fields(lead["utms"])
    if custom:
        payload["customFields"] = custom
    data = jobber_meta.graphql(CLIENT_CREATE, {"input": payload})
    _user_errors(data, "clientCreate")
    client = (data.get("clientCreate") or {}).get("client") or {}
    props = ((client.get("clientProperties") or {}).get("nodes") or [])
    return client.get("id"), (props[0]["id"] if props else None)


def ensure_property(client, address_text):
    address = parse_address(address_text)
    street = (address.get("street1") or "").lower()
    city = (address.get("city") or "").lower()
    postal = address.get("postalCode") or ""
    for node in ((client.get("clientProperties") or {}).get("nodes") or []):
        existing = node.get("address") or {}
        existing_street = (existing.get("street1") or "").lower()
        existing_city = (existing.get("city") or "").lower()
        existing_zip = existing.get("postalCode") or ""
        if street and existing_street and (street in existing_street or existing_street in street):
            return node["id"]
        if not street and postal and existing_zip == postal and (not city or city == existing_city):
            return node["id"]
    # A city/ZIP-only address is not a street. Reuse a matching property when we
    # can; otherwise create the request on the client without a new property.
    if not street:
        return None
    data = jobber_meta.graphql(PROPERTY_CREATE, {
        "clientId": client["id"],
        "input": {"properties": [{"address": address}]},
    })
    _user_errors(data, "propertyCreate")
    props = ((data.get("propertyCreate") or {}).get("properties") or [])
    return props[0]["id"] if props else None


def request_title(service):
    return {
        "tv": "Website quote: TV mounting",
        "media": "Website quote: media wall",
        "speakers": "Website quote: speakers",
    }.get(service, "Website quote")


def request_note(lead):
    utm_lines = [f"{key}: {value}" for key, value in lead["utms"].items()]
    lines = [
        "Website step-1 quote request",
        f"Name: {lead['name']}",
        f"Phone: {lead['phone']}",
        f"Email: {lead['email']}",
        f"Address: {lead['address']}",
    ]
    if lead.get("details"):
        lines.append(f"Need: {lead['details']}")
    lines.append("Lead source:")
    lines.extend(utm_lines)
    return "\n".join(lines)


def create_request(client_id, property_id, lead):
    # Authenticated Jobber apps cannot set RequestCreateInput.source; that field
    # is hidden and the API rejects the mutation. leadSource is the writable field.
    payload = {
        "clientId": client_id,
        "title": request_title(lead["service"]),
        "leadSource": (lead.get("utms") or {}).get("utm_source") or "Website",
    }
    if property_id:
        payload["propertyId"] = property_id
    note = request_note(lead)
    # Do not create an assessment. An assessment moves the request out of New
    # and into the unscheduled/assessment state, unlike hosted-form requests.
    data = jobber_meta.graphql(REQUEST_CREATE, {"input": payload})
    _user_errors(data, "requestCreate")
    request_id = ((data.get("requestCreate") or {}).get("request") or {}).get("id")
    if not request_id:
        raise jobber_meta.JobberError("Jobber did not return a request id")
    try:
        note_data = None
        last_error = None
        for field in ("message", "note", "text"):
            try:
                note_data = jobber_meta.graphql(REQUEST_NOTE, {
                    "requestId": request_id,
                    "input": {field: note},
                })
                _user_errors(note_data, "requestCreateNote")
                last_error = None
                break
            except Exception as exc:
                last_error = exc
        if last_error:
            raise last_error
    except Exception as exc:
        log.warning("Jobber request note was not saved: %s", exc)
    return request_id


def capture_lead(lead):
    if dry_run():
        return {"client_id": "dry-run", "request_id": "dry-run", "created_client": False}
    existing = find_client(lead["email"], lead["phone"])
    created = False
    if existing:
        client_id = existing["id"]
        property_id = ensure_property(existing, lead["address"])
    else:
        client_id, property_id = create_client(lead)
        created = True
        if not client_id:
            raise jobber_meta.JobberError("Jobber did not return a client id")
    request_id = create_request(client_id, property_id, lead)
    return {"client_id": client_id, "request_id": request_id, "created_client": created}


def jobber_form_url(base_url, utms):
    parsed = urlparse(base_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    for key in UTM_KEYS:
        query.pop(key, None)
        if utms.get(key):
            query[key] = utms[key]
    return urlunparse(parsed._replace(query=urlencode(query)))


MAX_PHOTOS = 10
MAX_PHOTO_BYTES = 12 * 1024 * 1024
PHOTO_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/avif": ".avif",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "application/pdf": ".pdf",
}


def _ensure_photo_table(store):
    blob = "BYTEA" if store.pg else "BLOB"
    with store._lock, store._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS quote_photos ("
            "token TEXT PRIMARY KEY, request_id TEXT, content_type TEXT, "
            f"filename TEXT, data {blob}, created_at BIGINT)"
        )
        conn.commit()


def collect_details(service, form):
    spec = quote_forms.form_for(service)
    answers = {}
    errors = {}
    for field in spec["fields"]:
        if field["type"] in ("photos", "note"):
            continue
        if field["type"] == "multi":
            values = [clean(value, 200) for value in form.getlist(field["name"])]
            values = [value for value in values if value in field["options"]]
            answers[field["name"]] = values
            if field["required"] and not values:
                errors[field["name"]] = "Choose at least one option."
        else:
            value = clean(form.get(field["name"]), 2000 if field["type"] == "textarea" else 300)
            if field["type"] in ("radio", "select") and value and value not in field["options"]:
                value = ""
            answers[field["name"]] = value
            if field["required"] and not value:
                errors[field["name"]] = "Please answer this question."
    return answers, errors


def details_title(service, answers):
    base = request_title({
        "tv-mounting": "tv",
        "media-walls": "media",
        "speakers": "speakers",
    }.get(service, "tv"))
    bits = []
    if service == "media-walls":
        if answers.get("package"):
            bits.append(answers["package"].split(" (Starting")[0])
        if answers.get("timeline"):
            bits.append(answers["timeline"])
    elif service == "speakers":
        installing = answers.get("installing") or []
        if installing:
            bits.append(", ".join(installing[:2]))
        elif answers.get("project_info"):
            bits.append(answers["project_info"][:60])
    else:
        counts = answers.get("tv_count") or []
        sizes = answers.get("tv_size") or []
        places = answers.get("install_location") or []
        mounts = answers.get("mount_supply") or []
        if counts:
            bits.append(counts[0] + (" TV" if counts[0] == "1" else " TVs"))
        if sizes:
            bits.append(sizes[0])
        if places:
            bits.append(places[0])
        if mounts:
            mount = mounts[0]
            if "MantelMount" in mount or "Drop-Down" in mount:
                bits.append("MantelMount")
            elif "already have" in mount:
                bits.append("own mount")
            else:
                bits.append(mount.replace("Supply ", ""))
    title = base if not bits else base + " – " + ", ".join(bits)
    return title[:140]


def details_note(service, answers, photo_urls):
    spec = quote_forms.form_for(service)
    lines = ["Website step-2 service details"]
    for field in spec["fields"]:
        if field["type"] in ("photos", "note"):
            continue
        value = answers.get(field["name"])
        if isinstance(value, list):
            if not value:
                continue
            shown = ", ".join(value)
        else:
            if not value:
                continue
            shown = value
        lines.append(f"{field['label']}: {shown}")
    if photo_urls:
        lines.append("Photos:")
        lines.extend(photo_urls)
    else:
        lines.append("Photos: —")
    return "\n".join(lines)


HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs"}
HEIF_GENERIC_BRANDS = {b"mif1", b"msf1", b"heif"}
AVIF_BRANDS = {b"avif", b"avis"}


def _ftyp_brands(data):
    if len(data) < 12 or data[4:8] != b"ftyp":
        return set()
    brands = {data[8:12]}
    end = min(len(data), 64)
    for offset in range(16, end - 3, 4):
        brands.add(data[offset:offset + 4])
    return brands


def sniff_upload_type(data):
    """Return an allowed content type from magic bytes, or None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"%PDF"):
        return "application/pdf"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    brands = _ftyp_brands(data)
    if brands & AVIF_BRANDS:
        return "image/avif"
    if brands & HEIF_BRANDS:
        return "image/heic"
    if brands & HEIF_GENERIC_BRANDS:
        return "image/heif"
    return None


def save_photos(request_id, files):
    saved = []
    errors = []
    chosen = [item for item in files if item and item.filename]
    if len(chosen) > MAX_PHOTOS:
        return [], "Please upload 10 photos or fewer."
    store = jobber_meta.store()
    _ensure_photo_table(store)
    for item in chosen:
        data = item.read(MAX_PHOTO_BYTES + 1)
        if not data or len(data) > MAX_PHOTO_BYTES:
            errors.append(item.filename)
            continue
        # Filename and the browser MIME type are not enough to accept a file.
        content_type = sniff_upload_type(data)
        if content_type not in PHOTO_TYPES:
            errors.append(item.filename)
            continue
        token = secrets.token_urlsafe(18)
        filename = clean(item.filename, 120) or ("photo" + PHOTO_TYPES[content_type])
        with store._lock, store._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                store._q(
                    "INSERT INTO quote_photos "
                    "(token, request_id, content_type, filename, data, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)"
                ),
                (token, request_id, content_type, filename, data, int(time.time())),
            )
            conn.commit()
        saved.append({"token": token, "filename": filename, "content_type": content_type})
    if errors:
        return saved, "Please upload JPG, PNG, GIF, WEBP, HEIC, or PDF files under 12 MB."
    return saved, None


def load_photo(token):
    store = jobber_meta.store()
    _ensure_photo_table(store)
    with store._lock, store._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            store._q("SELECT content_type, filename, data FROM quote_photos WHERE token = ?"),
            (token,),
        )
        row = cur.fetchone()
    if not row:
        return None
    data = row[2]
    if isinstance(data, memoryview):
        data = data.tobytes()
    return {"content_type": row[0], "filename": row[1], "data": data}


def submit_details(request_id, service, answers, photo_urls):
    note = details_note(service, answers, photo_urls)
    if dry_run() or not request_id or request_id == "dry-run":
        return note
    # Jobber can set requestDetails only when the request is created. Step 2
    # happens later, and requestEdit cannot write form answers, so the answers
    # go on a pinned note and a short request title.
    payload = {"message": note, "pinned": True}
    if photo_urls:
        payload["attachments"] = [{"url": url} for url in photo_urls]
    try:
        data = jobber_meta.graphql(REQUEST_NOTE, {
            "requestId": request_id,
            "input": payload,
        })
        _user_errors(data, "requestCreateNote")
    except jobber_meta.JobberError as exc:
        if not photo_urls:
            raise
        log.warning("Jobber photo attachments were not saved: %s", exc)
        data = jobber_meta.graphql(REQUEST_NOTE, {
            "requestId": request_id,
            "input": {"message": note, "pinned": True},
        })
        _user_errors(data, "requestCreateNote")
    try:
        edited = jobber_meta.graphql(REQUEST_EDIT, {
            "requestId": request_id,
            "input": {"title": details_title(service, answers)},
        })
        _user_errors(edited, "requestEdit")
    except Exception as exc:
        log.warning("Jobber request title was not updated: %s", exc)
    return note


def send_meta_lead(lead, event_id, request_ip, user_agent):
    token = env("META_CAPI_TOKEN")
    if not token or dry_run():
        return
    first, last = split_name(lead["name"])
    address = parse_address(lead["address"])
    event = {
        "event_name": "Lead",
        "event_time": int(time.time()),
        "event_id": event_id,
        "action_source": "website",
        "event_source_url": "https://www.southernutahtvmounting.com/quote",
        "user_data": jobber_meta.build_user_data({
            "email": lead["email"],
            "phone": lead["phone"],
            "first_name": first,
            "last_name": last,
            "city": address.get("city"),
            "state": address.get("province"),
            "zip": address.get("postalCode"),
            "country": "us",
        }),
        "custom_data": {
            "content_name": "Quote Request",
            "lead_source": lead["utms"].get("utm_source") or "Website",
        },
    }
    if request_ip and request_ip != "unknown":
        event["user_data"]["client_ip_address"] = request_ip
    if user_agent:
        event["user_data"]["client_user_agent"] = user_agent
    try:
        jobber_meta.send_to_meta(event)
    except Exception as exc:
        log.warning("Meta CAPI Lead was not sent: %s", exc)
