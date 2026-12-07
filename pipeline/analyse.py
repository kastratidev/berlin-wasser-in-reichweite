"""Analyse "Wasser in Reichweite?": Hitze, Alter, Trinkbrunnen und Kuehle Raeume in Berlin.

Aufruf:  python -I pipeline/analyse.py
Liest die Rohdaten aus RAW_DIR (siehe fetch.py) und schreibt:
  site/data/daten.js                 alle Werte + Kartengeometrie fuer die Webseite
  site/data/planungsraeume.csv       Kennzahlen je Planungsraum (542 Zeilen)
  site/data/bezirke.csv              Kennzahlen je Bezirk
  site/data/standortvorschlaege.csv  25 Suchraeume fuer neue Trinkbrunnen
  site/data/standortvorschlaege.geojson  dieselben Punkte in WGS84

Methode in Kurzform (Details: README.md, Abschnitt Methodik):
  1. Jeder bewohnte Block (ISU5, Einwohnerdichte 2025) wird durch einen Punkt
     innerhalb des Blocks vertreten (shapely representative_point).
  2. Hitzebelastung = bioklimatische Gesamtbewertung 2022 "ungünstig" oder
     "sehr ungünstig" (Verknüpfung ueber den Blockschluessel).
  3. Luftlinie zum naechsten Trinkbrunnen in Betrieb und zum naechsten
     Kuehlen Raum (KD-Baum, Meter in EPSG:25833).
  4. Aggregation auf Planungsraeume (LOR 2021) und Bezirke.
  5. Standortvorschlag: gieriges Verfahren (Maximum Coverage), das 25 Punkte
     waehlt, die moeglichst viele hitzeempfindliche Menschen in hitzebelasteten
     Bloecken neu in 500 m Reichweite bringen.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.geometry import Point, shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import geo  # noqa: E402


# ---------------------------------------------------------------- Laden

def load(name: str) -> list[dict]:
    path = config.RAW_DIR / name
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["features"]


def _num(v) -> int:
    return int(v) if v is not None else 0


def build_blocks(ew_features: list[dict], heat_features: list[dict]) -> dict:
    heat = {f["properties"]["schl5"]: f["properties"]["phk_gesamt"] for f in heat_features}
    keys, xs, ys, ew, a65, a80, u6, cls, typ = [], [], [], [], [], [], [], [], []
    unterdrueckt = 0
    for f in ew_features:
        p = f["properties"]
        e = _num(p.get("ew2025"))
        if e <= 0:
            continue
        if p.get("alter_65_u70") is None:
            unterdrueckt += 1
        pt = shape(f["geometry"]).representative_point()
        keys.append(p["schluessel"])
        xs.append(pt.x)
        ys.append(pt.y)
        ew.append(e)
        a65.append(sum(_num(p.get(k)) for k in config.AGE_65_FIELDS))
        a80.append(sum(_num(p.get(k)) for k in config.AGE_80_FIELDS))
        u6.append(sum(_num(p.get(k)) for k in config.AGE_U6_FIELDS))
        cls.append(heat.get(p["schluessel"], "ohne Bewertung"))
        typ.append(p.get("typklar") or "")
    cls_arr = np.array(cls, dtype=object)
    return {
        "key": np.array(keys, dtype=object),
        "xy": np.column_stack([xs, ys]),
        "ew": np.array(ew, dtype=np.int64),
        "a65": np.array(a65, dtype=np.int64),
        "a80": np.array(a80, dtype=np.int64),
        "u6": np.array(u6, dtype=np.int64),
        "cls": cls_arr,
        "hot": np.isin(cls_arr, config.HEAT_CLASSES),
        "typ": np.array(typ, dtype=object),
        "unterdrueckt_alter": unterdrueckt,
    }


def fountains(features: list[dict]) -> dict:
    xy = np.array([f["geometry"]["coordinates"][:2] for f in features], dtype=float)
    in_betrieb = np.array([not f["properties"].get("einschraenkungen") for f in features])
    return {"xy": xy, "in_betrieb": in_betrieb, "props": [f["properties"] for f in features]}


def cool_rooms(features: list[dict]) -> dict:
    xy = np.array([f["geometry"]["coordinates"][:2] for f in features], dtype=float)
    props = [f["properties"] for f in features]
    tage = [geo.oeffnungstage(p.get("oeffnungszeiten")) for p in props]
    return {"xy": xy, "props": props, "tage": tage}


def nearest_distance(points: np.ndarray, targets: np.ndarray) -> np.ndarray:
    if len(targets) == 0:
        return np.full(len(points), np.inf)
    d, _ = cKDTree(targets).query(points)
    return d


def assign_plr(points_xy: np.ndarray, plr_geoms: list) -> np.ndarray:
    tree = STRtree(plr_geoms)
    pts = [Point(x, y) for x, y in points_xy]
    inp, idx = tree.query(pts, predicate="within")
    out = np.full(len(pts), -1, dtype=np.int64)
    out[inp] = idx
    missing = np.where(out < 0)[0]
    if len(missing):  # Punkte exakt auf einer Grenze: naechster Planungsraum
        for i in missing:
            j = tree.nearest(pts[i])
            out[i] = int(j)
    return out


# ---------------------------------------------------------------- Standortvorschlag

def greedy_sites(cand_xy: np.ndarray, demand_xy: np.ndarray, demand_w: np.ndarray,
                 radius: float, k: int) -> list[dict]:
    """Gieriges Maximum-Coverage: waehlt k Kandidaten mit maximalem Zugewinn."""
    if len(demand_xy) == 0 or len(cand_xy) == 0:
        return []
    tree = cKDTree(demand_xy)
    lists = tree.query_ball_point(cand_xy, r=radius)
    lengths = np.array([len(lst) for lst in lists])
    flat = np.fromiter((i for lst in lists for i in lst), dtype=np.int64, count=int(lengths.sum()))
    # Zu welchem Kandidaten gehoert jeder Eintrag in flat? (robust auch fuer Kandidaten ohne Bedarf im Radius)
    owner = np.repeat(np.arange(len(cand_xy)), lengths)
    covered = np.zeros(len(demand_xy), dtype=bool)
    picks = []
    for rank in range(1, k + 1):
        if not len(flat):
            break
        w = np.where(covered[flat], 0, demand_w[flat]).astype(np.float64)
        gains = np.rint(np.bincount(owner, weights=w, minlength=len(cand_xy))).astype(np.int64)
        best = int(np.argmax(gains))
        if gains[best] <= 0:
            break
        idx = np.array(lists[best], dtype=np.int64)
        newly = idx[~covered[idx]]
        covered[newly] = True
        picks.append({"rank": rank, "cand": best, "gain": int(gains[best]), "newly": newly})
    return picks


# ---------------------------------------------------------------- Hauptanalyse

def analyse() -> dict:
    ew_f = load("ua_einwohnerdichte_2025.geojson")
    heat_f = load("bj_ua_phk_biokl_siedl_2022.geojson")
    tb_f = load("trinkwasserbrunnen.geojson")
    kr_f = load("kuehle_raeume.geojson")
    plr_f = load("a_lor_plr_2021.geojson")

    B = build_blocks(ew_f, heat_f)
    TB = fountains(tb_f)
    KR = cool_rooms(kr_f)
    plr_geoms = [shape(f["geometry"]) for f in plr_f]
    plr_props = [f["properties"] for f in plr_f]

    B["plr"] = assign_plr(B["xy"], plr_geoms)
    B["d_tb"] = nearest_distance(B["xy"], TB["xy"][TB["in_betrieb"]])
    B["d_tb_alle"] = nearest_distance(B["xy"], TB["xy"])
    B["d_kr"] = nearest_distance(B["xy"], KR["xy"])
    vuln = B["a65"] + B["u6"]
    hot = B["hot"]
    gap_tb = hot & (B["d_tb"] > config.RADIUS_BRUNNEN_M)
    gap_kr = hot & (B["d_kr"] > config.RADIUS_KUEHL_M)

    def s(arr, mask=None):
        return int(arr.sum() if mask is None else arr[mask].sum())

    totals = {
        "einwohner": s(B["ew"]),
        "ab65": s(B["a65"]),
        "ab80": s(B["a80"]),
        "unter6": s(B["u6"]),
        "bloecke_bewohnt": int(len(B["ew"])),
        "bloecke_alter_unterdrueckt": int(B["unterdrueckt_alter"]),
        "einwohner_mit_hitzebewertung": s(B["ew"], B["cls"] != "ohne Bewertung"),
        "einwohner_hitze": s(B["ew"], hot),
        "ab65_hitze": s(B["a65"], hot),
        "ab80_hitze": s(B["a80"], hot),
        "unter6_hitze": s(B["u6"], hot),
        "ab65_hitze_ohne_brunnen": s(B["a65"], gap_tb),
        "ab80_hitze_ohne_brunnen": s(B["a80"], gap_tb),
        "unter6_hitze_ohne_brunnen": s(B["u6"], gap_tb),
        "empfindlich_hitze": s(vuln, hot),
        "empfindlich_hitze_ohne_brunnen": s(vuln, gap_tb),
        "ab65_hitze_ohne_kuehlraum": s(B["a65"], gap_kr),
        "ab65_hitze_ohne_beides": s(B["a65"], gap_tb & gap_kr),
        "ab65_hitze_ohne_brunnen_wenn_alle_in_betrieb": s(
            B["a65"], hot & (B["d_tb_alle"] > config.RADIUS_BRUNNEN_M)),
        "brunnen_gesamt": int(len(TB["xy"])),
        "brunnen_in_betrieb": int(TB["in_betrieb"].sum()),
        "kuehlraeume": int(len(KR["xy"])),
        "kuehlraeume_rollstuhlgerecht": sum(
            1 for p in KR["props"] if p.get("rollstuhlgerechter_zugang") == "rollstuhlgerecht"),
        "kuehlraeume_wochenende": sum(1 for t in KR["tage"] if t & {"Sa", "So"}),
        "kuehlraeume_sonntag": sum(1 for t in KR["tage"] if "So" in t),
        "kuehlraeume_tage_unklar": sum(1 for t in KR["tage"] if not t),
    }
    totals["anteil_ab65_hitze_ohne_brunnen"] = totals["ab65_hitze_ohne_brunnen"] / max(totals["ab65_hitze"], 1)
    totals["anteil_ab65_hitze_ohne_kuehlraum"] = totals["ab65_hitze_ohne_kuehlraum"] / max(totals["ab65_hitze"], 1)
    totals["anteil_einwohner_mit_hitzebewertung"] = totals["einwohner_mit_hitzebewertung"] / totals["einwohner"]

    heat_classes = []
    for c in list(config.HEAT_ORDER) + ["ohne Bewertung"]:
        m = B["cls"] == c
        heat_classes.append({"klasse": c, "einwohner": s(B["ew"], m), "ab65": s(B["a65"], m)})

    sensitivity = []
    for r in config.SENSITIVITAET_M:
        m = hot & (B["d_tb"] > r)
        sensitivity.append({"radius_m": r, "ab65_ohne": s(B["a65"], m),
                            "anteil": s(B["a65"], m) / max(totals["ab65_hitze"], 1),
                            "unter6_ohne": s(B["u6"], m)})

    # ---- Planungsraeume
    n_plr = len(plr_geoms)
    tb_plr = assign_plr(TB["xy"], plr_geoms)
    kr_plr = assign_plr(KR["xy"], plr_geoms)

    def by_plr(values, mask=None):
        v = values if mask is None else np.where(mask, values, 0)
        return np.bincount(B["plr"], weights=v, minlength=n_plr).astype(np.int64)

    plr_ew = by_plr(B["ew"])
    plr_a65 = by_plr(B["a65"])
    plr_a65_hot = by_plr(B["a65"], hot)
    plr_gap65 = by_plr(B["a65"], gap_tb)
    plr_gapu6 = by_plr(B["u6"], gap_tb)
    plr_ew_hot = by_plr(B["ew"], hot)
    plr_gap65_kr = by_plr(B["a65"], gap_kr)
    plr_tb = np.bincount(tb_plr[TB["in_betrieb"]], minlength=n_plr)
    plr_kr = np.bincount(kr_plr, minlength=n_plr)

    plr_rows = []
    for i, p in enumerate(plr_props):
        plr_rows.append({
            "id": p["plr_id"], "name": p["plr_name"], "bzr": p["bzr_name"],
            "bezirk": p["bez"].split(" - ", 1)[-1], "bez_nr": p["bez"].split(" - ", 1)[0],
            "einwohner": int(plr_ew[i]), "ab65": int(plr_a65[i]),
            "anteil_hitze": round(float(plr_ew_hot[i] / plr_ew[i]), 4) if plr_ew[i] else 0.0,
            "ab65_hitze": int(plr_a65_hot[i]), "luecke65": int(plr_gap65[i]), "lueckeu6": int(plr_gapu6[i]),
            "luecke65_kuehl": int(plr_gap65_kr[i]),
            "brunnen": int(plr_tb[i]), "kuehlraeume": int(plr_kr[i]),
        })

    # ---- Bezirke
    bez_rows = {}
    for r in plr_rows:
        b = bez_rows.setdefault(r["bezirk"], {"bezirk": r["bezirk"], "nr": r["bez_nr"], "einwohner": 0, "ab65": 0,
                                              "ab65_hitze": 0, "luecke65": 0, "lueckeu6": 0, "brunnen": 0,
                                              "kuehlraeume": 0, "luecke65_kuehl": 0})
        for k in ("einwohner", "ab65", "ab65_hitze", "luecke65", "lueckeu6", "brunnen", "kuehlraeume", "luecke65_kuehl"):
            b[k] += r[k]
    bezirke = sorted(bez_rows.values(), key=lambda b: b["nr"])
    for b in bezirke:
        b["anteil_mit_brunnen"] = round(1 - b["luecke65"] / b["ab65_hitze"], 4) if b["ab65_hitze"] else None

    # ---- Standortvorschlag (Suchraeume)
    demand_mask = gap_tb & (vuln > 0)
    cand_mask = hot
    picks = greedy_sites(B["xy"][cand_mask], B["xy"][demand_mask], vuln[demand_mask],
                         config.RADIUS_BRUNNEN_M, config.NEUE_BRUNNEN)
    cand_idx = np.where(cand_mask)[0]
    dem_idx = np.where(demand_mask)[0]
    vorschlaege, kum = [], 0
    for pk in picks:
        bi = cand_idx[pk["cand"]]
        x, y = B["xy"][bi]
        lat, lon = geo.utm33_to_wgs84(float(x), float(y))
        newly_blocks = dem_idx[pk["newly"]]
        kum += pk["gain"]
        pr = plr_rows[B["plr"][bi]]
        vorschlaege.append({
            "rang": pk["rank"], "x": round(float(x)), "y": round(float(y)),
            "lat": round(lat, 6), "lon": round(lon, 6),
            "planungsraum": pr["name"], "plr_id": pr["id"], "bezirk": pr["bezirk"],
            "neu_erreicht": pk["gain"], "neu_ab65": int(B["a65"][newly_blocks].sum()),
            "neu_unter6": int(B["u6"][newly_blocks].sum()), "kumuliert": kum,
            "abstand_heute_m": round(float(B["d_tb"][bi])), "flaechentyp": B["typ"][bi],
        })

    # Reichweite heutiger Brunnen (hitzeempfindliche Menschen in hitzebelasteten Bloecken in 500 m)
    hot_tree = cKDTree(B["xy"][hot])
    hot_vuln = vuln[hot]
    reach = [int(hot_vuln[lst].sum()) for lst in
             hot_tree.query_ball_point(TB["xy"][TB["in_betrieb"]], r=config.RADIUS_BRUNNEN_M)]
    totals["brunnen_reichweite_median"] = int(np.median(reach)) if reach else 0
    # Gleiche Basis fuer den Vergleich: alle hitzeempfindlichen Menschen in Hitzebloecken im 500-m-Umkreis
    # des Suchraums (wie beim Median der heutigen Brunnen), nicht nur die neu erreichten.
    pick_xy = B["xy"][[cand_idx[pk["cand"]] for pk in picks]] if picks else np.empty((0, 2))
    for v, lst in zip(vorschlaege, hot_tree.query_ball_point(pick_xy, r=config.RADIUS_BRUNNEN_M)):
        v["umkreis_empfindlich"] = int(hot_vuln[lst].sum())

    return {
        "B": B, "TB": TB, "KR": KR, "plr_geoms": plr_geoms, "plr_props": plr_props,
        "totals": totals, "heat_classes": heat_classes, "sensitivity": sensitivity,
        "plr_rows": plr_rows, "bezirke": bezirke, "vorschlaege": vorschlaege,
    }


# ---------------------------------------------------------------- Export

def build_map(res: dict) -> dict:
    union = unary_union(res["plr_geoms"])
    minx, miny, maxx, maxy = union.bounds
    pad = 500
    frame = geo.Frame(minx - pad, maxy + pad, config.SVG_SCALE_M)
    w, h = frame.xy(maxx + pad, miny - pad)
    plr = []
    for g, p in zip(res["plr_geoms"], res["plr_props"]):
        simp = g.simplify(config.SIMPLIFY_PLR_M, preserve_topology=True)
        plr.append({"id": p["plr_id"], "d": geo.svg_path(simp, frame)})
    bez = {}
    for g, p in zip(res["plr_geoms"], res["plr_props"]):
        bez.setdefault(p["bez"].split(" - ", 1)[-1], []).append(g)
    bez_out = []
    for name, geoms in bez.items():
        u = unary_union(geoms).simplify(config.SIMPLIFY_BEZ_M, preserve_topology=True)
        lp = u.representative_point()
        lx, ly = frame.xy(lp.x, lp.y)
        bez_out.append({"name": name, "d": geo.svg_path(u, frame), "lx": lx, "ly": ly})
    outline = geo.svg_path(union.simplify(config.SIMPLIFY_BEZ_M), frame)

    TB, KR = res["TB"], res["KR"]
    brunnen = []
    for (x, y), ok, p in zip(TB["xy"], TB["in_betrieb"], TB["props"]):
        sx, sy = frame.xy(x, y)
        brunnen.append({"sx": sx, "sy": sy, "ort": p.get("standort") or "", "art": (p.get("trinkbrunnenart") or "").strip(),
                        "bezirk": p.get("bezirk") or "", "betrieb": bool(ok),
                        "hinweis": p.get("einschraenkungen") or ""})
    kuehl = []
    for (x, y), p, t in zip(KR["xy"], KR["props"], KR["tage"]):
        sx, sy = frame.xy(x, y)
        kuehl.append({"sx": sx, "sy": sy, "name": p.get("kuehle_raeume") or "", "adresse": p.get("adresse") or "",
                      "zeiten": (p.get("oeffnungszeiten") or "").strip(),
                      "rollstuhl": p.get("rollstuhlgerechter_zugang") or "",
                      "wochenende": bool(t & {"Sa", "So"}), "link": p.get("link") or ""})
    for v in res["vorschlaege"]:
        v["sx"], v["sy"] = frame.xy(v["x"], v["y"])
    return {"breite": w, "hoehe": h, "plr": plr, "bezirke": bez_out, "umriss": outline,
            "brunnen": brunnen, "kuehlraeume": kuehl}


def write_outputs(res: dict, manifest: dict | None = None) -> dict:
    config.SITE_DATA.mkdir(parents=True, exist_ok=True)
    karte = build_map(res)
    quellen = [{k: spec[k] for k in ("title", "portal", "license", "credit")} |
               {"wfs": f"{config.WFS_BASE}/{spec['service']}"} for spec in config.LAYERS]
    payload = {
        "erstellt": dt.date.today().isoformat(),
        "abgerufen": (manifest or {}).get("abgerufen"),
        "parameter": {"radius_brunnen_m": config.RADIUS_BRUNNEN_M, "radius_kuehl_m": config.RADIUS_KUEHL_M,
                      "hitzeklassen": list(config.HEAT_CLASSES), "neue_brunnen": config.NEUE_BRUNNEN},
        "summen": res["totals"], "hitzeklassen": res["heat_classes"], "sensitivitaet": res["sensitivity"],
        "bezirke": res["bezirke"], "planungsraeume": res["plr_rows"], "vorschlaege": res["vorschlaege"],
        "karte": karte, "quellen": quellen,
    }
    js = "window.BH_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (config.SITE_DATA / "daten.js").write_text(js, encoding="utf-8")

    def write_csv(name, rows, fields):
        with open(config.SITE_DATA / name, "w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            wr.writeheader()
            wr.writerows(rows)

    write_csv("planungsraeume.csv", res["plr_rows"],
              ["id", "name", "bzr", "bezirk", "einwohner", "ab65", "anteil_hitze", "ab65_hitze", "luecke65",
               "lueckeu6", "luecke65_kuehl", "brunnen", "kuehlraeume"])
    write_csv("bezirke.csv", res["bezirke"],
              ["nr", "bezirk", "einwohner", "ab65", "ab65_hitze", "luecke65", "lueckeu6", "anteil_mit_brunnen",
               "brunnen", "kuehlraeume", "luecke65_kuehl"])
    write_csv("standortvorschlaege.csv", res["vorschlaege"],
              ["rang", "lat", "lon", "x", "y", "planungsraum", "plr_id", "bezirk", "neu_erreicht", "neu_ab65",
               "neu_unter6", "kumuliert", "umkreis_empfindlich", "abstand_heute_m", "flaechentyp"])
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [v["lon"], v["lat"]]},
         "properties": {k: v[k] for k in ("rang", "planungsraum", "bezirk", "neu_erreicht", "neu_ab65", "neu_unter6")}}
        for v in res["vorschlaege"]]}
    (config.SITE_DATA / "standortvorschlaege.geojson").write_text(
        json.dumps(gj, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def main() -> None:
    manifest_path = config.RAW_DIR / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    res = analyse()
    payload = write_outputs(res, manifest)
    t = payload["summen"]
    print(json.dumps(t, ensure_ascii=False, indent=1))
    print("Vorschlag 1-5:", [(v["rang"], v["planungsraum"], v["neu_erreicht"]) for v in payload["vorschlaege"][:5]])


if __name__ == "__main__":
    main()
