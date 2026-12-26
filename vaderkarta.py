"""
Väderkarta (version 3): visar temperatur, vind och nederbörd från SMHI och Trafikverket.

- Inget visas när du håller musen över en punkt. Tryck/klicka på punkten
  för namn, temperatur, vind och nederbörd.
- Nere till vänster står när kartan senast byggdes, samt versionsnummer.
- Uppe till vänster finns en hopfällbar lista med de varmaste och kallaste
  stationerna.
- Datahämtningen ligger i kladsida.py (samma mapp), så båda sidorna
  använder samma kod.

Installera:  pip install requests folium
Kör:         TRAFIKVERKET_KEY=din_nyckel python vaderkarta.py
Resultat:    vaderkarta.html

OBS: Flödet (karta.yml) kör "python vaderkarta.py". Byt därför namn på den här
filen till vaderkarta.py när du lägger in den i repot.

Versionshistorik:
  1  Första kartan (tooltip vid hover, bara temperatur).
  2  Bara klick, tidsstämpel, vind och nederbörd, grå punkter utan temperatur.
  3  Lista med högsta och lägsta temperatur, versionsnummer på kartan.
"""

import datetime
import html

import folium
from branca.element import Element

from kladsida import hamta_smhi, hamta_trafikverket

VERSION = "3"

TYPER = {"rain": "Regn", "snow": "Snö", "sleet": "Blötsnö", "none": "Ingen"}


def siffra(x, enhet):
    if x is None:
        return "saknas"
    return f"{x:.1f}".replace(".", ",") + " " + enhet


def nederbord_text(st):
    p, pt = st.get("p"), st.get("pt")
    if p is None and pt is None:
        return "saknas"
    typ = TYPER.get(pt)
    if p is None:
        return typ or "saknas"
    if typ and typ != "Ingen":
        return f"{typ}, {siffra(p, 'mm/h')}"
    return "Ingen" if p < 0.1 else siffra(p, "mm/h")


def farg(temp):
    if temp is None:
        return "gray"  # stationen mäter inte temperatur
    if temp < -10:
        return "darkblue"
    if temp < 0:
        return "blue"
    if temp < 10:
        return "green"
    if temp < 20:
        return "orange"
    return "red"


def popup_html(st):
    return (
        f"<b>{html.escape(st['n'])}</b><br>"
        f"Temperatur: {siffra(st.get('t'), '°C')}<br>"
        f"Vind: {siffra(st.get('w'), 'm/s')}<br>"
        f"Nederbörd: {nederbord_text(st)}<br>"
        f"<small>Källa: {html.escape(st['k'])}</small>"
    )


def tidsstampel():
    """Aktuell tid i svensk tid, eller UTC om tidszonsdata saknas."""
    nu = datetime.datetime.now(datetime.timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        return nu.astimezone(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d %H:%M") + " (svensk tid)"
    except Exception:
        return nu.strftime("%Y-%m-%d %H:%M") + " UTC"


def topplista(punkter, antal=5):
    """Panel med de varmaste och kallaste stationerna (hopfällbar på mobilen)."""
    med_temp = [p for p in punkter if p.get("t") is not None]
    kallast = sorted(med_temp, key=lambda p: p["t"])[:antal]
    varmast = sorted(med_temp, key=lambda p: p["t"], reverse=True)[:antal]

    def rader(lista):
        return "".join(
            f"<li>{html.escape(p['n'])}: {siffra(p['t'], '°C')}</li>" for p in lista
        )

    stil = "margin:4px 0;padding-left:18px"
    return (
        '<details style="position:fixed;top:10px;left:55px;z-index:9999;'
        "background:rgba(255,255,255,.9);color:#222;padding:6px 10px;"
        'border-radius:6px;font:12px sans-serif;max-width:230px;">'
        "<summary><b>Högsta och lägsta</b></summary>"
        f'<b>Varmast</b><ol style="{stil}">{rader(varmast)}</ol>'
        f'<b>Kallast</b><ol style="{stil}">{rader(kallast)}</ol>'
        "</details>"
    )


def bygg_karta(punkter, filnamn="vaderkarta.html"):
    karta = folium.Map(location=[62.0, 15.0], zoom_start=5)  # mitt i Sverige
    lager = {
        "SMHI": folium.FeatureGroup(name="SMHI"),
        "Trafikverket": folium.FeatureGroup(name="Trafikverket"),
    }
    for p in punkter:
        folium.CircleMarker(
            location=[p["la"], p["lo"]],
            radius=8,
            color=farg(p.get("t")),
            fill=True,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html(p), max_width=260),  # visas bara vid klick
        ).add_to(lager[p["k"]])
    for l in lager.values():
        l.add_to(karta)
    folium.LayerControl().add_to(karta)  # slå av/på källor

    stampel = (
        '<div style="position:fixed;bottom:8px;left:8px;z-index:9999;'
        "background:rgba(255,255,255,.85);color:#222;padding:4px 8px;"
        'border-radius:6px;font:12px sans-serif;">'
        f"Uppdaterad {tidsstampel()} &middot; v{VERSION}</div>"
    )
    karta.get_root().html.add_child(Element(stampel))
    karta.get_root().html.add_child(Element(topplista(punkter)))
    karta.save(filnamn)
    print(f"Sparade {filnamn} med {len(punkter)} stationer.")


def hamta_allt():
    punkter = []
    for hamta in (hamta_smhi, hamta_trafikverket):
        try:
            punkter += hamta()
        except Exception as e:  # en källa som fallerar ska inte stoppa kartan
            print(f"{hamta.__name__} misslyckades, fortsätter med övrigt:", e)
    return punkter


if __name__ == "__main__":
    alla = hamta_allt()
    if not alla:
        raise SystemExit("Ingen data kunde hämtas, kartan uppdateras inte.")
    bygg_karta(alla)
