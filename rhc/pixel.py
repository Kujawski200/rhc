"""Własne pixel arty: odznaki klubów i koszulki zawodników. Bez herbów, zdjęć i podobizn."""
from .kluby import klub
from .wspolne import uprosc

LITERY = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
    "G": "011100101101011", "H": "101101111101101", "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "111101101101101", "O": "010101101101010", "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101",
    "S": "011100010001110", "T": "111010010010010", "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111", "2": "110001010100111", "3": "110001010001110",
    "4": "101101111001001", "5": "111100110001110", "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    " ": "000000000000000", "-": "000000111000000", ":": "000010000010000"}
CYFRY = {
    "0": "0111010001100111010111001100010111 0", "1": "00100011000010000100001000010001110", "2": "01110100010000100010001000100011111", "3": "11111000100010000010000011000101110",
    "4": "00010001100101010010111110001000010", "5": "11111100001111000001000011000101110", "6": "00110010001000011110100011000101110", "7": "11111000010001000100010000100001000",
    "8": "01110100011000101110100011000101110", "9": "01110100011000101111000010001001100"}
CYFRY["0"] = "01110100011001110101110011000101110"
DLON = ["....X.......", "..X.X.X.....", "..X.X.X.X...", "..X.X.X.X...", "..X.X.X.X...", "..XXXXXXX...", "X.XXXXXXX...", "XXXXXXXXX...", ".XXXXXXXX...",
        "..XXXXXXX...", "...XXXXX....", "...XXXXX...."]


def _svg(siatka, tytul="", klasa="pixel"):
    """Siatka kolorów -> SVG. Sąsiednie piksele w wierszu łączymy w jeden prostokąt."""
    h, w, out = len(siatka), max(map(len, siatka)), []
    for y, wiersz in enumerate(siatka):
        x = 0
        while x < len(wiersz):
            k, s = wiersz[x], x
            while x < len(wiersz) and wiersz[x] == k:
                x += 1
            if k:
                out.append(f'<rect x="{s}" y="{y}" width="{x - s}" height="1" fill="{k}"/>')
    opis = f' role="img" aria-label="{tytul}"' if tytul else ' aria-hidden="true"'
    return f'<svg class="{klasa}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges"{opis}>{"".join(out)}</svg>'


def _napis(siatka, tekst, x, y, kolor, font=LITERY, sz=3):
    for z in tekst:
        g = font.get(z, font.get(" ", "0" * 35))
        for i, b in enumerate(g):
            if b == "1" and 0 <= y + i // sz < len(siatka) and 0 <= x + i % sz < len(siatka[0]):
                siatka[y + i // sz][x + i % sz] = kolor
        x += sz + 1


def _jasnosc(k):
    r, g, b = (int(k[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b


def _wzor(wzor, x, y, w, h, a, b):
    return {"pasy": b if (x * 5 // w) % 2 else a, "obrecze": b if (y // 3) % 2 else a, "polowa": b if x >= w / 2 else a, "szarfa": b if abs((x - w / 2) + (y - h / 2)) < 2.2 else a,
            "krzyz": b if abs(x - w // 2) <= 1 or abs(y - h // 3) <= 1 else a, "pas": b if abs(x - w // 2) <= 1 else a}.get(wzor, a)


TARCZA = [15] * 11 + [13, 13, 11, 9, 7, 5, 3]


def odznaka(nazwa):
    k = klub(nazwa)
    a, b = k["kolory"][0], k["kolory"][-1]
    s = [[None] * 15 for _ in TARCZA]
    for y, szer in enumerate(TARCZA):
        od = (15 - szer) // 2
        for x in range(od, od + szer):
            brzeg = y == 0 or x in (od, od + szer - 1) or y == len(TARCZA) - 1 or (y + 1 < len(TARCZA) and TARCZA[y + 1] < szer and x < od + 1 + (szer - TARCZA[y + 1]) // 2) \
                or (y + 1 < len(TARCZA) and TARCZA[y + 1] < szer and x >= od + szer - 1 - (szer - TARCZA[y + 1]) // 2)
            s[y][x] = "#E6E6E6" if brzeg else _wzor(k["wzor"], x, y, 15, 18, a, b)
    for y in range(4, 11):
        for x in range(1, 14):
            s[y][x] = "#000000"
    if k["wzor"] == "rekawy" or k["wzor"] == "gladki":
        for x in range(1, 14):
            s[3][x] = s[11][x] = b if s[11][x] else None
        s[11][1] = s[11][13] = "#E6E6E6"
    _napis(s, uprosc(k["skrot"]).upper()[:3], 2, 5, "#FFFFFF")
    return _svg(s, f"Odznaka: {k['nazwa']}", "pixel odznaka")


def koszulka(nazwa, nazwisko, nr):
    """Zawodnik od tyłu: barwy klubu, numer i nazwisko. Celowo bez twarzy."""
    k = klub(nazwa)
    a, b = k["kolory"][0], k["kolory"][-1]
    rekaw = b if k["wzor"] == "rekawy" else a
    skora, wlosy = "#8C8C8C", "#5A5A5A"
    s = [[None] * 28 for _ in range(33)]

    def prost(x, y, w, h, kolor):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                s[yy][xx] = kolor(xx, yy) if callable(kolor) else kolor
    prost(10, 0, 8, 1, wlosy), prost(9, 1, 10, 5, wlosy), prost(10, 6, 8, 2, skora), prost(8, 3, 1, 2, skora), prost(19, 3, 1, 2, skora), prost(12, 8, 4, 1, skora)
    prost(10, 9, 8, 1, b), prost(6, 10, 16, 23, lambda x, y: _wzor(k["wzor"], x - 6, y - 10, 16, 23, a, b))
    prost(3, 11, 3, 8, rekaw), prost(22, 11, 3, 8, rekaw), prost(2, 12, 1, 7, rekaw), prost(25, 12, 1, 7, rekaw)
    prost(2, 18, 4, 1, b), prost(22, 18, 4, 1, b), prost(2, 19, 3, 9, skora), prost(23, 19, 3, 9, skora)
    n = str(nr or "")
    if n:
        szer = len(n) * 6 - 1
        jednolita = k["wzor"] in ("gladki", "rekawy")
        if not jednolita:
            prost(14 - (szer + 4) // 2, 14, szer + 4, 11, "#000000")
        kolor = "#FFFFFF" if not jednolita or _jasnosc(a) < 140 else "#111111"
        _napis(s, n, 14 - szer // 2 - (szer % 2 == 0), 16, kolor, CYFRY, 5)
    return _svg(s, f"{nazwisko}, {k['nazwa']}" + (f", numer {n}" if n else ""), "pixel koszulka")


def napis(tekst, kolor="#FFFFFF"):
    t = uprosc(tekst).upper()
    s = [[None] * max(1, len(t) * 4 - 1) for _ in range(5)]
    _napis(s, t, 0, 0, kolor)
    return _svg(s, tekst, "pixel napis")


def tablica(a, b):
    """Wynik jak na starej tablicy świetlnej."""
    lewa, prawa = str(a), str(b)
    w = (len(lewa) + len(prawa)) * 6 + 5
    s = [[None] * w for _ in range(7)]
    _napis(s, lewa, 0, 0, "#FFFFFF", CYFRY, 5)
    x = len(lewa) * 6 + 1
    s[2][x] = s[4][x] = "#FFFFFF"
    _napis(s, prawa, x + 2 + 1, 0, "#FFFFFF", CYFRY, 5)
    return _svg([w[: x + 3 + len(prawa) * 6 - 1] for w in s], f"Wynik {a}:{b}", "pixel tablica")


def liczba(n):
    t = str(n)
    s = [[None] * (len(t) * 6 - 1) for _ in range(7)]
    _napis(s, t, 0, 0, "#FFFFFF", CYFRY, 5)
    return _svg(s, t, "pixel cyfry")


def dlon():
    return _svg([["#FFFFFF" if z == "X" else None for z in w] for w in DLON], "", "pixel dlon")
