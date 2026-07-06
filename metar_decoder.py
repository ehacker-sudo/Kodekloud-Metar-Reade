"""Decode a raw METAR string into plain-English weather descriptions."""
import re

WEATHER_DESCRIPTORS = {
    "MI": "shallow", "PR": "partial", "BC": "patches of", "DR": "low drifting",
    "BL": "blowing", "SH": "showers of", "TS": "thunderstorm with", "FZ": "freezing",
}

WEATHER_PHENOMENA = {
    "DZ": "drizzle", "RA": "rain", "SN": "snow", "SG": "snow grains",
    "IC": "ice crystals", "PL": "ice pellets", "GR": "hail", "GS": "small hail",
    "UP": "unknown precipitation", "BR": "mist", "FG": "fog", "FU": "smoke",
    "VA": "volcanic ash", "DU": "widespread dust", "SA": "sand", "HZ": "haze",
    "PY": "spray", "PO": "dust whirls", "SQ": "squalls", "FC": "funnel cloud",
    "SS": "sandstorm", "DS": "dust storm", "TS": "thunderstorm",
}

CLOUD_COVER = {
    "SKC": "clear skies", "CLR": "clear skies", "NSC": "no significant clouds",
    "NCD": "no clouds detected", "FEW": "a few clouds", "SCT": "scattered clouds",
    "BKN": "broken clouds", "OVC": "overcast skies", "VV": "sky obscured",
}


def wind_direction_name(degrees):
    names = ["north", "north-northeast", "northeast", "east-northeast", "east",
             "east-southeast", "southeast", "south-southeast", "south",
             "south-southwest", "southwest", "west-southwest", "west",
             "west-northwest", "northwest", "north-northwest"]
    return names[int((degrees + 11.25) % 360 // 22.5)]


def c_to_f(c):
    return round(c * 9 / 5 + 32)


def decode_temp(token):
    """Decode METAR temperature token like '21' or 'M04' into Celsius int."""
    return -int(token[1:]) if token.startswith("M") else int(token)


def decode_metar(raw):
    """Return a dict with 'summary' (one-liner) and 'details' (list of strings)."""
    tokens = raw.split()
    details = []
    parts = {}

    # Strip station id and report type
    tokens = [t for t in tokens if t not in ("METAR", "SPECI", "AUTO", "COR")]

    # Observation time e.g. 061753Z
    m = next((re.match(r"^(\d{2})(\d{2})(\d{2})Z$", t) for t in tokens
              if re.match(r"^\d{6}Z$", t)), None)
    if m:
        details.append(f"Observed on day {int(m.group(1))} of the month at "
                       f"{m.group(2)}:{m.group(3)} UTC.")

    # Wind e.g. 27010KT, 27010G20KT, VRB03KT, 00000KT
    for t in tokens:
        m = re.match(r"^(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?KT$", t)
        if m:
            speed_kt = int(m.group(2))
            mph = round(speed_kt * 1.15078)
            if speed_kt == 0:
                parts["wind"] = "calm winds"
            elif m.group(1) == "VRB":
                parts["wind"] = f"variable winds at {mph} mph"
            else:
                parts["wind"] = (f"wind from the {wind_direction_name(int(m.group(1)))} "
                                 f"at {mph} mph")
            if m.group(3):
                parts["wind"] += f", gusting to {round(int(m.group(3)) * 1.15078)} mph"
            details.append("Wind: " + parts["wind"] + ".")
            break

    # Visibility e.g. 10SM, 1/2SM, 2 1/2SM
    vis = None
    for i, t in enumerate(tokens):
        m = re.match(r"^(?:M)?(\d+)?(?:\s)?(\d/\d)?SM$", t)
        if t.endswith("SM"):
            body = t[:-2].lstrip("M")
            try:
                if "/" in body:
                    num, den = body.split("/")
                    whole = 0
                    if i > 0 and tokens[i - 1].isdigit() and len(tokens[i - 1]) == 1:
                        whole = int(tokens[i - 1])
                    vis = whole + int(num) / int(den)
                else:
                    vis = float(body)
            except ValueError:
                pass
            break
    if vis is None:
        # International format: 4-digit visibility in meters (after wind token)
        for i, t in enumerate(tokens):
            if re.match(r"^\d{4}$", t) and i > 0 and tokens[i - 1].endswith(("KT", "MPS")):
                meters = int(t)
                vis = 10 if meters == 9999 else round(meters / 1609.34, 1)
                break
    if vis is not None:
        if vis >= 10:
            parts["vis"] = "visibility 10+ miles"
        elif vis == int(vis):
            parts["vis"] = f"visibility {int(vis)} mile{'s' if vis != 1 else ''}"
        else:
            parts["vis"] = f"visibility {vis:g} miles"
        details.append("Visibility: " + parts["vis"].replace("visibility ", "") + ".")

    # Present weather e.g. -RA, +TSRA, VCFG, BR
    weather = []
    wx_re = re.compile(
        r"^(\+|-|VC)?(" + "|".join(WEATHER_DESCRIPTORS) + r")?"
        r"((?:" + "|".join(WEATHER_PHENOMENA) + r")+)$")
    for t in tokens:
        m = wx_re.match(t)
        if not m or not m.group(3):
            continue
        intensity = {"+": "heavy ", "-": "light ", "VC": "nearby "}.get(m.group(1), "")
        descriptor = WEATHER_DESCRIPTORS.get(m.group(2), "")
        phen = [WEATHER_PHENOMENA[m.group(3)[i:i + 2]]
                for i in range(0, len(m.group(3)), 2)]
        desc = " ".join(filter(None, [intensity.strip(), descriptor, " and ".join(phen)]))
        weather.append(desc)
    if weather:
        parts["wx"] = ", ".join(weather)
        details.append("Weather: " + parts["wx"] + ".")

    # Clouds e.g. FEW030, BKN100, OVC008, CLR
    clouds = []
    for t in tokens:
        m = re.match(r"^(SKC|CLR|NSC|NCD|FEW|SCT|BKN|OVC|VV)(\d{3})?", t)
        if m:
            desc = CLOUD_COVER[m.group(1)]
            if m.group(2):
                desc += f" at {int(m.group(2)) * 100:,} feet"
            clouds.append(desc)
    if clouds:
        parts["clouds"] = clouds[0]
        details.append("Sky: " + "; ".join(clouds) + ".")

    # Temperature/dewpoint e.g. 21/09, M04/M10
    for t in tokens:
        m = re.match(r"^(M?\d{2})/(M?\d{2})$", t)
        if m:
            temp_c = decode_temp(m.group(1))
            dew_c = decode_temp(m.group(2))
            parts["temp"] = f"{c_to_f(temp_c)}°F ({temp_c}°C)"
            details.append(f"Temperature: {c_to_f(temp_c)}°F ({temp_c}°C), "
                           f"dew point {c_to_f(dew_c)}°F ({dew_c}°C).")
            break

    # Altimeter e.g. A3012 or Q1013
    for t in tokens:
        m = re.match(r"^A(\d{4})$", t)
        if m:
            details.append(f"Pressure: {int(m.group(1)) / 100:.2f} inHg.")
            break
        m = re.match(r"^Q(\d{4})$", t)
        if m:
            details.append(f"Pressure: {int(m.group(1))} hPa.")
            break

    # Build friendly one-line summary
    sky = parts.get("wx") or parts.get("clouds") or "conditions unavailable"
    pieces = [sky.capitalize()]
    if "temp" in parts:
        pieces.append(parts["temp"])
    if "wind" in parts:
        pieces.append(parts["wind"])
    if "vis" in parts:
        pieces.append(parts["vis"])
    summary = ", ".join(pieces) + "."

    return {"summary": summary, "details": details}
