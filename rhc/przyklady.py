"""Przykłady z prawdziwych meczów do każdego ćwiczenia.

Program przegląda akcje bramkowe i wyniki kolejki i sam rozpoznaje, gdzie dany schemat zadziałał.
Źródło zapisuje najwyżej pięć ostatnich podań akcji, stąd słowa „co najmniej”.
"""
from .cwiczenia import CWICZENIA
from .przebieg import STALE, liczba, opis_gola
from .wspolne import POSTY, l, odmiana, wczytaj_json, zapisz_json

PLIK = POSTY / "przyklady.json"
NA_CWICZENIE = 3
METRY_X, METRY_Y = 1.05, 0.68


def _podania(a):
    return [k for k in a if k["e"] in ("pass", "cross") and "x2" in k]


def z_gola(g):
    """Zwraca {ćwiczenie: (siła, opis)} dla jednego gola."""
    a, w = g.get("akcja") or [], {}
    if g["typ"] == "own" or not a:
        return w
    p, syt, otwarta = _podania(a), g.get("sytuacja"), g.get("sytuacja") not in (*STALE, "rzut karny")
    start = (100 - a[0]["x"]) * METRY_X
    ost = next((k for k in reversed(p) if k["as"]), p[-1] if p else None)
    if otwarta and ost and ost["x"] >= 88 and ost["x"] - ost["x2"] >= 1.5 and 25 <= ost["y2"] <= 75:
        w["wycofanie"] = (2 + (ost["x"] - ost["x2"]) / 10, f"{ost['kto']} wchodzi {l((100 - ost['x']) * METRY_X, 0)} m od linii końcowej i cofa piłkę o {l((ost['x'] - ost['x2']) * METRY_X, 0)} m. {g['zawodnik']} kończy akcję.")
    if otwarta and ost and ost["x"] >= 72 and min(ost["y"], 100 - ost["y"]) <= 24 and ost["x2"] >= 86 and 30 <= ost["y2"] <= 70 and ost["x2"] >= ost["x"] - 1:
        w["dosrodkowanie"] = (1.5 + (g.get("xg") or 0) + (ost["e"] == "cross"), f"{ost['kto']} zagrywa z boku {l(abs(ost['y2'] - ost['y']) * METRY_Y, 0)} m w poprzek boiska. {g['zawodnik']} kończy w polu karnym.")
    if otwarta:
        for i in range(len(p) - 2):
            if p[i]["x2"] - p[i]["x"] >= 6 and p[i + 1]["x"] - p[i + 1]["x2"] >= 2 and p[i + 2]["x2"] - p[i + 2]["x"] >= 5:
                w["trzeci"] = (2 + (p[i + 2]["x2"] - p[i + 2]["x"]) / 20, f"{p[i]['kto']} gra do przodu, {p[i + 1]['kto']} zgrywa do tyłu, a {p[i + 2]['kto']} jest wolny i podaje za linię. Gol: {g['zawodnik']}.")
        zm = max(p, key=lambda k: abs(k["y2"] - k["y"]), default=None)
        if zm and abs(zm["y2"] - zm["y"]) >= 38:
            w["przerzut"] = (1 + abs(zm["y2"] - zm["y"]) / 40, f"{zm['kto']} zmienia stronę podaniem na {l(abs(zm['y2'] - zm['y']) * METRY_Y, 0)} m w poprzek boiska. Akcję kończy {g['zawodnik']}.")
        if syt == "kontratak" and len(a) >= 3:
            w["kontra"] = (1.5 + start / 40, f"Kontratak zaczyna się {l(start, 0)} m od bramki i po {odmiana(len(p), 'podaniu', 'podaniach', 'podaniach')} kończy golem. Strzela {g['zawodnik']}.")
        if syt != "kontratak" and 2 <= len(p) <= 3 and start >= 40:
            w["szybki_atak"] = (1 + start / 50, f"{odmiana(len(p), 'podanie', 'podania', 'podań')} i {l(start, 0)} m drogi do bramki. Zaczyna {a[0]['kto']}, kończy {g['zawodnik']}.")
        if len(p) <= 4 and len(a) >= 3 and start <= 45 and a[0]["e"] in ("tackle", "interception", "pass", "ball-movement") and syt in ("gra otwarta", "kontratak"):
            w["pulapka"] = (1 + (a[0]["e"] in ("tackle", "interception")) + (syt == "kontratak") + (45 - start) / 45,
                            f"Zapis akcji zaczyna się już {l(start, 0)} m od bramki rywala. {a[0]['kto']} {'odbiera piłkę' if a[0]['e'] in ('tackle', 'interception') else 'ma ją jako pierwszy'}, a po chwili trafia {g['zawodnik']}.")
        if ost and (g.get("xg") or 0) >= 0.2 and len(a) >= 2:
            w["wykonczenie"] = (1 + g["xg"], f"{ost['kto']} podaje, {g['zawodnik']} strzela z pozycji wartej {l(g['xg'])} xG.")
    if syt == "rzut rożny":
        w["rozny"] = (1 + len(a) / 3, (f"Rzut rożny wykonuje {a[0]['kto']}" + (f", przedłuża {p[1]['kto']}" if len(p) > 1 else "") + f", trafia {g['zawodnik']}.") if len(a) >= 2 else f"Po rzucie rożnym trafia {g['zawodnik']}.")
    if syt in ("stały fragment", "rzut wolny"):
        w["wolny"] = (1 + len(a) / 3, (f"Zagrywa {a[0]['kto']}, trafia {g['zawodnik']}." if len(a) >= 2 else f"Po rzucie wolnym trafia {g['zawodnik']}."))
    return w


def z_meczu(m):
    """Przykłady obronne: tu liczy się cały mecz, a nie jeden gol."""
    for dom in (True, False):
        ja, on, stracone = m.nazwa(dom), m.nazwa(not dom), m.gole_strony(not dom)
        pole, pos = liczba(m.stat(not dom, "touches_in_penalty_area")), liczba(m.stat(dom, "ball_possession"))
        if m.czerwone and m.czerwone[0]["dom"] == dom and m.czerwone[0]["minuta"] <= 65:
            mi = m.czerwone[0]["minuta"]
            po = sum(g["dom"] != dom and g["minuta"] > mi for g in m.gole)
            if po == 0:
                yield "blok", 3 + (65 - mi) / 30, f"{ja} gra w dziesięciu od {mi}. minuty i nie traci gola do końca. {on} zbiera w tym czasie {l(sum(s.xg for s in m.zgry(not dom) if s.minuta > mi))} xG."
        elif pos and pos <= 38 and stracone <= 1 and m.punkty(dom) >= 1:
            yield "blok", 1 + (40 - pos) / 20, f"{ja} ma piłkę tylko przez {pos}% czasu, a mimo to {'wygrywa' if m.punkty(dom) == 3 else 'remisuje'} i traci {odmiana(stracone, 'gola', 'gole', 'goli')}."
        if pole and pole >= 28 and stracone == 0:
            yield "obrona_pola", 1 + pole / 30, f"{on} nie strzela gola mimo liczby kontaktów z piłką w polu karnym: {pole}. Wybicia po stronie {ja}: {liczba(m.stat(dom, 'clearances')) or 0}."
        rog = liczba(m.stat(not dom, "corner_kicks"))
        if rog and rog >= 7 and not any(g["dom"] != dom and g.get("sytuacja") == "rzut rożny" for g in m.gole):
            yield "rozny_obrona", rog / 5, f"{on} wykonuje {odmiana(rog, 'rzut rożny', 'rzuty rożne', 'rzutów rożnych')}, {ja} nie traci po nich gola. Wartość tych prób: {l(sum(s.xg for s in m.zgry(not dom) if s.sytuacja == 'rzut rożny'))} xG."
        d75, g75 = (sum(g["dom"] == s and g["minuta"] <= 75 for g in m.gole) for s in (dom, not dom))
        if d75 - g75 == 1 and m.punkty(dom) == 3:
            x = sum(s.xg for s in m.zgry(not dom) if s.minuta > 75)
            yield "koncowka", 2 - x, f"{ja} prowadzi jednym golem po 75 minutach i dowozi zwycięstwo. {on} ma w końcówce {l(x)} xG."
        ter, kon = liczba(m.stat(dom, "final_third_entries")), sum(s.sytuacja == "kontratak" for s in m.zgry(not dom))
        if ter and ter >= 60 and kon == 0:
            yield "zabezpieczenie", ter / 50, f"Wejścia w ostatnią tercję: {ja} {ter}. Strzały z kontrataku, na które pozwala: 0 (rywal: {on})."


def zbierz(mecze, ligi):
    """Dopisuje świeże przykłady do posty/przyklady.json. Zostają trzy na ćwiczenie."""
    stare = wczytaj_json(PLIK, {}) or {}
    nowe = {k: [] for k in CWICZENIA}
    for m in mecze:
        baza = {"mecz": f"{m.dom} – {m.gosc} {m.wynik}", "id": m.id, "data": m.data[:10], "liga": ligi[m.liga]["nazwa"], "dom": m.dom, "gosc": m.gosc}
        for g in m.gole:
            for k, (sila, opis) in z_gola(g).items():
                nowe[k].append({**baza, "minuta": g["minuta"], "sila": round(sila, 2), "opis": opis, "druzyna": m.nazwa(g["dom"]), "akcja": g["akcja"]})
        for k, sila, opis in z_meczu(m):
            nowe[k].append({**baza, "minuta": None, "sila": round(sila, 2), "opis": opis})
    wynik = {}
    for k in CWICZENIA:
        lista, mecze_ = [], set()
        swieze = sorted(nowe[k], key=lambda x: -x["sila"])
        for x in swieze + [s for s in stare.get(k, []) if s["id"] not in {n["id"] for n in swieze}]:
            if x["id"] not in mecze_ and len(lista) < NA_CWICZENIE:
                mecze_.add(x["id"])
                lista.append(x)
        wynik[k] = lista
    zapisz_json(PLIK, wynik)
    return wynik


__all__ = ["zbierz", "opis_gola"]
