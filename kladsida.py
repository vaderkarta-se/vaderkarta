"""
Klädsida: bygger klader.html med temperatur, vind och nederbörd från närmaste
mätstationer, och en figur med lämpliga kläder.

Klädvalet utgår från "känns som"-temperaturen (vindkyla):
    T_eff = 13,12 + 0,6215*T - 13,956*v^0,16 + 0,48669*T*v^0,16
där T är lufttemperatur i °C och v vindhastighet i m/s. Formeln används
bara när det är högst +10 °C och minst 1,3 m/s i vind.

Skriptet är fristående (det importerar inte vaderkarta.py). Alla stationer
bäddas in i sidan, och webbläsaren väljer närmaste station med hjälp av
telefonens plats. Ingen position skickas någonstans.

Kör:  TRAFIKVERKET_KEY=din_nyckel python kladsida.py
"""

import datetime
import json
import os
from xml.sax.saxutils import quoteattr

import requests

SMHI = "https://opendata-download-metobs.smhi.se/api/version/1.0"
TRV_URL = "https://api.trafikinfo.trafikverket.se/v2/data.json"
TRV_KEY = os.environ.get("TRAFIKVERKET_KEY")

MALL = """<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vad ska jag ha på mig?</title>
<style>
  :root { --bg:#f4f7fa; --fg:#1b2733; --card:#ffffff; --muted:#5b6b7a; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#121a22; --fg:#e8eef3; --card:#1c2733; --muted:#9db0c0; }
  }
  body { margin:0; font-family:-apple-system,system-ui,sans-serif; background:var(--bg); color:var(--fg); }
  main { max-width:420px; margin:0 auto; padding:20px 16px 40px; text-align:center; }
  .card { background:var(--card); border-radius:20px; padding:20px; box-shadow:0 2px 10px #0002; }
  h1 { font-size:1.1rem; margin:0 0 12px; font-weight:600; }
  .temp { font-size:3rem; font-weight:700; margin:4px 0 0; }
  .lbl { color:var(--muted); font-size:.85rem; margin-bottom:6px; }
  .rader { color:var(--muted); font-size:.85rem; margin:8px 0; }
  .rader div { margin:2px 0; }
  .msg, .upd { color:var(--muted); font-size:.9rem; }
  .text { font-size:1.05rem; margin:8px 0 0; }
  svg { width:78%; max-width:260px; height:auto; }
  select, button { font-size:1rem; padding:10px; border-radius:10px; border:1px solid #8884;
                   background:var(--card); color:var(--fg); width:100%; margin-top:10px; }
</style>
</head>
<body>
<main>
  <h1>Vad ska jag ha på mig?</h1>
  <div class="card">
    <div id="lbl" class="lbl">Välj station eller tillåt platsåtkomst.</div>
    <div id="effekt" class="temp"></div>
    <div id="fig"></div>
    <div id="text" class="text"></div>
    <div id="detalj" class="rader"></div>
  </div>
  <button id="loc">Använd min position</button>
  <select id="sel" aria-label="Välj station"></select>
  <p id="msg" class="msg"></p>
  <p class="upd">Data uppdaterad __UPPDATERAD__. Källor: SMHI och Trafikverket. Kyleffekt enligt SMHI:s formel.</p>
</main>
<script>
const D = __DATA__;
const MAXKM = { w: 50, p: 40 };

function km(a, b, c, d) {
  const R = 6371, r = Math.PI / 180;
  const dl = (c - a) * r, dn = (d - b) * r;
  const x = Math.sin(dl / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dn / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}

function narmast(lat, lon, harData, maxkm) {
  let bast = null, d0 = Infinity;
  for (const s of D) {
    if (!harData(s)) continue;
    const d = km(lat, lon, s.la, s.lo);
    if (d < d0) { d0 = d; bast = s; }
  }
  return bast && d0 <= maxkm ? { s: bast, d: d0 } : null;
}

// Vindkyla. T i grader C, v i m/s. Gäller upp till +10 C och från ca 1,3 m/s.
function kyla(t, v) {
  if (v == null || t > 10 || v < 1.3) return t;
  const p = Math.pow(v, 0.16);
  return 13.12 + 0.6215 * t - 13.956 * p + 0.48669 * t * p;
}

// Returnerar { aktiv, typ, mm } utifrån närmaste nederbördsstation.
function nederbord(s, t) {
  const harTyp = s.pt != null && s.pt !== "none";
  const aktiv = harTyp || (s.p != null && s.p >= 0.1);
  if (!aktiv) return { aktiv: false, typ: null, mm: s.p };
  const typ = harTyp ? s.pt : (t <= 0.5 ? "snow" : "rain");
  return { aktiv: true, typ: typ, mm: s.p };
}

function outfit(te, ned, v) {
  const o = { top: "#4a90d9", pants: "#34495e", jacket: null, long: true, shorts: false,
              hat: null, scarf: false, gloves: false, boots: false, umbrella: false,
              precip: null, text: "" };
  let bas;
  if (te < -10) {
    Object.assign(o, { jacket: "#2b4c7e", hat: "beanie", scarf: true, gloves: true, boots: true });
    bas = "Tjock vinterjacka, mössa, halsduk, vantar och varma skor.";
  } else if (te < 0) {
    Object.assign(o, { jacket: "#2b4c7e", hat: "beanie", gloves: true, boots: true });
    bas = "Vinterjacka, mössa och vantar.";
  } else if (te < 8) {
    Object.assign(o, { jacket: "#4f6d7a" });
    bas = "Jacka och långbyxor. En tunn mössa kan vara bra.";
  } else if (te < 15) {
    Object.assign(o, { jacket: "#8aa1b1" });
    bas = "Lätt jacka eller tjockare tröja och långbyxor.";
  } else if (te < 21) {
    o.long = false;
    bas = "T-shirt och långbyxor. Ta med en tunn tröja.";
  } else if (te < 27) {
    Object.assign(o, { long: false, shorts: true });
    bas = "T-shirt och shorts.";
  } else {
    Object.assign(o, { long: false, shorts: true, hat: "sun" });
    bas = "T-shirt, shorts och solhatt. Drick gott om vatten.";
  }
  const extra = [];
  if (ned && ned.aktiv) {
    if (ned.typ === "snow") {
      o.precip = "snow";
      o.boots = true;
      if (!o.hat && te < 3) o.hat = "beanie";
      extra.push("Det snöar: välj vattentäta skor.");
    } else {
      o.precip = "rain";
      o.jacket = "#f1c40f";
      extra.push(ned.typ === "sleet" ? "Det faller blötsnö: välj regnjacka och vattentäta skor." : "Det regnar: ta regnjacka.");
      if (ned.typ === "sleet") o.boots = true;
      if (v == null || v < 8) { o.umbrella = true; extra.push("Paraply funkar."); }
      else { extra.push("För blåsigt för paraply."); }
      if (ned.mm != null && ned.mm >= 4) { o.boots = true; extra.push("Kraftigt regn: regnbyxor och gummistövlar."); }
    }
  }
  if (v != null && v >= 14) extra.push("Mycket kraftig vind: håll dig inomhus om du kan.");
  else if (v != null && v >= 10) extra.push("Blåsigt: välj ett vindtätt ytterplagg.");
  o.text = (bas + " " + extra.join(" ")).trim();
  return o;
}

function figure(o) {
  const skin = "#f1c9a5";
  const sleeve = o.jacket || o.top;
  let s = '<svg viewBox="-10 -30 250 330" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Figur med lämpliga kläder">';
  // nederbörd i bakgrunden
  for (let i = 0; i < 18; i++) {
    const x = (i * 37) % 230 - 5, y = ((i * 53) % 260) - 20;
    if (o.precip === "rain") {
      s += '<line x1="' + x + '" y1="' + y + '" x2="' + (x - 5) + '" y2="' + (y + 12) + '" stroke="#4a90d9" stroke-width="2" stroke-linecap="round" opacity=".7"/>';
    } else if (o.precip === "snow") {
      s += '<circle cx="' + x + '" cy="' + y + '" r="2.8" fill="#8fb2d6"/>';
    }
  }
  // ben
  if (o.shorts) {
    s += '<rect x="80" y="165" width="18" height="97" rx="6" fill="' + skin + '"/>';
    s += '<rect x="102" y="165" width="18" height="97" rx="6" fill="' + skin + '"/>';
    s += '<rect x="78" y="165" width="22" height="42" rx="6" fill="' + o.pants + '"/>';
    s += '<rect x="100" y="165" width="22" height="42" rx="6" fill="' + o.pants + '"/>';
  } else {
    s += '<rect x="79" y="165" width="20" height="97" rx="7" fill="' + o.pants + '"/>';
    s += '<rect x="101" y="165" width="20" height="97" rx="7" fill="' + o.pants + '"/>';
  }
  const shoe = o.boots ? "#5a3b2a" : "#333";
  s += '<ellipse cx="89" cy="267" rx="16" ry="8" fill="' + shoe + '"/>';
  s += '<ellipse cx="111" cy="267" rx="16" ry="8" fill="' + shoe + '"/>';
  // armar
  if (o.long || o.jacket) {
    s += '<rect x="56" y="92" width="17" height="78" rx="8" fill="' + sleeve + '"/>';
    s += '<rect x="127" y="92" width="17" height="78" rx="8" fill="' + sleeve + '"/>';
  } else {
    s += '<rect x="58" y="116" width="13" height="56" rx="6" fill="' + skin + '"/>';
    s += '<rect x="129" y="116" width="13" height="56" rx="6" fill="' + skin + '"/>';
    s += '<rect x="56" y="92" width="17" height="32" rx="8" fill="' + o.top + '"/>';
    s += '<rect x="127" y="92" width="17" height="32" rx="8" fill="' + o.top + '"/>';
  }
  const hand = o.gloves ? "#c0392b" : skin;
  s += '<circle cx="64" cy="176" r="8" fill="' + hand + '"/>';
  s += '<circle cx="136" cy="176" r="8" fill="' + hand + '"/>';
  // överkropp
  s += '<rect x="74" y="88" width="52" height="86" rx="12" fill="' + o.top + '"/>';
  if (o.jacket) {
    s += '<rect x="70" y="86" width="60" height="94" rx="14" fill="' + o.jacket + '"/>';
    s += '<line x1="100" y1="92" x2="100" y2="178" stroke="#0004" stroke-width="2"/>';
  }
  // huvud
  s += '<rect x="93" y="72" width="14" height="18" fill="' + skin + '"/>';
  s += '<circle cx="100" cy="52" r="22" fill="' + skin + '"/>';
  s += '<circle cx="92" cy="50" r="2.2" fill="#222"/><circle cx="108" cy="50" r="2.2" fill="#222"/>';
  s += '<path d="M92 60 Q100 67 108 60" stroke="#222" stroke-width="2" fill="none" stroke-linecap="round"/>';
  if (o.scarf) {
    s += '<rect x="82" y="76" width="36" height="13" rx="6" fill="#c0392b"/>';
    s += '<rect x="108" y="84" width="10" height="32" rx="4" fill="#c0392b"/>';
  }
  if (o.hat === "beanie") {
    s += '<path d="M77 46 Q100 6 123 46 Z" fill="#2c3e50"/><circle cx="100" cy="14" r="6" fill="#c0392b"/>';
  } else if (o.hat === "sun") {
    s += '<ellipse cx="100" cy="38" rx="38" ry="7" fill="#e8c872"/>';
    s += '<path d="M81 38 Q100 8 119 38 Z" fill="#e8c872"/>';
  }
  // paraply
  if (o.umbrella) {
    s += '<line x1="140" y1="18" x2="140" y2="176" stroke="#444" stroke-width="3" stroke-linecap="round"/>';
    s += '<path d="M50 20 Q140 -55 230 20 Z" fill="#2e86de"/>';
    s += '<path d="M50 20 Q73 32 95 20 Q117 32 140 20 Q163 32 185 20 Q207 32 230 20" fill="#2e86de"/>';
  }
  return s + "</svg>";
}

const fmt = x => x.toFixed(1).replace(".", ",");
const el = id => document.getElementById(id);
const avst = d => d < 1 ? "mindre än 1 km" : d.toFixed(0) + " km";

function rad(text) {
  const d = document.createElement("div");
  d.textContent = text;
  el("detalj").appendChild(d);
}

function visa(lat, lon) {
  const nt = narmast(lat, lon, s => s.t != null, Infinity);
  const detalj = el("detalj");
  while (detalj.firstChild) detalj.removeChild(detalj.firstChild);
  if (!nt) { el("effekt").textContent = "Ingen data"; return; }
  const t = nt.s.t;
  const nw = narmast(lat, lon, s => s.w != null, MAXKM.w);
  const np = narmast(lat, lon, s => s.p != null || s.pt != null, MAXKM.p);
  const v = nw ? nw.s.w : null;
  const te = kyla(t, v);
  const ned = np ? nederbord(np.s, t) : null;
  const o = outfit(te, ned, v);

  const kanns = Math.abs(te - t) >= 0.05;
  el("lbl").textContent = kanns ? "Känns som" : "Temperatur";
  el("effekt").textContent = fmt(te) + " °C";
  el("fig").innerHTML = figure(o);
  el("text").textContent = o.text;

  rad("Uppmätt temperatur: " + fmt(t) + " °C (" + nt.s.n + ", " + nt.s.k + ", " + avst(nt.d) + ")");
  if (nw) rad("Vind: " + fmt(v) + " m/s (" + nw.s.n + ", " + nw.s.k + ", " + avst(nw.d) + ")");
  else rad("Vind: ingen mätstation inom " + MAXKM.w + " km, räknar utan vind.");
  if (np) {
    const mm = np.s.p != null ? ", " + fmt(np.s.p) + " mm/h" : "";
    const namn = { rain: "Regn", snow: "Snö", sleet: "Blötsnö" };
    rad("Nederbörd: " + (ned.aktiv ? (namn[ned.typ] || "Regn") + mm : "ingen") +
        " (" + np.s.n + ", " + np.s.k + ", " + avst(np.d) + ")");
  } else {
    rad("Nederbörd: ingen mätstation inom " + MAXKM.p + " km.");
  }
}

const sel = el("sel");
const msg = el("msg");
const sorterad = D.slice().sort((a, b) => a.n.localeCompare(b.n, "sv"));
const forst = document.createElement("option");
forst.value = "";
forst.textContent = "Välj station manuellt…";
sel.appendChild(forst);
sorterad.forEach((s, i) => {
  const op = document.createElement("option");
  op.value = String(i);
  op.textContent = s.n + " (" + s.k + ")";
  sel.appendChild(op);
});
sel.addEventListener("change", () => {
  if (sel.value !== "") { const s = sorterad[Number(sel.value)]; visa(s.la, s.lo); msg.textContent = ""; }
});

function hitta() {
  if (!navigator.geolocation) { msg.textContent = "Platsstöd saknas. Välj station i listan."; return; }
  msg.textContent = "Hämtar din position…";
  navigator.geolocation.getCurrentPosition(p => {
    msg.textContent = "";
    visa(p.coords.latitude, p.coords.longitude);
  }, () => { msg.textContent = "Ingen platsåtkomst. Välj station i listan."; },
  { timeout: 10000, maximumAge: 600000 });
}
el("loc").addEventListener("click", hitta);
hitta();
</script>
</body>
</html>
"""


def _get(url):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()


def _tal(x, lo, hi):
    """Returnerar x som float om det ligger inom [lo, hi], annars None."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if lo <= v <= hi else None


def _dig(d, *vag):
    for v in vag:
        if isinstance(d, dict):
            d = d.get(v)
        else:
            return None
    return d


def smhi_nyckel(titel, summary, reserv):
    """Slår upp parameternummer via SMHI:s parameterlista, med reservvärde."""
    try:
        for p in _get(f"{SMHI}.json")["resource"]:
            if str(p.get("title", "")).lower().startswith(titel) and summary in str(p.get("summary", "")).lower():
                return str(p["key"])
    except Exception as e:
        print("SMHI: parameterlistan kunde inte läsas:", e)
    return reserv


def smhi_param(nyckel, lo, hi):
    stationer = {str(s["key"]): s for s in _get(f"{SMHI}/parameter/{nyckel}.json")["station"]}
    data = _get(f"{SMHI}/parameter/{nyckel}/station-set/all/period/latest-hour/data.json")["station"]
    ut = {}
    for s in data:
        info = stationer.get(str(s.get("key")))
        if not info or not s.get("value"):
            continue
        v = _tal(s["value"][-1].get("value"), lo, hi)
        if v is None:
            continue
        namn = s.get("name") or info.get("name") or "Okänd"
        ut[str(s["key"])] = (namn, info["latitude"], info["longitude"], v)
    return ut


def hamta_smhi():
    spec = {
        "t": ("1", -60, 50),
        "w": (smhi_nyckel("vindhastighet", "medelvärde 10 min", "4"), 0, 80),
        "p": (smhi_nyckel("nederbördsmängd", "summa 1 timme", "7"), 0, 200),
    }
    stationer = {}
    for falt, (nyckel, lo, hi) in spec.items():
        try:
            res = smhi_param(nyckel, lo, hi)
        except Exception as e:
            print(f"SMHI {falt} (parameter {nyckel}) misslyckades:", e)
            continue
        print(f"SMHI {falt}: parameter {nyckel}, {len(res)} stationer")
        for k, (namn, lat, lon, v) in res.items():
            st = stationer.setdefault(
                k,
                {"n": namn, "la": round(lat, 4), "lo": round(lon, 4),
                 "t": None, "w": None, "p": None, "pt": None, "k": "SMHI"},
            )
            st[falt] = v
    return list(stationer.values())


def _trv_fraga(includes):
    inc = "".join(f"<INCLUDE>{i}</INCLUDE>" for i in includes)
    xml = (
        "<REQUEST>"
        f"<LOGIN authenticationkey={quoteattr(TRV_KEY)} />"
        '<QUERY objecttype="WeatherMeasurepoint" schemaversion="2.1">'
        f"<FILTER/>{inc}</QUERY></REQUEST>"
    )
    r = requests.post(
        TRV_URL, data=xml.encode("utf-8"), headers={"Content-Type": "text/xml"}, timeout=60
    )
    r.raise_for_status()
    res = r.json()["RESPONSE"]["RESULT"][0]
    if "ERROR" in res:
        raise RuntimeError("Trafikverket svarade med fel för de begärda fälten")
    return res.get("WeatherMeasurepoint", [])


def hamta_trafikverket():
    if not TRV_KEY:
        print("Ingen TRAFIKVERKET_KEY satt, hoppar över Trafikverket.")
        return []
    bas = ["Name", "Geometry.WGS84", "Observation.Air.Temperature.Value"]
    utokat = bas + [
        "Observation.Wind.Speed.Value",
        "Observation.Wind.Height",
        "Observation.Weather.Precipitation",
        "Observation.Aggregated30minutes.Precipitation.TotalWaterEquivalent.Value",
    ]
    try:
        punkter = _trv_fraga(utokat)
    except Exception as e:
        print("Trafikverket: utökad fråga misslyckades, försöker med bara temperatur:", e)
        punkter = _trv_fraga(bas)

    typer = {"no": "none", "rain": "rain", "freezing_rain": "rain", "snow": "snow", "sleet": "sleet"}
    ut = []
    for p in punkter:
        try:
            lon, lat = p["Geometry"]["WGS84"].replace("POINT (", "").rstrip(")").split()
            lat, lon = float(lat), float(lon)
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
        obs = p.get("Observation") or {}
        if isinstance(obs, list):
            obs = obs[0] if obs else {}
        t = _tal(_dig(obs, "Air", "Temperature", "Value"), -60, 50)

        vind = obs.get("Wind")
        if isinstance(vind, dict):
            vind = [vind]
        w = None
        if isinstance(vind, list) and vind:
            val = next((x for x in vind if _dig(x, "Height") == 10), vind[0])
            w = _tal(_dig(val, "Speed", "Value"), 0, 80)

        typ_ra = _dig(obs, "Weather", "Precipitation")
        pt = typer.get(typ_ra) if isinstance(typ_ra, str) else None
        mm30 = _tal(
            _dig(obs, "Aggregated30minutes", "Precipitation", "TotalWaterEquivalent", "Value"), 0, 100
        )
        if mm30 is not None:
            nederb = round(mm30 * 2, 2)  # mm per 30 min -> mm per timme
        elif pt == "none":
            nederb = 0.0
        else:
            nederb = None

        if t is None and w is None and nederb is None and pt is None:
            continue
        ut.append(
            {"n": p.get("Name", "Okänd"), "la": round(lat, 4), "lo": round(lon, 4),
             "t": t, "w": w, "p": nederb, "pt": pt, "k": "Trafikverket"}
        )
    return ut


def bygg(filnamn="klader.html"):
    data = []
    for hamta in (hamta_smhi, hamta_trafikverket):
        try:
            data += hamta()
        except Exception as e:
            print(f"{hamta.__name__} misslyckades, fortsätter med övrigt:", e)
    if not data:
        raise SystemExit("Ingen data kunde hämtas, sidan uppdateras inte.")
    uppdaterad = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = MALL.replace("__DATA__", js).replace("__UPPDATERAD__", uppdaterad)
    with open(filnamn, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Sparade {filnamn} med {len(data)} stationer.")


if __name__ == "__main__":
    bygg()
