"""Ranking Power wszystkich drużyn z czterech rozgrywek i zmiana od poprzedniego wydania."""
from .symulacja import SKLADNIKI, power
from .wspolne import POSTY, data_meczu, dzis, wczytaj_json, zapisz_json

PLIK = POSTY / "power.json"


def zbuduj(tabele, ligi):
    stare = wczytaj_json(PLIK, {}) or {}
    historia, dzien = stare.get("historia") or {}, dzis().isoformat()
    wczesniej = max((d for d in historia if (dzis() - data_meczu(d)).days >= 5), default=None)
    d = {"data": dzien, "od": wczesniej, "ligi": {}, "skladniki": {k: [n, w, o] for k, (n, w, o) in SKLADNIKI.items()}}
    migawka = {}
    for k, tab in tabele.items():
        if not tab or not any(t["played"] for t in tab):
            continue
        w = power(tab)
        migawka[k] = {x["n"]: x["power"] for x in w}
        dawniej = (historia.get(wczesniej) or {}).get(k) or {}
        for x in w:
            x["zmiana"] = x["power"] - dawniej[x["n"]] if x["n"] in dawniej else None
            x.pop("id")
        d["ligi"][k] = {"nazwa": ligi[k]["nazwa"], "druzyny": w}
    historia[dzien] = migawka
    d["historia"] = dict(sorted(historia.items())[-30:])
    zapisz_json(PLIK, d)
    return d
