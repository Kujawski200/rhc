"""Kontekst z mediów: darmowe kanały RSS. Pokazujemy tylko tytuł i link, nie kopiujemy treści."""
import datetime as dt
import email.utils
import os
import re
import xml.etree.ElementTree as ET

import requests

from .kluby import _slownik, klub
from .wspolne import dzis, log, uprosc

KANALY = [("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"), ("The Guardian", "https://www.theguardian.com/football/rss")]
_pobrane = None


def _wszystkie():
    global _pobrane
    if _pobrane is not None:
        return _pobrane
    _pobrane = []
    if os.environ.get("RHC_BEZ_RSS"):
        return _pobrane
    for zrodlo, url in KANALY:
        try:
            o = requests.get(url, timeout=20, headers={"User-Agent": "RightHandCoach/1.0"})
            o.raise_for_status()
            if b"<!DOCTYPE" in o.content[:500] or b"<!ENTITY" in o.content:
                continue
            for i in ET.fromstring(o.content).iter("item"):
                tytul, link = i.findtext("title") or "", i.findtext("link") or ""
                data = email.utils.parsedate_to_datetime(i.findtext("pubDate")).date() if i.findtext("pubDate") else dzis()
                if link.startswith("https://") and dzis() - data <= dt.timedelta(days=21):
                    _pobrane.append({"tytul": tytul.strip(), "url": link.split("?")[0], "zrodlo": zrodlo, "data": data.isoformat()})
        except (requests.RequestException, ET.ParseError, ValueError, TypeError) as e:
            log.warning(f"  ! wiadomości {zrodlo}: {type(e).__name__}")
    return _pobrane


def o_klubie(*nazwy, ile=3):
    slownik, _ = _slownik()
    wzorce = [n for n, k in slownik.items() if k["nazwa"] in {klub(x)["nazwa"] for x in nazwy} and len(n) > 3]
    w = [a for a in _wszystkie() if any(re.search(rf"\b{re.escape(n)}\b", uprosc(a["tytul"])) for n in wzorce)]
    return w[:ile]


def o_meczu(m, ile=3):
    """Tylko artykuły z dnia meczu i dwóch następnych, najpierw te, które wymieniają obie drużyny."""
    d = dt.date.fromisoformat(m.data[:10])
    okno = {(d + dt.timedelta(days=i)).isoformat() for i in range(3)}
    a, b = ([x for x in o_klubie(n, ile=50) if x["data"] in okno] for n in (m.dom, m.gosc))
    obie = [x for x in a if x in b]
    return (obie + [x for x in a + b if x not in obie])[:ile]
