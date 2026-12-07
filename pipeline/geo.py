"""Kleine Hilfsfunktionen ohne schwere GIS-Abhaengigkeiten.

- utm33_to_wgs84 / wgs84_to_utm33: ETRS89/UTM 33N <-> geographische Koordinaten
  (GRS80, Formeln nach Snyder 1987; Genauigkeit im Zentimeterbereich fuer Berlin).
- svg_path: Shapely-(Multi)Polygon -> kompakter SVG-Pfad in 10-m-Einheiten.
- oeffnungstage: liest Wochentage aus den Freitext-Oeffnungszeiten der Kuehlen Raeume.
"""
from __future__ import annotations

import math
import re

# GRS80 / ETRS89
_A = 6378137.0
_F = 1 / 298.257222101
_E2 = _F * (2 - _F)
_EP2 = _E2 / (1 - _E2)
_K0 = 0.9996
_LON0 = math.radians(15.0)  # Zone 33
_FE = 500000.0


def _meridian_arc(phi: float) -> float:
    e2, e4, e6 = _E2, _E2 ** 2, _E2 ** 3
    return _A * (
        (1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
        - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
        + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
        - (35 * e6 / 3072) * math.sin(6 * phi)
    )


def wgs84_to_utm33(lat: float, lon: float) -> tuple[float, float]:
    phi, lam = math.radians(lat), math.radians(lon)
    n = _A / math.sqrt(1 - _E2 * math.sin(phi) ** 2)
    t = math.tan(phi) ** 2
    c = _EP2 * math.cos(phi) ** 2
    a = math.cos(phi) * (lam - _LON0)
    m = _meridian_arc(phi)
    x = _FE + _K0 * n * (a + (1 - t + c) * a ** 3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * _EP2) * a ** 5 / 120)
    y = _K0 * (m + n * math.tan(phi) * (a * a / 2 + (5 - t + 9 * c + 4 * c * c) * a ** 4 / 24
                                        + (61 - 58 * t + t * t + 600 * c - 330 * _EP2) * a ** 6 / 720))
    return x, y


def utm33_to_wgs84(x: float, y: float) -> tuple[float, float]:
    m = y / _K0
    mu = m / (_A * (1 - _E2 / 4 - 3 * _E2 ** 2 / 64 - 5 * _E2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - _E2)) / (1 + math.sqrt(1 - _E2))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
            + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    n1 = _A / math.sqrt(1 - _E2 * math.sin(phi1) ** 2)
    t1 = math.tan(phi1) ** 2
    c1 = _EP2 * math.cos(phi1) ** 2
    r1 = _A * (1 - _E2) / (1 - _E2 * math.sin(phi1) ** 2) ** 1.5
    d = (x - _FE) / (n1 * _K0)
    lat = phi1 - (n1 * math.tan(phi1) / r1) * (
        d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * _EP2) * d ** 4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * _EP2 - 3 * c1 * c1) * d ** 6 / 720)
    lon = _LON0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6
                   + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * _EP2 + 24 * t1 * t1) * d ** 5 / 120) / math.cos(phi1)
    return math.degrees(lat), math.degrees(lon)


class Frame:
    """Bildet EPSG:25833-Meter auf SVG-Einheiten ab (y nach unten)."""

    def __init__(self, minx: float, maxy: float, scale_m: float):
        self.minx, self.maxy, self.scale = minx, maxy, scale_m

    def xy(self, x: float, y: float) -> tuple[int, int]:
        return round((x - self.minx) / self.scale), round((self.maxy - y) / self.scale)


def _ring(coords, frame: Frame) -> str:
    pts = []
    last = None
    for x, y in coords:
        p = frame.xy(x, y)
        if p != last:
            pts.append(p)
            last = p
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return ""
    out = [f"M{pts[0][0]} {pts[0][1]}"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        out.append(f"l{x1 - x0} {y1 - y0}")
    return "".join(out) + "z"


def svg_path(geom, frame: Frame) -> str:
    polys = getattr(geom, "geoms", [geom])
    parts = []
    for poly in polys:
        if poly.is_empty:
            continue
        parts.append(_ring(poly.exterior.coords, frame))
        for hole in poly.interiors:
            parts.append(_ring(hole.coords, frame))
    return "".join(p for p in parts if p)


_TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
_TAG_RE = re.compile(r"\b(Mo|Di|Mi|Do|Fr|Sa|So)\b(?:\s*[-–]\s*\b(Mo|Di|Mi|Do|Fr|Sa|So)\b)?")


def oeffnungstage(text: str | None) -> set[str]:
    """Wochentage, an denen laut Freitext geoeffnet ist.

    Klammerzusaetze (Hinweise) werden ignoriert. Unlesbare Angaben ergeben
    eine leere Menge; das wird in der Auswertung als "unklar" gezaehlt.
    """
    if not text:
        return set()
    clean = re.sub(r"\([^)]*\)", " ", text)
    clean = re.sub(r"Geschlossen:[^\n]*", " ", clean)
    tage: set[str] = set()
    for von, bis in _TAG_RE.findall(clean):
        i = _TAGE.index(von)
        if bis:
            j = _TAGE.index(bis)
            rng = range(i, j + 1) if j >= i else list(range(i, 7)) + list(range(0, j + 1))
            tage.update(_TAGE[k] for k in rng)
        else:
            tage.add(von)
    return tage
