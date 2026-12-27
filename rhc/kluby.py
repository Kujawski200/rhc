"""Słownik klubów: różne nazwy w źródłach -> jeden klub, skrót i kolory."""
import hashlib
from functools import lru_cache
from pathlib import Path

from .wspolne import uprosc

ZBEDNE = {"fc", "cf", "afc", "ac", "sc", "ssc", "as", "cd", "ud", "rcd", "ca", "club", "de", "the", "us", "calcio"}


def _rdzen(nazwa):
    slowa = uprosc(nazwa).split()
    return " ".join(s for s in slowa if s not in ZBEDNE) or " ".join(slowa)


@lru_cache
def _slownik():
    kluby, skroty = {}, {}
    for linia in (Path(__file__).parent / "kluby.txt").read_text(encoding="utf-8").splitlines():
        if not linia.strip() or linia.startswith("#"):
            continue
        nazwa, skrot, wzor, kolory, inne = (linia.split("|") + [""])[:5]
        k = {"nazwa": nazwa, "skrot": skrot, "wzor": wzor, "kolory": kolory.split(",")}
        for n in [nazwa, *filter(None, inne.split(","))]:
            kluby[uprosc(n)] = k
            skroty.setdefault(_rdzen(n), k)
    return kluby, skroty


def klub(nazwa):
    """Zwraca klub ze słownika. Nieznany klub dostaje własny skrót i kolor."""
    kluby, skroty = _slownik()
    k = kluby.get(uprosc(nazwa)) or skroty.get(_rdzen(nazwa))
    if k:
        return k
    r = _rdzen(nazwa).replace(" ", "").upper()
    barwy = ["#5B8DEF", "#E08A3C", "#3FAE8C", "#C96BA8", "#C9B23F", "#D9605A"]
    kolor = barwy[int(hashlib.md5(r.encode()).hexdigest(), 16) % len(barwy)]
    return {"nazwa": str(nazwa), "skrot": (r + "XXX")[:3], "wzor": "gladki", "kolory": [kolor, "#FFFFFF"]}


def ten_sam(a, b):
    return klub(a)["nazwa"] == klub(b)["nazwa"]
