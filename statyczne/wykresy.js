"use strict";
/* Wykresy, boiska i animacje ćwiczeń. Czysty SVG, bez zewnętrznych bibliotek. */
(() => {
  const K = { dom: "#338ced", gosc: "#e76624", trzeci: "#00a888", siatka: "#242424", os: "#4a4a4a", cichy: "#8d8d8d", jasny: "#f3f3f3" };
  const SERIE = [K.dom, K.gosc, K.trzeci];
  const NS = "http://www.w3.org/2000/svg";
  const l = (x, m = 2) => Number(x).toFixed(m).replace(".", ",").replace("-", "\u2212");

  const el = (nazwa, atr = {}, rodzic, tekst) => {
    const e = document.createElementNS(NS, nazwa);
    for (const [k, v] of Object.entries(atr)) e.setAttribute(k, v);
    if (tekst !== undefined) e.textContent = tekst;
    if (rodzic) rodzic.append(e);
    return e;
  };
  const html = (nazwa, atr = {}, rodzic, tekst) => {
    const e = document.createElement(nazwa);
    for (const [k, v] of Object.entries(atr)) k === "style" ? (e.style.cssText = v) : e.setAttribute(k, v);
    if (tekst !== undefined) e.textContent = tekst;
    if (rodzic) rodzic.append(e);
    return e;
  };
  const svg = (w, h, opis, rodzic) => el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": opis }, rodzic);

  /* --- dymek z wartością: mysz, dotyk i klawiatura --- */
  let dymek;
  const pokaz = (e, t) => {
    dymek ??= html("div", { class: "dymek", role: "status" }, document.body);
    dymek.hidden = false;
    dymek.textContent = t;
    const r = e.clientX !== undefined && e.type !== "focus" ? { x: e.clientX, y: e.clientY } : (() => { const b = e.target.getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y }; })();
    const b = dymek.getBoundingClientRect();
    dymek.style.left = Math.max(6, Math.min(innerWidth - b.width - 6, r.x + 12)) + "px";
    dymek.style.top = (r.y - b.height - 12 < 4 ? r.y + 18 : r.y - b.height - 12) + "px";
  };
  const schowaj = () => { if (dymek) dymek.hidden = true; };
  const opisz = (e, t) => {
    e.setAttribute("tabindex", "0");
    e.setAttribute("aria-label", t.replace(/\n/g, ", "));
    e.style.outlineOffset = "2px";
    for (const z of ["pointerenter", "pointermove", "pointerdown", "focus"]) e.addEventListener(z, x => pokaz(x, t));
    for (const z of ["pointerleave", "blur"]) e.addEventListener(z, schowaj);
  };
  addEventListener("scroll", schowaj, { passive: true });

  const legenda = (gdzie, lista, okrag) => {
    const d = html("div", { class: "legenda" }, gdzie);
    lista.forEach(([n, k]) => html("span", { style: `--k:${k}`, ...(okrag ? { class: "okrag" } : {}) }, d, n));
  };
  const kroki = (min, max, ile) => {
    const s = (max - min) / ile || 1, p = 10 ** Math.floor(Math.log10(s));
    const k = [1, 2, 2.5, 5, 10].map(m => m * p).find(x => x >= s);
    const w = [];
    for (let v = Math.ceil(min / k - 1e-9) * k; v <= max + 1e-9; v += k) w.push(Math.abs(v) < 1e-9 ? 0 : +v.toFixed(6));
    return { w, m: Number.isInteger(k) ? 0 : Number.isInteger(+(k * 10).toFixed(6)) ? 1 : 2 };
  };
  const tabela = (gdzie, naglowki, wiersze) => {
    const d = html("details", {}, gdzie);
    html("summary", {}, d, "Dane w tabeli");
    const t = html("table", { class: "dane" }, html("div", { class: "przewijaj" }, d));
    const tr = html("tr", {}, html("thead", {}, t));
    naglowki.forEach(n => html("th", { scope: "col" }, tr, n));
    const b = html("tbody", {}, t);
    wiersze.forEach(w => { const r = html("tr", {}, b); w.forEach((x, i) => html(i ? "td" : "th", i ? {} : { scope: "row" }, r, x)); });
  };

  /* --- xG w czasie meczu --- */
  const os_xg = (box, d, W) => {
    legenda(box, [[d.dom, K.dom], [d.gosc, K.gosc]]);
    const H = W < 500 ? 280 : 340, L = 34, P = 14, G = 26, D = 30;
    const maks = Math.max(1, ...d.linia_dom.map(p => p[1]), ...d.linia_gosc.map(p => p[1])) * 1.08;
    const X = m => L + (W - L - P) * Math.min(m, 97) / 97, Y = v => H - D - (H - D - G) * v / maks;
    const s = svg(W, H, `Narastające xG: ${d.dom} i ${d.gosc}`, box);
    const k = kroki(0, maks, 4);
    k.w.forEach(v => { el("line", { x1: L, x2: W - P, y1: Y(v), y2: Y(v), stroke: v ? K.siatka : K.os }, s); el("text", { x: L - 7, y: Y(v) + 4, "text-anchor": "end" }, s, l(v, k.m)); });
    [0, 15, 30, 45, 60, 75, 90].forEach(m => el("text", { x: X(m), y: H - 9, "text-anchor": "middle" }, s, m + "'"));
    el("line", { x1: X(45), x2: X(45), y1: G, y2: H - D, stroke: K.os, "stroke-dasharray": "2 4" }, s);
    (d.czerwone || []).forEach(c => {
      const g = el("g", {}, s);
      el("line", { x1: X(c.m), x2: X(c.m), y1: G - 6, y2: H - D, stroke: K.jasny, "stroke-dasharray": "5 4" }, g);
      el("rect", { x: X(c.m) - 4, y: G - 20, width: 9, height: 13, fill: "#e5383b", stroke: "#fff" }, g);
      opisz(g, `Czerwona kartka, ${c.m}. minuta\n${c.kto || (c.d ? d.dom : d.gosc)}`);
    });
    const linia = (p, kol) => el("path", { d: p.map((q, i) => i ? `H${X(q[0])}V${Y(q[1])}` : `M${X(q[0])} ${Y(q[1])}`).join(""), fill: "none", stroke: kol, "stroke-width": 2.5, "stroke-linejoin": "round" }, s);
    linia(d.linia_gosc, K.gosc); linia(d.linia_dom, K.dom);
    const wart = (p, m) => p.filter(q => q[0] <= m + .95).at(-1)[1];
    d.gole.forEach(g => {
      const kol = g.d ? K.dom : K.gosc, y = Y(wart(g.d ? d.linia_dom : d.linia_gosc, g.m));
      const c = el("g", {}, s);
      el("circle", { cx: X(g.m), cy: y, r: 7, fill: kol, stroke: "#000", "stroke-width": 2 }, c);
      el("text", { x: X(g.m), y: y - 13, "text-anchor": "middle", class: "jasny" }, c, g.stan);
      opisz(c, `Gol na ${g.stan}, ${g.m}. minuta\n${g.sam ? "gol samobójczy" : g.kto || (g.d ? d.dom : d.gosc)}`);
    });
    tabela(box, ["Minuta", "Drużyna", "Gol", "Stan"], d.gole.map(g => [g.m + "'", g.d ? d.dom : d.gosc, g.sam ? "samobójczy" : g.kto, g.stan]));
  };

  /* --- boisko: połowa z bramką u góry, w metrach --- */
  const polowa = (s, gl = 52.5) => {
    const o = { fill: "none", stroke: "#4a4a4a", "stroke-width": .35 };
    el("rect", { x: 0, y: 0, width: 68, height: gl, ...o }, s);
    el("rect", { x: 13.84, y: 0, width: 40.32, height: 16.5, ...o }, s);
    el("rect", { x: 24.84, y: 0, width: 18.32, height: 5.5, ...o }, s);
    el("rect", { x: 30.34, y: -1.8, width: 7.32, height: 1.8, ...o, stroke: "#8a8a8a" }, s);
    el("circle", { cx: 34, cy: 11, r: .4, fill: "#8a8a8a" }, s);
    el("path", { d: "M26.7 16.5A9.15 9.15 0 0 0 41.3 16.5", ...o }, s);
    if (gl > 50) el("path", { d: `M24.85 ${gl}A9.15 9.15 0 0 1 43.15 ${gl}`, ...o }, s);
  };
  const mapa_strzalow = (box, d) => {
    const w = html("div", { class: "pola" }, box);
    for (const dom of [true, false]) {
      const lista = d.strzaly.filter(x => x.d === dom), kol = dom ? K.dom : K.gosc, n = dom ? d.dom : d.gosc;
      const pole = html("div", {}, w), h = html("h4", {}, pole);
      html("span", {}, h, n);
      html("span", { class: "l" }, h, `${lista.length} strz. / ${l(lista.reduce((a, x) => a + x.xg, 0))} xG`);
      const s = el("svg", { viewBox: "-1 -3 70 44", role: "img", "aria-label": `Strzały: ${n}` }, pole);
      polowa(s, 40);
      lista.sort((a, b) => b.xg - a.xg).forEach(x => {
        const c = el("circle", { cx: 68 * (1 - x.y / 100), cy: Math.min(105 * (1 - x.x / 100), 39), r: .55 + 2.7 * Math.sqrt(x.xg), fill: x.g ? kol : "#000", "fill-opacity": x.g ? 1 : .45, stroke: x.g ? "#fff" : kol, "stroke-width": x.g ? .4 : .45 }, s);
        opisz(c, `${x.kto || n}, ${x.m}. minuta\n${x.g ? "Gol" : "Bez gola"}, ${l(x.xg)} xG\n${x.s}`);
      });
    }
    tabela(box, ["Minuta", "Drużyna", "Zawodnik", "xG", "Gol", "Akcja"], [...d.strzaly].sort((a, b) => a.m - b.m).map(x => [x.m + "'", x.d ? d.dom : d.gosc, x.kto, l(x.xg), x.g ? "tak" : "", x.s]));
  };

  /* --- rozrzut --- */
  const rozrzut = (box, d, W) => {
    const waski = W < 560, H = waski ? W * 1.02 : Math.min(520, W * .62), L = 58, P = 18, G = 16, D = 46;
    const xs = d.punkty.map(p => p.x), ys = d.punkty.map(p => p.y);
    let [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    if (d.przekatna) { const m = Math.max(1, -x0, x1, -y0, y1); x0 = y0 = -m; x1 = y1 = m; }
    const mx = (x1 - x0 || 1) * .08, my = (y1 - y0 || 1) * .1; x0 -= mx; x1 += mx; y0 -= my; y1 += my;
    const X = v => L + (W - L - P) * (v - x0) / (x1 - x0), Y = v => { const t = (v - y0) / (y1 - y0); return G + (H - G - D) * (d.odwroc_y ? t : 1 - t); };
    const s = svg(W, H, `${d.os_x} i ${d.os_y}`, box), kx = kroki(x0, x1, waski ? 4 : 7), ky = kroki(y0, y1, 5);
    kx.w.forEach(v => { el("line", { x1: X(v), x2: X(v), y1: G, y2: H - D, stroke: K.siatka }, s); el("text", { x: X(v), y: H - D + 17, "text-anchor": "middle" }, s, l(v, kx.m)); });
    ky.w.forEach(v => { el("line", { x1: L, x2: W - P, y1: Y(v), y2: Y(v), stroke: K.siatka }, s); el("text", { x: L - 7, y: Y(v) + 4, "text-anchor": "end" }, s, l(v, ky.m)); });
    if (d.przekatna) el("line", { x1: X(x0), y1: Y(x0), x2: X(x1), y2: Y(x1), stroke: K.cichy, "stroke-dasharray": "4 5" }, s);
    else { const sr = a => a.reduce((q, w) => q + w, 0) / a.length; el("line", { x1: X(sr(xs)), x2: X(sr(xs)), y1: G, y2: H - D, stroke: K.cichy, "stroke-dasharray": "4 5" }, s); el("line", { x1: L, x2: W - P, y1: Y(sr(ys)), y2: Y(sr(ys)), stroke: K.cichy, "stroke-dasharray": "4 5" }, s); }
    el("text", { x: L, y: H - 8, class: "nazwa" }, s, d.os_x + " \u2192");
    el("text", { x: 13, y: H - D, class: "nazwa", transform: `rotate(-90 13 ${H - D})` }, s, (d.odwroc_y ? "\u2190 " : "") + d.os_y + (d.odwroc_y ? "" : " \u2192"));
    const zajete = [];
    const wolne = b => b[0] > L - 2 && b[2] < W && b[1] > 0 && b[3] < H - D + 2 && !zajete.some(z => b[0] < z[2] && b[2] > z[0] && b[1] < z[3] && b[3] > z[1]);
    d.punkty.forEach(p => zajete.push([X(p.x) - 6, Y(p.y) - 6, X(p.x) + 6, Y(p.y) + 6]));
    [...d.punkty].sort((a, b) => b.w - a.w).forEach(p => {
      const g = el("g", {}, s), x = X(p.x), y = Y(p.y), t = p.w && !waski && !d.przekatna ? p.n : p.s, w = t.length * (p.w ? 8 : 7.4) + 4;
      for (const [dx, dy, a] of [[10, 4, "start"], [-10, 4, "end"], [0, -11, "middle"], [0, 20, "middle"]]) {
        const lx = x + dx - (a === "end" ? w : a === "middle" ? w / 2 : 0), b = [lx, y + dy - 11, lx + w, y + dy + 3];
        if (wolne(b)) { zajete.push(b); el("text", { x: x + dx, y: y + dy, "text-anchor": a, ...(p.w ? { class: "jasny", "font-weight": 700 } : {}) }, g, t); break; }
      }
      el("circle", { cx: x, cy: y, r: p.w ? 7 : 5, fill: p.w ? K.dom : "#6f6f6f", stroke: "#000", "stroke-width": 2 }, g);
      opisz(g, `${p.n}\n${d.przekatna ? "Różnica xG" : d.os_x}: ${l(p.x)}\n${d.przekatna ? "Różnica bramek" : d.os_y}: ${l(p.y, d.przekatna ? 0 : 2)}${p.r !== undefined ? `\nAnomaly Score: ${l(p.r, 0)}` : ""}`);
    });
    if (!d.przekatna) tabela(box, ["Drużyna", d.os_x, d.os_y], [...d.punkty].sort((a, b) => b.x - a.x).map(p => [p.n, l(p.x), l(p.y)]));
  };

  /* --- linie --- */
  const trend = (box, d, W) => {
    if (d.serie.length > 1) legenda(box, d.serie.map((s, i) => [s.n, SERIE[i]]));
    const H = W < 500 ? 260 : 310, L = 42, P = 40, G = 18, D = 34, n = d.etykiety.length, w = d.serie.flatMap(s => s.w), m = d.miejsca ?? 2;
    let y0 = Math.min(0, ...w), y1 = d.maks ?? Math.max(...w) * 1.12;
    const X = i => L + (W - L - P) * (n > 1 ? i / (n - 1) : .5), Y = v => H - D - (H - D - G) * (v - y0) / (y1 - y0 || 1);
    const s = svg(W, H, d.serie.map(x => x.n).join(", "), box), k = kroki(y0, y1, 4);
    k.w.forEach(v => { el("line", { x1: L, x2: W - P, y1: Y(v), y2: Y(v), stroke: v ? K.siatka : K.os }, s); el("text", { x: L - 7, y: Y(v) + 4, "text-anchor": "end" }, s, l(v, k.m)); });
    const co = Math.ceil(n / Math.max(2, Math.floor((W - L - P) / 64)));
    d.etykiety.forEach((e, i) => { if ((n - 1 - i) % co === 0) el("text", { x: X(i), y: H - 10, "text-anchor": "middle" }, s, e.replace("mecz ", "")); });
    const konce = d.serie.map(x => Y(x.w.at(-1))), podpisy = [...konce];
    // etykiety na końcach linii nie mogą na siebie wchodzić
    const kol = konce.map((_, i) => i).sort((a, b) => konce[a] - konce[b]);
    kol.forEach((j, i) => { if (i) podpisy[j] = Math.max(podpisy[j], podpisy[kol[i - 1]] + 15); });
    const nadmiar = Math.max(0, podpisy[kol.at(-1)] - (H - D)); kol.forEach(j => { podpisy[j] -= nadmiar; });
    d.serie.forEach((x, j) => {
      el("path", { d: x.w.map((v, i) => `${i ? "L" : "M"}${X(i)} ${Y(v)}`).join(""), fill: "none", stroke: SERIE[j], "stroke-width": 2.5, "stroke-linejoin": "round" }, s);
      el("circle", { cx: X(n - 1), cy: konce[j], r: 5, fill: SERIE[j], stroke: "#000", "stroke-width": 2 }, s);
      el("text", { x: X(n - 1) + 9, y: podpisy[j] + 4, class: "jasny" }, s, l(x.w.at(-1), m));
    });
    const krok = n > 1 ? (W - L - P) / (n - 1) : W;
    d.etykiety.forEach((e, i) => opisz(el("rect", { x: X(i) - krok / 2, y: G, width: krok, height: H - D - G, fill: "transparent" }, s), [e, ...d.serie.map(x => `${x.n}: ${l(x.w[i], m)}`)].join("\n")));
    tabela(box, ["", ...d.serie.map(x => x.n)], d.etykiety.map((e, i) => [e, ...d.serie.map(x => l(x.w[i], m))]));
  };

  /* --- słupki parami --- */
  const slupki = (box, d, W) => {
    legenda(box, d.serie.map((s, i) => [s, SERIE[i]]));
    const lw = Math.min(130, Math.max(122, W * .3)), wys = 22, blok = d.serie.length * (wys + 2) + 20, H = d.grupy.length * blok, w = d.grupy.flatMap(g => g.w);
    const min = Math.min(0, ...w), maks = Math.max(0, ...w), P = 52, L = lw + (min < 0 ? 62 : 0), X = v => L + (W - L - P) * (v - min) / (maks - min || 1);
    const s = svg(W, H, d.grupy.map(g => g.n).join(", "), box);
    d.grupy.forEach((g, i) => {
      const y = i * blok + 8;
      el("text", { x: 0, y: y + (blok - 20) / 2 + 4, class: "nazwa jasny" }, s, g.n);
      g.w.forEach((v, j) => {
        const a = X(Math.min(0, v)), b = X(Math.max(0, v)), r = el("rect", { x: a, y: y + j * (wys + 2), width: Math.max(b - a, 1.5), height: wys, fill: SERIE[j] }, s);
        opisz(r, `${g.n}\n${d.serie[j]}: ${l(v, Number.isInteger(v) ? 0 : 2)}`);
        el("text", { x: v < 0 ? a - 6 : b + 6, y: y + j * (wys + 2) + 15, "text-anchor": v < 0 ? "end" : "start", class: "jasny" }, s, l(v, Number.isInteger(v) ? 0 : Math.abs(v) >= 10 ? 1 : 2));
      });
    });
    el("line", { x1: X(0), x2: X(0), y1: 0, y2: H - 6, stroke: K.cichy }, s);
    tabela(box, ["", ...d.serie], d.grupy.map(g => [g.n, ...g.w.map(v => l(v))]));
  };

  /* --- składniki oceny --- */
  const skladniki = (box, d, W) => {
    const wiersz = 46, H = d.czesci.length * wiersz + 8, P = 74, mx = Math.max(...d.czesci.map(c => c.max)), s = svg(W, H, `Anomaly Score ${l(d.wynik, 0)}`, box);
    d.czesci.forEach((c, i) => {
      const y = i * wiersz;
      el("text", { x: 0, y: y + 14, class: "nazwa jasny" }, s, c.n);
      el("rect", { x: 0, y: y + 22, width: (W - P) * c.max / mx, height: 12, fill: "#262626" }, s);
      el("rect", { x: 0, y: y + 22, width: (W - P) * c.w / mx, height: 12, fill: K.jasny }, s);
      el("text", { x: (W - P) * c.max / mx + 9, y: y + 33, class: "jasny" }, s, `${l(c.w, 0)} z ${c.max}`);
    });
  };

  /* --- bilans przez lata z paskiem obecności --- */
  const obecnosc = (box, d, W) => {
    const H = W < 500 ? 280 : 330, L = 42, P = 12, G = 14, D = 58, n = d.punkty.length, w = d.punkty.map(p => p.w), y0 = Math.min(0, ...w) - .1, y1 = Math.max(0, ...w) + .1;
    const X = i => L + (W - L - P) * i / (n - 1), Y = v => H - D - (H - D - G) * (v - y0) / (y1 - y0), s = svg(W, H, `Bilans xG i obecność: ${d.zawodnik}`, box), k = kroki(y0, y1, 4);
    k.w.forEach(v => { el("line", { x1: L, x2: W - P, y1: Y(v), y2: Y(v), stroke: v ? K.siatka : K.cichy }, s); el("text", { x: L - 7, y: Y(v) + 4, "text-anchor": "end" }, s, l(v, k.m)); });
    el("path", { d: w.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(""), fill: "none", stroke: K.dom, "stroke-width": 2 }, s);
    const sz = (W - L - P) / n;
    d.punkty.forEach((p, i) => { el("rect", { x: X(i) - sz / 2, y: H - D + 12, width: Math.max(sz + .3, 1), height: 14, fill: p.min >= 60 ? K.trzeci : p.min > 0 ? "#0a5a4a" : "#262626" }, s); });
    let rok = "";
    d.punkty.forEach((p, i) => { const r = p.d.slice(0, 4); if (r !== rok) { rok = r; if (i && (W > 560 || r % 2 === 0)) { el("line", { x1: X(i), x2: X(i), y1: G, y2: H - D, stroke: K.siatka }, s); el("text", { x: X(i), y: H - 12, "text-anchor": "middle" }, s, r); } } });
    const co = Math.max(1, Math.round(n / 60));
    for (let i = 0; i < n; i += co) { const p = d.punkty[i]; opisz(el("rect", { x: X(i) - sz * co / 2, y: G, width: sz * co, height: H - D + 12, fill: "transparent" }, s), `${p.d}\nŚrednia z 10 meczów: ${l(p.w)}\nMinuty w tym meczu: ${p.min}`); }
    legenda(box, [["Średni bilans xG drużyny", K.dom], ["Grał co najmniej 60 minut", K.trzeci], ["Grał krócej", "#0a5a4a"], ["Nie grał", "#262626"]]);
  };

  /* --- przewaga minuta po minucie --- */
  const momentum = (box, d, W) => {
    legenda(box, [[d.dom, K.dom], [d.gosc, K.gosc]]);
    const H = W < 500 ? 250 : 290, L = 8, P = 8, G = 34, D = 40, mx = Math.max(10, ...d.wartosci.map(v => Math.abs(v[1]))), mm = Math.max(90, ...d.wartosci.map(v => v[0]));
    const X = m => L + (W - L - P) * m / (mm + 1), sr = G + (H - G - D) / 2, Y = v => sr - (H - G - D) / 2 * v / mx, sz = (W - L - P) / (mm + 1);
    const s = svg(W, H, `Przewaga: ${d.dom} i ${d.gosc}`, box);
    d.wartosci.forEach(([m, v]) => { const r = el("rect", { x: X(m - 1) + .5, width: Math.max(1, sz - 1), y: Math.min(sr, Y(v)), height: Math.max(1, Math.abs(Y(v) - sr)), fill: v >= 0 ? K.dom : K.gosc }, s); opisz(r, `${Math.ceil(m)}. minuta\nPrzewaga: ${v === 0 ? "brak" : v > 0 ? d.dom : d.gosc}`); r.removeAttribute("tabindex"); });
    el("line", { x1: L, x2: W - P, y1: sr, y2: sr, stroke: K.cichy }, s);
    [0, 15, 30, 45, 60, 75, 90].forEach(m => el("text", { x: Math.max(12, Math.min(W - 14, X(m))), y: H - 8, "text-anchor": "middle" }, s, m + "'"));
    d.zdarzenia.forEach(z => {
      const x = X(z.m) - sz / 2, y = z.d ? G - 14 : H - D + 13, g = el("g", {}, s);
      el("line", { x1: x, x2: x, y1: z.d ? G - 6 : sr, y2: z.d ? sr : H - D + 5, stroke: z.r === "zmiana" ? K.os : K.jasny, "stroke-dasharray": z.r === "zmiana" ? "2 3" : "" }, g);
      if (z.r === "gol") el("circle", { cx: x, cy: y, r: 7, fill: "#fff", stroke: "#000", "stroke-width": 2 }, g);
      else if (z.r === "kartka") el("rect", { x: x - 4.5, y: y - 7, width: 9, height: 13, fill: "#e5383b", stroke: "#fff" }, g);
      else el("path", { d: `M${x - 5} ${y + 4}L${x} ${y - 5}L${x + 5} ${y + 4}Z`, fill: "#000", stroke: "#b4b4b4", "stroke-width": 1.5 }, g);
      opisz(g, `${z.m}. minuta\n${z.t}`);
    });
    const p = html("div", { class: "legenda drobna" }, box); ["\u25cf gol", "\u25b3 zmiana", "\u25ae czerwona kartka"].forEach(t => html("em", {}, p, t));
    tabela(box, ["Minuta", "Drużyna", "Zdarzenie"], d.zdarzenia.map(z => [z.m + "'", z.d ? d.dom : d.gosc, z.t]));
  };

  /* --- jedna akcja: podania i biegi na boisku, w metrach, atak w górę --- */
  const rysujAkcje = (gdzie, kroki, kol, opis) => {
    const P = q => [68 * (1 - q[1] / 100), 105 * (1 - q[0] / 100)], pkt = kroki.flatMap(k => [[k.x, k.y], ...(k.x2 !== undefined ? [[k.x2, k.y2]] : [])]).map(P);
    const dol = Math.min(105, Math.max(38, ...pkt.map(p => p[1])) + 5), s = el("svg", { viewBox: `-2 -3.5 72 ${dol + 5}`, role: "img", "aria-label": opis }, gdzie);
    polowa(s, dol > 52.5 ? 105 : 52.4);
    if (dol > 52.5) { el("line", { x1: 0, x2: 68, y1: 52.5, y2: 52.5, stroke: K.os, "stroke-width": .35 }, s); el("circle", { cx: 34, cy: 52.5, r: 9.15, fill: "none", stroke: K.os, "stroke-width": .35 }, s); }
    let sciezka = "", nr = 0;
    kroki.forEach((k, i) => {
      const a = P([k.x, k.y]), nast = kroki[i + 1], gol = k.e === "goal", b = gol ? [34 + (a[0] - 34) * .12, 0] : k.x2 !== undefined ? P([k.x2, k.y2]) : nast ? P([nast.x, nast.y]) : a;
      const bieg = ["ball-movement", "ball-touch", "dribble"].includes(k.e);
      el("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: gol ? kol : "#e8e8e8", "stroke-width": gol ? .9 : .5, ...(bieg ? { "stroke-dasharray": "1.4 1.2" } : {}) }, s);
      sciezka += `${sciezka ? "L" : "M"}${a[0]} ${a[1]}L${b[0]} ${b[1]}`;
    });
    kroki.forEach(k => {
      const a = P([k.x, k.y]), g = el("g", {}, s); nr++;
      el("circle", { cx: a[0], cy: a[1], r: 2.1, fill: k.e === "goal" ? kol : "#000", stroke: k.e === "goal" ? "#fff" : kol, "stroke-width": .5 }, g);
      el("text", { x: a[0], y: a[1] + .85, "text-anchor": "middle", style: `font:700 2.4px Liczby,monospace;fill:${k.e === "goal" ? "#000" : "#fff"};stroke:none` }, g, nr);
      opisz(g, `${nr}. ${k.kto || ""}\n${{ goal: "strzał i gol", pass: k.as ? "podanie, asysta" : "podanie", cross: k.as ? "dośrodkowanie, asysta" : "dośrodkowanie", "ball-movement": "bieg z piłką", "ball-touch": "kontakt", "throw-in": "wrzut z autu", save: "obrona bramkarza", miss: "strzał niecelny", interception: "przechwyt", tackle: "odbiór", clearance: "wybicie", post: "strzał w słupek" }[k.e] || k.e}`);
    });
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const p = el("circle", { r: 1.1, fill: "#fff", stroke: "#000", "stroke-width": .3 }, s);
      el("animateMotion", { path: sciezka, dur: Math.max(3, kroki.length * 1.1) + "s", repeatCount: "indefinite", keyPoints: "0;1;1", keyTimes: "0;0.82;1", calcMode: "linear" }, p);
    }
  };
  const akcja = (box, d) => rysujAkcje(box, d.kroki, d.d ? K.dom : K.gosc, "Akcja z meczu");
  const akcje = (box, d) => {
    legenda(box, [[d.dom, K.dom], [d.gosc, K.gosc]], true);
    const w = html("div", { class: "pola akcje" }, box);
    d.akcje.forEach(a => { const p = html("div", {}, w); html("h4", {}, p, `${a.stan}, ${a.t}`); rysujAkcje(p, a.kroki, a.d ? K.dom : K.gosc, a.t);
      const o = html("ol", { class: "zagrania" }, p); a.kroki.forEach(k => html("li", {}, o, k.kto || "?")); });
  };

  /* --- rozkład miejsc na koniec sezonu --- */
  const miejsca = (box, d, W) => {
    if (d.druzyny.length > 1) legenda(box, d.druzyny.map((x, i) => [x.n, SERIE[i]]));
    const nry = [...new Set(d.druzyny.flatMap(x => x.miejsca.map(m => m[0])))].sort((a, b) => a - b), od = nry[0], kon = Math.max(nry.at(-1), od + 3), n = kon - od + 1;
    const H = W < 500 ? 240 : 280, L = 6, P = 6, G = 24, D = 30, mx = Math.max(...d.druzyny.flatMap(x => x.miejsca.map(m => m[1]))), kol = (W - L - P) / n, sz = Math.min(54, (kol - 8) / d.druzyny.length);
    const s = svg(W, H, "Szansa na każde miejsce", box);
    el("line", { x1: L, x2: W - P, y1: H - D, y2: H - D, stroke: K.cichy }, s);
    for (let i = 0; i < n; i++) el("text", { x: L + kol * (i + .5), y: H - 9, "text-anchor": "middle", class: "jasny" }, s, od + i + ".");
    d.druzyny.forEach((x, j) => x.miejsca.forEach(([m, p]) => {
      const cx = L + kol * (m - od + .5) + (j - (d.druzyny.length - 1) / 2) * (sz + 2), h = Math.max(1.5, (H - D - G) * p / mx);
      opisz(el("rect", { x: cx - sz / 2, y: H - D - h, width: sz, height: h, fill: SERIE[j] }, s), `${x.n}\n${m}. miejsce: ${l(100 * p, p < .1 ? 1 : 0)}%`);
      if (p >= .03 && sz > 20) el("text", { x: cx, y: H - D - h - 6, "text-anchor": "middle", class: "jasny" }, s, l(100 * p, 0) + "%");
    }));
    tabela(box, ["Miejsce", ...d.druzyny.map(x => x.n)], nry.map(m => [m + ".", ...d.druzyny.map(x => l(100 * (x.miejsca.find(q => q[0] === m)?.[1] || 0), 1) + "%")]));
  };

  /* --- El Clásico: różnica bramek i różnica xG, mecz po meczu --- */
  const clasico = (box, d, W) => {
    legenda(box, [["Barcelona lepsza", K.dom], ["Real lepszy", K.gosc], ["Różnica xG", K.jasny]]);
    const r = d.mecze.map(m => { const z = m.dom === "Barcelona" ? 1 : -1; return { ...m, g: z * (m.gd - m.gg), x: m.xgd === null ? null : z * (m.xgd - m.xgg) }; });
    const H = W < 500 ? 260 : 300, L = 26, P = 6, G = 12, D = 30, mx = Math.max(3, ...r.map(m => Math.max(Math.abs(m.g), Math.abs(m.x || 0)))) + .4, kol = (W - L - P) / r.length, sr = G + (H - G - D) / 2, Y = v => sr - (H - G - D) / 2 * v / mx;
    const s = svg(W, H, "Wyniki El Clásico", box);
    kroki(-mx, mx, 6).w.filter(Number.isInteger).forEach(v => { el("line", { x1: L, x2: W - P, y1: Y(v), y2: Y(v), stroke: v ? K.siatka : K.cichy }, s); el("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end" }, s, Math.abs(v)); });
    let rok = "", ost = -99;
    r.forEach((m, i) => {
      const x = L + kol * i, g = el("g", {}, s);
      el("rect", { x, y: G, width: kol, height: H - G - D, fill: "transparent" }, g);
      if (m.g) el("rect", { x: x + kol * .15, width: kol * .7, y: Math.min(sr, Y(m.g)), height: Math.abs(Y(m.g) - sr), fill: m.g > 0 ? K.dom : K.gosc }, g);
      else el("circle", { cx: x + kol / 2, cy: sr, r: 4, fill: "#8d8d8d" }, g);
      if (m.x !== null) el("line", { x1: x + kol * .05, x2: x + kol * .95, y1: Y(m.x), y2: Y(m.x), stroke: "#000", "stroke-width": 5 }, g), el("line", { x1: x + kol * .05, x2: x + kol * .95, y1: Y(m.x), y2: Y(m.x), stroke: K.jasny, "stroke-width": 2.5 }, g);
      opisz(g, `${m.data}\n${m.dom} ${m.gd}:${m.gg} ${m.gosc}${m.x === null ? "" : `\nxG ${l(m.xgd)} : ${l(m.xgg)}`}`);
      const y = m.data.slice(0, 4); if (y !== rok && x - ost > 38) { rok = y; ost = x; el("text", { x: x + kol / 2, y: H - 9, "text-anchor": "middle" }, s, y); }
    });
    tabela(box, ["Data", "Mecz", "Wynik", "xG"], [...r].reverse().map(m => [m.data, `${m.dom} – ${m.gosc}`, `${m.gd}:${m.gg}`, m.xgd === null ? "–" : `${l(m.xgd)} : ${l(m.xgg)}`]));
  };

  const RYSUJ = { os_xg, mapa_strzalow, rozrzut, trend, slupki, skladniki, obecnosc, momentum, akcja, akcje, miejsca, clasico };
  document.querySelectorAll(".wykres").forEach(f => {
    const box = f.querySelector(".rysunek"), d = JSON.parse(f.querySelector("script").textContent);
    let W = 0;
    new ResizeObserver(() => {
      const nowa = Math.round(box.clientWidth);
      if (!nowa || Math.abs(nowa - W) < 4) return;
      W = nowa;
      const otwarte = box.querySelector("details")?.open;
      box.replaceChildren();
      RYSUJ[f.dataset.typ](box, d, W);
      if (otwarte) box.querySelector("details").open = true;
    }).observe(box);
  });

  /* --- animowane schematy: wspólny początek, kilka zakończeń i tryb „Zagraj” --- */
  const spokojnie = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Rozpoznane rozwiązania pamięta przeglądarka. Bez pamięci (np. tryb prywatny) licznik działa do zamknięcia strony.
  const POSTEP = "rhc-rozwiazania";
  let znane = new Set();
  try { znane = new Set(JSON.parse(localStorage.getItem(POSTEP) || "[]")); } catch { /* brak pamięci */ }
  const licznik = document.querySelector("[data-postep]");
  const pokazPostep = () => {
    if (!licznik) return;
    const wszystkie = +licznik.dataset.postep, ile = [...znane].length;
    licznik.querySelector(".ile").textContent = `${ile} z ${wszystkie}`;
    licznik.querySelector("i").style.setProperty("--w", `${100 * ile / wszystkie}%`);
    licznik.querySelector("button").hidden = !ile;
  };
  const zapiszPostep = () => { try { localStorage.setItem(POSTEP, JSON.stringify([...znane])); } catch { /* brak pamięci */ } pokazPostep(); document.dispatchEvent(new Event("rhc-postep")); };
  if (licznik) {
    const dozwolone = new Set([...document.querySelectorAll("[data-cwiczenie]")].flatMap(c => { const d = JSON.parse(c.querySelector("script").textContent); return d.rozwiazania.map((_, i) => `${d.klucz}:${i}`); }));
    znane = new Set([...znane].filter(x => dozwolone.has(x)));
    licznik.hidden = false;
    licznik.querySelector("button").addEventListener("click", () => { znane.clear(); zapiszPostep(); });
    pokazPostep();
  }

  document.querySelectorAll("[data-cwiczenie]").forEach(c => {
    const d = JSON.parse(c.querySelector("script").textContent), s = el("svg", { viewBox: "-2 -3.5 72 58.5", role: "img", "aria-label": `Animacja: ${d.tytul}` }, c.querySelector(".scena"));
    polowa(s);
    d.bramki.forEach(([x, y]) => el("rect", { x: x - 2.2, y, width: 4.4, height: 1.5, fill: "none", stroke: "#cfcfcf", "stroke-width": .4 }, s));
    const slady = el("g", {}, s), druzyny = el("g", {}, s), przycisk = c.querySelector(".graj"), nr = c.querySelector(".faza-nr");
    const wybory = [...c.querySelectorAll(".wybor button")], drogi = [...c.querySelectorAll(".droga")], wspolne = [...c.querySelectorAll(".wspolne li")];
    const wielkosci = [...c.querySelectorAll("[data-wersja]")], opisy = [...c.querySelectorAll("[data-opis]")];
    let gracze = {}, W = d.wersje.std;
    const rysujGraczy = () => {
      druzyny.replaceChildren(); gracze = {};
      const tlok = Object.keys(W.gracze).length > 18 ? .86 : 1;           // przy 11 na 11 znaczniki są trochę mniejsze
      for (const id of Object.keys(W.gracze)) {
        const z = el("g", {}, druzyny), g = el("g", { transform: `scale(${tlok})` }, z), kol = id === "gk" ? "#cfcfcf" : id[0] === "a" ? K.dom : K.gosc;
        if (id[0] === "b") el("rect", { x: -1.55, y: -1.55, width: 3.1, height: 3.1, fill: kol }, g); else el("circle", { r: 1.75, fill: kol }, g);
        el("text", { y: .75, "text-anchor": "middle", style: "font:700 2.1px Liczby,monospace;fill:#000" }, g, id === "gk" ? "B" : id.slice(1));
        gracze[id] = z;
      }
    };
    const blysk = el("circle", { fill: "none", stroke: "#fff", "stroke-width": .5, opacity: 0 }, s);
    const pilka = el("circle", { r: .95, fill: "#fff", stroke: "#000", "stroke-width": .3 }, s);
    const przy = (st, k) => Array.isArray(st.p) ? st.p : [k[st.p][0] + 1.7, k[st.p][1] - 1.5];
    const CZAS = 1900, PAUZA = 700, KROK = CZAS + PAUZA, KONIEC = 1500;
    let droga = 0, stany, punkty, ile, t = 0, gra = false, ostatni = 0, faza = -2, stop = null, poStopie = null, reczny = false;
    const ustawDroge = r => {
      droga = r; faza = -2;
      stany = [{ g: { ...W.gracze }, p: W.pilka }];
      [...W.fazy, ...W.rozwiazania.find(x => x.nr === r).fazy].forEach(f => stany.push({ g: { ...stany.at(-1).g, ...f.ruchy }, p: f.pilka }));
      ile = stany.length - 1;
      punkty = [...wspolne.slice(W.od), ...drogi[r].querySelectorAll("li")];
      drogi.forEach((x, i) => { x.hidden = i !== r; });
      wybory.forEach((x, i) => x.setAttribute("aria-pressed", i === r));
    };
    const ustawWersje = k => {
      W = d.wersje[k] || d.wersje.std;
      const jest = d.wersje[k] ? k : "std", moze = i => W.rozwiazania.some(x => x.nr === i);
      wielkosci.forEach(b => b.setAttribute("aria-pressed", b.dataset.wersja === jest));
      opisy.forEach(o => { o.hidden = o.dataset.opis !== jest; });
      wspolne.forEach((li, i) => { li.hidden = i < W.od; });
      wybory.forEach((b, i) => { b.hidden = !moze(i); });
      rysujGraczy(); ustawDroge(moze(droga) ? droga : W.rozwiazania[0].nr);
    };
    const plynnie = x => x < .5 ? 2 * x * x : 1 - (2 - 2 * x) ** 2 / 2;
    const ustaw = () => {
      const f = Math.min(ile - 1, Math.floor(t / KROK)), u = Math.min(1, (t - f * KROK) / CZAS), a = stany[f], b = stany[f + 1], k = {};
      for (const id in gracze) {
        const e = plynnie(u);
        k[id] = [a.g[id][0] + (b.g[id][0] - a.g[id][0]) * e, a.g[id][1] + (b.g[id][1] - a.g[id][1]) * e];
        gracze[id].setAttribute("transform", `translate(${k[id][0].toFixed(2)} ${k[id][1].toFixed(2)})`);
      }
      // piłka przy nodze, a przy zmianie właściciela leci w drugiej części fazy
      const od = przy(a, k), zmiana = JSON.stringify(a.p) !== JSON.stringify(b.p), v = zmiana ? plynnie(Math.max(0, Math.min(1, (u - .3) / .6))) : 0, cel = zmiana ? przy(b, k) : od;
      pilka.setAttribute("cx", od[0] + (cel[0] - od[0]) * v); pilka.setAttribute("cy", od[1] + (cel[1] - od[1]) * v);
      const po = f === ile - 1 ? Math.max(0, Math.min(1, (t - f * KROK - CZAS * .9) / 900)) : 0;      // błysk po golu
      blysk.setAttribute("cx", cel[0]); blysk.setAttribute("cy", cel[1]); blysk.setAttribute("r", 1 + 6 * po); blysk.setAttribute("opacity", po > 0 && po < 1 ? 1 - po : 0);
      const wGolu = f === ile - 1 && u >= .9;
      const napis = wGolu ? `Gol: +${d.rozwiazania[droga].pkt} pkt` : `Faza ${f + 1} z ${ile}`;
      if (nr.textContent !== napis) nr.textContent = napis;
      if (f !== faza) {
        faza = f;
        slady.replaceChildren();
        for (const id in gracze) { const [p, q] = [a.g[id], b.g[id]]; if (Math.hypot(p[0] - q[0], p[1] - q[1]) > 1.5) el("line", { x1: p[0], y1: p[1], x2: q[0], y2: q[1], stroke: id[0] === "a" ? K.dom : id === "gk" ? "#aaa" : K.gosc, "stroke-width": .3, "stroke-dasharray": "1 1", opacity: .75 }, slady); }
        if (zmiana) { const p = przy(a, a.g), q = przy(b, b.g); el("line", { x1: p[0], y1: p[1], x2: q[0], y2: q[1], stroke: "#fff", "stroke-width": .3, opacity: .7 }, slady); }
        punkty.forEach((li, i) => li.classList.toggle("teraz", i === f));
      }
    };
    const klatka = teraz => {
      if (!gra) return;
      t += Math.min(60, teraz - ostatni); ostatni = teraz;
      if (stop !== null && t >= stop) { t = stop; ustaw(); graj(false); const g = poStopie; stop = poStopie = null; g(); return; }
      if (t > ile * KROK + KONIEC) t = 0;
      ustaw(); requestAnimationFrame(klatka);
    };
    const graj = x => { if (gra === x) return; gra = x; przycisk.textContent = x ? "Zatrzymaj" : "Odtwórz"; if (x) { ostatni = performance.now(); requestAnimationFrame(klatka); } };
    // odtwarza do chwili "do"; przy ograniczonym ruchu od razu pokazuje koniec
    const odtworzDo = (od, do_, potem) => { t = od; stop = do_; poStopie = potem; if (spokojnie) { t = do_; ustaw(); stop = poStopie = null; potem(); } else { graj(false); graj(true); } };

    przycisk.addEventListener("click", () => { reczny = true; if (gra) graj(false); else { if (t >= ile * KROK) t = 0; graj(true); } });
    wybory.forEach((b, i) => b.addEventListener("click", () => { reczny = true; graj(false); ustawDroge(i); t = W.fazy.length * KROK; ustaw(); if (!spokojnie) graj(true); }));
    [...wspolne, ...drogi.flatMap(x => [...x.querySelectorAll("li")])].forEach(li => { li.style.cursor = "pointer"; li.addEventListener("click", () => { reczny = true; graj(false); t = punkty.indexOf(li) * KROK + CZAS; faza = -2; ustaw(); }); });

    const q = c.querySelector(".quiz");
    if (q) {
      const start = q.querySelector(".zagraj"), pyt = q.querySelector(".pytanie"), odp = q.querySelector(".odpowiedzi"), wynik = q.querySelector(".wynik"), dalej = q.querySelector(".nastepna"), wyjdz = q.querySelector(".wyjdz"), stan = q.querySelector(".stan");
      let poprzednia = -1;
      const klucz = i => `${d.klucz}:${i}`;
      const pokazStan = () => { stan.textContent = `Rozpoznane: ${d.rozwiazania.filter((_, i) => znane.has(klucz(i))).length} z ${d.rozwiazania.length}`; };
      const tryb = x => { c.classList.toggle("w-grze", x); start.hidden = x; wyjdz.hidden = !x; if (!x) { pyt.textContent = wynik.textContent = ""; odp.replaceChildren(); dalej.hidden = true; stop = poStopie = null; } };
      const runda = () => {
        reczny = true; tryb(true); wynik.textContent = ""; dalej.hidden = true; odp.replaceChildren();
        pyt.textContent = "Patrz, co robi rywal.";
        const mozliwe = W.rozwiazania.map(x => x.nr);
        let pula = mozliwe.filter(i => !znane.has(klucz(i)));
        if (!pula.length) pula = mozliwe;
        if (pula.length > 1) pula = pula.filter(i => i !== poprzednia);
        const r = poprzednia = pula[Math.floor(Math.random() * pula.length)], x = d.rozwiazania[r], decyzja = (W.fazy.length + 1) * KROK - PAUZA;
        graj(false); ustawDroge(r); faza = -2;
        odtworzDo(0, decyzja, () => {
          pyt.textContent = `${x.sygnal} Co wybierasz?`;
          mozliwe.map(i => [d.rozwiazania[i], i]).forEach(([y, i]) => html("button", { type: "button" }, odp, y.nazwa).addEventListener("click", e => {
            const dobrze = i === r;
            [...odp.children].forEach((g, j) => { g.disabled = true; if (mozliwe[j] === r) g.classList.add("dobra"); });
            if (!dobrze) e.currentTarget.classList.add("zla");
            if (dobrze) { znane.add(klucz(r)); zapiszPostep(); }
            wynik.textContent = dobrze ? `Dobrze. Zobacz zakończenie za ${x.pkt} pkt.` : `Nie tym razem. ${y.nazwa} działa wtedy, gdy: ${y.sygnal.charAt(0).toLowerCase()}${y.sygnal.slice(1)}`;
            odtworzDo(decyzja, ile * KROK + 300, () => { dalej.hidden = false; });
          }));
          odp.querySelector("button")?.focus({ preventScroll: true });
        });
      };
      start.addEventListener("click", runda); dalej.addEventListener("click", runda);
      wyjdz.addEventListener("click", () => { tryb(false); graj(false); ustawDroge(W.rozwiazania[0].nr); t = 0; ustaw(); });
      wielkosci.forEach(b => b.addEventListener("click", () => tryb(false)));
      document.addEventListener("rhc-wielkosc", () => tryb(false));
      document.addEventListener("rhc-postep", pokazStan); pokazStan();
    }
    const zmienWersje = k => { const gral = gra; graj(false); ustawWersje(k); t = 0; ustaw(); if (gral && !spokojnie) graj(true); };
    wielkosci.forEach(b => b.addEventListener("click", () => zmienWersje(b.dataset.wersja)));
    document.addEventListener("rhc-wielkosc", e => zmienWersje(e.detail));
    ustawWersje("std"); ustaw();
    if (!spokojnie) new IntersectionObserver(w => { const widac = w[0].isIntersecting; if (!reczny) graj(widac); else if (!widac && gra && stop === null) graj(false); }, { threshold: .5 }).observe(c.querySelector(".scena"));
  });

  const wszystkie = document.querySelector(".wielkosc-wszystkie");
  if (wszystkie) {
    wszystkie.hidden = false;
    const g = [...wszystkie.querySelectorAll("button")];
    g.forEach(b => b.addEventListener("click", () => { g.forEach(x => x.setAttribute("aria-pressed", x === b)); document.dispatchEvent(new CustomEvent("rhc-wielkosc", { detail: b.dataset.wszystkie })); }));
  }

  /* --- zagadka w ciekawostkach --- */
  document.querySelectorAll(".zagadka").forEach(z => {
    const g = [...z.querySelectorAll("button")], dobra = +z.dataset.dobra;
    g.forEach((b, i) => b.addEventListener("click", () => {
      g.forEach((x, j) => { x.disabled = true; if (j === dobra) x.classList.add("dobra"); });
      if (i !== dobra) b.classList.add("zla");
      z.querySelector(".wynik").textContent = i === dobra ? "Dobrze. Szczegóły są niżej." : `Nie tym razem. Prawidłowa odpowiedź: ${g[dobra].textContent}.`;
    }));
  });

  /* --- zakładki --- */
  document.querySelectorAll(".zakladki").forEach(z => {
    const g = [...z.querySelectorAll("button")];
    const pokaz = k => g.forEach(b => { b.setAttribute("aria-pressed", b.dataset.cel === k); document.getElementById(b.dataset.cel).hidden = b.dataset.cel !== k; });
    const zHasha = () => { const h = decodeURIComponent(location.hash.slice(1)); if (g.some(b => b.dataset.cel === h)) pokaz(h); };
    g.forEach(b => b.addEventListener("click", () => { history.replaceState(null, "", "#" + b.dataset.cel); pokaz(b.dataset.cel); }));
    pokaz(g[0].dataset.cel); zHasha(); addEventListener("hashchange", zHasha);
  });

  /* --- filtrowanie po tagach --- */
  const guziki = [...document.querySelectorAll(".filtry button")];
  if (guziki.length) {
    const filtruj = t => {
      guziki.forEach(g => g.setAttribute("aria-pressed", g.dataset.tag === t));
      document.querySelectorAll(".karty li").forEach(li => { li.hidden = t && !li.dataset.tagi.split(" ").includes(t); });
    };
    guziki.forEach(g => g.addEventListener("click", () => { history.replaceState(null, "", g.dataset.tag ? "#" + g.dataset.tag : location.pathname); filtruj(g.dataset.tag); }));
    const zadany = decodeURIComponent(location.hash.slice(1));
    if (guziki.some(g => g.dataset.tag === zadany)) filtruj(zadany);
  }
})();
