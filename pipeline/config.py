"""Zentrale Einstellungen der Analyse "Wasser in Reichweite?".

Alle Schwellenwerte stehen hier, damit sie in Code, Webseite und Methodik
identisch sind. Rohdaten liegen standardmaessig unter data/raw; ein anderer
Ordner kann ueber die Umgebungsvariable BH_RAW_DIR gesetzt werden.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.environ.get("BH_RAW_DIR", ROOT / "data" / "raw"))
SITE_DATA = ROOT / "site" / "data"
OUT_DIR = Path(os.environ.get("BH_OUT_DIR", ROOT / "data" / "out"))

WFS_BASE = "https://gdi.berlin.de/services/wfs"
CRS = "EPSG:25833"  # ETRS89 / UTM Zone 33N, Meter

# (Dienst, Layer, Dateiname, Datensatzseite auf daten.berlin.de, Lizenz, Quellenvermerk)
LAYERS = [
    {
        "service": "trinkwasserbrunnen",
        "layer": "trinkwasserbrunnen",
        "file": "trinkwasserbrunnen.geojson",
        "title": "Trinkwasserbrunnen - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/trinkwasserbrunnen-wfs-47dba2c3",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Berliner Wasserbetriebe",
    },
    {
        "service": "kuehle_raeume",
        "layer": "kuehle_raeume",
        "file": "kuehle_raeume.geojson",
        "title": "Kühle Räume (Hitzeschutz) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/kuhle-raume-hitzeschutz-wfs-89e7079b",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Senatsverwaltung für Wissenschaft, Gesundheit und Pflege Berlin (Hitzeschutz)",
    },
    {
        "service": "ua_einwohnerdichte_2025",
        "layer": "ua_einwohnerdichte_2025",
        "file": "ua_einwohnerdichte_2025.geojson",
        "title": "Einwohnerdichte 2025 (Umweltatlas) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/einwohnerdichte-2025-umweltatlas-wfs-b2654f6b",
        "license": "Creative Commons Namensnennung 3.0 Deutschland (CC BY 3.0 DE)",
        "credit": "Amt für Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas)",
    },
    {
        "service": "ua_klimabewertung_2022",
        "layer": "bj_ua_phk_biokl_siedl_2022",
        "file": "bj_ua_phk_biokl_siedl_2022.geojson",
        "title": "Klimabewertungskarten 2022 (Umweltatlas) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/klimabewertungskarten-2022-umweltatlas-wfs-ac0751a2",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Umweltatlas Berlin, Senatsverwaltung für Stadtentwicklung",
    },
    {
        "service": "lor_2021",
        "layer": "a_lor_plr_2021",
        "file": "a_lor_plr_2021.geojson",
        "title": "Lebensweltlich orientierte Räume (LOR) (01.01.2021) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/lebensweltlich-orientierte-raume-lor-01-01-2021-wfs-34c86848",
        "license": "Creative Commons Namensnennung 3.0 Deutschland (CC BY 3.0 DE)",
        "credit": "Amt für Statistik Berlin-Brandenburg",
    },
]

# Hitzebelastete Bloecke: bioklimatische Gesamtbewertung der Siedlungsflaechen
# (Tag und Nacht) der Planungshinweiskarte Stadtklima 2022.
HEAT_CLASSES = ("ungünstig", "sehr ungünstig")
HEAT_ORDER = ("günstig", "weniger günstig", "ungünstig", "sehr ungünstig")

# Erreichbarkeit (Luftlinie). 500 m entspricht dem maximalen Einzugsbereich,
# den der Umweltatlas fuer wohnungsnahe Gruenanlagen ansetzt.
RADIUS_BRUNNEN_M = 500
RADIUS_KUEHL_M = 1000
SENSITIVITAET_M = (300, 500, 1000)

# Hitzeempfindliche Gruppen: Menschen ab 65 und Kinder unter 6 Jahren.
AGE_65_FIELDS = ("alter_65_u70", "alter_70_u75", "alter75_u80", "alter_80plus")
AGE_80_FIELDS = ("alter_80plus",)
AGE_U6_FIELDS = ("alter_u6",)

# Standortvorschlag: so viele neue Brunnen werden greedy gesetzt.
NEUE_BRUNNEN = 25

# Kartenvereinfachung fuer die Webseite (Meter) und Rasterteiler fuer SVG.
SIMPLIFY_PLR_M = 20
SIMPLIFY_BEZ_M = 40
SVG_SCALE_M = 10  # 1 SVG-Einheit = 10 m
