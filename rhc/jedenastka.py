"""Drużyna tygodnia: najlepsi zawodnicy ostatnich dni ze wszystkich rozgrywek naraz.

Ocena RHC = średnia dwóch ocen meczowych ze źródła (rating i bsd_rating). Ustawienie nie jest stałe:
program sprawdza kilka formacji i wybiera tę, która mieści najlepszych. Każdy trafia tylko na pozycję,
na której naprawdę zagrał w swoim meczu (role.py).
"""
import datetime as dt

from . import role
from .przebieg import liczba
from .wspolne import POSTY, data_meczu, dzis, l, odmiana, wczytaj_json, zapisz_json

PLIK = POSTY / "jedenastka.json"
# Miejsca w ustawieniu, w każdej linii od lewej. Jedno miejsce może przyjąć kilka ról.
_LO, _PO, _SR = ("LO", "LW"), ("PO", "PW"), ("SP", "DP", "OP")
_CZWORKA, _TROJKA = [_LO, ("SO",), ("SO",), _PO], [("SO",)] * 3
FORMACJE = {"4-3-3": [_CZWORKA, [_SR] * 3, [("LS",), ("N",), ("PS",)]],
            "4-4-2": [_CZWORKA, [("LS",), _SR, _SR, ("PS",)], [("N",)] * 2],
            "3-4-3": [_TROJKA, [_LO, _SR, _SR, _PO], [("LS",), ("N",), ("PS",)]],
            "3-5-2": [_TROJKA, [_LO, _SR, _SR, _SR, _PO], [("N",)] * 2]}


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


def _obsadz(linie, pula):
    """Wkłada najwyżej ocenionych na miejsca, na których naprawdę grali. None, gdy kogoś brakuje."""
    wziete, wynik = set(), []
    for linia in linie:
        for miejsce in dict.fromkeys(linia):
            ile, ofensywni = linia.count(miejsce), 0
            for z in pula:
                if not ile:
                    break
                if z["rola"] not in miejsce or z["id"] in wziete or (z["rola"] == "OP" and ofensywni):
                    continue                          # najwyżej jeden ofensywny pomocnik w środku
                ofensywni += z["rola"] == "OP"
                wziete.add(z["id"])
                wynik.append((linie.index(linia), miejsce, z))
                ile -= 1
            if ile:
                return None
    uklad = []
    for i, linia in enumerate(linie):
        kolejka = {m: sorted((z for j, k, z in wynik if j == i and k == m), key=lambda z: -z["y"]) for m in dict.fromkeys(linia)}
        uklad.append([kolejka[m].pop(0) for m in linia])
    return uklad


def uloz(mecze, statystyki, ligi):
    """statystyki: {id meczu: [wiersze zawodników]}"""
    pula = []
    for m in mecze:
        sklad = {}
        for s, dom in (("home", True), ("away", False)):
            xi = m.sklady[s]["xi"]
            for nr, p in enumerate(xi + m.sklady[s]["lawka"]):
                sklad[p["id"]] = (p, dom, nr if nr < len(xi) == 11 else None, m.sklady[s].get("formacja") or "")
        poz_sr = {x["player_id"]: x for s in ("home", "away") for x in m.pozycje[s]}
        for r in statystyki.get(m.id) or []:
            o = ocena(r)
            if o is None or (r.get("minutes_played") or 0) < 60 or r["player_id"] not in sklad:
                continue
            p, dom, nr, formacja = sklad[r["player_id"]]
            y = (poz_sr.get(r["player_id"]) or {}).get("y")
            ro = role.rola(p["poz"], y, formacja, nr)
            if ro is None:
                continue
            pula.append({"n": p["nazwisko"], "nr": p["nr"], "klub": m.nazwa(dom), "ocena": round(o, 2), "poz": p["poz"], "rola": ro, "nazwa_roli": role.NAZWY[ro], "mecz": f"{m.dom} – {m.gosc} {m.wynik}",
                         "liga": ligi[m.liga]["nazwa"], "min": r["minutes_played"], "za": _dlaczego(r, p["poz"]), "y": 50 if y is None else y, "id": r["player_id"]})
    naj = {}
    for z in sorted(pula, key=lambda z: -z["ocena"]):
        naj.setdefault(z["id"], z)                      # jeden zawodnik mógł zagrać dwa mecze
    pula = list(naj.values())
    bramkarz = next((z for z in pula if z["rola"] == "BR"), None)
    opcje = []
    for nazwa, linie in FORMACJE.items():
        uklad = bramkarz and _obsadz(linie, pula)
        if uklad:
            opcje.append((bramkarz["ocena"] + sum(z["ocena"] for x in uklad for z in x), nazwa, [[bramkarz], *uklad]))
    if not opcje:
        return None
    suma, formacja, linie = max(opcje, key=lambda o: o[0])
    xi = [z for x in linie for z in x]
    wziete = {z["id"] for z in xi}
    daty = sorted(m.data[:10] for m in mecze)
    return {"id": f"{daty[-1]}", "od": daty[0], "do": daty[-1], "mecze": len(mecze), "formacja": formacja, "srednia": round(suma / 11, 2), "linie": linie, "lawka": [z for z in pula if z["id"] not in wziete][:5],
            "gwiazda": max(xi, key=lambda z: z["ocena"])}


def zapisz(j, osobne):
    """Ta sama kolejka nadpisuje się (czwartek uzupełnia poniedziałek). Trzymamy 10 ostatnich tygodni.
    osobne: {klucz: {"nazwa": ..., jedenastka}} dla lig krajowych razem, każdej ligi i Ligi Mistrzów."""
    t = [x for x in (wczytaj_json(PLIK, {}) or {}).get("tygodnie", []) if abs((data_meczu(x["do"]) - data_meczu(j["do"])).days) > 3]
    zapisz_json(PLIK, {"tygodnie": sorted([j, *t], key=lambda x: x["do"], reverse=True)[:10], "osobne": osobne})


__all__ = ["wybierz_okno", "uloz", "zapisz", "liczba"]
