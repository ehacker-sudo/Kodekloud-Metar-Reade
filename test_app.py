"""Unit tests for the METAR Reader app.

Two layers:
  * TestDecodeMetar — pure unit tests feeding mock METAR strings to
    metar_decoder.decode_metar and asserting the plain-English output.
  * TestIndexRoute — Flask route tests using the test client, with
    requests.get mocked so no real HTTP calls are made.
"""

from unittest.mock import patch, Mock

import pytest
import requests

import app as app_module
from metar_decoder import decode_metar


# ---------------------------------------------------------------------------
# Mock METAR readings
# ---------------------------------------------------------------------------

METAR_KSFO = "KSFO 061756Z 28012G18KT 10SM FEW008 SCT200 18/12 A3005"
METAR_KHIO = "KHIO 061753Z 00000KT 2 1/2SM -RA BR OVC008 M04/M06 A2992"
METAR_INTL = "EGLL 061750Z 24008KT 9999 BKN030 21/09 Q1013"
METAR_STORM = "KDFW 061755Z VRB03KT 1/2SM +TSRA FG VV002 24/23 A2980"


class TestDecodeMetar:
    """The decoder interprets mock METAR readings correctly."""

    def test_observation_time(self):
        details = " ".join(decode_metar(METAR_KSFO)["details"])
        assert "day 6 of the month at 17:56 UTC" in details

    def test_wind_with_gusts(self):
        d = decode_metar(METAR_KSFO)
        # 280° = west, 12 kt ≈ 14 mph, gust 18 kt ≈ 21 mph
        assert "wind from the west at 14 mph, gusting to 21 mph" in d["summary"]

    def test_calm_wind(self):
        assert "calm winds" in decode_metar(METAR_KHIO)["summary"]

    def test_variable_wind(self):
        # VRB03KT: 3 kt ≈ 3 mph
        assert "variable winds at 3 mph" in decode_metar(METAR_STORM)["summary"]

    def test_visibility_10_plus(self):
        assert "visibility 10+ miles" in decode_metar(METAR_KSFO)["summary"]

    def test_visibility_mixed_fraction(self):
        # "2 1/2SM" -> 2.5 miles
        assert "visibility 2.5 miles" in decode_metar(METAR_KHIO)["summary"]

    def test_visibility_simple_fraction(self):
        assert "visibility 0.5 miles" in decode_metar(METAR_STORM)["summary"]

    def test_visibility_international_meters(self):
        # 9999 meters means 10+ km, reported as 10+ miles
        assert "visibility 10+ miles" in decode_metar(METAR_INTL)["summary"]

    def test_weather_light_rain_and_mist(self):
        details = " ".join(decode_metar(METAR_KHIO)["details"])
        assert "Weather: light rain, mist." in details

    def test_weather_heavy_thunderstorm_rain(self):
        details = " ".join(decode_metar(METAR_STORM)["details"])
        assert "Weather: heavy thunderstorm with rain, fog." in details

    def test_clouds_with_heights(self):
        details = " ".join(decode_metar(METAR_KSFO)["details"])
        assert "a few clouds at 800 feet" in details
        assert "scattered clouds at 20,000 feet" in details

    def test_sky_obscured(self):
        details = " ".join(decode_metar(METAR_STORM)["details"])
        assert "sky obscured at 200 feet" in details

    def test_temperature_positive(self):
        # 18°C = 64°F
        assert "64°F (18°C)" in decode_metar(METAR_KSFO)["summary"]

    def test_temperature_negative(self):
        # M04 = -4°C = 25°F, dew point M06 = -6°C = 21°F
        details = " ".join(decode_metar(METAR_KHIO)["details"])
        assert "Temperature: 25°F (-4°C), dew point 21°F (-6°C)." in details

    def test_altimeter_inhg(self):
        assert "Pressure: 30.05 inHg." in decode_metar(METAR_KSFO)["details"]

    def test_altimeter_hpa(self):
        assert "Pressure: 1013 hPa." in decode_metar(METAR_INTL)["details"]

    def test_summary_prefers_weather_over_clouds(self):
        assert decode_metar(METAR_KHIO)["summary"].startswith("Light rain")

    def test_summary_falls_back_to_clouds(self):
        assert decode_metar(METAR_KSFO)["summary"].startswith("A few clouds")

    def test_empty_report(self):
        d = decode_metar("")
        assert d["summary"] == "Conditions unavailable."
        assert d["details"] == []


# ---------------------------------------------------------------------------
# Flask route tests (requests.get mocked)
# ---------------------------------------------------------------------------

@pytest.fixture
def client():
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as client:
        yield client


def mock_response(text="", status=200):
    resp = Mock()
    resp.text = text
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"{status} error")
    else:
        resp.raise_for_status.return_value = None
    return resp


class TestIndexRoute:
    def test_get_shows_form(self, client):
        assert client.get("/").status_code == 200

    def test_valid_code_renders_decoded_metar(self, client):
        with patch("app.requests.get", return_value=mock_response(METAR_KSFO)) as mock_get:
            resp = client.post("/", data={"airport": "ksfo"})
        html = resp.get_data(as_text=True)
        assert resp.status_code == 200
        assert METAR_KSFO in html
        assert "wind from the west at 14 mph" in html
        mock_get.assert_called_once_with(
            app_module.METAR_API, params={"ids": "KSFO"}, timeout=10)

    def test_multiline_response_uses_first_report(self, client):
        two_reports = METAR_KSFO + "\nKSFO 061656Z 27010KT 10SM CLR 17/12 A3004"
        with patch("app.requests.get", return_value=mock_response(two_reports)):
            resp = client.post("/", data={"airport": "KSFO"})
        html = resp.get_data(as_text=True)
        assert "061756Z" in html
        assert "061656Z" not in html

    def test_invalid_code_shows_validation_error(self, client):
        with patch("app.requests.get") as mock_get:
            resp = client.post("/", data={"airport": "TOOLONG!"})
        assert "valid 3–4 character airport code" in resp.get_data(as_text=True)
        mock_get.assert_not_called()

    def test_unknown_station_empty_body(self, client):
        with patch("app.requests.get", return_value=mock_response("")):
            resp = client.post("/", data={"airport": "ZZZZ"})
        assert "No METAR found for &#39;ZZZZ&#39;" in resp.get_data(as_text=True)

    def test_api_error_shows_friendly_message(self, client):
        with patch("app.requests.get", return_value=mock_response(status=500)):
            resp = client.post("/", data={"airport": "KSFO"})
        assert "Could not reach the aviation weather service" in resp.get_data(as_text=True)

    def test_network_timeout_shows_friendly_message(self, client):
        with patch("app.requests.get", side_effect=requests.Timeout):
            resp = client.post("/", data={"airport": "KSFO"})
        assert "Could not reach the aviation weather service" in resp.get_data(as_text=True)
