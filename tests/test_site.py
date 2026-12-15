import re
import pytest
from southernUtahTvMounting import app, JOBBER_QUOTE_URL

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


def test_quote_buttons_use_hosted_form_same_tab(client):
    for path in ["/", "/contact", "/quote", "/standard_service", "/sound_bar_service"]:
        html = client.get(path).get_data(as_text=True)
        assert JOBBER_QUOTE_URL in html, path
        for tag in re.findall(r"<a [^>]*>", html):
            if JOBBER_QUOTE_URL in tag:
                assert "_blank" not in tag, (path, tag)


def test_call_conversion_snippet_sitewide(client):
    for path in ["/", "/contact", "/thank-you"]:
        html = client.get(path).get_data(as_text=True)
        assert "AW-17916285260/FW-fCKSb6fIbEMyik99C" in html
        assert "(928) 533-5549" in html
