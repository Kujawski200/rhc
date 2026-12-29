"""Gemini wygładza styl gotowych zdań. Nie dostaje prawa do zmiany faktów.

Jedno zapytanie na post, wynik zostaje zapisany w poście, więc limit prawie się nie zużywa.
Każde zdanie, które dodaje liczbę, nazwisko albo gubi tryb przypuszczający, odrzucamy.
"""
import json
import os
import re
import time

import requests

from . import zuzycie
from .wspolne import log, uprosc

ADRES = os.environ.get("GEMINI_ADRES", "https://generativelanguage.googleapis.com/v1beta/models")
PRZYPUSZCZENIE = ("moż", "mogł", "mógł", "mogą", "mogl", "prawdopodob", "sugeruj", "hipotez", "niewykluczon", "wygląda na")
POLECENIE = """Jesteś redaktorem polskiego portalu o taktyce piłkarskiej. Popraw styl zdań: mają być żywe, krótkie i naturalne.
Zasady bez wyjątków:
- nie dodawaj, nie usuwaj i nie zmieniaj żadnej liczby, nazwiska, klubu ani daty,
- nie dodawaj nowych faktów, przyczyn, porównań ani ocen,
- teksty typu "rada" to wskazówki dla trenera: konkretnie, w trybie rozkazującym,
- teksty typu "hipoteza" zostają w trybie przypuszczającym (może, mogło),
- długość podobna do oryginału, bez pogrubień, wykrzykników i pytań retorycznych,
- pole "tytul" najwyżej 80 znaków.
Zwróć wyłącznie JSON: tę samą listę obiektów z polami "nr" i "tekst".
"""


def liczby(t):
    return sorted(re.findall(r"\d+(?:[.,:]\d+)*", t))


def _nazwy(t):
    """Słowa z wielkiej litery poza początkiem zdania, skrócone do rdzenia (odmiana przez przypadki)."""
    return {uprosc(w)[:4] for w in re.findall(r"(?<![.!?:]\s)(?<!^)\b[A-ZĄĆĘŁŃÓŚŹŻ][\w’'-]{2,}", t)}


def dopuszczalne(stary, nowy, typ):
    if not nowy or not 0.45 <= len(nowy) / len(stary) <= 1.8:
        return False
    if liczby(stary) != liczby(nowy):
        return False
    znane = {uprosc(w)[:4] for w in re.findall(r"\w{3,}", stary)}
    if not _nazwy(nowy) <= znane:
        return False
    if typ == "hipoteza" and not any(p in nowy.lower() for p in PRZYPUSZCZENIE):
        return False
    if typ == "fakt" and any(p in nowy.lower() and p not in stary.lower() for p in ("dlatego", "ponieważ", "z powodu", "dzięki temu")):
        return False
    return not (typ == "tytul" and len(nowy) > 90)


def wygladz(post, ust):
    klucz = os.environ.get("GEMINI_API_KEY")
    if not ust.get("wlaczony") or not klucz:
        if ust.get("wlaczony"):
            log.warning("  ! Gemini: brak klucza GEMINI_API_KEY, zostają zdania programu")
        return post
    pola = [("tytul", post, "tytul"), ("lead", post, "lead")]
    pola += [(b.get("etykieta") or "tekst", b, "tekst") for b in post["bloki"] if b["rodzaj"] == "tekst"]
    for b in post["bloki"]:
        if b["rodzaj"] == "przyczyny":
            pola += [("fakt", c, "fakt") for c in b["pozycje"]]
    for c in post["trener"]["wnioski"]:
        pola += [("rada", c, "zysk"), ("rada", c, "strata"), ("rada", c, "trening")]
    wejscie = [{"nr": i, "typ": t, "tekst": o[k]} for i, (t, o, k) in enumerate(pola)]
    cialo = {"systemInstruction": {"parts": [{"text": POLECENIE}]}, "contents": [{"role": "user", "parts": [{"text": json.dumps(wejscie, ensure_ascii=False)}]}],
             "generationConfig": {"responseMimeType": "application/json", "thinkingConfig": {"thinkingLevel": "low"}}}      # poprawa stylu nie wymaga długiego myślenia
    o = None
    try:
        for model, pauza in [(ust["model"], 0), (ust["model"], 20), (ust.get("model_zapasowy"), 5)]:       # 503 oznacza chwilowe przeciążenie
            if not model:
                continue
            time.sleep(pauza if not os.environ.get("RHC_SZYBKO") else 0)
            try:
                o = requests.post(f"{ADRES}/{model}:generateContent", headers={"x-goog-api-key": klucz}, timeout=180, json=cialo)
                if o.status_code == 400 and "thinking" in o.text.lower():
                    cialo["generationConfig"].pop("thinkingConfig", None)
                    o = requests.post(f"{ADRES}/{model}:generateContent", headers={"x-goog-api-key": klucz}, timeout=180, json=cialo)
            except requests.Timeout:
                zuzycie.gemini(model, 408, cel=post["tytul"])
                o = None
                continue
            u = (o.json().get("usageMetadata") or {}) if o.status_code == 200 else {}
            zuzycie.gemini(model, o.status_code, u.get("promptTokenCount"), (u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0), post["tytul"])
            if o.status_code not in (429, 500, 503):
                break
        if o is None or o.status_code != 200:
            log.warning(f"  ! Gemini: {'brak odpowiedzi na czas' if o is None else 'HTTP ' + str(o.status_code)}, zostają zdania programu")
            return post
        tekst = "".join(p.get("text", "") for p in o.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
        odp = {int(x["nr"]): str(x["tekst"]).strip() for x in json.loads(tekst)}
    except (requests.RequestException, KeyError, IndexError, ValueError, TypeError) as e:
        log.warning(f"  ! Gemini: {type(e).__name__}, zostają zdania programu")
        return post
    przyjete = 0
    for i, (typ, obiekt, pole) in enumerate(pola):
        if dopuszczalne(obiekt[pole], odp.get(i, ""), typ):
            obiekt[pole] = odp[i]
            przyjete += 1
    log.info(f"  Gemini: przyjęto {przyjete} z {len(pola)} poprawionych zdań")
    post["redakcja"] = "Gemini" if przyjete else "program"
    return post
