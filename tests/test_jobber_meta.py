import base64
import hashlib
import hmac
import json
import os

import pytest

import jobber_meta
from southernUtahTvMounting import app

SECRET = "test-client-secret"


def sign(body, secret=SECRET):
    return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


def sha(v):
    return hashlib.sha256(v.encode()).hexdigest()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBBER_CLIENT_SECRET", SECRET)
    monkeypatch.setenv("JOBBER_SETUP_KEY", "setup-key")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    jobber_meta._store = jobber_meta.Store(database_url="", sqlite_path=str(tmp_path / "t.sqlite3"))
    started = []
    monkeypatch.setattr(jobber_meta, "_run_async", lambda event: started.append(event))
    app.config["TESTING"] = True
    c = app.test_client()
    c.started = started
    return c


def post(client, payload, signature=None):
    body = json.dumps(payload).encode()
    return client.post("/webhooks/jobber", data=body, content_type="application/json",
                       headers={"X-Jobber-Hmac-SHA256": signature if signature is not None else sign(body)})


def hook(topic, item="abc"):
    return {"data": {"webHookEvent": {"topic": topic, "appId": "a", "accountId": "MQ==",
                                      "itemId": item, "occurredAt": "2026-12-14T10:00:00-07:00"}}}


# ---- signature ----
def test_signature_valid():
    body = b'{"data":{}}'
    assert jobber_meta.verify_signature(body, sign(body), SECRET)


def test_signature_rejects_tampered_or_missing():
    body = b'{"data":{}}'
    assert not jobber_meta.verify_signature(body + b" ", sign(body), SECRET)
    assert not jobber_meta.verify_signature(body, sign(body, "other"), SECRET)
    assert not jobber_meta.verify_signature(body, "", SECRET)


def test_webhook_bad_signature_401(client):
    r = post(client, hook("REQUEST_CREATE"), signature="nope")
    assert r.status_code == 401
    assert client.started == []


def test_webhook_valid_returns_200_and_queues(client):
    r = post(client, hook("REQUEST_CREATE"))
    assert r.status_code == 200
    # REQUEST_CREATE is accepted (200) but not processed, to avoid double-counting the pixel Lead
    assert client.started == []


def test_webhook_unknown_topic_ignored(client):
    r = post(client, hook("CLIENT_CREATE"))
    assert r.status_code == 200
    assert client.started == []


# ---- normalization / hashing ----
def test_meta_documented_hash_examples():
    assert sha(jobber_meta.norm_email(" John_Smith@gmail.com ")) == \
        "62a14e44f765419d10fea99367361a727c12365e2520f32218d505ed9aa0f62f"
    assert jobber_meta.norm_phone("(650)555-1212") == "16505551212"
    assert sha(jobber_meta.norm_phone("(650)555-1212")) == \
        "e323ec626319ca94ee8bff2e4c87cf613be6ea19919ed1364124e16807ab3176"
    assert sha(jobber_meta.norm_country("United States")) == \
        "79adb2a2fce5c6ba215fe5f27f532d4e7edbac4b6a5e09e1ef3a08084a904621"


def test_normalization_rules():
    assert jobber_meta.norm_phone("1 (928) 533-5549") == "19285335549"
    assert jobber_meta.norm_name(" O'Neil-Smith ") == "oneilsmith"
    assert jobber_meta.norm_city("St. George") == "stgeorge"
    assert jobber_meta.norm_state("Utah") == "ut"
    assert jobber_meta.norm_state("UT") == "ut"
    assert jobber_meta.norm_zip("84770-1234") == "84770"
    assert jobber_meta.norm_country("US") == "us"


def test_user_data_hashed_and_missing_omitted():
    ud = jobber_meta.build_user_data({"email": "A@B.com", "phone": "9285335549", "city": "St George"})
    assert ud["em"] == [sha("a@b.com")]
    assert ud["ph"] == [sha("19285335549")]
    assert ud["ct"] == [sha("stgeorge")]
    assert ud["country"] == [sha("us")]
    assert "fn" not in ud and "zp" not in ud
    assert "A@B.com" not in json.dumps(ud)


# ---- event mapping ----
CLIENT = {"id": "c1", "firstName": "Jane", "lastName": "Doe", "email": "jane@example.com",
          "phone": "(435) 555-0100", "emails": [], "phones": [],
          "billingAddress": {"city": "St. George", "province": "Utah", "postalCode": "84770",
                             "country": "United States"}}


def test_request_create_sends_no_server_lead():
    rec = {"id": "r1", "email": None, "phone": None, "contactName": None, "client": CLIENT,
           "property": None}
    assert "REQUEST_CREATE" not in jobber_meta.TOPIC_EVENTS
    assert jobber_meta.build_event("REQUEST_CREATE", "r1", "2026-12-14T10:00:00-07:00", rec) == (None, None)


def test_quote_approved_maps_to_custom_event_with_value():
    rec = {"id": "q1", "quoteStatus": "approved", "amounts": {"total": 450.0}, "client": CLIENT,
           "property": {"address": {"city": "Washington", "province": "UT", "postalCode": "84780",
                                    "country": "US"}}}
    _, ev = jobber_meta.build_event("QUOTE_APPROVED", "q1", None, rec)
    assert ev["event_name"] == "QuoteApproved"
    assert ev["custom_data"]["value"] == 450.0 and ev["custom_data"]["currency"] == "USD"
    assert ev["user_data"]["ct"] == [sha("washington")]


def test_invoice_only_purchase_when_paid():
    unpaid = {"id": "i1", "invoiceStatus": "AWAITING_PAYMENT", "amounts": {"total": 300}, "client": CLIENT}
    assert jobber_meta.build_event("INVOICE_UPDATE", "i1", None, unpaid) == (None, None)
    paid = dict(unpaid, invoiceStatus="PAID", amounts={"total": 325.5, "paymentsTotal": 325.5})
    key, ev = jobber_meta.build_event("INVOICE_UPDATE", "i1", None, paid)
    assert key == "Purchase:i1"
    assert ev["event_name"] == "Purchase"
    assert ev["custom_data"] == {"lead_event_source": "Jobber", "event_source": "crm",
                                 "value": 325.5, "currency": "USD"}


def test_unknown_topic_maps_to_nothing():
    assert jobber_meta.build_event("CLIENT_CREATE", "x", None, {"client": CLIENT}) == (None, None)


# ---- processing with mocked HTTP ----
class FakeResp:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


def test_process_sends_once_and_dedupes(client, monkeypatch):
    monkeypatch.setenv("META_CAPI_TOKEN", "tok")
    monkeypatch.setattr(jobber_meta, "graphql", lambda q, v: {
        "invoice": {"id": v["id"], "invoiceStatus": "PAID", "amounts": {"total": 200}, "client": CLIENT}})
    sent = []

    def fake_post(url, json=None, timeout=None):
        sent.append((url, json))
        return FakeResp(200, {"events_received": 1})
    monkeypatch.setattr(jobber_meta.requests, "post", fake_post)

    ev = hook("INVOICE_UPDATE", "inv1")["data"]["webHookEvent"]
    jobber_meta.process_webhook(ev)
    jobber_meta.process_webhook(ev)  # duplicate delivery
    assert len(sent) == 1
    url, payload = sent[0]
    assert url == "https://graph.facebook.com/v27.0/1713880446802417/events"
    assert payload["data"][0]["event_name"] == "Purchase"
    assert "jane@example.com" not in json.dumps(payload)


def test_process_releases_claim_when_meta_fails(client, monkeypatch):
    monkeypatch.setenv("META_CAPI_TOKEN", "tok")
    monkeypatch.setattr(jobber_meta, "graphql", lambda q, v: {
        "quote": {"id": v["id"], "amounts": {"total": 100}, "client": CLIENT}})
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append(1)
        return FakeResp(500 if len(calls) == 1 else 200, {"error": {"code": 1}})
    monkeypatch.setattr(jobber_meta.requests, "post", fake_post)
    ev = hook("QUOTE_APPROVED", "q9")["data"]["webHookEvent"]
    jobber_meta.process_webhook(ev)
    jobber_meta.process_webhook(ev)  # retry allowed because claim was released
    assert len(calls) == 2


def test_token_refresh_stores_rotated_refresh_token(client, monkeypatch):
    jobber_meta.store().set_many({"refresh_token": "old"})
    monkeypatch.setattr(jobber_meta.requests, "post", lambda *a, **k: FakeResp(
        200, {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 3600}))
    assert jobber_meta.refresh_access_token() == "new-access"
    assert jobber_meta.store().get("refresh_token") == "new-refresh"


# ---- OAuth routes are gated ----
def test_connect_requires_setup_key(client):
    assert client.get("/jobber/connect").status_code == 404
    assert client.get("/jobber/connect?key=wrong").status_code == 404


# ---- paid-invoice detection ----
@pytest.mark.parametrize("record, expected", [
    ({"invoiceStatus": "PAID"}, True),
    ({"invoiceStatus": "paid"}, True),
    ({"invoiceStatus": "AWAITING_PAYMENT", "amounts": {"paymentsTotal": 350, "invoiceBalance": 0}}, True),
    ({"invoiceStatus": "AWAITING_PAYMENT", "amounts": {"paymentsTotal": 0, "invoiceBalance": 350}}, False),
    ({"invoiceStatus": "PAST_DUE", "amounts": {"paymentsTotal": 100, "invoiceBalance": 250}}, False),
    ({"invoiceStatus": "DRAFT", "amounts": {"paymentsTotal": 350, "invoiceBalance": 0}}, False),
    ({"invoiceStatus": "BAD_DEBT", "amounts": {"paymentsTotal": 350, "invoiceBalance": 0}}, False),
])
def test_invoice_is_paid(record, expected):
    assert jobber_meta._invoice_is_paid(record) is expected


def test_purchase_sent_when_balance_zero_but_status_not_flipped():
    rec = {"id": "i2", "invoiceStatus": "AWAITING_PAYMENT",
           "amounts": {"total": 350, "paymentsTotal": 350, "invoiceBalance": 0}, "client": CLIENT}
    key, ev = jobber_meta.build_event("INVOICE_UPDATE", "i2", None, rec)
    assert key == "Purchase:i2" and ev["event_name"] == "Purchase"
