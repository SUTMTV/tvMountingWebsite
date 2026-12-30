import json
import re
import pytest
from southernUtahTvMounting import (
    app,
    JOBBER_MEDIA_WALL_QUOTE_URL,
    JOBBER_QUOTE_URL,
    JOBBER_SPEAKER_QUOTE_URL,
)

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
    assert "/quote?service=media-walls" in html
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in html
    assert "work_request_embed_snippet.js" not in html
    assert "embedded_work_request_form" not in html
    media_wall_quote_labels = [
        "Get a Media Wall Quote",
        "Claim the Early-Bird Offer",
        "Request a Quote",
    ]
    for label in media_wall_quote_labels:
        assert label in html, label
    for tag in re.findall(r"<a [^>]*>", html):
        if "/quote?service=media-walls" in tag:
            assert "_blank" not in tag, tag
    assert "1419473" not in html
    assert "5479544" not in html
    assert html.count("/quote?service=media-walls") >= 8
    assert "(928) 533-5549" in html
    assert "TVFireplace.jpg" not in html
    assert "SoundBarInstall.jpg" in html
    assert "InWallConcealment.JPG" in html
    assert "licensed Utah electrician" in html


def test_quote_buttons_use_hosted_form_same_tab(client):
    for path in ["/", "/contact", "/quote", "/standard_service", "/sound_bar_service"]:
        html = client.get(path).get_data(as_text=True)
        assert 'href="/quote"' in html, path
        assert JOBBER_QUOTE_URL not in html, path
        assert JOBBER_MEDIA_WALL_QUOTE_URL not in html, path
        assert JOBBER_SPEAKER_QUOTE_URL not in html, path
        for tag in re.findall(r"<a [^>]*>", html):
            if 'href="/quote"' in tag:
                assert "_blank" not in tag, (path, tag)


def test_header_quote_flow_stays_on_tv_mounting_form(client):
    for path in ["/", "/contact", "/quote"]:
        response = client.get(path)
        html = response.get_data(as_text=True)
        assert response.status_code == 200, path
        assert 'href="/quote"' in html, path
        assert JOBBER_QUOTE_URL not in html, path
        assert "1419473" not in html, path
        assert JOBBER_MEDIA_WALL_QUOTE_URL not in html, path
        assert "5479468" not in html, path
        assert JOBBER_SPEAKER_QUOTE_URL not in html, path
        assert "5479544" not in html, path
    contact = client.get("/contact").get_data(as_text=True)
    quote = client.get("/quote").get_data(as_text=True)
    assert 'href="/quote"' in contact
    assert 'name="address"' in quote
    assert "Next" in quote


def test_media_walls_header_and_body_use_media_wall_form_only(client):
    response = client.get("/media-walls")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "1419473" not in html
    assert JOBBER_QUOTE_URL not in html
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in html
    quote_hrefs = re.findall(r'<a [^>]*href="([^"]+)"', html)
    quote_starts = [href for href in quote_hrefs if href.startswith("/quote")]
    assert quote_starts
    assert all(href == "/quote?service=media-walls" for href in quote_starts)
    assert 'class="btn_one btn-primary" href="/quote?service=media-walls"' in html
    assert 'class="services-overlay-quote" href="/quote?service=media-walls"' in html
    assert "5479544" not in html
    assert JOBBER_SPEAKER_QUOTE_URL not in html


def test_speaker_installation_page_and_quote_routing(client):
    response = client.get("/speaker-installation")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "1419473" not in html
    assert "5479468" not in html
    assert JOBBER_QUOTE_URL not in html
    assert JOBBER_MEDIA_WALL_QUOTE_URL not in html
    assert JOBBER_SPEAKER_QUOTE_URL not in html
    quote_hrefs = re.findall(r'<a [^>]*href="([^"]+)"', html)
    quote_starts = [href for href in quote_hrefs if href.startswith("/quote")]
    assert quote_starts
    assert all(href == "/quote?service=speakers" for href in quote_starts)
    assert 'class="btn_one btn-primary" href="/quote?service=speakers"' in html
    assert 'class="services-overlay-quote" href="/quote?service=speakers"' in html
    for anchor in ["services-heading", "packages-heading", "process-heading", "speaker-cta-heading"]:
        assert f'id="{anchor}"' in html, anchor
    assert "Soundbar Mounting" in html
    assert "5.1 / 7.1 Surround Sound Systems" in html
    assert "In-Ceiling &amp; In-Wall Speakers" in html
    assert "Outdoor &amp; Patio Speakers" in html
    assert "Sonos" in html
    assert "Starting at $525" in html
    assert "Starting at $1,049" in html
    assert "no car audio" in html
    assert "(928) 533-5549" in html
    assert "TVFireplace.jpg" not in html
    assert "SoundBarInstall.jpg" in html
    assert "InWallConcealment.JPG" in html
    assert "work_request_embed_snippet.js" not in html
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://www.southernutahtvmounting.com/speaker-installation" in sitemap
    home = client.get("/").get_data(as_text=True)
    assert 'href="/speaker-installation"' in home


NEW_ASSET_PATHS = [
    "/static/assets/alcove-fireplace.jpg",
    "/static/assets/concealment-loop-poster.jpg",
    "/static/assets/concealment-loop.mp4",
    "/static/assets/frame-tv-art.jpg",
    "/static/assets/living-room-install.jpg",
    "/static/assets/mantelmount-loop-poster.jpg",
    "/static/assets/mantelmount-loop.mp4",
    "/static/assets/media-wall-fireplace.jpg",
    "/static/assets/media-wall-floating.jpg",
    "/static/assets/media-wall-slat.jpg",
    "/static/assets/quote-trust-install.jpg",
    "/static/assets/soundbar-console.jpg",
    "/static/assets/speaker-patio.jpg",
    "/static/assets/speaker-surround.jpg",
    "/static/assets/standard-mount-clean.jpg",
]

PAGE_ASSET_MARKERS = {
    "/": ["living-room-install.jpg", "SoundBarInstall.jpg", "InWallConcealment.JPG"],
    "/media-walls": ["media-wall-slat.jpg", "media-wall-floating.jpg", "media-wall-fireplace.jpg", "Design Concept"],
    "/speaker-installation": ["speaker-surround.jpg", "speaker-patio.jpg", "soundbar-console.jpg", "Design Concept"],
    "/moterized_fireplace_service": ["mantelmount-loop.mp4", "mantelmount-loop-poster.jpg"],
    "/in_wall_concealment_service": ["concealment-loop.mp4", "concealment-loop-poster.jpg", "InWallConcealment.JPG"],
    "/alcove_service": ["alcove-fireplace.jpg"],
    "/samsung_frame_install_service": ["frame-tv-art.jpg"],
    "/sound_bar_service": ["soundbar-console.jpg", "SoundBarInstall.jpg"],
    "/standard_service": ["standard-mount-clean.jpg"],
    "/quote": ["quote-trust-install.jpg", 'name="address"', "Next"],
}


def test_new_upgrade_assets_and_pages_render(client):
    for asset in NEW_ASSET_PATHS:
        response = client.get(asset)
        assert response.status_code == 200, asset
        assert response.data, asset
    for path, markers in PAGE_ASSET_MARKERS.items():
        response = client.get(path)
        html = response.get_data(as_text=True)
        assert response.status_code == 200, path
        assert "TVFireplace.jpg" not in html, path
        for marker in markers:
            assert marker in html, (path, marker)
    media = client.get("/media-walls").get_data(as_text=True)
    speaker = client.get("/speaker-installation").get_data(as_text=True)
    quote = client.get("/quote").get_data(as_text=True)
    assert "/quote?service=media-walls" in media
    assert "/quote?service=speakers" in speaker
    assert 'name="address"' in quote
    assert "SoundBarInstall.jpg" in media
    assert "InWallConcealment.JPG" in media
    assert "SoundBarInstall.jpg" in speaker
    assert "InWallConcealment.JPG" in speaker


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


def test_homepage_and_privacy_omit_street_address(client):
    for path in ["/", "/privacy-policy"]:
        html = client.get(path).get_data(as_text=True)
        visible = re.sub(
            r'<script type="application/ld\+json">.*?</script>',
            "",
            html,
            flags=re.DOTALL,
        )
        assert "Wake Forest" not in visible, path
        assert "1749" not in visible, path
        schema = json.loads(
            html.split('application/ld+json">', 1)[1].split("</script>", 1)[0]
        )
        assert schema["address"]["streetAddress"] == "2689 E Wake Forest LN"
