from flask import Flask, Response, render_template, request, redirect, url_for, session, abort
import json
import os
import uuid
from xml.sax.saxutils import escape

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024 * 10 + 1024 * 1024

REVIEWS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reviews.json")
SITE_ORIGIN = "https://www.southernutahtvmounting.com"
BUSINESS_PHONE = "+1-928-533-5549"

# Canonical public marketing/service pages. thank-you and get-a-quote stay out.
SITEMAP_PATHS = [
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

PAGE_SEO = {
    "home": {
        "path": "/",
        "title": "TV Mounting in St. George, Washington & Hurricane, UT",
        "description": (
            "Professional TV mounting in St. George, Washington, and Hurricane, UT. "
            "Samsung Frame TV installs, MantelMount fireplace mounts, and hidden wires. "
            "Call (928) 533-5549."
        ),
    },
    "quote": {
        "path": "/quote",
        "title": "Get a TV Mounting Quote | St. George & Southern Utah",
        "description": (
            "Request a free TV mounting quote for St. George, Washington, Hurricane, "
            "and Washington County, UT. Frame TV, fireplace, and outdoor installs."
        ),
    },
    "contact": {
        "path": "/contact",
        "title": "Contact Southern Utah TV Mounting | St. George, UT",
        "description": (
            "Contact Southern Utah TV Mounting for installs in St. George, Washington, "
            "and Hurricane. Call (928) 533-5549 or send a quote request."
        ),
    },
    "standard_service": {
        "path": "/standard_service",
        "title": "Standard TV Wall Mounting | St. George & Southern Utah",
        "description": (
            "Secure standard TV wall mounting in St. George, Washington, and Hurricane, UT. "
            "Level installs on wood or metal studs starting at $150."
        ),
    },
    "outdoor_service": {
        "path": "/outdoor_service",
        "title": "Outdoor TV Mounting in St. George & Southern Utah",
        "description": (
            "Outdoor TV mounting for patios and backyards in St. George, Washington, "
            "and Hurricane, UT. Weather-ready hardware on stucco, brick, and siding."
        ),
    },
    "masonry_fireplace_service": {
        "path": "/masonry_fireplace_service",
        "title": "Fireplace & Masonry TV Mounting | Southern Utah",
        "description": (
            "Fireplace TV mounting on brick, stone, and tile in St. George, Washington, "
            "and Hurricane. MantelMount options available for a better viewing angle."
        ),
    },
    "in_wall_concealment_service": {
        "path": "/in_wall_concealment_service",
        "title": "In-Wall TV Wire Concealment | St. George, UT",
        "description": (
            "Hide TV wires in the wall for a clean install in St. George, Washington, "
            "and Hurricane, UT. In-wall cable routing and paintable raceways."
        ),
    },
    "sound_bar_service": {
        "path": "/sound_bar_service",
        "title": "Soundbar Installation in St. George & Southern Utah",
        "description": (
            "Soundbar mounting below your TV in St. George, Washington, and Hurricane, UT. "
            "Clean placement with hidden cables for streaming devices and consoles."
        ),
    },
    "alcove_service": {
        "path": "/alcove_service",
        "title": "Custom TV Alcove Installation | Southern Utah",
        "description": (
            "Custom alcove and recessed TV installs in St. George, Washington, and "
            "Hurricane, UT. We plan screen fit, depth, and a clean finished look."
        ),
    },
    "moterized_fireplace_service": {
        "path": "/moterized_fireplace_service",
        "title": "MantelMount Fireplace TV Installation | Southern Utah",
        "description": (
            "Motorized MantelMount fireplace TV installation in St. George, Washington, "
            "and Hurricane, UT. Lower the screen for viewing, then raise it after."
        ),
    },
    "samsung_frame_install_service": {
        "path": "/samsung_frame_install_service",
        "title": "Samsung Frame TV Installation | St. George, UT",
        "description": (
            "Samsung Frame TV installation in St. George, Washington, and Hurricane, UT. "
            "Slim Fit mounting, One Connect planning, and a gallery-clean finish."
        ),
    },
    "media_walls": {
        "path": "/media-walls",
        "title": "Custom Media Walls in St. George, UT",
        "description": (
            "Custom media walls in St. George and Southern Utah: wood slat accent TV walls, "
            "floating media consoles, and fireplace media wall packages. Call (928) 533-5549."
        ),
    },
    "speaker_installation": {
        "path": "/speaker-installation",
        "title": "Speaker Installation in St. George, UT | Surround Sound & Sonos",
        "description": (
            "Speaker installation in St. George and Southern Utah: surround sound, soundbar mounting, "
            "in-ceiling and in-wall speakers, outdoor patio speakers, and Sonos home audio. "
            "Call (928) 533-5549."
        ),
    },
    "privacy_policy": {
        "path": "/privacy-policy",
        "title": "Privacy Policy | Southern Utah TV Mounting",
        "description": (
            "Privacy policy for Southern Utah TV Mounting, serving St. George, "
            "Washington, Hurricane, and Washington County, UT."
        ),
    },
    "terms_of_service": {
        "path": "/terms-of-service",
        "title": "Terms of Service | Southern Utah TV Mounting",
        "description": (
            "Terms of service and SMS program details for Southern Utah TV Mounting "
            "in St. George, Washington, and Hurricane, UT."
        ),
    },
    "thank_you": {
        "path": "/thank-you",
        "title": "Quote Request Received | Southern Utah TV Mounting",
        "description": (
            "Thank you for contacting Southern Utah TV Mounting. We received your "
            "quote request and will follow up shortly."
        ),
        "robots": "noindex, nofollow",
    },
    "services": {
        "path": "/",
        "title": "TV Mounting in St. George, Washington & Hurricane, UT",
        "description": (
            "Professional TV mounting in St. George, Washington, and Hurricane, UT. "
            "Samsung Frame TV installs, MantelMount fireplace mounts, and hidden wires. "
            "Call (928) 533-5549."
        ),
    },
}

DEFAULT_SEO = {
    "path": "/",
    "title": "TV Mounting in St. George, Washington & Hurricane, UT",
    "description": (
        "Professional TV mounting in St. George, Washington, and Hurricane, UT. "
        "Samsung Frame TV installs, MantelMount fireplace mounts, and hidden wires."
    ),
}

LOCAL_BUSINESS_SCHEMA = {
    "@context": "https://schema.org",
    "@type": "HomeAndConstructionBusiness",
    "name": "Southern Utah TV Mounting",
    "url": SITE_ORIGIN + "/",
    "telephone": BUSINESS_PHONE,
    "email": "samuel.teuscher@southernutahtvmounting.com",
    "image": SITE_ORIGIN + "/static/assets/TVMountingLogo.png",
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "2689 E Wake Forest LN",
        "addressLocality": "St. George",
        "addressRegion": "UT",
        "postalCode": "84790",
        "addressCountry": "US",
    },
    "areaServed": [
        {"@type": "City", "name": "St. George"},
        {"@type": "City", "name": "Washington"},
        {"@type": "City", "name": "Hurricane"},
        {"@type": "City", "name": "Ivins"},
        {"@type": "City", "name": "Santa Clara"},
        {"@type": "City", "name": "Leeds"},
        {"@type": "City", "name": "Toquerville"},
        {"@type": "City", "name": "LaVerkin"},
        {"@type": "AdministrativeArea", "name": "Washington County, UT"},
    ],
    "priceRange": "$$",
    "description": (
        "Professional TV mounting, Samsung Frame TV installation, MantelMount "
        "fireplace installs, and wire concealment in St. George, Washington, "
        "Hurricane, and Washington County, UT."
    ),
}


def load_reviews():
    """Read reviews.json; return [] if it's missing, empty, or invalid so the site still loads."""
    try:
        with open(REVIEWS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        app.logger.warning("Could not load reviews.json: %s", e)
        return []
    return data if isinstance(data, list) else []


def canonical_url(path):
    if path == "/":
        return SITE_ORIGIN + "/"
    return SITE_ORIGIN + path


import jobber_meta  # Jobber -> Meta Conversions API sync (see SETUP.md)
import quote_intake
import quote_forms
jobber_meta.init_app(app)

# Jobber hosted quote form. Jobber only auto-redirects to /thank-you from the hosted form
# (not the embedded one), so every quote button points here.
JOBBER_QUOTE_URL = "https://clienthub.getjobber.com/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/1419473/new"
# Dedicated Custom Media Walls form. Hosted (not embedded) so /thank-you still fires.
JOBBER_MEDIA_WALL_QUOTE_URL = "https://clienthub.getjobber.com/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/5479468/new"
# Dedicated Speaker & Home Theater Audio form. Hosted (not embedded) so /thank-you still fires.
JOBBER_SPEAKER_QUOTE_URL = "https://clienthub.getjobber.com/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/5479544/new"


@app.context_processor
def inject_template_globals():
    seo = PAGE_SEO.get(request.endpoint, DEFAULT_SEO)
    path = seo.get("path", request.path if request.path != "/" else "/")
    if request.endpoint == "media_walls" or request.path.rstrip("/") == "/media-walls":
        header_quote_url = "/quote?service=media-walls"
        jobber_form_url = JOBBER_MEDIA_WALL_QUOTE_URL
    elif request.endpoint == "speaker_installation" or request.path.rstrip("/") == "/speaker-installation":
        header_quote_url = "/quote?service=speakers"
        jobber_form_url = JOBBER_SPEAKER_QUOTE_URL
    else:
        header_quote_url = "/quote"
        jobber_form_url = JOBBER_QUOTE_URL
    return {
        "JOBBER_QUOTE_URL": JOBBER_QUOTE_URL,
        "JOBBER_MEDIA_WALL_QUOTE_URL": JOBBER_MEDIA_WALL_QUOTE_URL,
        "JOBBER_SPEAKER_QUOTE_URL": JOBBER_SPEAKER_QUOTE_URL,
        "QUOTE_START_URL": "/quote",
        "MEDIA_WALL_QUOTE_START_URL": "/quote?service=media-walls",
        "SPEAKER_QUOTE_START_URL": "/quote?service=speakers",
        "HEADER_QUOTE_URL": header_quote_url,
        "HEADER_JOBBER_FORM_URL": jobber_form_url,
        "seo_title": seo["title"],
        "seo_description": seo["description"],
        "seo_canonical": canonical_url(path),
        "seo_robots": seo.get("robots", "index, follow"),
        "seo_json_ld": json.dumps(LOCAL_BUSINESS_SCHEMA, ensure_ascii=False),
    }


#base server site host app
@app.route("/")
def home():
    return render_template("index.html", reviews=load_reviews())

def _quote_service():
    service = (request.values.get("service") or "tv-mounting").strip()
    return service if service in quote_intake.SERVICE_FORMS else "tv-mounting"


def _jobber_url_for_service(service):
    if service == "media-walls":
        return JOBBER_MEDIA_WALL_QUOTE_URL
    if service == "speakers":
        return JOBBER_SPEAKER_QUOTE_URL
    return JOBBER_QUOTE_URL


@app.route('/quote', methods=['GET', 'POST'])
def quote():
    service = _quote_service()
    form_url = _jobber_url_for_service(service)
    if request.method == 'GET':
        return render_template(
            "quote.html",
            csrf_token=quote_intake.csrf_token(session),
            service=service,
            fallback_form_url=form_url,
            form_values={},
            form_errors={},
            form_error=None,
        )

    if request.form.get(quote_intake.HONEYPOT_FIELD):
        return render_template("quote-continue.html", continue_url=form_url,
                               fire_conversions=False, event_id="", service=service,
                               handoff_error=True, fallback_only=True,
                               form_spec=None, csrf_token="", form_values={},
                               form_errors={}, form_error=None)

    if not quote_intake.csrf_ok(session, request.form.get("csrf_token")):
        return render_template(
            "quote.html",
            csrf_token=quote_intake.csrf_token(session),
            service=service,
            fallback_form_url=form_url,
            form_values=request.form,
            form_errors={},
            form_error="Please submit the form again.",
        ), 400

    lead, errors = quote_intake.validate(request.form)
    lead["service"] = quote_intake.SERVICE_FORMS[service]
    if errors:
        return render_template(
            "quote.html",
            csrf_token=quote_intake.csrf_token(session),
            service=service,
            fallback_form_url=form_url,
            form_values=request.form,
            form_errors=errors,
            form_error="Please fix the highlighted fields.",
        ), 400

    ip = quote_intake.client_ip(request)
    if quote_intake.rate_limited(ip):
        return render_template(
            "quote.html",
            csrf_token=quote_intake.csrf_token(session),
            service=service,
            fallback_form_url=form_url,
            form_values=request.form,
            form_errors={},
            form_error="Please wait a few minutes before sending another request, or call (928) 533-5549.",
        ), 429

    quote_intake.record_attempt(ip)
    try:
        captured = quote_intake.capture_lead(lead)
    except Exception as exc:
        app.logger.warning("Quote intake could not create a Jobber lead: %s", exc)
        return render_template(
            "quote-continue.html",
            continue_url=quote_intake.jobber_form_url(form_url, lead["utms"]),
            fire_conversions=False,
            event_id="",
            service=service,
            handoff_error=True,
            fallback_only=True,
            form_spec=None,
            csrf_token="",
            form_values={},
            form_errors={},
            form_error=None,
        )

    event_id = uuid.uuid4().hex
    quote_intake.send_meta_lead(
        lead, event_id, ip, request.headers.get("User-Agent", "")
    )
    session["quote_handoff"] = {
        "continue_url": quote_intake.jobber_form_url(form_url, lead["utms"]),
        "event_id": event_id,
        "service": service,
        "request_id": captured.get("request_id"),
    }
    session["quote_lead_captured"] = True
    return redirect(url_for("quote_continue"))


def _quote_continue_page(handoff, fire_conversions, form_values=None, form_errors=None, form_error=None, status=200):
    service = handoff.get("service") or "tv-mounting"
    response = app.make_response(render_template(
        "quote-continue.html",
        continue_url=handoff.get("continue_url") or "",
        fire_conversions=fire_conversions,
        event_id=handoff.get("event_id") or "",
        service=service,
        handoff_error=False,
        fallback_only=False,
        form_spec=quote_forms.form_for(service),
        csrf_token=quote_intake.csrf_token(session),
        form_values=form_values or {},
        form_errors=form_errors or {},
        form_error=form_error,
    ))
    response.status_code = status
    if fire_conversions:
        response.set_cookie(
            "sutv_lead_captured",
            "1",
            max_age=6 * 60 * 60,
            secure=bool(os.environ.get("RENDER")),
            samesite="Lax",
            httponly=False,
        )
    return response


@app.route("/quote/continue", methods=["GET", "POST"])
def quote_continue():
    handoff = session.get("quote_handoff") or {}
    if not handoff.get("request_id"):
        return redirect(url_for("quote"))
    if request.method == "GET":
        return _quote_continue_page(handoff, fire_conversions=True)

    if not quote_intake.csrf_ok(session, request.form.get("csrf_token")):
        app.logger.warning("Quote step 2 validation failed: csrf")
        return _quote_continue_page(
            handoff, False, request.form, {}, "Please submit the form again.", 400
        )
    service = handoff.get("service") or "tv-mounting"
    answers, errors = quote_intake.collect_details(service, request.form)
    photos, photo_error = quote_intake.save_photos(
        handoff.get("request_id"), request.files.getlist("photos")
    )
    if photo_error:
        errors["photos"] = photo_error
    if errors:
        # Field names only. Do not log posted answers or contact details.
        app.logger.warning(
            "Quote step 2 validation failed: %s",
            ", ".join(sorted(errors)),
        )
        return _quote_continue_page(
            handoff, False, request.form, errors, "Please answer the highlighted questions.", 400
        )
    photo_urls = [
        SITE_ORIGIN + url_for("quote_photo", token=photo["token"])
        for photo in photos
    ]
    try:
        quote_intake.submit_details(handoff.get("request_id"), service, answers, photo_urls)
    except Exception as exc:
        app.logger.warning("Quote details could not update the Jobber request: %s", exc)
        return _quote_continue_page(
            handoff,
            False,
            request.form,
            {},
            "We could not save these details just now. Use the full quote form, or call (928) 533-5549.",
            200,
        )
    session["quote_details_saved"] = True
    return redirect(url_for("thank_you"))


@app.route("/quote/photos/<token>")
def quote_photo(token):
    photo = quote_intake.load_photo(token)
    if not photo:
        abort(404)
    content_type = quote_intake.sniff_upload_type(photo["data"])
    if not content_type:
        abort(404)
    filename = "".join(ch for ch in (photo["filename"] or "upload") if ch not in "\r\n\"")
    disposition = "inline" if content_type.startswith("image/") else "attachment"
    return Response(
        photo["data"],
        mimetype=content_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.route("/get-a-quote", strict_slashes=False)
def get_a_quote_redirect():
    target = url_for("quote")
    if request.query_string:
        target = f"{target}?{request.query_string.decode()}"
    return redirect(target, code=301)


@app.route("/robots.txt")
def robots_txt():
    body = "\n".join([
        "User-agent: *",
        "Allow: /",
        "Allow: /get-a-quote",
        "Allow: /get-a-quote/",
        "",
        f"Sitemap: {SITE_ORIGIN}/sitemap.xml",
        "",
    ])
    return Response(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    urls = []
    for path in SITEMAP_PATHS:
        loc = escape(canonical_url(path))
        urls.append(
            "  <url>\n"
            f"    <loc>{loc}</loc>\n"
            "    <changefreq>weekly</changefreq>\n"
            "  </url>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    return Response(xml, mimetype="application/xml")


@app.route("/#services")
def services():
    if request.path == "/":
        return None
    return render_template("index.html")

#we'll have a bunch of service routes here===============================
@app.route("/standard_service")
def standard_service():
    return render_template("standard-service.html")

@app.route("/outdoor_service")
def outdoor_service():
    return render_template("outdoor-service.html")

@app.route("/masonry_fireplace_service")
def masonry_fireplace_service():
    return render_template("masonry-fireplace-services.html")

@app.route("/in_wall_concealment_service")
def in_wall_concealment_service():
    return render_template("in-wall-concealment-service.html")

@app.route("/sound_bar_service")
def sound_bar_service():
    return render_template("sound-bar-service.html")

@app.route("/alcove_service")
def alcove_service():
    return render_template("alcove-service.html")

@app.route("/moterized_fireplace_service")
def moterized_fireplace_service():
    return render_template("moterized-mantel-service.html")

@app.route("/samsung_frame_install_service")
def samsung_frame_install_service():
    return render_template("samsung-frame-install-service.html")

@app.route("/media-walls")
def media_walls():
    return render_template("media-walls.html")

@app.route("/speaker-installation")
def speaker_installation():
    return render_template("speaker-installation.html")
#========================================================
@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/thank-you", strict_slashes=False)
def thank_you():
    skip = bool(session.get("quote_lead_captured") or request.cookies.get("sutv_lead_captured"))
    return render_template("thank-you.html", skip_lead_conversions=skip)
@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy-policy.html")


@app.route("/terms-of-service")
def terms_of_service():
    return render_template("terms-of-service.html")


if __name__ == "__main__":
    app.run(debug=True)
