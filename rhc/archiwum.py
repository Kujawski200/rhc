"""Historia 2017/18–2025/26: archiwum Understat udostępnione przez xGTables.

To inny model xG niż w bieżącym sezonie, dlatego nigdy nie łączymy tych liczb
na jednym wykresie. Źródło prosi o podpis: Understat (przez xGTables).
"""
import csv
import io
import os
import time
from functools import lru_cache

import requests

from .kluby import klub
from .wspolne import DANE, log

ADRES = os.environ.get("ARCHIWUM_ADRES", "https://www.xgtables.io/history").rstrip("/")
OSTATNI = 2025            # sezon 2025/26 zamyka archiwum
PIERWSZY = 2017
_sesja = requests.Session()
_sesja.headers["User-Agent"] = "RightHandCoach/1.0 (projekt studencki)"


class BladArchiwum(RuntimeError):
    pass


@lru_cache
def _folder(liga):
    """Archiwum ma własne nazwy lig ('epl', 'la-liga'...). Sprawdzamy je w spisie, żeby nie zgadywać."""
    try:
        spis = {str(s.get("league")) for s in _sesja.get(f"{ADRES}/index.json", timeout=30).json().get("seasons") or []}
    except (requests.RequestException, ValueError, AttributeError):
        return liga
    goly = lambda n: "".join(z for z in n.lower() if z.isalnum())
    return next((s for s in spis if goly(s) == goly(liga)), liga)


@lru_cache(maxsize=64)
def _plik(liga, sezon, nazwa):
    cel = DANE / "cache" / "archiwum" / f"{liga}_{sezon}_{nazwa}.csv"
    if not cel.exists():
        url = f"{ADRES}/{_folder(liga)}/{sezon}/{nazwa}.csv"
        for proba in range(3):
            try:
                time.sleep(0.4)
                o = _sesja.get(url, timeout=60)
                if o.ok and not o.text.lstrip().startswith("<"):
                    cel.parent.mkdir(parents=True, exist_ok=True)
                    cel.write_bytes(o.content)
                    break
                blad = f"HTTP {o.status_code}"
                if o.status_code == 404:
                    raise BladArchiwum(f"{url}: {blad}")
            except requests.RequestException as e:
                blad = type(e).__name__
            time.sleep(2 ** proba)
        else:
            raise BladArchiwum(f"{url}: {blad}")
    return list(csv.DictReader(io.StringIO(cel.read_text(encoding="utf-8-sig"))))


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def tabela(liga, sezon):
    """Tabela sezonu z miejscami (archiwum ich nie podaje, więc je liczymy)."""
    w = [{"klub": klub(r["club"])["nazwa"], "mecze": int(f(r["played"])), "pkt": int(f(r["points"])), "gz": int(f(r["gf"])),
          "gs": int(f(r["ga"])), "xg": f(r.get("xg")), "xga": f(r.get("xga")), "ppda": f(r.get("ppda"))}
         for r in _plik(liga, sezon, "standings")]
    w.sort(key=lambda r: (-r["pkt"], -(r["gz"] - r["gs"]), -r["gz"]))
    for i, r in enumerate(w, 1):
        r["miejsce"] = i
    return w


def mecze(liga, sezon):
    wynik = []
    for r in _plik(liga, sezon, "fixtures"):
        try:
            a, b = (int(x) for x in r["score"].split("-"))
        except (ValueError, KeyError):
            continue
        zle = str(r.get("totals_unreliable", "")).strip().lower() == "true"
        wynik.append({"id": r["fixture_id"], "data": r["date"][:10], "dom": klub(r["home"])["nazwa"], "gosc": klub(r["away"])["nazwa"],
                      "gd": a, "gg": b, "xgd": None if zle or not r["home_xg"] else f(r["home_xg"]),
                      "xgg": None if zle or not r["away_xg"] else f(r["away_xg"])})
    return wynik


def wystepy(liga, sezon):
    return _plik(liga, sezon, "appearances")


def zawodnicy(liga, sezon):
    return _plik(liga, sezon, "players")


def dostepne(liga, sezony):
    """Pobiera sezony po kolei; brak jednego nie blokuje pozostałych."""
    ok = []
    for s in sezony:
        try:
            _plik(liga, s, "standings")
            ok.append(s)
        except BladArchiwum as e:
            log.warning(f"  ! archiwum {s}/{str(s + 1)[2:]}: {e}")
            if not ok and s != sezony[0]:
                break
    return ok
