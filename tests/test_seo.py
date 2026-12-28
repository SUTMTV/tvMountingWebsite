import json
import xml.etree.ElementTree as ET

import pytest

from southernUtahTvMounting import SITEMAP_PATHS, SITE_ORIGIN, app

PUBLIC_PAGES = [
    "/",
    "/quote",
    "/contact",
    "/standard_service",
    "/outdoor_service",
    "/masonry_fireplace_service",
    "/in_wall_concealment_service",
    "/sound_bar_service",
    "/alcove_service",
    "/moterized_fireplace_service",
    "/samsung_frame_install_service",
    "/media-walls",
    "/speaker-installation",
    "/privacy-policy",
    "/terms-of-service",
]


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_get_a_quote_redirects_permanently(client):
    for path in ["/get-a-quote", "/get-a-quote/"]:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 301, path
        assert response.headers["Location"].endswith("/quote"), path


def test_get_a_quote_redirect_preserves_query_string(client):
    response = client.get("/get-a-quote?utm_source=google", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["Location"].endswith("/quote?utm_source=google")


def test_robots_txt_allows_quote_redirect_and_lists_sitemap(client):
    response = client.get("/robots.txt")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    assert "Disallow: /get-a-quote" not in body
    assert "Allow: /get-a-quote" in body
    assert "Sitemap: https://www.southernutahtvmounting.com/sitemap.xml" in body


def test_sitemap_lists_canonical_public_pages(client):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "xml" in response.mimetype
    root = ET.fromstring(response.get_data())
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [node.text for node in root.findall("sm:url/sm:loc", ns)]
    expected = [
        SITE_ORIGIN + "/" if path == "/" else SITE_ORIGIN + path
        for path in SITEMAP_PATHS
    ]
    assert locs == expected
    joined = "\n".join(locs)
    assert "/thank-you" not in joined
    assert "/get-a-quote" not in joined


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_public_pages_have_local_seo_tags(client, path):
    html = client.get(path).get_data(as_text=True)
    canonical = SITE_ORIGIN + "/" if path == "/" else SITE_ORIGIN + path
    assert "<title>" in html
    assert 'name="description"' in html
    assert f'rel="canonical" href="{canonical}"' in html
    assert "St. George" in html
    assert "Washington" in html
    assert "Hurricane" in html
    assert 'application/ld+json' in html
    assert "HomeAndConstructionBusiness" in html
    assert "+1-928-533-5549" in html
    assert "noindex" not in html
    schema = json.loads(
        html.split('application/ld+json">', 1)[1].split("</script>", 1)[0]
    )
    assert schema["name"] == "Southern Utah TV Mounting"
    assert schema["url"] == SITE_ORIGIN + "/"
    assert schema["telephone"] == "+1-928-533-5549"
    area_names = {item["name"] for item in schema["areaServed"]}
    assert {"St. George", "Washington", "Hurricane", "Washington County, UT"} <= area_names


def test_media_walls_is_in_sitemap_and_has_local_seo(client):
    html = client.get("/media-walls").get_data(as_text=True)
    assert client.get("/media-walls").status_code == 200
    assert "<title>Custom Media Walls in St. George, UT</title>" in html
    assert "wood slat accent TV walls" in html
    assert "floating media consoles" in html
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://www.southernutahtvmounting.com/media-walls" in sitemap
    home = client.get("/").get_data(as_text=True)
    assert 'href="/media-walls"' in home


def test_speaker_installation_is_in_sitemap_and_has_local_seo(client):
    html = client.get("/speaker-installation").get_data(as_text=True)
    assert client.get("/speaker-installation").status_code == 200
    assert "<title>Speaker Installation in St. George, UT | Surround Sound &amp; Sonos</title>" in html
    assert "surround sound" in html
    assert "soundbar mounting" in html
    assert "in-ceiling" in html
    assert "outdoor patio speakers" in html
    assert "Sonos home audio" in html
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://www.southernutahtvmounting.com/speaker-installation" in sitemap
    home = client.get("/").get_data(as_text=True)
    assert 'href="/speaker-installation"' in home


def test_homepage_title_and_description_are_localized(client):
    html = client.get("/").get_data(as_text=True)
    assert "<title>TV Mounting in St. George, Washington &amp; Hurricane, UT</title>" in html
    assert "Samsung Frame TV" in html
    assert "MantelMount" in html


def test_thank_you_is_noindex_and_tracks_generate_lead(client):
    html = client.get("/thank-you").get_data(as_text=True)
    assert 'name="robots" content="noindex, nofollow"' in html
    assert "generate_lead" in html
    assert "sutv_ga4_lead_sent" in html
    assert "G-3W68VT76BQ" in html
    # Existing Ads and Meta thank-you conversions stay in place
    assert "AW-17916285260/tPQfCJymy_sbEMyik99C" in html
    assert "fbq('track', 'Lead'" in html


def test_generate_lead_not_duplicated_on_other_pages(client):
    for path in PUBLIC_PAGES:
        html = client.get(path).get_data(as_text=True)
        assert "generate_lead" not in html, path


def test_phone_click_and_core_tags_are_sitewide(client):
    for path in PUBLIC_PAGES + ["/thank-you"]:
        html = client.get(path).get_data(as_text=True)
        assert "phone_call_click" in html, path
        assert "G-3W68VT76BQ" in html, path
        assert "AW-17916285260" in html, path
        assert "GT-PB6FP33L" in html, path
        assert "AW-17916285260/FW-fCKSb6fIbEMyik99C" in html, path
        assert "fbq('init', '1713880446802417')" in html, path
        assert "fbq('track', 'Contact')" in html, path
        assert "/wdwh" not in html, path
        assert "GTM-TC7B6XTB" not in html, path
