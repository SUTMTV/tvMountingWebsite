import json
import shutil
import subprocess
from pathlib import Path

import pytest

from southernUtahTvMounting import app

ROOT = Path(__file__).resolve().parents[1]

# Executes the shared script's tracking section against a minimal browser.
HARNESS = r"""
const fs = require('fs');
const vm = require('vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const full = fs.readFileSync(input.script, 'utf8');
const code = full.slice(full.indexOf("// Pass the visitor's latest marketing source"));
const storage = {};
for (const name of ['localStorage', 'sessionStorage']) {
  const data = {};
  storage[name] = {
    getItem(k) { if (input.blockStorage) throw new Error('blocked'); return data[k] ?? null; },
    setItem(k, v) { if (input.blockStorage) throw new Error('blocked'); data[k] = String(v); }
  };
}
let result = [];
for (const page of input.pages) {
  if (page.expire) {
    for (const s of Object.values(storage)) {
      const saved = JSON.parse(s.getItem('sutv_lead_source'));
      saved.time -= 8 * 24 * 60 * 60 * 1000;
      s.setItem('sutv_lead_source', JSON.stringify(saved));
    }
  }
  const location = new URL(page.url, 'https://www.southernutahtvmounting.com');
  const links = (input.links || []).map(() => null);
  result = input.links.map(href => ({href}));
  const events = {};
  const window = {
    location, ...storage,
    localStorage: storage.localStorage,
    sessionStorage: storage.sessionStorage,
    addEventListener(name, fn) { events[name] = fn; }
  };
  const document = {
    referrer: page.referrer || '',
    readyState: 'complete',
    querySelectorAll() { return result; },
    addEventListener(name, fn) { events[name] = fn; }
  };
  vm.runInNewContext(code, {window, document, URL, URLSearchParams});
  if (page.dynamic) {
    const link = {href: input.links[0]};
    result.push(link);
    events.click();
  }
  result = result.map(l => l.href);
}
process.stdout.write(JSON.stringify(result));
"""

HUB = "https://clienthub.getjobber.com/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/"
LINKS = [HUB + form + "/new" for form in ("1419473", "5479468", "5479544")]
LINKS += ["https://example.com/?x=1", "https://clienthub.getjobber.com/other"]
SITE = "https://www.southernutahtvmounting.com"


def run(pages, block_storage=False):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to run the browser-script checks")
    payload = {
        "script": str(ROOT / "static" / "lead-source.js"),
        "pages": pages,
        "links": LINKS,
        "blockStorage": block_storage,
    }
    proc = subprocess.run(
        [node, "-e", HARNESS], input=json.dumps(payload),
        text=True, capture_output=True, check=True,
    )
    links = json.loads(proc.stdout)
    assert links[3:5] == LINKS[3:5]
    from urllib.parse import parse_qs, urlsplit
    parsed = []
    for original, link in zip(LINKS[:3], links[:3]):
        assert link.split("?")[0] == original
        query = parse_qs(urlsplit(link).query)
        for click_id in ("gclid", "gbraid", "wbraid", "dclid", "fbclid"):
            assert click_id not in query
        parsed.append({k: v[0] for k, v in query.items()})
    assert parsed[0] == parsed[1] == parsed[2]
    return parsed[0]


@pytest.mark.parametrize("url,referrer,expected", [
    ("/?utm_source=facebook&utm_medium=paid_social&utm_campaign=new_leads&utm_content=Frame+TV",
     "https://l.facebook.com/",
     {"utm_source": "Facebook Ads", "utm_medium": "paid_social", "utm_campaign": "new_leads", "utm_content": "Frame TV"}),
    ("/?utm_source=ig&utm_medium=Instagram_Reels&utm_campaign=New+Leads+Campaign_SUTM&utm_content=Ad",
     "",
     {"utm_source": "Facebook Ads", "utm_medium": "paid_social", "utm_campaign": "New Leads Campaign_SUTM", "utm_content": "Ad"}),
    ("/?utm_source=fb&utm_medium=Facebook_Mobile_Feed&utm_campaign=New+Leads&utm_content=New+Leads+Ad",
     "https://l.facebook.com/",
     {"utm_source": "Facebook Ads", "utm_medium": "paid_social", "utm_campaign": "New Leads", "utm_content": "New Leads Ad"}),
    ("/?utm_source=fb&utm_campaign=New+Leads",
     "",
     {"utm_source": "Facebook Ads", "utm_medium": "paid_social", "utm_campaign": "New Leads"}),
    ("/?utm_source=an&utm_medium=an", "", {"utm_source": "Facebook Ads", "utm_medium": "paid_social"}),
    ("/?utm_source=google&utm_medium=cpc&utm_campaign=123&gclid=abc", "",
     {"utm_source": "Google Search Ads", "utm_medium": "cpc", "utm_campaign": "123"}),
    ("/?gclid=abc", "", {"utm_source": "Google Search Ads", "utm_medium": "cpc"}),
    ("/?gbraid=abc", "", {"utm_source": "Google Search Ads", "utm_medium": "cpc"}),
    ("/?wbraid=abc", "", {"utm_source": "Google Search Ads", "utm_medium": "cpc"}),
    ("/?utm_source=google_lsa", "", {"utm_source": "Google LSA", "utm_medium": "local_services"}),
    ("/?utm_source=google_pmax&utm_medium=cpc", "", {"utm_source": "Google Performance Max", "utm_medium": "cpc"}),
    ("/", "https://www.google.com/", {"utm_source": "Website", "utm_medium": "organic"}),
    ("/", "https://duckduckgo.com/", {"utm_source": "Website", "utm_medium": "organic"}),
    ("/?www.southernutahtvmounting.com", "", {"utm_source": "Website", "utm_medium": "direct"}),
    ("/", "https://www.yelp.com/", {"utm_source": "Other", "utm_medium": "referral", "utm_content": "yelp.com"}),
    ("/?fbclid=abc", "", {"utm_source": "Meta (untagged)", "utm_medium": "referral"}),
    ("/?utm_source=jobber&utm_medium=email&utm_campaign=mantelmount", "",
     {"utm_source": "jobber", "utm_medium": "email", "utm_campaign": "mantelmount"}),
    ("/?utm_source={{site_source_name}}&utm_medium={{placement}}", "",
     {"utm_source": "Website", "utm_medium": "direct"}),
])
def test_source_persists_to_all_jobber_forms(url, referrer, expected):
    pages = [
        {"url": url, "referrer": referrer},
        {"url": "/quote", "referrer": SITE + "/"},
        {"url": "/thank-you", "referrer": "https://clienthub.getjobber.com/", "dynamic": True},
    ]
    assert run(pages) == expected


def test_latest_source_replaces_previous_campaign():
    assert run([
        {"url": "/?utm_source=facebook&utm_medium=paid_social&utm_content=Frame"},
        {"url": "/", "referrer": ""},
        {"url": "/quote", "referrer": SITE + "/"},
    ]) == {"utm_source": "Facebook Ads", "utm_medium": "paid_social", "utm_content": "Frame"}
    assert run([
        {"url": "/?utm_source=facebook&utm_medium=paid_social&utm_content=Frame"},
        {"url": "/", "referrer": "https://www.google.com/"},
    ]) == {"utm_source": "Website", "utm_medium": "organic"}


def test_expired_source_and_blocked_storage():
    assert run([
        {"url": "/?gclid=abc"},
        {"url": "/", "expire": True},
    ]) == {"utm_source": "Website", "utm_medium": "direct"}
    assert run([{"url": "/?gclid=abc"}], block_storage=True) == {
        "utm_source": "Google Search Ads", "utm_medium": "cpc"
    }


def test_every_page_loads_tracking_script():
    client = app.test_client()
    for path in ["/", "/quote", "/media-walls", "/speaker-installation", "/contact", "/thank-you"]:
        html = client.get(path).get_data(as_text=True)
        assert "lead-source.js?v=20261230quote1" in html
        if path == "/quote":
            assert 'data-lead-utm="utm_source"' in html
        elif path in ("/media-walls", "/speaker-installation", "/contact"):
            assert "/quote" in html
        else:
            assert 'href="/quote"' in html
        assert "<iframe" not in html.lower()
