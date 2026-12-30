
// Pass the visitor's latest marketing source to Jobber's hosted request forms.
// Jobber records utm_* parameters on these links as the client's lead source.
(function () {
  var KEY = 'sutv_lead_source';
  var MAX_AGE = 7 * 24 * 60 * 60 * 1000;
  var UTM = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content'];
  var current = null;

  function clean(value) {
    value = (value || '').trim();
    if (!value || /\{\{.*\}\}/.test(value) || /^\{[\w]+\}$/.test(value)) return '';
    return value.slice(0, 200);
  }
  function hostIs(host, domain) {
    return host === domain || host.endsWith('.' + domain);
  }
  function load() {
    var stores = ['localStorage', 'sessionStorage'];
    for (var i = 0; i < stores.length; i++) {
      try {
        var saved = JSON.parse(window[stores[i]].getItem(KEY) || 'null');
        if (saved && saved.params && typeof saved.time === 'number' &&
            Date.now() - saved.time < MAX_AGE) return saved;
      } catch (e) {}
    }
    return null;
  }
  function save(params) {
    current = { time: Date.now(), params: params };
    ['localStorage', 'sessionStorage'].forEach(function (name) {
      try { window[name].setItem(KEY, JSON.stringify(current)); } catch (e) {}
    });
  }
  function make(base, source, medium) {
    var p = {};
    UTM.forEach(function (k) { if (base[k]) p[k] = base[k]; });
    p.utm_source = source;
    if (medium) p.utm_medium = medium;
    return p;
  }
  function parseReferrer() {
    try { return document.referrer ? new URL(document.referrer) : null; } catch (e) { return null; }
  }
  function isSearch(host) {
    return /(^|\.)(google\.(com|[a-z]{2}|co\.[a-z]{2}|com\.[a-z]{2})|bing\.com|duckduckgo\.com|yahoo\.com|ecosia\.org|search\.brave\.com|startpage\.com|yandex\.com)$/.test(host) ||
      host === 'com.google.android.googlequicksearchbox';
  }

  function capture() {
    var q = new URLSearchParams(window.location.search);
    var u = {};
    UTM.forEach(function (k) { u[k] = clean(q.get(k)); });
    var source = u.utm_source.toLowerCase();
    var medium = u.utm_medium.toLowerCase();
    var campaign = u.utm_campaign.toLowerCase();
    var hasUtm = !!(u.utm_source || u.utm_medium || u.utm_campaign);
    var googleClick = ['gclid', 'gbraid', 'wbraid', 'dclid'].some(function (k) { return !!q.get(k); });
    var metaClick = !!q.get('fbclid');
    var meta = /^(facebook|fb|instagram|ig|meta|an|msg|th|threads|facebook_ads|meta_ads)$/.test(source);
    var paid = /^(paid|paid_social|paidsocial|paid-social|cpc|cpm|ppc|cpv|paid_search|display|ads?)$/.test(medium);
    var saved = load();

    if (source === 'google_lsa' || source === 'lsa' ||
        /^(lsa|local_services|local_services_ads)$/.test(medium)) {
      save(make(u, 'Google LSA', 'local_services')); return;
    }
    if (meta && (paid ||
        /^(facebook|instagram|threads|messenger)_.+/.test(medium) ||
        (source === 'an' && medium === 'an') ||
        /^(new[ _]?leads)(\b|_)/.test(campaign))) {
      save(make(u, 'Facebook Ads', 'paid_social')); return;
    }
    if ((source === 'google' || source === 'google_ads' || source === 'google_pmax') &&
        (paid || (googleClick && medium !== 'organic'))) {
      if (source === 'google_pmax' || medium === 'pmax' || medium === 'paid_pmax') {
        save(make(u, 'Google Performance Max', u.utm_medium || 'cpc'));
      } else {
        save(make(u, 'Google Search Ads', 'cpc'));
      }
      return;
    }
    if (source === 'google_pmax') {
      save(make(u, 'Google Performance Max', 'cpc')); return;
    }
    if (hasUtm) {
      if (medium === 'organic') save(make(u, 'Website', 'organic'));
      else save(make(u, u.utm_source || 'Other'));
      return;
    }
    if (googleClick) { save(make(u, 'Google Search Ads', 'cpc')); return; }
    if (metaClick) {
      // Meta also adds fbclid to unpaid posts, so an untagged click is not proof of an ad.
      save(make(u, 'Meta (untagged)', 'referral')); return;
    }

    var ref = parseReferrer();
    var host = ref ? ref.hostname.toLowerCase() : '';
    var internal = host && (
      host === window.location.hostname.toLowerCase() ||
      hostIs(host, 'southernutahtvmounting.com') ||
      hostIs(host, 'getjobber.com')
    );
    if (host && !internal) {
      if (isSearch(host)) { save(make({}, 'Website', 'organic')); return; }
      var isMetaRef = hostIs(host, 'facebook.com') || hostIs(host, 'instagram.com') || hostIs(host, 'fb.com');
      // Keep a tagged Meta ad if the same visitor returns through an untagged Meta link.
      if (isMetaRef && saved && saved.params.utm_source === 'Facebook Ads') { current = saved; return; }
      save(make({}, isMetaRef ? 'Meta (untagged)' : 'Other', 'referral'));
      if (!isMetaRef) {
        current.params.utm_content = host.replace(/^www\./, '').slice(0, 200);
        save(current.params);
      }
      return;
    }
    if (saved) { current = saved; return; }
    save(make({}, 'Website', 'direct'));
  }

  function fillForm(data) {
    if (!data || !data.params) return;
    document.querySelectorAll('[data-lead-utm]').forEach(function (input) {
      if (!input || !input.getAttribute) return;
      var key = input.getAttribute('data-lead-utm');
      input.value = data.params[key] || '';
    });
  }

  function apply() {
    try {
      var data = current || load();
      if (!data) return;
      var latest = load();
      if (latest && latest.time > data.time) data = current = latest;
      fillForm(data);
      document.querySelectorAll('a[href]').forEach(function (link) {
        var url;
        try { url = new URL(link.href, window.location.href); } catch (e) { return; }
        if (url.hostname !== 'clienthub.getjobber.com' ||
            url.pathname.indexOf('/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/') !== 0) return;
        UTM.forEach(function (k) {
          url.searchParams.delete(k);
          if (data.params[k]) url.searchParams.set(k, data.params[k]);
        });
        link.href = url.toString();
      });
    } catch (e) {
      // Leave the original Jobber links usable if tracking fails.
    }
  }

  try { capture(); } catch (e) {}
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', apply);
  else apply();
  window.addEventListener('pageshow', apply);
  ['click', 'auxclick', 'contextmenu', 'pointerdown', 'focusin'].forEach(function (name) {
    document.addEventListener(name, apply, true);
  });
})();
