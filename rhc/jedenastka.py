"""Drużyna tygodnia: najlepsi zawodnicy ostatnich dni ze wszystkich rozgrywek naraz.

Ocena RHC = średnia dwóch ocen meczowych ze źródła (rating i bsd_rating). Ustawienie nie jest stałe:
program sprawdza kilka formacji i wybiera tę, która mieści najlepszych.
"""
import datetime as dt

from .przebieg import liczba
from .wspolne import POSTY, data_meczu, dzis, l, odmiana, wczytaj_json, zapisz_json

PLIK = POSTY / "jedenastka.json"
FORMACJE = [(4, 3, 3), (3, 4, 3), (4, 4, 2), (3, 5, 2), (5, 3, 2), (4, 5, 1)]


def wybierz_okno(mecze):
    """Mecze z ostatnich 7 dni. Gdy jest ich mało (przerwa), bierzemy wszystkie ostatnie kolejki."""
    od = dzis() - dt.timedelta(days=7)
    swieze = [m for m in mecze if data_meczu(m.data) >= od]
    return swieze if len(swieze) >= 8 else mecze


def ocena(p):
    r = [x for x in (p.get("rating"), p.get("bsd_rating")) if x]
    return sum(r) / len(r) if r else None


def _dlaczego(p, poz):
    f = []
    if p.get("goals"):
        f.append(odmiana(p["goals"], "gol", "gole", "goli"))
    if p.get("goal_assist"):
        f.append(odmiana(p["goal_assist"], "asysta", "asysty", "asyst"))
    if poz == "G":
        if p.get("saves"):
            f.append(odmiana(p["saves"], "obrona", "obrony", "obron"))
        if (p.get("goals_prevented") or 0) > 0.2:
            f.append(f"{l(p['goals_prevented'])} gola uratowane")
        return f[:3]
    kand = [(p.get("key_pass") or 0, 2, "kluczowe podanie", "kluczowe podania", "kluczowych podań"),
            ((p.get("total_tackle") or 0) + (p.get("interception") or 0), 4, "odbiór i przechwyt", "odbiory i przechwyty", "odbiorów i przechwytów"),
            (p.get("won_contest") or 0, 3, "udany drybling", "udane dryblingi", "udanych dryblingów"),
            (p.get("ball_recovery") or 0, 7, "odzyskana piłka", "odzyskane piłki", "odzyskanych piłek"),
            (p.get("total_clearance") or 0, 6, "wybicie", "wybicia", "wybić"),
            (p.get("duel_won") or 0, 7, "wygrany pojedynek", "wygrane pojedynki", "wygranych pojedynków"),
            (p.get("total_pass") or 0, 60, "podanie", "podania", "podań")]
    for n, prog, *formy in sorted(kand, key=lambda k: -k[0] / k[1]):
        if n >= prog and len(f) < 3:
            f.append(odmiana(n, *formy))
    return f[:3]


def uloz(mecze, statystyki, ligi):
    """statystyki: {id meczu: [wiersze zawodników]}"""
    pula = {k: [] for k in "GDMF"}
    for m in mecze:
        sklad = {}
        for s, dom in (("home", True), ("away", False)):
            for p in m.sklady[s]["xi"] + m.sklady[s]["lawka"]:
                sklad[p["id"]] = (p, dom)
        poz_sr = {x["player_id"]: x for s in ("home", "away") for x in m.pozycje[s]}
        for r in statystyki.get(m.id) or []:
            o = ocena(r)
            if o is None or (r.get("minutes_played") or 0) < 60 or r["player_id"] not in sklad:
                continue
            p, dom = sklad[r["player_id"]]
            if p["poz"] not in pula:
                continue
            ap = poz_sr.get(r["player_id"]) or {}
            pula[p["poz"]].append({"n": p["nazwisko"], "nr": p["nr"], "klub": m.nazwa(dom), "ocena": round(o, 2), "poz": p["poz"], "mecz": f"{m.dom} – {m.gosc} {m.wynik}",
                                   "liga": ligi[m.liga]["nazwa"], "min": r["minutes_played"], "za": _dlaczego(r, p["poz"]), "x": ap.get("x") or 50, "y": ap.get("y") or 50, "id": r["player_id"]})
    for k in pula:
        naj = {}
        for z in sorted(pula[k], key=lambda z: -z["ocena"]):
            naj.setdefault(z["id"], z)                  # jeden zawodnik mógł zagrać dwa mecze
        pula[k] = list(naj.values())
    if not pula["G"] or len(pula["D"]) < 3 or len(pula["M"]) < 3 or not pula["F"]:
        return None
    opcje = []
    for d, p, n in FORMACJE:
        if len(pula["D"]) >= d and len(pula["M"]) >= p and len(pula["F"]) >= n:
            xi = pula["G"][:1] + pula["D"][:d] + pula["M"][:p] + pula["F"][:n]
            opcje.append((sum(z["ocena"] for z in xi), f"{d}-{p}-{n}", xi))
    if not opcje:
        return None
    suma, formacja, xi = max(opcje, key=lambda o: o[0])
    linie = []
    for k in "GDMF":
        linie.append(sorted((z for z in xi if z["poz"] == k), key=lambda z: -z["y"]))     # wysokie y to lewa strona drużyny
    wziete = {z["id"] for z in xi}
    lawka = sorted((z for k in pula for z in pula[k] if z["id"] not in wziete), key=lambda z: -z["ocena"])[:5]
    daty = sorted(m.data[:10] for m in mecze)
    return {"id": f"{daty[-1]}", "od": daty[0], "do": daty[-1], "mecze": len(mecze), "formacja": formacja, "srednia": round(suma / 11, 2), "linie": linie, "lawka": lawka,
            "gwiazda": max(xi, key=lambda z: z["ocena"])}


def zapisz(j, osobne):
    """Ta sama kolejka nadpisuje się (czwartek uzupełnia poniedziałek). Trzymamy 10 ostatnich tygodni.
    osobne: {klucz: {"nazwa": ..., jedenastka}} dla lig krajowych razem, każdej ligi i Ligi Mistrzów."""
    t = [x for x in (wczytaj_json(PLIK, {}) or {}).get("tygodnie", []) if abs((data_meczu(x["do"]) - data_meczu(j["do"])).days) > 3]
    zapisz_json(PLIK, {"tygodnie": sorted([j, *t], key=lambda x: x["do"], reverse=True)[:10], "osobne": osobne})


__all__ = ["wybierz_okno", "uloz", "zapisz", "liczba"]
