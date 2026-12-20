"""
Väderkarta: hämtar lufttemperatur från SMHI och Trafikverket och ritar en karta.

Installera:   pip install requests folium
Kör:          TRAFIKVERKET_KEY=din_nyckel python vaderkarta.py
Resultat:     vaderkarta.html (öppna i webbläsaren)

Utan nyckel hoppar skriptet över Trafikverket och visar bara SMHI.
"""

import os

import folium
import requests

SMHI_BASE = "https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/1"
TRV_URL = "https://api.trafikinfo.trafikverket.se/v2/data.json"
TRV_KEY = os.environ.get("TRAFIKVERKET_KEY")


def hamta_smhi():
    """Returnerar lista med dicts: namn, lat, lon, temp, källa."""
    # 1) Stationslistan har koordinater
    stationer = requests.get(f"{SMHI_BASE}.json", timeout=30).json()["station"]
    pos = {s["key"]: s for s in stationer}

    # 2) Senaste timmens värden för alla stationer i ett anrop
    data = requests.get(
        f"{SMHI_BASE}/station-set/all/period/latest-hour/data.json", timeout=30
    ).json()

    resultat = []
    for s in data["station"]:
        if not s.get("value"):
            continue
        info = pos.get(s["key"])
        if not info:
            continue
        try:
            temp = float(s["value"][-1]["value"])
        except (ValueError, TypeError):
            continue
        resultat.append(
            {
                "namn": s["name"],
                "lat": info["latitude"],
                "lon": info["longitude"],
                "temp": temp,
                "källa": "SMHI",
            }
        )
    return resultat


def hamta_trafikverket():
    """Vägväderstationer från Trafikverkets öppna API (kräver gratis nyckel)."""
    if not TRV_KEY:
        print("Ingen TRAFIKVERKET_KEY satt, hoppar över Trafikverket.")
        return []

    xml = f"""
    <REQUEST>
      <LOGIN authenticationkey="{TRV_KEY}" />
      <QUERY objecttype="WeatherMeasurepoint" schemaversion="2.1">
        <FILTER/>
        <INCLUDE>Name</INCLUDE>
        <INCLUDE>Geometry.WGS84</INCLUDE>
        <INCLUDE>Observation.Air.Temperature.Value</INCLUDE>
      </QUERY>
    </REQUEST>
    """
    r = requests.post(
        TRV_URL,
        data=xml.encode("utf-8"),
        headers={"Content-Type": "text/xml"},
        timeout=60,
    )
    r.raise_for_status()
    punkter = r.json()["RESPONSE"]["RESULT"][0].get("WeatherMeasurepoint", [])

    resultat = []
    for p in punkter:
        try:
            # Geometri kommer som text: "POINT (lon lat)"
            lon, lat = p["Geometry"]["WGS84"].replace("POINT (", "").rstrip(")").split()
            temp = p["Observation"]["Air"]["Temperature"]["Value"]
        except (KeyError, ValueError, TypeError):
            continue  # stationen saknar temperatur eller position
        resultat.append(
            {
                "namn": p.get("Name", "Okänd"),
                "lat": float(lat),
                "lon": float(lon),
                "temp": float(temp),
                "källa": "Trafikverket",
            }
        )
    return resultat


def farg(temp):
    if temp < -10:
        return "darkblue"
    if temp < 0:
        return "blue"
    if temp < 10:
        return "green"
    if temp < 20:
        return "orange"
    return "red"


def bygg_karta(punkter, filnamn="vaderkarta.html"):
    karta = folium.Map(location=[62.0, 15.0], zoom_start=5)  # mitt i Sverige
    lager = {
        "SMHI": folium.FeatureGroup(name="SMHI"),
        "Trafikverket": folium.FeatureGroup(name="Trafikverket"),
    }
    for p in punkter:
        folium.CircleMarker(
            location=[p["lat"], p["lon"]],
            radius=6,
            color=farg(p["temp"]),
            fill=True,
            fill_opacity=0.8,
            tooltip=f'{p["namn"]}: {p["temp"]:.1f} °C',
            popup=f'{p["namn"]}<br>{p["temp"]:.1f} °C<br>Källa: {p["källa"]}',
        ).add_to(lager[p["källa"]])
    for l in lager.values():
        l.add_to(karta)
    folium.LayerControl().add_to(karta)  # slå av/på källor
    karta.save(filnamn)
    print(f"Sparade {filnamn} med {len(punkter)} stationer.")


if __name__ == "__main__":
    alla = hamta_smhi() + hamta_trafikverket()
    bygg_karta(alla)
    
import os
print(os.path.abspath("vaderkarta.html"))
