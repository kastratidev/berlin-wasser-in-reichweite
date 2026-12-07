"""Rendert die Seite headless (lokale Datei, kein Netz) und prueft Grundfunktionen.

Aufruf: python -I tests/render_check.py [Screenshot-Ordner]
Prueft: keine JS-Fehler, keine externen Anfragen, Karte mit 542 Flaechen,
Auswahl per Tastatur fuellt die Details, Tabellen vorhanden, Dark Mode rendert.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
url = (ROOT / "site" / "index.html").as_uri()
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "_shots"
shots.mkdir(parents=True, exist_ok=True)
fehler, extern = [], []
ok = True
with sync_playwright() as p:
    b = p.chromium.launch()
    for schema in ("light", "dark"):
        for breite in (1280, 390, 320):
            pg = b.new_page(viewport={"width": breite, "height": 900}, color_scheme=schema)
            pg.on("pageerror", lambda e: fehler.append(str(e)))
            pg.on("console", lambda m: fehler.append(m.text) if m.type == "error" else None)
            pg.on("request", lambda r: extern.append(r.url) if not r.url.startswith("file:") else None)
            pg.goto(url)
            pg.wait_for_timeout(400)
            n_plr = pg.locator("#karte path.plr").count()
            held = pg.locator("#held-wert").inner_text()
            pg.locator("#plr-wahl").focus()
            pg.keyboard.press("ArrowDown")
            pg.keyboard.press("ArrowDown")
            pg.select_option("#plr-wahl", "07100101")
            pg.wait_for_timeout(100)
            det = pg.locator("#details").inner_text()
            tabellen = pg.locator("table").count()
            vb0 = pg.locator("#karte svg").get_attribute("viewBox")
            pg.locator("#zoom").click()
            vb1 = pg.locator("#karte svg").get_attribute("viewBox")
            zoom_ok = vb0 != vb1
            pg.locator("#karte").screenshot(path=str(shots / f"karte-zoom-{schema}-{breite}.png"))
            pg.locator("#zoom").click()
            zoom_ok &= pg.locator("#karte svg").get_attribute("viewBox") == vb0
            # Tastatur: Balkenzeile fokussieren zeigt Tooltip; Kurve mit Pfeiltaste bedienen
            pg.locator("#bezirke-chart .zeile").first.focus()
            tip_balken = pg.locator("#tooltip").is_visible()
            pg.locator("#kurve svg").focus()
            pg.keyboard.press("ArrowRight")
            pg.keyboard.press("ArrowRight")
            tip_kurve = pg.locator("#tooltip").inner_text()
            status = pg.locator("#kurve [aria-live]").inner_text()
            tastatur_ok = tip_balken and "2 neue Brunnen" in tip_kurve and status.startswith("2 neue Brunnen")
            pg.keyboard.press("Escape")
            ok &= tastatur_ok
            print(f"   tastatur_ok={tastatur_ok}")
            ueberlauf = pg.evaluate("document.documentElement.scrollWidth") - breite
            ok &= zoom_ok and ueberlauf <= 0
            print(f"   zoom_ok={zoom_ok} ueberlauf_px={ueberlauf}")
            print(f"{schema}/{breite}: PLR-Pfade={n_plr} held={held!r} tabellen={tabellen} details_ok={'Wittenbergplatz' in det}")
            ok &= n_plr == 542 and held not in ("…", "") and "Wittenbergplatz" in det and tabellen >= 3
            pg.screenshot(path=str(shots / f"seite-{schema}-{breite}.png"), full_page=True)
            pg.close()
    b.close()
print("JS-Fehler:", fehler or "keine")
print("Externe Anfragen:", extern or "keine")
ok &= not fehler and not extern
print("ERGEBNIS:", "OK" if ok else "FEHLER")
sys.exit(0 if ok else 1)
