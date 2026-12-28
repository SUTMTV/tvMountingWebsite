import re
import pytest
from southernUtahTvMounting import app, JOBBER_MEDIA_WALL_QUOTE_URL, JOBBER_QUOTE_URL

CONVERSION = "AW-17916285260/tPQfCJymy_sbEMyik99C"


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_thank_you_ok(client):
    r = client.get("/thank-you")
    assert r.status_code == 200
    assert r.get_data(as_text=True).count(CONVERSION) == 1


def test_thank_you_trailing_slash(client):
    assert client.get("/thank-you/").status_code == 200


def test_conversion_only_on_thank_you(client):
    for path in ["/", "/contact", "/quote", "/standard_service", "/outdoor_service"]:
        r = client.get(path)
        assert r.status_code == 200
        assert CONVERSION not in r.get_data(as_text=True), path


def test_contact_page_sends_visitors_to_tracked_quote_flow(client):
    html = client.get("/contact").get_data(as_text=True)
    assert "work_request_embed_snippet.js" not in html
    assert "embedded_work_request_form" not in html
    assert 'href="/quote"' in html
    assert "(928) 533-5549" in html
    assert "samuel.teuscher@southernutahtvmounting.com" in html
    assert "St. George" in html


def test_media_walls_page_lists_lite_packages_without_rejected_photo(client):
    html = client.get("/media-walls").get_data(as_text=True)
    assert client.get("/media-walls").status_code == 200
    assert "Signature Slat Accent Wall" in html
    assert "Starting at $2,719" in html
    assert "Designer Floating Media Wall" in html
    assert "Starting at $3,967" in html
    assert "Fireplace Media Wall Showcase" in html
    assert "Starting at $5,223" in html
    assert "Early-Bird Launch Offer" in html
    assert "$400 off labor" in html
    assert JOBBER_MEDIA_WALL_QUOTE_URL in html
    assert "work_request_embed_snippet.js" not in html
    assert "embedded_work_request_form" not in html
    assert 'href="/quote"' not in html
    media_wall_quote_labels = [
        "Get a Media Wall Quote",
        "Claim the Early-Bird Offer",
        "Request a Quote",
    ]
    for label in media_wall_quote_labels:
        assert label in html, label
    for tag in re.findall(r"<a [^>]*>", html):
        if JOBBER_MEDIA_WALL_QUOTE_URL in tag:
            assert "_blank" not in tag, tag
    assert html.count(JOBBER_MEDIA_WALL_QUOTE_URL) >= 6
    assert "(928) 533-5549" in html
    assert "TVFireplace.jpg" not in html
    assert "SoundBarInstall.jpg" in html
    assert "InWallConcealment.JPG" in html
    assert "licensed Utah electrician" in html


def test_quote_buttons_use_hosted_form_same_tab(client):
    for path in ["/", "/contact", "/quote", "/standard_service", "/sound_bar_service"]:
        html = client.get(path).get_data(as_text=True)
        assert JOBBER_QUOTE_URL in html, path
        assert JOBBER_MEDIA_WALL_QUOTE_URL not in html, path
        for tag in re.findall(r"<a [^>]*>", html):
            if JOBBER_QUOTE_URL in tag:
                assert "_blank" not in tag, (path, tag)


def test_header_quote_flow_stays_on_tv_mounting_form(client):
    for path in ["/", "/media-walls", "/contact", "/quote"]:
        html = client.get(path).get_data(as_text=True)
        assert JOBBER_QUOTE_URL in html, path
    contact = client.get("/contact").get_data(as_text=True)
    quote = client.get("/quote").get_data(as_text=True)
    assert 'href="/quote"' in contact
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in contact
    assert JOBBER_QUOTE_URL in quote
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in quote


def test_call_conversion_snippet_sitewide(client):
    for path in ["/", "/contact", "/thank-you"]:
        html = client.get(path).get_data(as_text=True)
        assert "AW-17916285260/FW-fCKSb6fIbEMyik99C" in html
        assert "(928) 533-5549" in html


OTHER_PAGES = ["/", "/contact", "/quote", "/standard_service", "/outdoor_service",
               "/privacy-policy", "/terms-of-service"]


def test_meta_lead_once_on_thank_you(client):
    html = client.get("/thank-you").get_data(as_text=True)
    assert html.count("fbq('track', 'Lead'") == 1
    assert "content_name: 'Quote Request'" in html
    assert "eventID: metaEventId" in html
    assert "typeof fbq === 'function'" in html
    # existing Google Ads conversion still fires there
    assert html.count(CONVERSION) == 1


def test_meta_lead_not_on_other_pages(client):
    for path in OTHER_PAGES:
        html = client.get(path).get_data(as_text=True)
        assert "'Lead'" not in html, path


def test_meta_contact_handler_in_base(client):
    for path in ["/"] + OTHER_PAGES + ["/thank-you"]:
        html = client.get(path).get_data(as_text=True)
        assert 'a[href^="tel:"]' in html, path
        assert "fbq('track', 'Contact')" in html, path
        assert "fbq('init', '1713880446802417')" in html, path
