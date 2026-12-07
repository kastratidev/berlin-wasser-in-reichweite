"""Tests für Auswertung, Ausgaben und Einreichungstexte.

Aufruf: python -I -m pytest -q tests
Die Tests brauchen keine Rohdaten und kein Netz: Sie prüfen die reinen
Funktionen mit kleinen Beispielen und die erzeugten Dateien in site/data.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import analyse  # noqa: E402
import config  # noqa: E402
import geo  # noqa: E402

SITE = ROOT / "site"
DATA = SITE / "data"
EIN = ROOT / "einreichung"


@pytest.fixture(scope="module")
def d() -> dict:
    raw = (DATA / "daten.js").read_text(encoding="utf-8")
    assert raw.startswith("window.BH_DATA = ")
    return json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))


def lies_csv(name: str) -> list[dict]:
    with open(DATA / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ------------------------------------------------------------ Geometrie

@pytest.mark.parametrize("lat,lon", [(52.5163, 13.3777), (52.3400, 13.0900), (52.6700, 13.7600), (48.2082, 16.3738)])
def test_utm_hin_und_zurueck(lat, lon):
    x, y = geo.wgs84_to_utm33(lat, lon)
    lat2, lon2 = geo.utm33_to_wgs84(x, y)
    assert abs(lat - lat2) < 1e-7 and abs(lon - lon2) < 1e-7


def _krueger(lat: float, lon: float) -> tuple[float, float]:
    """Unabhängige Referenz: Krüger-Reihe (4. Ordnung in n), GRS80, UTM-Zone 33."""
    import math
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - 2 / 3 * n ** 2 + 5 / 16 * n ** 3 + 41 / 180 * n ** 4,
          13 / 48 * n ** 2 - 3 / 5 * n ** 3 + 557 / 1440 * n ** 4,
          61 / 240 * n ** 3 - 103 / 140 * n ** 4,
          49561 / 161280 * n ** 4]
    phi, dl = math.radians(lat), math.radians(lon - 15)
    c = 2 * math.sqrt(n) / (1 + n)
    t = math.sinh(math.atanh(math.sin(phi)) - c * math.atanh(c * math.sin(phi)))
    xi, eta = math.atan(t / math.cos(dl)), math.atanh(math.sin(dl) / math.sqrt(1 + t * t))
    e = eta + sum(al[j] * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j in range(4))
    nn = xi + sum(al[j] * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j in range(4))
    return 500000 + k0 * A * e, k0 * A * nn


@pytest.mark.parametrize("lat,lon", [(52.516275, 13.377704), (52.4, 13.1), (52.65, 13.7)])
def test_utm_gegen_unabhaengige_formel(lat, lon):
    x, y = geo.wgs84_to_utm33(lat, lon)
    xr, yr = _krueger(lat, lon)
    assert abs(x - xr) < 0.05 and abs(y - yr) < 0.05


def test_suchraeume_liegen_in_berlin(d):
    for v in d["vorschlaege"]:
        assert 52.33 < v["lat"] < 52.68 and 13.08 < v["lon"] < 13.77
        lat, lon = geo.utm33_to_wgs84(v["x"], v["y"])
        assert abs(lat - v["lat"]) < 1e-5 and abs(lon - v["lon"]) < 1e-5


def test_svg_pfad_quadrat_mit_loch():
    from shapely.geometry import Polygon
    f = geo.Frame(0, 1000, 10)
    p = Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)], [[(400, 400), (600, 400), (600, 600), (400, 600)]])
    s = geo.svg_path(p, f)
    assert s.count("M") == 2 and s.count("z") == 2


# ------------------------------------------------------------ Öffnungszeiten

@pytest.mark.parametrize("text,erwartet", [
    ("Mo-Fr 10-18 Uhr", {"Mo", "Di", "Mi", "Do", "Fr"}),
    ("Mo, Mi, Fr 9-12 Uhr", {"Mo", "Mi", "Fr"}),
    ("Mo-So 8-20 Uhr", {"Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"}),
    ("Di-Do 10-16 Uhr, Sa 10-14 Uhr", {"Di", "Mi", "Do", "Sa"}),
    ("nach Vereinbarung", set()),
    (None, set()),
])
def test_oeffnungstage(text, erwartet):
    assert geo.oeffnungstage(text) == erwartet


def test_oeffnungstage_ignoriert_klammern():
    assert "So" not in geo.oeffnungstage("Mo-Fr 10-18 Uhr (So geschlossen)")


# ------------------------------------------------------------ Gierige Standortwahl

def test_greedy_gewinne_fallen_und_summe_stimmt():
    rng = np.random.default_rng(7)
    demand = rng.uniform(0, 5000, size=(400, 2))
    w = rng.integers(1, 50, size=400)
    cand = rng.uniform(0, 5000, size=(120, 2))
    picks = analyse.greedy_sites(cand, demand, w, 500, 10)
    gains = [p["gain"] for p in picks]
    assert gains == sorted(gains, reverse=True)
    gedeckt = set()
    for p in picks:
        neu = set(int(i) for i in p["newly"])
        assert not (neu & gedeckt), "ein Nachfragepunkt darf nur einmal zählen"
        gedeckt |= neu
        assert p["gain"] == int(w[list(neu)].sum()) if neu else p["gain"] == 0
    # Gesamtsumme = Gewicht aller Punkte, die irgendein gewählter Standort in 500 m erreicht
    gewaehlt = cand[[p["cand"] for p in picks]]
    dist = np.sqrt(((demand[:, None, :] - gewaehlt[None, :, :]) ** 2).sum(-1)).min(1)
    assert sum(gains) == int(w[dist <= 500].sum())


def test_greedy_kandidaten_ohne_bedarf():
    """Kandidaten ohne Nachfrage im Radius (auch am Ende der Liste) dürfen die Auswahl nicht stören."""
    demand = np.array([[0, 0], [10, 0]], float)
    w = np.array([3, 4])
    for cand in (np.array([[0, 0], [5000, 5000]], float), np.array([[5000, 5000], [0, 0]], float),
                 np.array([[9000, 0], [0, 0], [5000, 5000]], float)):
        picks = analyse.greedy_sites(cand, demand, w, 500, 3)
        assert len(picks) == 1 and picks[0]["gain"] == 7
        assert np.allclose(cand[picks[0]["cand"]], [0, 0])
    assert analyse.greedy_sites(np.array([[5000, 5000]], float), demand, w, 500, 2) == []


def test_greedy_erster_ist_optimal():
    demand = np.array([[0, 0], [10, 0], [2000, 0]], float)
    w = np.array([5, 5, 7])
    cand = np.array([[5, 0], [2000, 0]], float)
    picks = analyse.greedy_sites(cand, demand, w, 500, 2)
    assert picks[0]["cand"] == 0 and picks[0]["gain"] == 10 and picks[1]["gain"] == 7


def test_naechste_distanz():
    d = analyse.nearest_distance(np.array([[0, 0], [300, 400]], float), np.array([[0, 0]], float))
    assert np.allclose(d, [0, 500])


# ------------------------------------------------------------ Plausibilität der Ergebnisse

def test_summen_plausibel(d):
    s = d["summen"]
    assert 3_700_000 < s["einwohner"] < 4_100_000
    assert 0.15 < s["ab65"] / s["einwohner"] < 0.25
    assert 0.04 < s["unter6"] / s["einwohner"] < 0.07
    assert s["anteil_einwohner_mit_hitzebewertung"] >= 0.95
    assert s["ab65_hitze_ohne_brunnen"] <= s["ab65_hitze"] <= s["ab65"]
    assert s["ab65_hitze_ohne_beides"] <= min(s["ab65_hitze_ohne_brunnen"], s["ab65_hitze_ohne_kuehlraum"])
    assert s["ab65_hitze_ohne_brunnen_wenn_alle_in_betrieb"] <= s["ab65_hitze_ohne_brunnen"]
    assert s["empfindlich_hitze_ohne_brunnen"] == s["ab65_hitze_ohne_brunnen"] + s["unter6_hitze_ohne_brunnen"]
    assert s["brunnen_in_betrieb"] <= s["brunnen_gesamt"]
    assert s["kuehlraeume_sonntag"] <= s["kuehlraeume_wochenende"] <= s["kuehlraeume"]


def test_sensitivitaet_monoton(d):
    werte = [r["ab65_ohne"] for r in sorted(d["sensitivitaet"], key=lambda r: r["radius_m"])]
    assert werte == sorted(werte, reverse=True)
    mitte = [r for r in d["sensitivitaet"] if r["radius_m"] == config.RADIUS_BRUNNEN_M][0]
    assert mitte["ab65_ohne"] == d["summen"]["ab65_hitze_ohne_brunnen"]


def test_planungsraeume_vollstaendig(d):
    p = d["planungsraeume"]
    s = d["summen"]
    assert len(p) == 542 and len({r["id"] for r in p}) == 542
    assert sum(r["einwohner"] for r in p) == s["einwohner"], "jeder Block muss genau einem Planungsraum zugeordnet sein"
    assert sum(r["luecke65"] for r in p) == s["ab65_hitze_ohne_brunnen"]
    assert sum(r["brunnen"] for r in p) == s["brunnen_in_betrieb"]
    assert sum(r["kuehlraeume"] for r in p) == s["kuehlraeume"]


def test_bezirke_summen(d):
    b = d["bezirke"]
    assert len(b) == 12
    assert sum(x["luecke65"] for x in b) == d["summen"]["ab65_hitze_ohne_brunnen"]
    for x in b:
        assert 0 <= x["anteil_mit_brunnen"] <= 1


def test_vorschlaege_kumuliert(d):
    v = d["vorschlaege"]
    assert len(v) == config.NEUE_BRUNNEN
    kum = 0
    for i, x in enumerate(v, start=1):
        kum += x["neu_erreicht"]
        assert x["rang"] == i and x["kumuliert"] == kum
        assert x["neu_ab65"] + x["neu_unter6"] == x["neu_erreicht"]
        assert x["abstand_heute_m"] > 0
        # Umkreis zählt alle Hitzeempfindlichen in 500 m (gleiche Basis wie der Brunnen-Median), also mindestens die neu Erreichten
        assert x["umkreis_empfindlich"] >= x["neu_erreicht"]
    assert v[-1]["kumuliert"] <= d["summen"]["empfindlich_hitze_ohne_brunnen"]


# ------------------------------------------------------------ Ausgabedateien stimmen überein

def test_csv_gleich_daten_js(d):
    p = {r["id"]: r for r in lies_csv("planungsraeume.csv")}
    assert len(p) == 542
    for r in d["planungsraeume"]:
        c = p[r["id"]]
        assert int(c["luecke65"]) == r["luecke65"] and int(c["einwohner"]) == r["einwohner"]
    v = lies_csv("standortvorschlaege.csv")
    assert [int(x["neu_erreicht"]) for x in v] == [x["neu_erreicht"] for x in d["vorschlaege"]]
    b = lies_csv("bezirke.csv")
    assert sum(int(x["luecke65"]) for x in b) == d["summen"]["ab65_hitze_ohne_brunnen"]


def test_geojson_gueltig(d):
    g = json.loads((DATA / "standortvorschlaege.geojson").read_text(encoding="utf-8"))
    assert g["type"] == "FeatureCollection" and len(g["features"]) == len(d["vorschlaege"])
    for f, v in zip(g["features"], d["vorschlaege"]):
        lon, lat = f["geometry"]["coordinates"]
        assert abs(lon - v["lon"]) < 1e-6 and abs(lat - v["lat"]) < 1e-6


def test_karte_vollstaendig(d):
    k = d["karte"]
    assert len(k["plr"]) == 542 and len(k["bezirke"]) == 12
    assert len(k["brunnen"]) == d["summen"]["brunnen_gesamt"]
    assert len(k["kuehlraeume"]) == d["summen"]["kuehlraeume"]
    for m in k["brunnen"] + k["kuehlraeume"]:
        assert 0 <= m["sx"] <= k["breite"] and 0 <= m["sy"] <= k["hoehe"]


def test_quellen_mit_lizenz(d):
    assert len(d["quellen"]) == len(config.LAYERS)
    for q in d["quellen"]:
        assert q.get("lizenz") or q.get("license")


# ------------------------------------------------------------ Webseite

def test_html_verweise_und_barrierefreiheit():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert '<html lang="de">' in html
    for ref in re.findall(r'(?:src|href)="([^"#]+)"', html):
        if ref.startswith(("http://", "https://")):
            continue
        assert (SITE / ref).exists(), f"fehlende Datei: {ref}"
    scripts = re.findall(r'<script[^>]*src="([^"]+)"', html)
    assert scripts and all(not s.startswith("http") for s in scripts), "keine externen Skripte"
    assert "<link" not in html.replace('<link rel="stylesheet" href="style.css">', ""), "keine externen Stylesheets"
    for img in re.findall(r"<img[^>]*>", html):
        assert "alt=" in img
    assert 'class="skip"' in html


def test_keine_tracker():
    for f in ("index.html", "app.js"):
        t = (SITE / f).read_text(encoding="utf-8")
        for verboten in ("google-analytics", "googletagmanager", "fetch(\"http", "XMLHttpRequest", "cookie"):
            assert verboten not in t


# ------------------------------------------------------------ Einreichungstexte

def test_kurzbeschreibung_laenge():
    t = (EIN / "kurzbeschreibung.txt").read_text(encoding="utf-8").strip()
    assert 300 < len(t) <= 1500


def test_texte_zahlen_aktuell(d):
    t = (EIN / "kurzbeschreibung.txt").read_text(encoding="utf-8")
    zahl = f"{d['summen']['ab65_hitze_ohne_brunnen']:,}".replace(",", ".")
    assert zahl in t, "Kurzbeschreibung passt nicht zu daten.js: texte.py erneut ausführen"


def test_keine_langen_striche():
    dateien = [SITE / "index.html", SITE / "app.js", SITE / "style.css", ROOT / "README.md"]
    dateien += list(EIN.glob("*.txt")) + list(EIN.glob("*.md"))
    for f in dateien:
        if f.exists():
            t = f.read_text(encoding="utf-8")
            assert "—" not in t and "–" not in t, f"Gedankenstrich in {f.name}"
