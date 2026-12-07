/* Wasser in Reichweite? Darstellung der Analyse. Keine externen Bibliotheken, keine Tracker. */
(function () {
  "use strict";
  var D = window.BH_DATA;
  if (!D) { document.getElementById("stand").textContent = "Die Daten konnten nicht geladen werden."; return; }
  var S = D.summen;
  var NS = "http://www.w3.org/2000/svg";
  var nf = new Intl.NumberFormat("de-DE");
  function n(v) { return nf.format(Math.round(v)); }
  function pct(v) { return Math.round(v * 100).toLocaleString("de-DE") + " %"; }
  function el(tag, attrs, parent) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); }
    if (parent) parent.appendChild(e);
    return e;
  }
  function sv(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    if (attrs) for (var k in attrs) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); }
    if (parent) parent.appendChild(e);
    return e;
  }
  var R_B = D.parameter.radius_brunnen_m, R_K = D.parameter.radius_kuehl_m;
  var plrById = {};
  D.planungsraeume.forEach(function (p) { plrById[p.id] = p; });
  var rangLuecke = D.planungsraeume.slice().sort(function (a, b) { return b.luecke65 - a.luecke65; });
  rangLuecke.forEach(function (p, i) { p.rang = i + 1; });
  var vorschlagByPlr = {};
  D.vorschlaege.forEach(function (v) { (vorschlagByPlr[v.plr_id] = vorschlagByPlr[v.plr_id] || []).push(v); });

  /* ---------- Kopf und Kennzahlen ---------- */
  document.getElementById("stand").textContent = "Stand der Auswertung: " +
    new Date(D.erstellt).toLocaleDateString("de-DE") +
    (D.abgerufen ? " · Daten abgerufen am " + new Date(D.abgerufen).toLocaleDateString("de-DE") : "");
  document.getElementById("held-wert").textContent = n(S.ab65_hitze_ohne_brunnen);
  document.getElementById("held-text").textContent = "Menschen ab 65 Jahren wohnen in hitzebelasteten Berliner Blöcken und haben keinen Trinkbrunnen in " +
    R_B + " m Luftlinie. Das sind " + pct(S.anteil_ab65_hitze_ohne_brunnen) + " aller älteren Menschen in diesen Blöcken.";
  var kacheln = [
    ["Kinder unter 6 in derselben Lage", n(S.unter6_hitze_ohne_brunnen), "in hitzebelasteten Blöcken, kein Brunnen in " + R_B + " m"],
    ["Ab 65 ohne Kühlen Raum in " + n(R_K) + " m", n(S.ab65_hitze_ohne_kuehlraum), pct(S.anteil_ab65_hitze_ohne_kuehlraum) + " der Älteren in hitzebelasteten Blöcken"],
    ["Ab 65 ohne beides", n(S.ab65_hitze_ohne_beides), "weder Brunnen in " + R_B + " m noch Kühler Raum in " + n(R_K) + " m"],
    ["Kühle Räume mit Wochenendöffnung", S.kuehlraeume_wochenende + " von " + S.kuehlraeume, "laut den Öffnungszeiten im Datensatz"]
  ];
  var kc = document.getElementById("kacheln");
  kacheln.forEach(function (k) {
    var d = el("div", { "class": "kachel" }, kc);
    el("p", { "class": "kachel-label", text: k[0] }, d);
    el("p", { "class": "kachel-wert", text: k[1] }, d);
    el("p", { "class": "kachel-zusatz", text: k[2] }, d);
  });
  var v1 = D.vorschlaege[0];
  document.getElementById("einordnung").textContent =
    "Hitzebelastet heißt hier: Die Planungshinweiskarte Stadtklima 2022 bewertet den Wohnblock tags und nachts insgesamt als „ungünstig“ oder „sehr ungünstig“. " +
    "Das betrifft " + n(S.einwohner_hitze) + " von " + n(S.einwohner) + " Berlinerinnen und Berlinern. " +
    "Im " + R_B + "-m-Umkreis eines heutigen Trinkbrunnens wohnen im Median " + n(S.brunnen_reichweite_median) + " hitzeempfindliche Menschen (ab 65 oder unter 6) in solchen Blöcken. " +
    "Um den ersten Suchraum dieser Auswertung sind es " + n(v1.umkreis_empfindlich) + ", davon haben " + n(v1.neu_erreicht) + " heute keinen Brunnen in " + R_B + " m.";

  /* ---------- Tooltip ---------- */
  var tip = document.getElementById("tooltip");
  function zeigeTip(ev, html) {
    tip.innerHTML = html; tip.hidden = false;
    var x = ev.clientX + 14, y = ev.clientY + 14, w = tip.offsetWidth, h = tip.offsetHeight;
    if (x + w > window.innerWidth - 8) x = ev.clientX - w - 14;
    if (y + h > window.innerHeight - 8) y = ev.clientY - h - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }
  function versteckeTip() { tip.hidden = true; }
  /* Tooltip-Position für Tastatur: rechte obere Ecke des Elements */
  function punktVon(elm) { var r = elm.getBoundingClientRect(); return { clientX: r.right, clientY: r.top }; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  /* ---------- Karte ---------- */
  var GRENZEN = [0, 100, 250, 500, 1000];
  function klasse(v) { if (v <= 0) return 0; for (var i = 1; i < GRENZEN.length; i++) if (v <= GRENZEN[i]) return i; return 5; }
  var K = D.karte;
  var ewQ = (function () {
    var e = D.planungsraeume.map(function (p) { return p.einwohner; }).filter(function (v) { return v > 0; }).sort(function (a, b) { return a - b; });
    return [e[Math.floor(e.length / 4)], e[Math.floor(e.length * 3 / 4)]];
  })();
  document.getElementById("karte-intro").textContent =
    "Je dunkler ein Planungsraum, desto mehr Menschen ab 65 wohnen dort in hitzebelasteten Blöcken ohne Trinkbrunnen in " + R_B +
    " m. Die Karte zeigt Menschen, nicht Anteile, weil es darum geht, wo die meisten Betroffenen wohnen. Die Hälfte der bewohnten Planungsräume hat zwischen " +
    n(Math.round(ewQ[0] / 100) * 100) + " und " + n(Math.round(ewQ[1] / 100) * 100) + " Einwohner. " +
    "Unter der Karte stehen die zehn Planungsräume mit der größten Lücke.";
  var svg = sv("svg", { viewBox: "0 0 " + K.breite + " " + K.hoehe, role: "img",
    "aria-label": "Karte Berlins mit 542 Planungsräumen. Die größten Lücken liegen laut Auswertung in " +
      rangLuecke.slice(0, 3).map(function (p) { return p.name + " (" + p.bezirk + ")"; }).join(", ") +
      ". Alle Werte sind über die Auswahl, die Liste und die CSV-Datei auch ohne Karte erreichbar." }, document.getElementById("karte"));
  var gP = sv("g", {}, svg), gB = sv("g", {}, svg), gL = sv("g", {}, svg);
  var gBr = sv("g", { "data-ebene": "brunnen" }, svg), gK = sv("g", { "data-ebene": "kuehl" }, svg), gV = sv("g", { "data-ebene": "vorschlag" }, svg);
  var pfade = {};
  K.plr.forEach(function (f) {
    var p = plrById[f.id];
    var path = sv("path", { d: f.d, "class": "plr c" + klasse(p.luecke65), "data-id": f.id }, gP);
    pfade[f.id] = path;
    path.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>" + esc(p.name) + "</strong>" + esc(p.bezirk) + "<br>" + n(p.luecke65) +
        " ab 65 ohne Brunnen in " + R_B + " m<br>" + p.brunnen + " Trinkbrunnen in Betrieb");
    });
    path.addEventListener("pointerleave", versteckeTip);
    path.addEventListener("click", function () { waehle(f.id, true); });
  });
  var bezPfade = {};
  K.bezirke.forEach(function (b) {
    bezPfade[b.name] = sv("path", { d: b.d, "class": "bez" }, gB);
    sv("text", { x: b.lx, y: b.ly, "class": "bez-label", "text-anchor": "middle", text: b.name.replace("-", "-​") }, gL);
  });
  sv("path", { d: K.umriss, "class": "umriss" }, gB);

  var marker = [];
  K.brunnen.forEach(function (b) {
    var c = sv("circle", { cx: b.sx, cy: b.sy, "class": "marker m-brunnen" + (b.betrieb ? "" : " aus") }, gBr);
    c.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>Trinkbrunnen</strong>" + esc(b.ort) + "<br>" + esc(b.bezirk) + " · Typ " + esc(b.art) +
        (b.betrieb ? "<br>Betrieb Mai bis Oktober" : "<br>" + esc(b.hinweis)));
    });
    c.addEventListener("pointerleave", versteckeTip);
    marker.push({ e: c, typ: "kreis" });
  });
  K.kuehlraeume.forEach(function (k) {
    var r = sv("rect", { "class": "marker m-kuehl", "data-x": k.sx, "data-y": k.sy }, gK);
    r.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>Kühler Raum: " + esc(k.name) + "</strong>" + esc(k.adresse) + "<br>" +
        esc(k.zeiten).replace(/\n/g, "<br>") + "<br>" + esc(k.rollstuhl));
    });
    r.addEventListener("pointerleave", versteckeTip);
    marker.push({ e: r, typ: "quadrat", x: k.sx, y: k.sy });
  });
  D.vorschlaege.forEach(function (v) {
    var r = sv("rect", { "class": "marker m-vorschlag" }, gV);
    r.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>Suchraum " + v.rang + ": " + esc(v.planungsraum) + "</strong>" + esc(v.bezirk) + "<br>" +
        n(v.neu_erreicht) + " hitzeempfindliche Menschen neu in " + R_B + " m<br>heute " + n(v.abstand_heute_m) + " m bis zum nächsten Brunnen");
    });
    r.addEventListener("pointerleave", versteckeTip);
    r.addEventListener("click", function () { waehle(v.plr_id, true); });
    marker.push({ e: r, typ: "raute", x: v.sx, y: v.sy });
    if (v.rang <= 5) {
      var t = sv("text", { "class": "m-label", text: String(v.rang) }, gV);
      marker.push({ e: t, typ: "label", x: v.sx, y: v.sy });
    }
  });
  function skaliereMarker() {
    var w = svg.getBoundingClientRect().width || 800;
    var u = svg.viewBox.baseVal.width / w; /* SVG-Einheiten je Bildschirmpixel */
    marker.forEach(function (m) {
      if (m.typ === "kreis") { m.e.setAttribute("r", 4.5 * u); m.e.setAttribute("stroke-width", 1.6 * u); }
      else if (m.typ === "quadrat") {
        var s = 8 * u; m.e.setAttribute("x", m.x - s / 2); m.e.setAttribute("y", m.y - s / 2);
        m.e.setAttribute("width", s); m.e.setAttribute("height", s); m.e.setAttribute("stroke-width", 1.6 * u);
      } else if (m.typ === "raute") {
        var q = 9 * u; m.e.setAttribute("x", m.x - q / 2); m.e.setAttribute("y", m.y - q / 2);
        m.e.setAttribute("width", q); m.e.setAttribute("height", q); m.e.setAttribute("stroke-width", 1.8 * u);
        m.e.setAttribute("transform", "rotate(45 " + m.x + " " + m.y + ")");
      } else if (m.typ === "label") {
        m.e.setAttribute("x", m.x + 8 * u); m.e.setAttribute("y", m.y - 6 * u);
        m.e.style.fontSize = (13 * u) + "px"; m.e.style.strokeWidth = (3 * u) + "px";
      }
    });
    gL.querySelectorAll("text").forEach(function (t) { t.style.fontSize = (12 * u) + "px"; t.style.strokeWidth = (3 * u) + "px"; });
  }
  skaliereMarker();
  window.addEventListener("resize", skaliereMarker);
  [["ebene-brunnen", gBr], ["ebene-kuehl", gK], ["ebene-vorschlag", gV]].forEach(function (p) {
    var cb = document.getElementById(p[0]);
    function upd() { p[1].style.display = cb.checked ? "" : "none"; }
    cb.addEventListener("change", upd); upd();
  });

  /* Legende */
  var lg = document.getElementById("legende");
  el("span", { text: "Ab 65 ohne Brunnen in " + R_B + " m:" }, lg);
  var kl = el("span", { "class": "klassen" }, lg);
  var labels = ["0", "1 bis 100", "101 bis 250", "251 bis 500", "501 bis 1.000", "über 1.000"];
  var farben = ["var(--null)", "var(--k1)", "var(--k2)", "var(--k3)", "var(--k4)", "var(--k5)"];
  labels.forEach(function (t, i) {
    var k = el("span", { "class": "klasse" }, kl);
    var f = el("span", { "class": "feld" + (i === 0 ? " null" : "") }, k); f.style.background = farben[i];
    el("span", { "class": "wert", text: t }, k);
  });
  var sym = el("span", {}, lg);
  sym.innerHTML = '<span class="sym sym-brunnen" aria-hidden="true"></span> Trinkbrunnen in Betrieb (hohl: außer Betrieb) &nbsp; ' +
    '<span class="sym sym-kuehl" aria-hidden="true"></span> Kühler Raum &nbsp; <span class="sym sym-vorschlag" aria-hidden="true"></span> Suchraum (Nr. 1 bis 5 beschriftet)';

  /* Top 10 unter der Karte */
  var box = document.querySelector(".karte-box");
  var t10 = el("div", { "class": "top10" }, box);
  el("h3", { text: "Die zehn Planungsräume mit der größten Lücke" }, t10);
  var ol = el("ol", {}, t10);
  rangLuecke.slice(0, 10).forEach(function (p) {
    var li = el("li", {}, ol);
    var b = el("button", { type: "button", "class": "linkknopf", text: p.name + " (" + p.bezirk + ")" }, li);
    el("span", { text: ": " + n(p.luecke65) + " ab 65 ohne Brunnen, " + p.brunnen + " Brunnen im Planungsraum" }, li);
    b.addEventListener("click", function () { waehle(p.id, true); document.getElementById("details").focus(); });
  });

  /* Auswahl und Details */
  var sel = document.getElementById("plr-wahl");
  var nachBezirk = {};
  D.planungsraeume.forEach(function (p) { (nachBezirk[p.bez_nr + " " + p.bezirk] = nachBezirk[p.bez_nr + " " + p.bezirk] || []).push(p); });
  Object.keys(nachBezirk).sort().forEach(function (k) {
    var og = el("optgroup", { label: k.slice(3) }, sel);
    nachBezirk[k].sort(function (a, b) { return a.name.localeCompare(b.name, "de"); }).forEach(function (p) {
      el("option", { value: p.id, text: p.name }, og);
    });
  });
  sel.addEventListener("change", function () { if (sel.value) waehle(sel.value, false); });
  var zoomKnopf = document.getElementById("zoom"), gezoomt = false;
  function setzeAusschnitt() {
    if (gezoomt && aktiv) {
      var bb = bezPfade[plrById[aktiv].bezirk].getBBox(), pad = Math.max(bb.width, bb.height) * 0.06;
      var x0 = bb.x - pad, y0 = bb.y - pad, w0 = bb.width + 2 * pad, h0 = bb.height + 2 * pad, ar = K.breite / K.hoehe;
      /* Ausschnitt auf das Seitenverhältnis der Gesamtkarte erweitern, damit die Karte nicht springt */
      if (w0 / h0 < ar) { var nw = h0 * ar; x0 -= (nw - w0) / 2; w0 = nw; } else { var nh = w0 / ar; y0 -= (nh - h0) / 2; h0 = nh; }
      svg.setAttribute("viewBox", x0 + " " + y0 + " " + w0 + " " + h0);
      zoomKnopf.textContent = "Ganz Berlin zeigen";
    } else {
      svg.setAttribute("viewBox", "0 0 " + K.breite + " " + K.hoehe);
      zoomKnopf.textContent = aktiv ? "Auf " + plrById[aktiv].bezirk + " zoomen" : "Auf Bezirk zoomen";
    }
    skaliereMarker();
  }
  zoomKnopf.addEventListener("click", function () { gezoomt = !gezoomt; setzeAusschnitt(); });
  var det = document.getElementById("details");
  det.setAttribute("tabindex", "-1");
  var aktiv = null;
  function waehle(id, vonKarte) {
    var p = plrById[id]; if (!p) return;
    if (aktiv && pfade[aktiv]) pfade[aktiv].classList.remove("aktiv");
    aktiv = id;
    var path = pfade[id]; path.classList.add("aktiv"); gP.appendChild(path);
    if (vonKarte) sel.value = id;
    if (history.replaceState) history.replaceState(null, "", "#plr=" + id);
    zoomKnopf.disabled = false; setzeAusschnitt();
    var vs = vorschlagByPlr[id] || [];
    det.innerHTML = "";
    el("h3", { id: "details-titel", text: p.name }, det);
    el("p", { text: "Bezirksregion " + p.bzr + ", Bezirk " + p.bezirk }, det);
    var dl = el("dl", {}, det);
    [["Einwohner", n(p.einwohner)], ["davon ab 65", n(p.ab65)],
     ["Einwohner in hitzebelasteten Blöcken", pct(p.anteil_hitze)],
     ["Ab 65 in hitzebelasteten Blöcken", n(p.ab65_hitze)],
     ["davon ohne Brunnen in " + R_B + " m", n(p.luecke65)],
     ["Unter 6 dort ohne Brunnen in " + R_B + " m", n(p.lueckeu6)],
     ["Ab 65 dort ohne Kühlen Raum in " + n(R_K) + " m", n(p.luecke65_kuehl)],
     ["Trinkbrunnen in Betrieb im Planungsraum", n(p.brunnen)],
     ["Kühle Räume im Planungsraum", n(p.kuehlraeume)],
     ["Rang nach Lücke (1 = größte)", p.rang + " von " + D.planungsraeume.length]].forEach(function (r) {
      el("dt", { text: r[0] }, dl); el("dd", { text: r[1] }, dl);
    });
    if (vs.length) {
      el("p", { text: "Hier liegt " + vs.map(function (v) { return "Suchraum " + v.rang + " (" + n(v.neu_erreicht) + " Menschen neu erreicht)"; }).join(", ") + "." }, det);
    }
    if (p.einwohner === 0) el("p", { text: "In diesem Planungsraum sind keine Einwohner gemeldet." }, det);
  }
  var m = /plr=(\d{8})/.exec(location.hash);
  if (m && plrById[m[1]]) { sel.value = m[1]; waehle(m[1], false); }

  /* ---------- Tabellen ---------- */
  function tabelle(ziel, caption, spalten, zeilen) {
    var t = el("table", {}, ziel);
    el("caption", { text: caption }, t);
    var tr = el("tr", {}, el("thead", {}, t));
    var tb = el("tbody", {}, t);
    var sortKey = null, asc = true;
    spalten.forEach(function (s, i) {
      var th = el("th", { scope: "col", "class": s.zahl ? "zahl" : "" }, tr);
      var b = el("button", { type: "button", text: s.titel }, th);
      b.addEventListener("click", function () {
        asc = sortKey === i ? !asc : !s.zahl; sortKey = i;
        tr.querySelectorAll("th").forEach(function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", asc ? "ascending" : "descending");
        zeilen.sort(function (a, b2) {
          var x = s.wert(a), y = s.wert(b2);
          var c = typeof x === "number" ? x - y : String(x).localeCompare(String(y), "de");
          return asc ? c : -c;
        });
        fuelle();
      });
    });
    function fuelle() {
      tb.innerHTML = "";
      zeilen.forEach(function (z) {
        var r = el("tr", {}, tb);
        spalten.forEach(function (s, i) {
          var c = el(i === 0 ? "th" : "td", { "class": s.zahl ? "zahl" : "" }, r);
          if (i === 0) c.setAttribute("scope", "row");
          if (s.html) c.innerHTML = s.html(z); else c.textContent = s.anzeige ? s.anzeige(z) : s.wert(z);
        });
      });
    }
    fuelle();
    return t;
  }

  /* ---------- Bezirke: Balken ---------- */
  var bz = D.bezirke.filter(function (b) { return b.anteil_mit_brunnen !== null; })
    .sort(function (a, b) { return a.anteil_mit_brunnen - b.anteil_mit_brunnen; });
  var schlecht = bz[0], gut = bz[bz.length - 1];
  document.getElementById("bezirke-intro").textContent =
    "In " + schlecht.bezirk + " hat nur " + pct(schlecht.anteil_mit_brunnen) + " der älteren Menschen in hitzebelasteten Blöcken einen Trinkbrunnen in " + R_B +
    " m, in " + gut.bezirk + " sind es " + pct(gut.anteil_mit_brunnen) + ". Die meisten Betroffenen in absoluten Zahlen leben in " +
    D.bezirke.slice().sort(function (a, b) { return b.luecke65 - a.luecke65; })[0].bezirk + ".";
  (function balken() {
    var W = 760, L = 200, Rr = 60, Z = 32, B = 18, top = 26;
    var H = top + bz.length * Z + 8;
    var c = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "group",
      "aria-label": "Balkendiagramm: Anteil der Menschen ab 65 in hitzebelasteten Blöcken mit Trinkbrunnen in " + R_B + " m, je Bezirk. " +
        bz.map(function (b) { return b.bezirk + " " + pct(b.anteil_mit_brunnen); }).join(", ") }, document.getElementById("bezirke-chart"));
    var x = function (v) { return L + v * (W - L - Rr); };
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      sv("line", { x1: x(t), x2: x(t), y1: top - 6, y2: H - 8, "class": t === 0 ? "basis" : "raster" }, c);
      sv("text", { x: x(t), y: 14, "text-anchor": "middle", "class": "achse-text", text: pct(t) }, c);
    });
    bz.forEach(function (b, i) {
      var y = top + i * Z + (Z - B) / 2, w = Math.max(x(b.anteil_mit_brunnen) - L, 2);
      var g = sv("g", { "class": "zeile", tabindex: "0", role: "img",
        "aria-label": b.bezirk + ": " + pct(b.anteil_mit_brunnen) + " mit Brunnen in " + R_B + " m, " + n(b.ab65_hitze) + " ab 65 in hitzebelasteten Blöcken, " + b.brunnen + " Trinkbrunnen in Betrieb" }, c);
      sv("rect", { x: 0, y: top + i * Z, width: W, height: Z, "class": "zeilen-rahmen" }, g);
      sv("text", { x: L - 10, y: y + B / 2 + 5, "text-anchor": "end", text: b.bezirk, "font-size": 14 }, g);
      /* Balken: an der Basis eckig, am Datenende 4 px gerundet */
      var r = Math.min(4, w / 2);
      sv("path", { "class": "balken", d: "M" + L + " " + y + "h" + (w - r) + "a" + r + " " + r + " 0 0 1 " + r + " " + r +
        "v" + (B - 2 * r) + "a" + r + " " + r + " 0 0 1 " + (-r) + " " + r + "h" + (-(w - r)) + "z" }, g);
      sv("text", { x: L + w + 6, y: y + B / 2 + 5, text: pct(b.anteil_mit_brunnen), "font-size": 13 }, g);
      var tipText = "<strong>" + esc(b.bezirk) + "</strong>" + n(b.ab65_hitze) + " ab 65 in hitzebelasteten Blöcken<br>" +
          n(b.ab65_hitze - b.luecke65) + " davon mit Brunnen in " + R_B + " m<br>" + b.brunnen + " Trinkbrunnen in Betrieb";
      g.addEventListener("pointermove", function (ev) { zeigeTip(ev, tipText); });
      g.addEventListener("pointerleave", versteckeTip);
      g.addEventListener("focus", function () { zeigeTip(punktVon(g.querySelector(".balken")), tipText); });
      g.addEventListener("blur", versteckeTip);
    });
  })();
  tabelle(document.getElementById("bezirke-tabelle"), "Kennzahlen je Bezirk (Spaltenköpfe sortieren die Tabelle)", [
    { titel: "Bezirk", wert: function (b) { return b.bezirk; } },
    { titel: "Ab 65 in hitzebelasteten Blöcken", zahl: 1, wert: function (b) { return b.ab65_hitze; }, anzeige: function (b) { return n(b.ab65_hitze); } },
    { titel: "davon ohne Brunnen in " + R_B + " m", zahl: 1, wert: function (b) { return b.luecke65; }, anzeige: function (b) { return n(b.luecke65); } },
    { titel: "Anteil mit Brunnen", zahl: 1, wert: function (b) { return b.anteil_mit_brunnen || 0; }, anzeige: function (b) { return b.anteil_mit_brunnen === null ? "keine" : pct(b.anteil_mit_brunnen); } },
    { titel: "Unter 6 ohne Brunnen", zahl: 1, wert: function (b) { return b.lueckeu6; }, anzeige: function (b) { return n(b.lueckeu6); } },
    { titel: "Ab 65 ohne Kühlen Raum in " + n(R_K) + " m", zahl: 1, wert: function (b) { return b.luecke65_kuehl; }, anzeige: function (b) { return n(b.luecke65_kuehl); } },
    { titel: "Brunnen in Betrieb", zahl: 1, wert: function (b) { return b.brunnen; } },
    { titel: "Kühle Räume", zahl: 1, wert: function (b) { return b.kuehlraeume; } }
  ], D.bezirke.slice());

  /* ---------- Standortvorschläge: Kurve ---------- */
  var V = D.vorschlaege, letzte = V[V.length - 1];
  document.getElementById("vorschlag-intro").textContent =
    "Ein einfaches, nachvollziehbares Verfahren setzt nacheinander " + V.length + " neue Brunnen jeweils dorthin, wo sie die meisten hitzeempfindlichen Menschen neu in " + R_B +
    " m Reichweite bringen. Zusammen erreichen sie " + n(letzte.kumuliert) + " von " + n(S.empfindlich_hitze_ohne_brunnen) +
    " Menschen, die heute keinen Brunnen in der Nähe haben (" + pct(letzte.kumuliert / S.empfindlich_hitze_ohne_brunnen) + "). " +
    "Der erste Standort allein bringt " + n(V[0].neu_erreicht) + " Menschen neu in Reichweite. In seinem " + R_B + "-m-Umkreis wohnen insgesamt " +
    n(V[0].umkreis_empfindlich) + " hitzeempfindliche Menschen in hitzebelasteten Blöcken, bei einem heutigen Brunnen sind es im Median " + n(S.brunnen_reichweite_median) + ".";
  (function kurve() {
    var W = 760, H = 300, L = 64, Rr = 90, T = 16, Bm = 40;
    var pts = [{ k: 0, y: 0 }].concat(V.map(function (v) { return { k: v.rang, y: v.kumuliert }; }));
    var ymax = Math.ceil(letzte.kumuliert / 10000) * 10000;
    var x = function (k) { return L + k / V.length * (W - L - Rr); };
    var y = function (v) { return T + (1 - v / ymax) * (H - T - Bm); };
    var c = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", tabindex: "0", "class": "fokusbar",
      "aria-describedby": "kurve-hilfe",
      "aria-label": "Liniendiagramm: Mit 1, 5, 10 und " + V.length + " neuen Brunnen werden " +
        [1, 5, 10, V.length].map(function (k) { return n(V[k - 1].kumuliert); }).join(", ") + " hitzeempfindliche Menschen neu erreicht." }, document.getElementById("kurve"));
    for (var t = 0; t <= ymax; t += ymax / 4) {
      sv("line", { x1: L, x2: W - Rr, y1: y(t), y2: y(t), "class": t === 0 ? "basis" : "raster" }, c);
      sv("text", { x: L - 8, y: y(t) + 4, "text-anchor": "end", "class": "achse-text", text: n(t) }, c);
    }
    [0, 5, 10, 15, 20, 25].filter(function (k) { return k <= V.length; }).forEach(function (k) {
      sv("text", { x: x(k), y: H - Bm + 18, "text-anchor": "middle", "class": "achse-text", text: k }, c);
    });
    sv("text", { x: (L + W - Rr) / 2, y: H - 4, "text-anchor": "middle", "class": "achse-text", text: "Anzahl neuer Brunnen" }, c);
    var d = pts.map(function (p, i) { return (i ? "L" : "M") + x(p.k).toFixed(1) + " " + y(p.y).toFixed(1); }).join("");
    sv("path", { d: d + "L" + x(V.length) + " " + y(0) + "L" + x(0) + " " + y(0) + "z", "class": "flaeche" }, c);
    sv("path", { d: d, "class": "linie" }, c);
    pts.slice(1).forEach(function (p) { sv("circle", { cx: x(p.k), cy: y(p.y), r: 4, "class": "punkt" }, c); });
    sv("text", { x: x(V.length) + 8, y: y(letzte.kumuliert) + 5, text: n(letzte.kumuliert), "font-size": 14, "font-weight": 600 }, c);
    var kreuz = sv("line", { y1: T, y2: H - Bm, "class": "fadenkreuz", visibility: "hidden" }, c);
    var treffer = sv("rect", { x: L, y: T, width: W - L - Rr, height: H - T - Bm, fill: "transparent" }, c);
    var status = el("p", { "class": "sr-only", "aria-live": "polite" }, document.getElementById("kurve"));
    var hilfe = el("p", { "class": "sr-only", id: "kurve-hilfe", text: "Mit den Pfeiltasten links und rechts die Schritte durchgehen." }, document.getElementById("kurve"));
    var kAktiv = 0;
    function zeigeSchritt(k, ev) {
      var v = V[k - 1];
      kAktiv = k;
      kreuz.setAttribute("x1", x(k)); kreuz.setAttribute("x2", x(k)); kreuz.setAttribute("visibility", "visible");
      if (!ev) {
        var box = c.getBoundingClientRect();
        ev = { clientX: box.left + x(k) * box.width / W, clientY: box.top + y(v.kumuliert) * box.height / H };
      }
      zeigeTip(ev, "<strong>" + k + " neue Brunnen</strong>" + n(v.kumuliert) + " Menschen neu erreicht<br>Nr. " + k + ": " + esc(v.planungsraum) + " (+" + n(v.neu_erreicht) + ")");
      return v;
    }
    function verstecke() { kreuz.setAttribute("visibility", "hidden"); versteckeTip(); }
    treffer.addEventListener("pointermove", function (ev) {
      var box = c.getBoundingClientRect(), sx = (ev.clientX - box.left) * W / box.width;
      zeigeSchritt(Math.max(1, Math.min(V.length, Math.round((sx - L) / (W - L - Rr) * V.length))), ev);
    });
    treffer.addEventListener("pointerleave", verstecke);
    c.addEventListener("keydown", function (ev) {
      var k = kAktiv || 0;
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") k = Math.min(V.length, k + 1);
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") k = Math.max(1, k - 1);
      else if (ev.key === "Home") k = 1;
      else if (ev.key === "End") k = V.length;
      else if (ev.key === "Escape") { verstecke(); return; }
      else return;
      ev.preventDefault();
      var v = zeigeSchritt(k);
      status.textContent = k + " neue Brunnen: " + n(v.kumuliert) + " Menschen neu erreicht. Nummer " + k + ": " + v.planungsraum + ", plus " + n(v.neu_erreicht) + ".";
    });
    c.addEventListener("blur", function () { kAktiv = 0; verstecke(); });
  })();
  tabelle(document.getElementById("vorschlag-tabelle"), "Die " + V.length + " Suchräume für neue Trinkbrunnen", [
    { titel: "Rang", zahl: 1, wert: function (v) { return v.rang; } },
    { titel: "Planungsraum", wert: function (v) { return v.planungsraum; } },
    { titel: "Bezirk", wert: function (v) { return v.bezirk; } },
    { titel: "Neu erreicht", zahl: 1, wert: function (v) { return v.neu_erreicht; }, anzeige: function (v) { return n(v.neu_erreicht); } },
    { titel: "davon ab 65", zahl: 1, wert: function (v) { return v.neu_ab65; }, anzeige: function (v) { return n(v.neu_ab65); } },
    { titel: "Heute bis zum nächsten Brunnen", zahl: 1, wert: function (v) { return v.abstand_heute_m; }, anzeige: function (v) { return n(v.abstand_heute_m) + " m"; } },
    { titel: "Lage", wert: function (v) { return v.lat; }, html: function (v) {
      return '<a href="https://www.openstreetmap.org/?mlat=' + v.lat + "&mlon=" + v.lon + "#map=17/" + v.lat + "/" + v.lon +
        '" rel="noopener">Karte<span class="sr-only"> für Suchraum ' + v.rang + "</span></a>"; } }
  ], V.slice());

  /* ---------- Kühle Räume ---------- */
  var kmin = D.bezirke.slice().sort(function (a, b) { return a.kuehlraeume - b.kuehlraeume; })[0];
  var kmax = D.bezirke.slice().sort(function (a, b) { return b.kuehlraeume - a.kuehlraeume; })[0];
  var kt = document.getElementById("kuehl-text");
  [
    "Kühle Räume sind Orte, an denen man sich bei Hitze aufhalten kann: Bibliotheken, Kirchen, Stadtteilzentren. Der Datensatz nennt " + S.kuehlraeume +
      " solcher Räume, " + S.kuehlraeume_rollstuhlgerecht + " davon rollstuhlgerecht.",
    "Hitze macht kein Wochenende. Nach den Öffnungszeiten im Datensatz haben aber nur " + S.kuehlraeume_wochenende + " der " + S.kuehlraeume +
      " Räume samstags oder sonntags offen, sonntags " + S.kuehlraeume_sonntag + ". Bei " + S.kuehlraeume_tage_unklar + " Räumen lassen sich die Tage nicht aus dem Text lesen.",
    n(S.ab65_hitze_ohne_kuehlraum) + " Menschen ab 65 in hitzebelasteten Blöcken haben keinen Kühlen Raum in " + n(R_K) + " m Luftlinie. " +
      "Die Zahl der gemeldeten Räume unterscheidet sich stark zwischen den Bezirken: von " + kmin.kuehlraeume + " in " + kmin.bezirk +
      " bis " + kmax.kuehlraeume + " in " + kmax.bezirk + ". Ob das an fehlenden Räumen oder an fehlenden Meldungen liegt, lässt sich aus den offenen Daten nicht sagen."
  ].forEach(function (t) { el("p", { text: t }, kt); });

  /* ---------- Methode ---------- */
  var me = document.getElementById("methode");
  [
    "Grundlage sind fünf Datensätze von daten.berlin.de, abgerufen über die offenen WFS-Schnittstellen des Landes Berlin. Für jeden bewohnten Block aus der Einwohnerdichte 2025 (" +
      n(S.bloecke_bewohnt) + " Blöcke, " + n(S.einwohner) + " Einwohner, mit Altersgruppen) nimmt die Auswertung einen Punkt innerhalb des Blocks.",
    "Diesen Punkt verknüpft sie über den Blockschlüssel mit der bioklimatischen Gesamtbewertung der Planungshinweiskarte Stadtklima 2022. Für " +
      pct(S.anteil_einwohner_mit_hitzebewertung) + " der Einwohner gibt es eine Bewertung; „ungünstig“ und „sehr ungünstig“ gelten hier als hitzebelastet.",
    "Dann misst sie die Luftlinie zum nächsten Trinkbrunnen in Betrieb (" + S.brunnen_in_betrieb + " von " + S.brunnen_gesamt +
      " Brunnen; die übrigen sind laut Datensatz derzeit außer Betrieb) und zum nächsten Kühlen Raum. Die Grenze von " + R_B +
      " m entspricht dem größten Einzugsbereich, den der Umweltatlas für wohnungsnahe Grünanlagen ansetzt. Für Kühle Räume gilt " + n(R_K) + " m.",
    "Hitzeempfindlich heißt hier: Menschen ab 65 und Kinder unter 6 Jahren. Alle Werte werden auf die 542 Planungsräume (LOR 2021) und die 12 Bezirke summiert.",
    "Die Suchräume entstehen mit einem gierigen Maximum-Coverage-Verfahren: Kandidaten sind die Punkte aller hitzebelasteten Wohnblöcke. In jeder Runde gewinnt der Kandidat, der die meisten noch nicht versorgten hitzeempfindlichen Menschen in " +
      R_B + " m erreicht. Die Berechnung ist ein Python-Skript (numpy, scipy, shapely) und liegt mit Tests im Quellcode."
  ].forEach(function (t) { el("p", { text: t }, me); });
  var gr = document.getElementById("grenzen");
  [
    "Luftlinie ist kürzer als der echte Fußweg. Wer an einer breiten Straße, an Bahngleisen oder am Wasser wohnt, läuft oft weiter. Für sich genommen macht das die Lücke eher kleiner, als sie ist.",
    "Ein Block wird durch einen Punkt vertreten. Bei großen Blöcken kann ein Teil der Bewohner näher oder weiter weg wohnen.",
    "Die Hitzebewertung stammt von 2022, die Einwohnerzahlen aus der Einwohnerdichte 2025, die Brunnen und Kühlen Räume vom Abrufdatum. Spätere Änderungen sind nicht enthalten.",
    "Trinkbrunnen laufen von Mai bis Oktober. Ob ein Brunnen gerade defekt ist, weiß nur der aktuelle Datensatz.",
    "Kühle Räume werden von den Bezirken gemeldet; die Liste kann unvollständig sein. Öffnungszeiten werden aus Freitext gelesen.",
    "Die Suchräume ersetzen keine Standortplanung: Leitungen, Gehwegbreite, Eigentum und Denkmalschutz sind in den offenen Daten nicht enthalten."
  ].forEach(function (t) { el("li", { text: t }, gr); });
  tabelle(document.getElementById("sensitivitaet"), "Menschen ab 65 in hitzebelasteten Blöcken ohne Trinkbrunnen, je nach Entfernungsgrenze", [
    { titel: "Grenze (Luftlinie)", zahl: 1, wert: function (s) { return s.radius_m; }, anzeige: function (s) { return n(s.radius_m) + " m"; } },
    { titel: "Ab 65 ohne Brunnen", zahl: 1, wert: function (s) { return s.ab65_ohne; }, anzeige: function (s) { return n(s.ab65_ohne); } },
    { titel: "Anteil", zahl: 1, wert: function (s) { return s.anteil; }, anzeige: function (s) { return pct(s.anteil); } },
    { titel: "Unter 6 ohne Brunnen", zahl: 1, wert: function (s) { return s.unter6_ohne; }, anzeige: function (s) { return n(s.unter6_ohne); } }
  ], D.sensitivitaet.slice());
  var ql = document.getElementById("quellen");
  D.quellen.forEach(function (q) {
    var li = el("li", {}, ql);
    el("a", { href: q.portal, text: q.title }, li);
    el("span", { text: ": " + q.credit + ". Lizenz: " + q.license + ". Abruf über " + q.wfs }, li);
  });
})();
