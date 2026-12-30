import logging

import pytest

import jobber_meta
import quote_intake
from southernUtahTvMounting import (
    JOBBER_MEDIA_WALL_QUOTE_URL,
    JOBBER_QUOTE_URL,
    JOBBER_SPEAKER_QUOTE_URL,
    app,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QUOTE_INTAKE_DRY_RUN", raising=False)
    monkeypatch.delenv("META_CAPI_TOKEN", raising=False)
    jobber_meta._store = jobber_meta.Store(database_url="", sqlite_path=str(tmp_path / "q.sqlite3"))
    app.config["TESTING"] = True
    return app.test_client()


def _csrf(client):
    html = client.get("/quote").get_data(as_text=True)
    return html.split('name="csrf_token" value="', 1)[1].split('"', 1)[0]


def _payload(client, **extra):
    data = {
        "csrf_token": _csrf(client),
        "service": "tv-mounting",
        "name": "Alex Rivera",
        "phone": "(435) 555-0199",
        "email": "alex@example.com",
        "address": "100 Main St, St. George, UT 84770",
        "details": "65 inch over fireplace",
        "utm_source": "Facebook Ads",
        "utm_medium": "paid_social",
        "utm_campaign": "New Leads",
        "utm_content": "New Leads Ad",
    }
    data.update(extra)
    return data


def test_step_one_creates_jobber_lead_and_hands_off(client, monkeypatch):
    captured = {}

    def fake_capture(lead):
        captured["lead"] = lead
        return {"client_id": "c1", "request_id": "r1", "created_client": True}

    monkeypatch.setattr(quote_intake, "capture_lead", fake_capture)
    response = client.post("/quote", data=_payload(client), follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/quote/continue")
    assert captured["lead"]["email"] == "alex@example.com"
    assert captured["lead"]["utms"]["utm_source"] == "Facebook Ads"

    handoff = client.get("/quote/continue")
    html = handoff.get_data(as_text=True)
    assert handoff.status_code == 200
    assert "How many TV" in html
    assert "TV Display Size" in html
    assert "A few quick details help us give you the most accurate quote possible" in html
    assert "quote-callout" in html
    assert 'name="name"' not in html
    assert 'name="phone"' not in html
    assert 'name="email"' not in html
    assert 'name="address"' not in html
    assert JOBBER_QUOTE_URL not in html
    assert "AW-17916285260/tPQfCJymy_sbEMyik99C" in html
    assert "generate_lead" in html
    assert "fbq('track', 'Lead'" in html
    assert "gclid" not in html
    assert "fbclid" not in html
    cookie_headers = handoff.headers.getlist("Set-Cookie")
    assert any(value.startswith("sutv_lead_captured=1") for value in cookie_headers)

    thank_you = client.get("/thank-you").get_data(as_text=True)
    assert "skip_lead_conversions" not in thank_you
    assert "sutvAlreadyCaptured" in thank_you
    assert "if (!true && !sutvAlreadyCaptured())" in thank_you.replace(" ", "") or \
        "if (!true && !sutvAlreadyCaptured())" in thank_you or \
        "!true" in thank_you


def test_media_wall_and_speaker_handoff_keep_dedicated_forms(client, monkeypatch):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": False},
    )
    client.post("/quote", data=_payload(client, service="media-walls"))
    media = client.get("/quote/continue").get_data(as_text=True)
    assert "Which media wall package are you interested in?" in media
    assert "A few quick details help us give you the most accurate quote possible" in media
    assert "How many TV's?" not in media
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in media

    client.post("/quote?service=speakers", data=_payload(client, service="speakers"))
    speakers = client.get("/quote/continue").get_data(as_text=True)
    assert "What are we installing?" in speakers
    assert "A few quick details help us give you the most accurate quote possible" in speakers
    assert "Which media wall package are you interested in?" not in speakers


def test_honeypot_does_not_create_a_lead(client, monkeypatch):
    called = []
    monkeypatch.setattr(quote_intake, "capture_lead", lambda lead: called.append(lead))
    response = client.post("/quote", data=_payload(client, company_website="http://spam.test"))
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert called == []
    assert "generate_lead" not in html
    assert JOBBER_QUOTE_URL in html
    assert "How many TV's?" not in html


def test_invalid_and_rate_limited_submissions(client, monkeypatch):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": True},
    )
    bad = client.post("/quote", data=_payload(client, email="not-an-email", phone="123"))
    assert bad.status_code == 400
    assert "Please enter a valid email address." in bad.get_data(as_text=True)

    for _ in range(quote_intake.RATE_LIMIT):
        ok = client.post("/quote", data=_payload(client), follow_redirects=False)
        assert ok.status_code == 302
    blocked = client.post("/quote", data=_payload(client))
    assert blocked.status_code == 429


def test_jobber_failure_keeps_hosted_form_fallback(client, monkeypatch):
    def boom(lead):
        raise jobber_meta.JobberError("nope")

    monkeypatch.setattr(quote_intake, "capture_lead", boom)
    response = client.post("/quote", data=_payload(client))
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert JOBBER_QUOTE_URL in html
    assert "Continue to the full quote form" in html
    assert "generate_lead" not in html


def test_dedupe_prefers_existing_email_match(monkeypatch):
    calls = []

    def fake_graphql(query, variables):
        calls.append(query)
        if "clients(first: 10" in query:
            return {"clients": {"nodes": [{
                "id": "existing",
                "emails": [{"address": "alex@example.com"}],
                "phones": [{"number": "4355550199"}],
                "clientProperties": {"nodes": [{
                    "id": "prop1",
                    "address": {"street1": "100 Main St", "city": "St. George", "postalCode": "84770"},
                }]},
            }]}}
        if "requestCreateNote" in query:
            return {"requestCreateNote": {"requestNote": {"id": "n1"}, "userErrors": []}}
        if "requestCreate" in query:
            return {"requestCreate": {"request": {"id": "r1"}, "userErrors": []}}
        if "customFieldConfigurations" in query:
            return {"customFieldConfigurations": {"nodes": []}}
        raise AssertionError(query)

    monkeypatch.setattr(jobber_meta, "graphql", fake_graphql)
    lead, errors = quote_intake.validate({
        "name": "Alex Rivera",
        "phone": "4355550199",
        "email": "alex@example.com",
        "address": "100 Main St, St. George, UT 84770",
        "utm_source": "Facebook Ads",
    })
    assert not errors
    result = quote_intake.capture_lead(lead)
    assert result["client_id"] == "existing"
    assert result["created_client"] is False
    assert not any("clientCreate" in query for query in calls)
    assert any("requestCreate" in query for query in calls)


def test_request_create_omits_hidden_source_field(monkeypatch):
    captured = {}

    def fake_graphql(query, variables):
        if "clients(first: 10" in query:
            return {"clients": {"nodes": []}}
        if "customFieldConfigurations" in query:
            return {"customFieldConfigurations": {"nodes": []}}
        if "clientCreate" in query:
            return {"clientCreate": {"client": {"id": "c1", "clientProperties": {"nodes": [{"id": "p1"}]}}, "userErrors": []}}
        if "requestCreate(" in query or "requestCreate(input" in query:
            captured["input"] = variables["input"]
            assert "source" not in variables["input"]
            assert "assessment" not in variables["input"]
            assert variables["input"]["leadSource"] == "Website"
            return {"requestCreate": {"request": {"id": "r1"}, "userErrors": []}}
        if "requestCreateNote" in query:
            return {"requestCreateNote": {"requestNote": {"id": "n1"}, "userErrors": []}}
        raise AssertionError(query)

    monkeypatch.setattr(jobber_meta, "graphql", fake_graphql)
    lead, errors = quote_intake.validate({
        "name": "Test Lead",
        "phone": "9285335549",
        "email": "new-lead@example.com",
        "address": "St. George, UT 84790",
    })
    assert not errors
    parsed = quote_intake.parse_address("St. George, UT 84790")
    assert parsed["city"] == "St. George"
    assert parsed["province"] == "UT"
    assert parsed["postalCode"] == "84790"
    assert parsed["street1"] == ""
    result = quote_intake.capture_lead(lead)
    assert result["request_id"] == "r1"
    assert "source" not in captured["input"]


def test_graphql_error_includes_message_and_path(monkeypatch):
    class FakeResp:
        status_code = 200
        def json(self):
            return {"errors": [{
                "message": "Variable $input of type RequestCreateInput! was provided invalid value for source (Field is not defined on RequestCreateInput)",
                "path": ["requestCreate"],
                "extensions": {"problems": [{"path": ["source"], "explanation": "Field is not defined on RequestCreateInput"}]},
            }]}

    monkeypatch.setattr(jobber_meta, "get_access_token", lambda: "token")
    monkeypatch.setattr(jobber_meta.requests, "post", lambda *a, **k: FakeResp())
    try:
        jobber_meta.graphql("mutation { requestCreate }", {})
        assert False, "expected JobberError"
    except jobber_meta.JobberError as exc:
        text = str(exc)
        assert "Field is not defined on RequestCreateInput" in text
        assert "path=requestCreate" in text
        assert "source" in text


def _tv_details():
    return {
        "tv_count": "1",
        "tv_size": '55"-65"',
        "wall_material": "Standard Drywall (studs)",
        "install_location": "Above Fireplace",
        "hide_cables": "Yes",
        "mount_supply": "Supply tilting mount",
        "tv_model": "Samsung 65",
    }


def test_step_two_updates_request_and_thank_you_skips_conversions(client, monkeypatch):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": True},
    )
    saved = {}

    def fake_submit(request_id, service, answers, photo_urls):
        saved["request_id"] = request_id
        saved["answers"] = answers
        saved["photo_urls"] = photo_urls
        return "note"

    monkeypatch.setattr(quote_intake, "submit_details", fake_submit)
    client.post("/quote", data=_payload(client))
    page = client.get("/quote/continue")
    csrf = page.get_data(as_text=True).split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    payload = _tv_details()
    payload["csrf_token"] = csrf
    response = client.post("/quote/continue", data=payload, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/thank-you")
    assert saved["request_id"] == "r1"
    assert saved["answers"]["tv_count"] == ["1"]
    assert saved["answers"]["hide_cables"] == "Yes"

    thank_you = client.get("/thank-you").get_data(as_text=True)
    assert "!true" in thank_you
    assert thank_you.count("generate_lead") == 1


def test_step_two_failure_keeps_hosted_form_fallback(client, monkeypatch):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": True},
    )

    def boom(*args, **kwargs):
        raise jobber_meta.JobberError("nope")

    monkeypatch.setattr(quote_intake, "submit_details", boom)
    client.post("/quote", data=_payload(client))
    page = client.get("/quote/continue")
    csrf = page.get_data(as_text=True).split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    payload = _tv_details()
    payload["csrf_token"] = csrf
    response = client.post("/quote/continue", data=payload)
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert JOBBER_QUOTE_URL in html
    assert "Continue to the full quote form" in html
    assert "generate_lead" not in html


def test_step_two_validation_keeps_answers_and_names_the_missing_question(client, monkeypatch):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": True},
    )
    client.post("/quote", data=_payload(client))
    page = client.get("/quote/continue")
    csrf = page.get_data(as_text=True).split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    response = client.post("/quote/continue", data={
        "csrf_token": csrf,
        "tv_count": "1",
        "tv_size": '86"-98"+',
        "hide_cables": "No",
    })
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Please answer the highlighted questions." in html
    assert "Choose at least one option." in html
    assert 'value="1" checked' in html or "value=\"1\" checked" in html
    assert "86" in html and "checked" in html
    assert 'id="quote-field-wall_material"' in html
    assert "is-invalid" in html
    assert "quote-details.js" in html


def test_step_two_validation_logs_field_names_only(client, monkeypatch, caplog):
    monkeypatch.setattr(
        quote_intake, "capture_lead",
        lambda lead: {"client_id": "c1", "request_id": "r1", "created_client": True},
    )
    client.post("/quote", data=_payload(client))
    page = client.get("/quote/continue")
    csrf = page.get_data(as_text=True).split('name="csrf_token" value="', 1)[1].split('"', 1)[0]
    with caplog.at_level(logging.WARNING):
        response = client.post("/quote/continue", data={
            "csrf_token": csrf,
            "tv_count": "1",
            "tv_size": '86"-98"+',
            "hide_cables": "No",
        })
    assert response.status_code == 400
    logged = " ".join(record.getMessage() for record in caplog.records)
    assert "Quote step 2 validation failed:" in logged
    assert "wall_material" in logged
    assert "install_location" in logged
    assert "mount_supply" in logged
    assert '86"-98"+' not in logged
    assert "Alex Rivera" not in logged
    assert "alex@example.com" not in logged
    assert "(435) 555-0199" not in logged
    assert "100 Main St" not in logged


def test_step_two_pins_note_and_updates_title(monkeypatch):
    calls = []

    def fake_graphql(query, variables):
        calls.append((query, variables))
        if "requestCreateNote" in query:
            assert variables["input"]["pinned"] is True
            assert "86" in variables["input"]["message"]
            return {"requestCreateNote": {"requestNote": {"id": "n2"}, "userErrors": []}}
        if "requestEdit" in query:
            assert "1 TV" in variables["input"]["title"]
            assert "MantelMount" in variables["input"]["title"]
            return {"requestEdit": {"request": {"id": "r1"}, "userErrors": []}}
        raise AssertionError(query)

    monkeypatch.setattr(jobber_meta, "graphql", fake_graphql)
    answers = {
        "tv_count": ["1"],
        "tv_size": ['86"-98"+'],
        "wall_material": ["Standard Drywall (studs)"],
        "install_location": ["Above Fireplace"],
        "hide_cables": "No",
        "mount_supply": ["Supply Fireplace Drop-Down Mount (e.g., MantelMount)"],
    }
    quote_intake.submit_details("r1", "tv-mounting", answers, [])
    assert any("requestEdit" in query for query, _ in calls)


def _heic_bytes():
    return b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic"


def test_iphone_photo_without_mime_type_is_accepted(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    jobber_meta._store = jobber_meta.Store(database_url="", sqlite_path=str(tmp_path / "p.sqlite3"))

    class Upload:
        filename = "IMG_1001.HEIC"
        mimetype = ""
        def read(self, _limit):
            return _heic_bytes()

    saved, error = quote_intake.save_photos("r1", [Upload()])
    assert error is None
    assert saved[0]["content_type"] == "image/heic"


def test_jpg_named_html_upload_is_rejected(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    jobber_meta._store = jobber_meta.Store(database_url="", sqlite_path=str(tmp_path / "html.sqlite3"))

    class Upload:
        filename = "photo.jpg"
        mimetype = "image/jpeg"
        def read(self, _limit):
            return b"<html><body>not a photo</body></html>"

    saved, error = quote_intake.save_photos("r1", [Upload()])
    assert saved == []
    assert error


def test_photo_response_uses_sniffed_type_and_nosniff(client, tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    jobber_meta._store = jobber_meta.Store(database_url="", sqlite_path=str(tmp_path / "serve.sqlite3"))

    class Jpeg:
        filename = "wall.jpg"
        mimetype = "application/octet-stream"
        def read(self, _limit):
            return b"\xff\xd8\xff\xe0" + b"jpeg-bytes"

    class Pdf:
        filename = "notes.pdf"
        mimetype = ""
        def read(self, _limit):
            return b"%PDF-1.4 fake"

    saved, error = quote_intake.save_photos("r1", [Jpeg(), Pdf()])
    assert error is None
    image = client.get("/quote/photos/" + saved[0]["token"])
    assert image.status_code == 200
    assert image.headers["Content-Type"].startswith("image/jpeg")
    assert image.headers["X-Content-Type-Options"] == "nosniff"
    assert image.headers["Content-Disposition"].startswith("inline;")
    pdf = client.get("/quote/photos/" + saved[1]["token"])
    assert pdf.status_code == 200
    assert pdf.headers["Content-Type"].startswith("application/pdf")
    assert pdf.headers["X-Content-Type-Options"] == "nosniff"
    assert pdf.headers["Content-Disposition"].startswith("attachment;")


def test_thank_you_still_fires_without_step_one(client):
    html = client.get("/thank-you").get_data(as_text=True)
    assert "if (!false && !sutvAlreadyCaptured())" in html or "!false" in html
    assert html.count("AW-17916285260/tPQfCJymy_sbEMyik99C") == 1
