import pytest

from southernUtahTvMounting import app

PAIR_ASSETS = []
for pair, widths in (
    ("pair01", (480, 800, 1200)),
    ("pair02", (480, 800, 1200)),
    ("pair03", (480, 800, 1200)),
    ("pair04", (640, 960, 1280)),
):
    for kind in ("before", "after"):
        for width in widths:
            PAIR_ASSETS.append(f"/static/assets/before-after/{pair}-{kind}-{width}.jpg")
            PAIR_ASSETS.append(f"/static/assets/before-after/{pair}-{kind}-{width}.webp")

PAGE_PAIRS = {
    "/": ["pair01", "pair02", "pair03", "pair04"],
    "/standard_service": ["pair02", "pair01", "pair04"],
    "/masonry_fireplace_service": ["pair01", "pair04"],
    "/samsung_frame_install_service": ["pair03"],
    "/sound_bar_service": ["pair01", "pair04"],
    "/in_wall_concealment_service": ["pair02"],
    "/moterized_fireplace_service": ["pair01", "pair04"],
}


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_before_after_assets_are_served(client):
    for asset in PAIR_ASSETS:
        response = client.get(asset)
        assert response.status_code == 200, asset
        assert response.data, asset


def test_homepage_has_interactive_before_after_section(client):
    html = client.get("/").get_data(as_text=True)
    assert "See the Difference" in html
    assert 'data-ba-slider' in html
    assert html.count("data-ba-slider") == 4
    assert "style.css?v=20261230quote2" in html
    assert "script.js?v=20261229ba2" in html
    for pair_id in PAGE_PAIRS["/"]:
        assert f"{pair_id}-before-" in html
        assert f"{pair_id}-after-" in html
    assert 'role="slider"' in html
    assert "loading=\"lazy\"" in html


@pytest.mark.parametrize("path,pairs", PAGE_PAIRS.items())
def test_service_pages_reuse_matching_before_after_pairs(client, path, pairs):
    html = client.get(path).get_data(as_text=True)
    assert client.get(path).status_code == 200
    assert "See the Difference" in html
    assert html.count("data-ba-slider") == len(pairs)
    for pair_id in pairs:
        assert f"{pair_id}-after-" in html
