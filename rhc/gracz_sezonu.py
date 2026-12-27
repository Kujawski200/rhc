"""Wyścig o gracza sezonu. Liczy się każdy mecz: jakość, minuty i ranga rozgrywek.

Punkty za mecz = (ocena − 6) × minuty / 90 × waga rozgrywek, plus 0,5 dla najlepszego na boisku.
Ocena to średnia dwóch ocen ze źródła. Mecze Ligi Mistrzów ważą 1,25.
"""
import datetime as dt
from collections import defaultdict

from .jedenastka import ocena
from .kluby import klub
from .bsd import BladBSD, BladKlucza
from .wspolne import POSTY, data_meczu, dzis, log, zapisz_json

MIN_POKRYCIE = 0.8                 # przy większych brakach w danych zostaje poprzedni ranking
PLIK = POSTY / "gracz-sezonu.json"
WAGA_PUCHARU, PREMIA, POKAZ = 1.25, 0.5, 12


def _liczy_sie(liga, m):
    """Bez eliminacji Ligi Mistrzów."""
    return m["status"] == "finished" and m.get("home_score") is not None and not (liga.get("puchar") and str(m.get("stage") or "").startswith(("qualification", "playoff-round")))


def punkty(wiersze, waga=1.0):
    """{id zawodnika: (punkty, wiersz, czy najlepszy)} dla jednego meczu."""
    oc = {r["player_id"]: (ocena(r), r) for r in wiersze if r.get("minutes_played") and ocena(r)}
    if not oc:
        return {}
    naj = max((i for i, (o, r) in oc.items() if r["minutes_played"] >= 45), key=lambda i: oc[i][0], default=None)
    return {i: ((o - 6) * min(r["minutes_played"], 90) / 90 * waga + (PREMIA * waga if i == naj else 0), r, i == naj) for i, (o, r) in oc.items()}


def _tabela(wpisy, zostalo, rozegrane, tygodnie):
    """wpisy: [(data, id, druzyna_id, punkty, wiersz, naj, id meczu)]"""
    z = {}
    granica = (dzis() - dt.timedelta(days=7)).isoformat()
    for d, i, tid, p, r, naj, mid in sorted(wpisy, key=lambda w: w[0]):
        x = z.setdefault(i, {"id": i, "pkt": 0, "wczesniej": 0, "mecze": 0, "min": 0, "gole": 0, "asysty": 0, "naj": 0, "sr": 0, "tyg": defaultdict(float)})
        x["tid"] = tid                          # ostatni klub, gdy ktoś zmienił drużynę
        x.setdefault("gdzie", []).append(mid)
        x["pkt"] += p
        x["wczesniej"] += p if d < granica else 0
        x["mecze"] += 1
        x["min"] += r["minutes_played"]
        x["gole"] += r.get("goals") or 0
        x["asysty"] += r.get("goal_assist") or 0
        x["naj"] += naj
        x["sr"] += ocena(r) * r["minutes_played"]
        x["tyg"][next(t for t in tygodnie if d <= t)] += p
    lista = sorted(z.values(), key=lambda x: -x["pkt"])
    dawniej = {x["id"]: n for n, x in enumerate(sorted((x for x in z.values() if x["wczesniej"]), key=lambda x: -x["wczesniej"]), 1)}
    for n, x in enumerate(lista, 1):
        x["miejsce"], x["bylo"] = n, dawniej.get(x["id"])
        x["prognoza"] = x["pkt"] + x["pkt"] / max(1, rozegrane.get(x["tid"], 1)) * zostalo.get(x["tid"], 0)
    return lista[:POKAZ]


def _podpis(red, x):
    """Nazwisko i numer ze składów, od ostatniego meczu wstecz."""
    for mid in x["gdzie"][:-6:-1]:
        try:
            p = red.api.podpis(mid, x["id"])
        except BladKlucza:
            raise
        except BladBSD:
            continue
        if p:
            return p
    return None


def zbuduj(red):
    mecze = [(k, m) for k, liga in red.ligi.items() for m in red.lista[k] if _liczy_sie(liga, m)]
    wyniki = red.api.rownolegle(lambda km: (*km, red.api.zawodnicy_meczu(km[1])), mecze, "cały sezon, mecze")
    wpisy, nazwy = defaultdict(list), {}
    for w in filter(None, wyniki):
        k, m, wiersze = w
        nazwy |= {m["home_team_id"]: m["home_team"], m["away_team_id"]: m["away_team"]}
        for i, (p, r, naj) in punkty(wiersze, WAGA_PUCHARU if red.ligi[k].get("puchar") else 1.0).items():
            e = (m["event_date"][:10], i, r["team_id"], p, r, naj, m["id"])
            wpisy[k].append(e)
            wpisy["razem"].append(e)
    pelne = sum(bool(w and w[2]) for w in wyniki)
    if not wpisy["razem"] or pelne < MIN_POKRYCIE * len(mecze):
        return log.warning(f"  ! Oceny ma tylko {pelne} z {len(mecze)} meczów, ranking zostaje bez zmian")
    pierwszy = data_meczu(min(e[0] for e in wpisy["razem"]))
    kon = pierwszy + dt.timedelta(days=6 - pierwszy.weekday())
    tygodnie = []
    while not tygodnie or tygodnie[-1] < max(dzis().isoformat(), max(e[0] for e in wpisy["razem"])):
        tygodnie.append(kon.isoformat())
        kon += dt.timedelta(days=7)
    zostalo, rozegrane = defaultdict(lambda: defaultdict(int)), defaultdict(lambda: defaultdict(int))
    for k, liga in red.ligi.items():
        for m in red.lista[k]:
            for t in (m["home_team_id"], m["away_team_id"]):
                if _liczy_sie(liga, m):
                    rozegrane[k][t] += 1
                    rozegrane["razem"][t] += 1
                elif m["status"] not in ("finished", "cancelled", "unresolved"):
                    zostalo[k][t] += 1
                    zostalo["razem"][t] += 1
    d = {"data": dzis().isoformat(), "mecze": pelne, "wszystkie": len(mecze), "tygodnie": tygodnie, "tabele": {}}
    for k in ["razem", *red.ligi]:
        if not wpisy[k]:
            continue
        gracze = []
        for x in _tabela(wpisy[k], zostalo[k], rozegrane[k], tygodnie):
            podpis = _podpis(red, x)
            if not podpis:
                log.warning(f"  ! {nazwy.get(x['tid'])}: brak nazwiska zawodnika nr {x['id']} z {x['miejsce']}. miejsca, pomijam")
                continue
            n, nr, poz = podpis
            suma, seria = 0, []
            for t in tygodnie:
                suma += x["tyg"].get(t, 0)
                seria.append(round(suma, 1))
            gracze.append({"n": n, "nr": nr, "poz": poz, "klub": klub(nazwy.get(x["tid"], ""))["nazwa"], "pkt": round(x["pkt"], 1), "miejsce": x["miejsce"], "bylo": x["bylo"], "mecze": x["mecze"], "min": x["min"],
                           "gole": x["gole"], "asysty": x["asysty"], "naj": x["naj"], "ocena": round(x["sr"] / x["min"], 2), "prognoza": round(x["prognoza"]), **({"seria": seria} if x["miejsce"] <= 3 else {})})
        if not gracze:
            continue
        d["tabele"][k] = {"nazwa": "Wszystkie rozgrywki" if k == "razem" else red.ligi[k]["nazwa"], "gracze": gracze}
    if "razem" not in d["tabele"]:
        return None
    zapisz_json(PLIK, d)
    return d
