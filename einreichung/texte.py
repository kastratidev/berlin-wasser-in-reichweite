"""Erzeugt die Einreichungstexte aus den aktuellen Ergebnissen (site/data/daten.js).

Aufruf: python -I einreichung/texte.py
Schreibt kurzbeschreibung.txt, methodik.txt, ki.txt und datenfeedback_*.txt in
diesen Ordner. So bleiben die Zahlen im Formular und auf der Webseite gleich,
auch wenn die Daten vor der Einreichung neu abgerufen werden.
"""
from __future__ import annotations

import json
from pathlib import Path

HIER = Path(__file__).resolve().parent
DATEN = HIER.parent / "site" / "data" / "daten.js"
MAX_KURZ = 1500


def lade() -> dict:
    raw = DATEN.read_text(encoding="utf-8")
    return json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))


def n(v: float) -> str:
    return f"{round(v):,}".replace(",", ".")


def pct(v: float) -> str:
    return f"{round(v * 100)} %"


def texte(d: dict) -> dict[str, str]:
    s, v, p = d["summen"], d["vorschlaege"], d["parameter"]
    rb, rk = p["radius_brunnen_m"], p["radius_kuehl_m"]
    letzte = v[-1]
    kurz = (
        "„Wasser in Reichweite?“ zeigt, wo in Berlin ältere Menschen und kleine Kinder an heißen Tagen weit laufen müssen, "
        "um an Trinkwasser oder einen kühlen Ort zu kommen. Die Datenstory verknüpft fünf offene Datensätze: Einwohner mit "
        "Altersgruppen je Wohnblock (Einwohnerdichte 2025), die bioklimatische Bewertung der Planungshinweiskarte Stadtklima 2022, "
        f"die {s['brunnen_gesamt']} Trinkbrunnen der Berliner Wasserbetriebe, die {s['kuehlraeume']} Kühlen Räume und die Planungsräume (LOR 2021). "
        f"Ergebnis: {n(s['ab65_hitze_ohne_brunnen'])} Menschen ab 65 wohnen in hitzebelasteten Blöcken ohne Trinkbrunnen in {rb} m Luftlinie, "
        f"dazu {n(s['unter6_hitze_ohne_brunnen'])} Kinder unter 6. Nur {s['kuehlraeume_wochenende']} der {s['kuehlraeume']} Kühlen Räume öffnen laut "
        "Datensatz am Wochenende. Eine interaktive Karte zeigt die Lücken für alle 542 Planungsräume, jeder Kiez lässt sich per "
        f"Auswahlliste abrufen. Ein nachvollziehbares Verfahren schlägt {len(v)} Suchräume für neue Brunnen vor: Zusammen würden sie "
        f"{n(letzte['kumuliert'])} hitzeempfindliche Menschen neu erreichen. Im 500-m-Umkreis des ersten Suchraums wohnen {n(v[0]['umkreis_empfindlich'])} "
        f"hitzeempfindliche Menschen in Hitzeblöcken, um einen heutigen Brunnen im Median {n(s['brunnen_reichweite_median'])}. Für Bezirksämter, Wasserbetriebe, Hitzeschutz-Initiativen und alle, die wissen wollen, wie gut ihr Kiez "
        "versorgt ist. Zahlen, CSV-Dateien und Quellcode sind offen und reproduzierbar."
    )
    methodik = (
        "1. Daten: Abruf von fünf Datensätzen über die offenen WFS-Dienste von gdi.berlin.de (GeoJSON, EPSG:25833), "
        "Abrufzeit und SHA-256 je Datei werden protokolliert.\n"
        f"2. Für jeden bewohnten Block der Einwohnerdichte 2025 ({n(s['bloecke_bewohnt'])} Blöcke, {n(s['einwohner'])} Einwohner, "
        "mit Altersgruppen) wird ein Punkt innerhalb des Blocks gebildet (shapely representative_point).\n"
        "3. Verknüpfung über den Blockschlüssel mit der bioklimatischen Gesamtbewertung (Tag und Nacht) der Planungshinweiskarte "
        f"Stadtklima 2022. Bewertet sind Blöcke mit {pct(s['anteil_einwohner_mit_hitzebewertung'])} der Einwohner; „ungünstig“ und "
        "„sehr ungünstig“ gelten als hitzebelastet.\n"
        f"4. Luftlinie (KD-Baum, scipy) zum nächsten Trinkbrunnen in Betrieb ({s['brunnen_in_betrieb']} von {s['brunnen_gesamt']}) "
        f"und zum nächsten Kühlen Raum. Grenze für Trinkbrunnen {rb} m (größter Einzugsbereich wohnungsnaher Grünanlagen im Umweltatlas), "
        f"für Kühle Räume {n(rk)} m; für Trinkbrunnen zusätzlich Vergleichsrechnung mit 300 und 1.000 m.\n"
        "5. Hitzeempfindlich: Menschen ab 65 und Kinder unter 6. Summen je Planungsraum (LOR 2021) und Bezirk.\n"
        f"6. Suchräume: gieriges Maximum-Coverage-Verfahren über alle hitzebelasteten Wohnblöcke, {len(v)} Runden, Radius {rb} m.\n"
        "7. Öffnungstage der Kühlen Räume werden per Mustererkennung aus dem Freitext gelesen (Mo bis So, Bereiche wie Mo-Fr).\n"
        "8. Darstellung: statische Webseite (HTML, CSS, JavaScript ohne externe Bibliotheken, ohne Tracking), SVG-Karte, "
        "Tabellen als Alternative zu allen Grafiken, Tastaturbedienung, helles und dunkles Farbschema mit geprüften Kontrasten.\n"
        "Werkzeuge: Python 3.11 mit numpy, scipy, shapely; pytest für Tests der Auswertung; Playwright für automatische "
        "Darstellungstests (Desktop, Mobil, Dunkelmodus).\n"
        "Generative KI: Claude (Anthropic) für Recherche der Datensätze, Programmcode, Textentwürfe, Testfälle und Prüfungen; "
        "alle Zahlen entstehen im offenen Skript, die Verantwortung für Inhalt und Richtigkeit liegt beim Autor.\n"
        "Grenzen: Luftlinie statt Fußweg, ein Punkt je Block, Hitzebewertung von 2022, Kühle Räume nur so vollständig wie die Meldungen.\n"
        "Aufbereitungsskripte: https://github.com/kastratidev/berlin-wasser-in-reichweite (Ordner pipeline, Anleitung im README)."
    )
    ki = (
        "Claude (Anthropic): Recherche der passenden Datensätze, Programmcode für Auswertung und Webseite, Textentwürfe, "
        "Testfälle und Prüfungen. Alle Zahlen entstehen im offenen Auswertungsskript und lassen sich mit dem Quellcode nachrechnen."
    )
    fb_qualitaet = (
        "Trinkwasserbrunnen: Betriebszeit steht nur als Freitext im Feld „informationen“; „außer Betrieb“ ohne Datum oder "
        "voraussichtliches Ende; kein Änderungsdatum je Brunnen; Feldname „einschraenkungen“ weicht von der Datenformatbeschreibung "
        "(„einschränkungen“) ab.\n"
        "Kühle Räume: Öffnungszeiten als Freitext mit wechselnden Schreibweisen und Zusätzen (Saison, Schließdatum, Hinweise im "
        f"selben Feld); bei {s['kuehlraeume_tage_unklar']} Räumen sind die Tage nicht maschinell lesbar. Sehr ungleiche Zahl je Bezirk "
        "(z. B. 1 in Charlottenburg-Wilmersdorf, 22 in Reinickendorf); unklar, ob vollständig.\n"
        "Einwohnerdichte 2025: Feld „alter75_u80“, in der Datenformatbeschreibung „alter_75_u80“; der Stichtag fehlt in der "
        "Datenformatbeschreibung.\n"
        f"Klimabewertung 2022 (ISU5 2020) und Einwohnerdichte 2025 (ISU5 2024) passen nicht ganz zusammen: {n(s['einwohner'] - s['einwohner_mit_hitzebewertung'])} "
        "Einwohner wohnen in Blöcken ohne passende Bewertung.\n"
        "Zugang: Der WFS-Server gdi.berlin.de weist Anfragen mit dem Standard-User-Agent von Python (urllib) mit „Request Rejected“ "
        "ab; die CKAN-API von daten.berlin.de ist hinter einer JavaScript-Prüfung und für Skripte nicht abrufbar."
    )
    fb_fehlend = (
        "Ein routingfähiges Fußwegenetz (für echte Gehwege statt Luftlinie); geplante und beantragte Trinkbrunnen-Standorte; "
        "Nutzung je Brunnen (z. B. Wasserabgabe pro Saison); bei Kühlen Räumen Kapazität, Kühlung (klimatisiert ja/nein), "
        "Trinkwasser und Toilette als eigene Felder; eine aktuellere Hitzebewertung auf Blockebene."
    )
    fb_wuensche = (
        "Öffnungszeiten im maschinenlesbaren Format (z. B. OpenStreetMap opening_hours) und Saison als eigene Felder (von, bis); "
        "Status mit Datum und Änderungsdatum je Objekt; Feldnamen wie in der Datenformatbeschreibung; Stichtag in jeder "
        "Datenformatbeschreibung; direkte GeoJSON- oder CSV-Downloads neben WFS; Skript-Zugriff auf WFS und Katalog-API ohne "
        "Browser-Prüfung."
    )
    return {"kurzbeschreibung": kurz, "methodik": methodik, "ki": ki, "feedback_qualitaet": fb_qualitaet,
            "feedback_fehlend": fb_fehlend, "feedback_wuensche": fb_wuensche}


def main() -> None:
    t = texte(lade())
    if len(t["kurzbeschreibung"]) > MAX_KURZ:
        raise SystemExit(f"Kurzbeschreibung zu lang: {len(t['kurzbeschreibung'])} Zeichen")
    for k, v in t.items():
        (HIER / f"{k}.txt").write_text(v + "\n", encoding="utf-8")
        print(f"{k}.txt: {len(v)} Zeichen")


if __name__ == "__main__":
    main()
