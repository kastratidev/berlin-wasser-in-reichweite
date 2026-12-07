# Wasser in Reichweite?

Hitze, Alter und Trinkbrunnen in Berlins Wohnblöcken: eine Datenstory mit
offenen Daten des Landes Berlin, Beitrag zum Open-Data-Ideenwettbewerb Berlin
2026/27.

**Webseite:** https://kastratidev.github.io/berlin-wasser-in-reichweite/

Die Webseite in `site/` zeigt,

- wie viele Menschen ab 65 und Kinder unter 6 in hitzebelasteten Wohnblöcken
  keinen Trinkbrunnen in 500 m Luftlinie haben (Berlin gesamt, je Bezirk, je
  Planungsraum),
- wo Kühle Räume fehlen oder am Wochenende geschlossen sind,
- 25 Suchräume, an denen ein neuer Brunnen die meisten hitzeempfindlichen
  Menschen neu erreichen würde.

Die Seite ist statisch (HTML, CSS, JavaScript ohne Bibliotheken, ohne Tracking,
ohne externe Anfragen) und funktioniert auch direkt aus dem Dateisystem.

## Daten

| Datensatz | Herausgeber | Lizenz | Dienst |
|---|---|---|---|
| Trinkwasserbrunnen | Berliner Wasserbetriebe | DL-DE Zero 2.0 | `gdi.berlin.de/services/wfs/trinkwasserbrunnen` |
| Kühle Räume (Hitzeschutz) | Senatsverwaltung für Wissenschaft, Gesundheit und Pflege | DL-DE Zero 2.0 | `gdi.berlin.de/services/wfs/kuehle_raeume` |
| Einwohnerdichte 2025 (Umweltatlas) | Amt für Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas) | CC BY 3.0 DE | `gdi.berlin.de/services/wfs/ua_einwohnerdichte_2025` |
| Klimabewertungskarten 2022 (Umweltatlas), Layer `bj_ua_phk_biokl_siedl_2022` | Senatsverwaltung für Stadtentwicklung | DL-DE Zero 2.0 | `gdi.berlin.de/services/wfs/ua_klimabewertung_2022` |
| LOR-Planungsräume 2021 | Amt für Statistik Berlin-Brandenburg | CC BY 3.0 DE | `gdi.berlin.de/services/wfs/lor_2021` |

Links zu den Datensatzseiten stehen in `pipeline/config.py` und auf der Webseite.

## Methode in Kürze

1. Jeder bewohnte Block der Einwohnerdichte 2025 wird durch einen Punkt im
   Block vertreten.
2. Über den Blockschlüssel kommt die bioklimatische Gesamtbewertung der
   Planungshinweiskarte Stadtklima 2022 dazu; „ungünstig“ und „sehr ungünstig“
   gelten als hitzebelastet.
3. Luftlinie zum nächsten Trinkbrunnen in Betrieb (Grenze 500 m) und zum
   nächsten Kühlen Raum (Grenze 1.000 m); Vergleich mit 300 und 1.000 m.
4. Summen je Planungsraum und Bezirk.
5. Suchräume: gieriges Maximum-Coverage-Verfahren über alle hitzebelasteten
   Blöcke, 25 Runden, Radius 500 m.

Alle Schwellenwerte stehen in `pipeline/config.py`. Grenzen der Auswertung
(Luftlinie statt Fußweg, ein Punkt je Block, Stand der Daten) stehen auf der
Webseite im Abschnitt „Daten und Methode“.

## Nachrechnen

Voraussetzung: Python 3.11 mit `numpy`, `scipy`, `shapely`; für Tests `pytest`,
für den Darstellungstest `playwright` mit Chromium.

```bash
python -I pipeline/fetch.py      # lädt die fünf Datensätze (ca. 50 MB) nach data/raw
python -I pipeline/analyse.py    # schreibt site/data/*.csv, *.geojson, daten.js
python -I einreichung/texte.py   # erzeugt die Formulartexte aus den Ergebnissen
python -I -m pytest -q tests     # Tests der Auswertung und der Ausgaben
python -I tests/render_check.py  # rendert die Seite headless (Desktop, Mobil, dunkel)
```

Ein anderer Ordner für die Rohdaten lässt sich mit der Umgebungsvariable
`BH_RAW_DIR` setzen. `data/raw/MANIFEST.json` hält Abrufzeit, URL und SHA-256
jeder Datei fest.

## Ordner

- `pipeline/` Abruf (`fetch.py`), Auswertung (`analyse.py`), Geometrie und
  Öffnungszeiten (`geo.py`), Einstellungen (`config.py`)
- `site/` die Webseite, `site/data/` die Ergebnisse als CSV, GeoJSON und JS
- `tests/` Tests (`test_pipeline.py`) und Darstellungsprüfung (`render_check.py`)
- `einreichung/` Texte für das Einreichungsformular (`texte.py` erzeugt sie aus
  den Ergebnissen), Datensatzliste und Vorschaubild

## Einsatz von KI

Bei diesem Projekt wurde generative KI eingesetzt: Claude (Anthropic) für die
Recherche der Datensätze, den Programmcode der Auswertung und der Webseite,
Textentwürfe, Testfälle und Prüfungen. Alle Zahlen entstehen im
Auswertungsskript und lassen sich mit diesem Quellcode nachrechnen.

## Lizenzen

- Programmcode: MIT (`LICENSE`)
- Texte, Grafiken, abgeleitete Daten: CC BY 4.0 (`LICENSE-INHALTE.md`)
- Ausgangsdaten: Lizenzen der Herausgeber (Tabelle oben)
