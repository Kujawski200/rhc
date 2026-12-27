"""Niezależna kontrola wyników: Football-Data.co.uk."""
import csv
import datetime as dt
import io
import os

import requests

from .kluby import klub
from .wspolne import data_meczu, dzis, log

ADRES = os.environ.get("FD_ADRES", "https://www.football-data.co.uk/mmz4281")


def wyniki(kod):
    rok = dzis().year if dzis().month >= 7 else dzis().year - 1
    url = f"{ADRES}/{rok % 100:02d}{(rok + 1) % 100:02d}/{kod}.csv"
    try:
        o = requests.get(url, timeout=30, headers={"User-Agent": "RightHandCoach/1.0"})
        o.raise_for_status()
    except requests.RequestException as e:
        log.warning(f"  ! drugie źródło niedostępne ({type(e).__name__}), pomijam porównanie")
        return {}
    w = {}
    for r in csv.DictReader(io.StringIO(o.content.decode("utf-8-sig", errors="replace"))):
        try:
            d, m, y = r["Date"].split("/")
            data = dt.date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d))
            w[(klub(r["HomeTeam"])["nazwa"], klub(r["AwayTeam"])["nazwa"])] = (data, int(r["FTHG"]), int(r["FTAG"]))
        except (KeyError, ValueError, AttributeError):
            continue
    return w


def porownaj(mecze, liga):
    """Usuwa mecze, których wynik różni się między źródłami."""
    if not liga.get("football_data") or not mecze:
        return mecze
    inne, dobre, zgodne = wyniki(liga["football_data"]), [], 0
    for m in mecze:
        x = inne.get((m.dom, m.gosc))
        if x and abs((x[0] - data_meczu(m.data)).days) <= 2:
            if (x[1], x[2]) != (m.gole_dom, m.gole_gosc):
                log.warning(f"  ! {m.dom} – {m.gosc}: BSD {m.wynik}, Football-Data {x[1]}:{x[2]}. Mecz pominięty.")
                continue
            zgodne += 1
        dobre.append(m)
    if inne:
        log.info(f"  {liga['nazwa']}: drugie źródło potwierdza {zgodne} z {len(mecze)} wyników")
    return dobre
