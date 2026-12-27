"""Wpływ zawodnika: co drużyna robi z nim na boisku, a co bez niego.

To opis współwystępowania, nie dowód przyczyny. Dlatego każda różnica ma
przedział niepewności policzony metodą bootstrap (losowanie całych meczów).
"""
import random
from collections import Counter, defaultdict

from . import archiwum
from .kluby import klub
from .wspolne import uprosc


def na_boisku(mecz, pid, dom):
    """(od, do) w minutach albo None, gdy zawodnik nie zagrał."""
    s = mecz.sklady["home" if dom else "away"]
    zm = [z for z in mecz.zmiany if z["dom"] == dom]
    od = 0 if any(p["id"] == pid for p in s["xi"]) else next((z["minuta"] for z in zm if z["wszedl"] == pid), None)
    if od is None:
        return None
    do = next((z["minuta"] for z in zm if z["zszedl"] == pid), 90)
    czerwona = next((k["minuta"] for k in mecz.kartki if k["czerwona"] and k["id"] == pid), 90)
    return od, max(od, min(do, czerwona, 90))


def z_i_bez(mecze, pid, druzyna_id):
    """Sumy npxG z zawodnikiem i bez niego, tylko gra 11 na 11."""
    wiersze = []
    for m in mecze:
        dom = m.czy_dom(druzyna_id)
        koniec = min([k["minuta"] for k in m.czerwone] + [90])
        czas = na_boisku(m, pid, dom)
        od, do = (min(czas[0], koniec), min(czas[1], koniec)) if czas else (0, 0)
        w = {"min_z": do - od, "min_bez": koniec - (do - od), "z": [0.0, 0.0], "bez": [0.0, 0.0]}
        for s in m.strzaly:
            if s.karny or s.samobojczy or s.minuta > koniec:
                continue
            jest = czas is not None and (od < s.minuta <= do or (od == 0 and s.minuta == 0))
            w["z" if jest else "bez"][0 if s.dom == dom else 1] += s.xg
        wiersze.append(w)
    return wiersze


def _na90(w, klucz):
    minuty = sum(x[f"min_{klucz}"] for x in w)
    if not minuty:
        return None
    za, przeciw = (sum(x[klucz][i] for x in w) * 90 / minuty for i in (0, 1))
    return {"za": za, "przeciw": przeciw, "bilans": za - przeciw, "minuty": minuty}


def przedzial(wiersze, roznica, powtorzenia=2000, ziarno=7):
    """90-procentowy przedział dla różnicy (bootstrap po meczach)."""
    los, w = random.Random(ziarno), []
    for _ in range(powtorzenia):
        d = roznica([wiersze[los.randrange(len(wiersze))] for _ in wiersze])
        if d is not None:
            w.append(d)
    if len(w) < powtorzenia * 0.8:
        return None
    w.sort()
    return w[int(0.05 * len(w))], w[int(0.95 * len(w)) - 1]


def biezacy(mecze, pid, druzyna_id):
    w = z_i_bez(mecze, pid, druzyna_id)
    z, bez = _na90(w, "z"), _na90(w, "bez")
    if not z:
        return None

    def roznica(p):
        a, b = _na90(p, "z"), _na90(p, "bez")
        return a["bilans"] - b["bilans"] if a and b and b["minuty"] >= 45 else None

    return {"z": z, "bez": bez, "przedzial": przedzial(w, roznica) if bez else None}


# --- historia z archiwum -------------------------------------------------
def historia(liga, nazwisko, druzyna, sezony):
    """Mecze klubu z archiwum z informacją, ile minut zagrał zawodnik."""
    szukany, nazwa = uprosc(nazwisko), klub(druzyna)["nazwa"]
    wynik = []
    for s in sezony:
        minuty = {}
        for r in archiwum.wystepy(liga, s):
            if uprosc(r["player"]) == szukany:
                minuty[r["fixture_id"]] = (int(archiwum.f(r["minutes"])), r["side"])
        for m in archiwum.mecze(liga, s):
            if nazwa not in (m["dom"], m["gosc"]) or m["xgd"] is None:
                continue
            u_siebie = m["dom"] == nazwa
            gz, gs = (m["gd"], m["gg"]) if u_siebie else (m["gg"], m["gd"])
            xz, xs = (m["xgd"], m["xgg"]) if u_siebie else (m["xgg"], m["xgd"])
            mi, strona = minuty.get(m["id"], (0, ""))
            if strona and (strona == "h") != u_siebie:
                mi = 0                                    # grał w tym meczu przeciwko klubowi
            wynik.append({"sezon": s, "data": m["data"], "xgd": xz - xs, "pkt": 3 if gz > gs else 1 if gz == gs else 0, "min": mi})
    return sorted(wynik, key=lambda m: m["data"])


def porownaj_historie(mecze):
    """Mecze z zawodnikiem (min. 60 minut) i bez niego, tylko z sezonów, w których był w klubie."""
    w_klubie = {m["sezon"] for m in mecze if m["min"] > 0}
    z = [m for m in mecze if m["min"] >= 60]
    bez = [m for m in mecze if m["min"] == 0 and m["sezon"] in w_klubie]
    if len(z) < 15 or len(bez) < 6:
        return None
    sr = lambda g, k: sum(m[k] for m in g) / len(g)
    los, r = random.Random(7), []
    for _ in range(2000):
        a = [z[los.randrange(len(z))]["xgd"] for _ in z]
        b = [bez[los.randrange(len(bez))]["xgd"] for _ in bez]
        r.append(sum(a) / len(a) - sum(b) / len(b))
    r.sort()
    return {"z": {"n": len(z), "xgd": sr(z, "xgd"), "pkt": sr(z, "pkt")},
            "bez": {"n": len(bez), "xgd": sr(bez, "xgd"), "pkt": sr(bez, "pkt")},
            "roznica": sr(z, "xgd") - sr(bez, "xgd"), "przedzial": (r[100], r[1899])}


def przed_i_po(mecze, okno=38):
    """38 meczów klubu przed pierwszym występem i 38 meczów po nim (np. debiut młodego zawodnika)."""
    i = next((n for n, m in enumerate(mecze) if m["min"] > 0), None)
    if i is None or i < okno or len(mecze) - i < okno:
        return None
    sr = lambda g, k: sum(m[k] for m in g) / len(g)
    a, b = mecze[i - okno:i], mecze[i:i + okno]
    return {"data": mecze[i]["data"], "przed": {k: sr(a, k) for k in ("xgd", "pkt")}, "po": {k: sr(b, k) for k in ("xgd", "pkt")}, "n": okno}


def _formacja(liga, sezon, nazwisko):
    """Najczęstsza formacja zawodnika w sezonie: D, M albo F (pozycje w stylu DC, DMC, AMR, FW)."""
    c = Counter()
    for r in archiwum.wystepy(liga, sezon):
        if uprosc(r["player"]) == uprosc(nazwisko):
            p = r.get("position") or ""
            if p and p not in ("Sub", "GK"):
                c["F" if p.startswith("F") else "D" if p[0] == "D" and not p.startswith("DM") else "M"] += archiwum.f(r["minutes"])
    return c.most_common(1)[0][0] if c else None


def percentyle(liga, nazwisko, sezony, min_minut=900):
    """Miejsce zawodnika na tle graczy tej samej formacji w lidze, sezon po sezonie."""
    wynik = []
    for s in sezony:
        lista = [r for r in archiwum.zawodnicy(liga, s) if archiwum.f(r["minutes"]) >= min_minut]
        ja = next((r for r in lista if uprosc(r["player"]) == uprosc(nazwisko)), None)
        if not ja:
            continue
        rola = _formacja(liga, s, nazwisko) or "M"
        rywale = [r for r in lista if rola in r["position"].split() or r is ja]
        na90 = {"kreacja": lambda r: archiwum.f(r["xa"]), "udzial": lambda r: archiwum.f(r["xg_chain"]),
                "podania": lambda r: archiwum.f(r["key_passes"])}
        w = {"sezon": s, "rywali": len(rywale), "rola": rola}
        for n, fn in na90.items():
            moje = fn(ja) / archiwum.f(ja["minutes"])
            w[n] = round(100 * sum(fn(r) / archiwum.f(r["minutes"]) < moje for r in rywale) / max(1, len(rywale) - 1))
            w[n] = min(w[n], 100)
        wynik.append(w)
    return wynik


def kandydaci(liga, sezony, w_lidze):
    """Zawodnicy, przy których bilans drużyny najbardziej się zmienia (do automatycznego wyboru tematu)."""
    zebrane = defaultdict(lambda: {"z": [], "wszystkie": defaultdict(list)})
    for s in sezony:
        bilans = {}
        for m in archiwum.mecze(liga, s):
            if m["xgd"] is not None:
                bilans[m["id"]] = (m["dom"], m["gosc"], m["xgd"] - m["xgg"])
        klubowe = defaultdict(dict)
        for i, (d, g, x) in bilans.items():
            klubowe[d][i], klubowe[g][i] = x, -x
        grali = defaultdict(dict)
        for r in archiwum.wystepy(liga, s):
            if r["fixture_id"] in bilans:
                k = bilans[r["fixture_id"]][0 if r["side"] == "h" else 1]
                grali[(r["player"], k)][r["fixture_id"]] = archiwum.f(r["minutes"])
        for (n, k), w in grali.items():
            if k not in w_lidze:
                continue
            z = [klubowe[k][i] for i, mi in w.items() if mi >= 60]
            bez = [x for i, x in klubowe[k].items() if i not in w]
            zebrane[(n, k)]["z"] += z
            zebrane[(n, k)]["wszystkie"][s] = bez
    lista = []
    for (n, k), d in zebrane.items():
        bez = [x for b in d["wszystkie"].values() for x in b]
        if len(d["z"]) >= 30 and len(bez) >= 10 and sezony[-1] in d["wszystkie"]:
            roz = sum(d["z"]) / len(d["z"]) - sum(bez) / len(bez)
            lista.append((abs(roz) * min(len(bez), 25) ** 0.5, n, k))
    return [(n, k) for _, n, k in sorted(lista, reverse=True)]
