"""Symulacja reszty sezonu (Monte Carlo) i Power, czyli siła drużyny w skali 0–100."""
import random
from bisect import bisect
from collections import Counter
from itertools import accumulate
from statistics import mean, pstdev

from .anomalia import PRZEWAGA_DOMU, SREDNIA, _poisson, z_rozkladow, szanse
from .kluby import klub

POWTORZENIA = 4000


def sila_druzyn(tabela, k=5):
    """Atak i obrona względem średniej ligi. 70% xG, 30% gole, przy małej próbce ściągnięte do średniej."""
    w = {}
    for t in tabela:
        n = t.get("played") or 0
        g = t.get("xg_games") or 0
        za = 0.7 * t["xgf"] / g + 0.3 * t["gf"] / n if g and n and t.get("xgf") is not None else (t["gf"] / n if n else SREDNIA)
        pr = 0.7 * t["xga"] / g + 0.3 * t["ga"] / n if g and n and t.get("xga") is not None else (t["ga"] / n if n else SREDNIA)
        w[t["team_id"]] = (n, za, pr)
    sr = mean(v[1] for v in w.values()) if w else SREDNIA
    return {i: ((n * za + k * sr) / (n + k) / sr, (n * pr + k * sr) / (n + k) / sr) for i, (n, za, pr) in w.items()}, sr


def lambdy(sily, sr, a, b, neutralny=False):
    d = 1 if neutralny else PRZEWAGA_DOMU
    x, y = sily.get(a, (1, 1)), sily.get(b, (1, 1))
    return sr * x[0] * y[1] * d, sr * y[0] * x[1] / d


def pojedynek(tabela, a, b):
    s, sr = sila_druzyn(tabela)
    la, lb = lambdy(s, sr, a, b)
    return szanse(z_rozkladow(_poisson(la), _poisson(lb)))


def sezon(tabela, mecze, etap=None, ziarno=11):
    """{team_id: {"miejsca": {miejsce: szansa}, "pkt": średnia, "zakres": (5%, 95%)}} po rozegraniu wszystkich meczów."""
    ids = {t["team_id"] for t in tabela}
    rozegrane = {(m["home_team_id"], m["away_team_id"]) for m in mecze if m["status"] == "finished"}
    zostalo = {(m["home_team_id"], m["away_team_id"]) for m in mecze if m["status"] not in ("finished", "cancelled", "unresolved")
               and (etap is None or m.get("stage") == etap)} - rozegrane
    zostalo = [(a, b) for a, b in zostalo if a in ids and b in ids]
    s, sr = sila_druzyn(tabela)
    los = random.Random(ziarno)
    rozk = []
    for a, b in sorted(zostalo):
        la, lb = lambdy(s, sr, a, b)
        rozk.append((a, b, list(accumulate(_poisson(la))), list(accumulate(_poisson(lb)))))
    start = {t["team_id"]: (t["pts"], t["gf"] - t["ga"], t["gf"]) for t in tabela}
    miejsca, punkty = {i: Counter() for i in ids}, {i: [] for i in ids}
    for _ in range(POWTORZENIA):
        p = {i: list(v) for i, v in start.items()}
        for a, b, ca, cb in rozk:
            ga, gb = min(9, bisect(ca, los.random())), min(9, bisect(cb, los.random()))
            x, y = p[a], p[b]
            x[1] += ga - gb
            y[1] += gb - ga
            x[2] += ga
            y[2] += gb
            if ga > gb:
                x[0] += 3
            elif gb > ga:
                y[0] += 3
            else:
                x[0] += 1
                y[0] += 1
        for nr, i in enumerate(sorted(p, key=lambda i: (p[i][0], p[i][1], p[i][2], los.random()), reverse=True), 1):
            miejsca[i][nr] += 1
            punkty[i].append(p[i][0])
    w = {}
    for i in ids:
        q = sorted(punkty[i])
        w[i] = {"miejsca": {m: c / POWTORZENIA for m, c in sorted(miejsca[i].items())}, "pkt": mean(q), "zakres": (q[int(0.05 * len(q))], q[int(0.95 * len(q))]),
                "zostalo": sum(i in (a, b) for a, b in zostalo)}
    return w


SKLADNIKI = {"atak": ("Atak", 0.25, "xG na mecz"), "obrona": ("Obrona", 0.25, "xG oddane rywalom na mecz"), "skutecznosc": ("Skuteczność", 0.1, "gole ponad xG"),
             "bramka": ("Bramka", 0.1, "gole stracone poniżej xG rywali"), "forma": ("Forma", 0.15, "punkty z pięciu ostatnich meczów"), "punkty": ("Punkty", 0.15, "zdobyte z możliwych")}


def _na_mecz(tabela):
    ma = all(t.get("xg_games") and t.get("xgf") is not None for t in tabela)
    w = {}
    for t in tabela:
        n = max(1, t["played"])
        g = t.get("xg_games") or n
        gz, gs = t["gf"] / n, t["ga"] / n
        w[t["team_id"]] = {"za": t["xgf"] / g if ma else gz, "przeciw": t["xga"] / g if ma else gs, "gz": gz, "gs": gs}
    return w


def skale(tabela):
    """Średnia i odchylenie ligi dla ataku i obrony. Dzięki temu pojedyncze mecze trafiają na tę samą skalę co Power."""
    w = _na_mecz(tabela).values()
    return {k: (mean(x[k] for x in w), pstdev(x[k] for x in w) or 1) for k in ("za", "przeciw")}


def na_skali(x, sr, od, odwrotnie=False):
    return max(0.0, min(100.0, 50 + 18 * (sr - x if odwrotnie else x - sr) / od))


def power(tabela):
    """Power 0–100: 50 to średnia rozgrywek. Sześć składników, wagi w SKLADNIKI."""
    m = _na_mecz(tabela)

    def skala(f, odwrotnie=False):
        w = {i: f(x) for i, x in m.items()}
        sr, od = mean(w.values()), pstdev(w.values()) or 1
        return {i: na_skali(x, sr, od, odwrotnie) for i, x in w.items()}
    s = {"atak": skala(lambda x: x["za"]), "obrona": skala(lambda x: x["przeciw"], True), "skutecznosc": skala(lambda x: x["gz"] - x["za"]), "bramka": skala(lambda x: x["przeciw"] - x["gs"])}
    w = []
    for t in tabela:
        i, f = t["team_id"], t.get("form") or ""
        c = {k: v[i] for k, v in s.items()}
        c["forma"] = 100 * sum({"W": 3, "D": 1}.get(z, 0) for z in f) / (3 * max(1, len(f)))
        c["punkty"] = 100 * t["pts"] / (3 * max(1, t["played"]))
        w.append({"id": i, "n": klub(t["team_name"])["nazwa"], "miejsce": t["position"], "power": round(sum(SKLADNIKI[k][1] * v for k, v in c.items())), **{k: round(v) for k, v in c.items()}})
    return sorted(w, key=lambda x: (-x["power"], x["miejsce"]))
