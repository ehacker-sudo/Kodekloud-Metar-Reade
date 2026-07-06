"""METAR Reader — a small Flask web app.

Fetches the latest METAR (aviation weather report) for an airport from the
aviationweather.gov API and renders it as plain English using
:mod:`metar_decoder`.
"""

import re

import requests
from flask import Flask, render_template, request

from metar_decoder import decode_metar

app = Flask(__name__)

# NOAA Aviation Weather Center endpoint; returns raw METAR text for the
# station id(s) passed via the "ids" query parameter.
METAR_API = "https://aviationweather.gov/api/data/metar"

# Station identifiers are 3-4 alphanumeric characters (ICAO codes like KSFO,
# or shorter IATA-style codes). Validated before hitting the API.
AIRPORT_CODE_RE = re.compile(r"^[A-Z0-9]{3,4}$")


@app.route("/", methods=["GET", "POST"])
def index():
    """Render the lookup form and, on POST, the decoded METAR report.

    Template context:
        result: dict with the airport code, raw METAR, and decoded fields,
                or None if there is nothing to show.
        error:  user-facing error message, or None.
        code:   the submitted airport code, echoed back into the form.
    """
    result = None
    error = None
    code = ""
    if request.method == "POST":
        code = request.form.get("airport", "").strip().upper()
        if not AIRPORT_CODE_RE.match(code):
            error = "Please enter a valid 3–4 character airport code (e.g. KHIO or KSFO)."
        else:
            try:
                resp = requests.get(METAR_API, params={"ids": code}, timeout=10)
                resp.raise_for_status()
                raw = resp.text.strip()
                if not raw:
                    # The API returns 200 with an empty body for unknown stations.
                    error = f"No METAR found for '{code}'. Check the airport code (try the ICAO code, e.g. KLAX)."
                else:
                    # API may return multiple lines; use the first (most recent) report.
                    raw = raw.splitlines()[0].strip()
                    decoded = decode_metar(raw)
                    result = {"code": code, "raw": raw, **decoded}
            except requests.RequestException:
                # Covers timeouts, connection errors, and non-2xx responses.
                error = "Could not reach the aviation weather service. Please try again."
    return render_template("index.html", result=result, error=error, code=code)


if __name__ == "__main__":
    # Development server only; use a WSGI server (e.g. gunicorn) in production.
    app.run(debug=True, host="0.0.0.0", port=5000)
