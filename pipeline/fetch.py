"""Laedt alle Rohdaten ueber die offenen WFS-Dienste des Landes Berlin.

Aufruf:  python -I pipeline/fetch.py
Schreibt GeoJSON (EPSG:25833) nach RAW_DIR und ein MANIFEST.json mit
Abrufzeit, Bytezahl, Objektanzahl und SHA-256 je Datei.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import config  # noqa: E402

UA = "Mozilla/5.0 (compatible; berlin-hitze-wasser/1.0)"
# Hinweis: Die Firewall des GDI-Servers lehnt User-Agents mit "Python urllib" ab.


def wfs_url(service: str, layer: str) -> str:
    q = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": f"{service}:{layer}",
        "outputFormat": "application/json",
        "srsName": config.CRS,
    }
    return f"{config.WFS_BASE}/{service}?{urllib.parse.urlencode(q)}"


def fetch_all() -> dict:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"abgerufen": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "dateien": []}
    for spec in config.LAYERS:
        url = wfs_url(spec["service"], spec["layer"])
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r:
            body = r.read()
        if not body.lstrip().startswith(b"{"):
            raise RuntimeError(f"{spec['file']}: keine JSON-Antwort ({body[:120]!r})")
        data = json.loads(body)
        target = config.RAW_DIR / spec["file"]
        target.write_bytes(body)
        manifest["dateien"].append({
            "datei": spec["file"],
            "url": url,
            "bytes": len(body),
            "objekte": len(data.get("features", [])),
            "sha256": hashlib.sha256(body).hexdigest(),
        })
        print(f"{spec['file']}: {len(data.get('features', []))} Objekte")
        time.sleep(1.0)  # hoeflich zum Server
    (config.RAW_DIR / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    fetch_all()
