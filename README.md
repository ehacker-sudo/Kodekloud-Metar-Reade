# METAR Reader

A small Flask web app that fetches the latest METAR (aviation weather report)
for any airport and translates it into plain English.

Enter an airport code (e.g. `KSFO`, `KHIO`, `EGLL`) and the app retrieves the
current report from the [NOAA Aviation Weather Center](https://aviationweather.gov)
and decodes each part — wind, visibility, weather phenomena, cloud layers,
temperature/dew point, and pressure — into readable sentences, plus a
one-line summary.

## Example

Raw METAR:

```
KSFO 061756Z 28012KT 10SM FEW008 SCT200 17/12 A3012
```

Decoded: wind from the west at 12 knots, 10 miles visibility, few clouds at
800 ft, scattered at 20,000 ft, temperature 17 °C, dew point 12 °C,
altimeter 30.12 inHg.

## Installation

Requires Python 3.9+.

```bash
git clone https://github.com/<your-username>/metar-reader.git
cd metar-reader

# Optional but recommended: use a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## Usage

```bash
python3 app.py
```

Then open <http://localhost:5000> and enter an ICAO airport code
(e.g. `KHIO`, `KSFO`, `EGLL`). US airports usually take their IATA code
prefixed with `K` (LAX → `KLAX`).

The built-in server is for development. To run in production, use a WSGI
server such as gunicorn:

```bash
pip install gunicorn
gunicorn -b 0.0.0.0:5000 app:app
```

## Project structure

- `app.py` — Flask app: form handling, input validation, and the
  aviationweather.gov API call.
- `metar_decoder.py` — parses raw METAR tokens (wind, visibility, weather,
  clouds, temperature, pressure) into readable sentences and a one-line summary.
- `templates/index.html` — the single-page UI.
- `requirements.txt` — Python dependencies (Flask, requests).

## Data source

Weather data comes from the NOAA Aviation Weather Center's public
[Data API](https://aviationweather.gov/data/api/). No API key is required.

## Disclaimer

This tool is for educational and informational purposes only. Do not use it
for flight planning or operational decisions — consult official aviation
weather briefing services.
