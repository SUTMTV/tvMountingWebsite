from flask import Flask, render_template, request, redirect, url_for
import json
import os

app = Flask(__name__)

REVIEWS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reviews.json")


def load_reviews():
    """Read reviews.json; return [] if it's missing, empty, or invalid so the site still loads."""
    try:
        with open(REVIEWS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        app.logger.warning("Could not load reviews.json: %s", e)
        return []
    return data if isinstance(data, list) else []


import jobber_meta  # Jobber -> Meta Conversions API sync (see SETUP.md)
jobber_meta.init_app(app)

# Jobber hosted quote form. Jobber only auto-redirects to /thank-you from the hosted form
# (not the embedded one), so every quote button points here.
JOBBER_QUOTE_URL = "https://clienthub.getjobber.com/hubs/3928b611-6db2-46b3-b59b-c4a2df3ac684/public/requests/1419473/new"


@app.context_processor
def inject_jobber_url():
    return {"JOBBER_QUOTE_URL": JOBBER_QUOTE_URL}


#base server site host app
@app.route("/")
def home():
    return render_template("index.html", reviews=load_reviews())

@app.route('/quote', methods=['GET', 'POST'])
def quote():
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        email = request.form.get('email')
        city = request.form.get('city')
        tv_size = request.form.get('tv_size')
        wall_type = request.form.get('wall_type')
        services = request.form.getlist('services')
        details = request.form.getlist('details')

        #TODO: Process the quote (e.g. send an email notification to yourself or save to database)
        
        return render_template('quote_success.html', name=name)

    return render_template('quote.html')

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
#========================================================
@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/thank-you", strict_slashes=False)
def thank_you():
    return render_template("thank-you.html")
@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy-policy.html")


@app.route("/terms-of-service")
def terms_of_service():
    return render_template("terms-of-service.html")


if __name__ == "__main__":
    app.run(debug=True)
