"""Rola zawodnika w konkretnym meczu, np. lewy skrzydłowy albo stoper.

Źródło zna tylko cztery pozycje (G, D, M, F). Rolę odczytujemy z dwóch rzeczy:
1. miejsca w składzie: źródło wypisuje linie ustawienia od obrony, a każdą od prawej do lewej,
2. średniej pozycji na boisku (y: 0 = prawa strona, 100 = lewa). Rozstrzyga ona, gdy ktoś grał gdzie indziej, niż zapowiadało ustawienie.
"""
NAZWY = {"BR": "bramkarz", "LO": "lewy obrońca", "PO": "prawy obrońca", "LW": "lewy wahadłowy", "PW": "prawy wahadłowy", "SO": "stoper", "DP": "defensywny pomocnik", "SP": "środkowy pomocnik",
         "OP": "ofensywny pomocnik", "LS": "lewy skrzydłowy", "PS": "prawy skrzydłowy", "N": "napastnik"}
SRODEK = 10          # bliżej osi boiska niż tyle: zawodnik z boku grał w środku
BOK = 20             # dalej od osi niż tyle: zawodnik ze środka grał z boku


def _strona(y, lewa, prawa):
    return lewa if y >= 50 else prawa


def _z_ustawienia(formacja, nr):
    """Rola według miejsca w składzie (nr 0 = bramkarz) albo None przy nieczytelnym ustawieniu."""
    try:
        linie = [int(x) for x in (formacja or "").split("-")]
    except ValueError:
        return None
    if sum(linie) != 10 or len(linie) < 3 or not 3 <= linie[0] <= 5:
        return None
    if nr == 0:
        return "BR"
    nr -= 1
    for i, ile in enumerate(linie):
        if nr < ile:
            break
        nr -= ile
    prawy, lewy = nr == 0, nr == ile - 1
    if i == 0:
        if ile == 3 or not (prawy or lewy):
            return "SO"
        return ("PO" if prawy else "LO") if ile == 4 else ("PW" if prawy else "LW")
    if i == len(linie) - 1:
        return "N" if ile < 3 or not (prawy or lewy) else "PS" if prawy else "LS"
    if ile >= 4 and (prawy or lewy):
        return ("PW" if prawy else "LW") if linie[0] == 3 else ("PS" if prawy else "LS")
    if i >= 2:                                        # druga linia pomocy, za napastnikiem
        return "OP" if ile < 3 or not (prawy or lewy) else "PS" if prawy else "LS"
    return "DP" if ile == 1 else "SP"


def rola(poz, y=None, formacja="", nr=None):
    """poz: litera ze źródła, nr: miejsce w wyjściowym składzie (None = rezerwowy)."""
    if poz == "G":
        return "BR"
    r = _z_ustawienia(formacja, nr) if nr is not None else None
    if r is None:                                     # rezerwowy albo dziwne ustawienie: zostaje średnia pozycja
        if y is None:
            return None
        bok = abs(y - 50)
        if poz == "D":
            return _strona(y, "LO", "PO") if bok >= 25 else "SO"
        return _strona(y, "LS", "PS") if bok >= BOK else "N" if poz == "F" else "SP"
    if y is None:
        return r
    bok = abs(y - 50)
    if r in ("LS", "PS"):
        return ("N" if poz == "F" else "OP") if bok < SRODEK else _strona(y, "LS", "PS")
    if r in ("SP", "OP", "DP") and bok >= BOK:
        return _strona(y, "LS", "PS")
    return r
