"""Trzy wielkości każdego ćwiczenia: mała grupa, standard i 11 na 11.

Mała grupa to ten sam schemat bez zawodników, którzy nie są potrzebni. W wersji 11 na 11 program dostawia
brakujących: każdy stoi na swojej pozycji, przesuwa się za piłką i nie zasłania podań ani strzałów.
"""
import math

# klucz: zostają, od której fazy zaczynamy, które rozwiązania
MALE = {
    "dosrodkowanie": ("a1 a2 a3 b2 b3 gk", 1, (0, 1, 2)), "wycofanie": ("a2 a3 a4 a5 b1 b2 b3 gk", 1, (0, 1, 2)), "wykonczenie": (None, 0, (0, 1, 2)),
    "koncowka": ("a1 a2 a3 a4 a5 a6 b2 b4 b5", 1, (0, 1, 2)), "blok": ("a4 a7 a8 a9 b3 b5 b8 gk", 1, (0, 1)), "zabezpieczenie": ("a2 a4 a5 a6 a7 b1 b4 b5 gk", 1, (0, 1, 2)), "kontra": (None, 0, (0, 1, 2)),
    "rozny": ("a1 a2 a3 a4 a5 b1 b2 b3 gk", 0, (0, 1, 2)), "trzeci": ("a1 a2 a3 a4 a5 b1 b2 b4 gk", 0, (0, 1, 2)), "przerzut": ("a1 a5 a6 a7 b3 b4 b6 gk", 2, (0, 1, 2)), "szybki_atak": ("a1 a2 a3 a4 b1 b2 b3 gk", 0, (0, 1)),
    "pulapka": ("a1 a2 a3 a4 b1 b2 b3 b4 gk", 0, (0, 1, 2)), "obrona_pola": ("a1 a2 a4 a5 b1 b2 b3 b5 gk", 0, (0, 1, 2, 3)), "rozny_obrona": ("a1 a2 a5 a7 b1 b2 b4 gk", 0, (0, 1, 2)), "wolny": ("a1 a3 a4 a5 b2 b3 b4 gk", 0, (0, 1, 2)),
}

# klucz: (mała grupa: kto, jak), (11 na 11: jak)
OPISY = {
    "dosrodkowanie": (("6 osób: skrzydłowy, dwóch nabiegających, dwóch stoperów i bramkarz", "Pole karne i pas przy linii bocznej. Skrzydłowy zaczyna z piłką, po 6 akcjach zmiana ról."), "Całe boisko. Gol po dośrodkowaniu liczy się za 2, każdy inny za 1. W polu karnym w chwili zagrania musi być co najmniej trzech atakujących."),
    "wycofanie": (("8 osób: 4 na 3 plus bramkarz", "Boisko 40 na 35 metrów z jedną bramką. Po stracie obrońcy wybijają piłkę za linię i zaczyna następna akcja."), "Całe boisko. Gol po podaniu wstecznym z linii końcowej liczy się za 3, każdy inny za 1."),
    "wykonczenie": (("4 osoby: 2 na 1 plus bramkarz", "Samo pole karne. Można ćwiczyć nawet w trójkę, bez obrońcy, wtedy na strzał są 3 sekundy."), "Całe boisko, ale w polu karnym można mieć najwyżej dwa kontakty. Kto złamie zasadę, oddaje piłkę."),
    "koncowka": (("9 osób: 6 na 3, bez dużych bramek", "Boisko 40 na 40 metrów, dwie małe bramki. Trójka po odbiorze ma 5 sekund na strzał do dowolnej bramki."), "Całe boisko, ostatnie 10 minut meczu. Niebiescy zaczynają od 1:0, rywal może grać z dodatkowym napastnikiem kosztem obrońcy."),
    "blok": (("8 osób: 4 na 3 plus bramkarz", "Jedna boczna strefa, 35 na 30 metrów. Atak ma 20 sekund, potem piłka przechodzi do broniących."), "Całe boisko. Przez 15 minut niebiescy bronią na własnej połowie i grają tylko z kontrataku. Gol po odbiorze liczy się za 3."),
    "zabezpieczenie": (("9 osób: 5 na 3 plus bramkarz", "Boisko 40 na 40 metrów. Trener sam oddaje piłkę rywalowi, żeby strata przychodziła z zaskoczenia."), "Całe boisko. Odbiór w 5 sekund po stracie to 1 punkt, a gol po takim odbiorze to 3."),
    "kontra": (("7 osób: 3 na 2, trzeci obrońca goni, do tego bramkarz", "Pas od linii środkowej do bramki. Dwie trójki na zmianę, każda ma 10 sekund."), "Całe boisko. Po odbiorze na własnej połowie drużyna ma 12 sekund na strzał, inaczej oddaje piłkę."),
    "rozny": (("9 osób: 5 na 3 plus bramkarz", "Pole karne. Obrońców jest mniej, więc liczy się celność zagrania i moment startu."), "Pełne ustawienie obu drużyn. Po wybiciu gra trwa dalej na całym boisku, a kontratak po rogu rywala liczy się za 2."),
    "trzeci": (("9 osób: 5 na 3 plus bramkarz", "Boisko 40 na 35 metrów. Napastnik gra na jeden kontakt."), "Całe boisko. Gol jest ważny za 3, gdy w akcji było zgranie do zawodnika ustawionego przodem do bramki."),
    "przerzut": (("8 osób: 4 na 3 plus bramkarz", "Połowa boiska. Zaczyna podanie na drugą stronę, dalej gra się normalnie do bramki."), "Całe boisko podzielone na trzy pasy. Gol liczy się za 2, jeśli piłka przeszła w akcji z jednego skrajnego pasa do drugiego."),
    "szybki_atak": (("8 osób: 4 na 3 plus bramkarz", "Boisko 45 na 40 metrów. Piłkę wprowadza rywal, odbiór uruchamia zegar: 10 sekund na strzał."), "Całe boisko. Po odbiorze w środkowej strefie są najwyżej cztery podania do strzału. Gol po nich liczy się za 3."),
    "pulapka": (("9 osób: 4 na 4 plus bramkarz rywala", "Boisko 40 na 35 metrów. Rywal musi zacząć krótkim podaniem od bramkarza."), "Całe boisko. Rywal każdą akcję zaczyna krótko od bramkarza. Odbiór na jego połowie to 1 punkt, gol po nim 3."),
    "obrona_pola": (("9 osób: 4 na 4 plus bramkarz", "Pole karne i pas przy linii bocznej. Po odbiorze jedno podanie do małej bramki."), "Całe boisko. Rywal może strzelać gole tylko po dośrodkowaniach, a broniący po wybiciu grają normalny kontratak."),
    "rozny_obrona": (("8 osób: 4 na 3 plus bramkarz", "Pole karne. Każdy broniący odpowiada za jedną strefę: bliższy słupek, środek, krótkie rozegranie i druga piłka."), "Pełne ustawienie obu drużyn, 8 rogów z rzędu. Drużyna, która obroni wszystkie, dostaje 3 punkty."),
    "wolny": (("8 osób: 4 na 3 plus bramkarz", "Połowa boiska. Wykonawca zmienia miejsce kopnięcia po każdej próbie."), "Pełne ustawienie obu drużyn. Po każdym rzucie wolnym gra trwa dalej, aż piłka opuści boisko."),
}

ATAK = [(20, 47), (34, 49), (48, 47), (27, 37), (42, 37), (5, 26), (63, 26), (22, 25), (47, 25), (34, 33)]
BLOK = [(14, 13), (28, 11), (41, 11), (54, 13), (10, 23), (27, 22), (42, 22), (58, 23), (29, 34), (41, 35)]
SKALA = [(-dx, -dy) for r in range(0, 26, 2) for dx, dy in sorted({(round(r * math.cos(k * math.pi / 8)), round(r * math.sin(k * math.pi / 8))) for k in range(16)})]


def drogi(c):
    """Każda droga od początku do gola: [(pozycje, piłka), ...]"""
    for r in c["rozwiazania"]:
        g, p = {k: tuple(v) for k, v in c["gracze"].items()}, c["pilka"]
        w = [(g, p)]
        for f in c["fazy"] + r["fazy"]:
            g = {**g, **{k: tuple(v) for k, v in f["ruchy"].items()}}
            p = f["pilka"]
            w.append((g, p))
        yield w


def gdzie(g, p):
    return tuple(p) if isinstance(p, (list, tuple)) else g[p]


def _od_odcinka(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _za_pilka(baza, pilka):
    """Zawodnik bez zadania przesuwa się razem z drużyną, ale mniej niż piłka."""
    return (round(max(1.5, min(66.5, baza[0] + 0.22 * (pilka[0] - 34))), 1), round(max(2.5, min(51, baza[1] + 0.12 * (min(pilka[1], 52) - 26))), 1))


def mala(c, zostaja, od, ktore):
    zostaja = set(zostaja.split()) if isinstance(zostaja, str) else set(zostaja or c["gracze"])
    g, p = dict(c["gracze"]), c["pilka"]
    for f in c["fazy"][:od]:
        g, p = {**g, **f["ruchy"]}, f["pilka"]
    tnij = lambda f: {"ruchy": {k: v for k, v in f["ruchy"].items() if k in zostaja}, "pilka": f["pilka"]}
    return {"gracze": {k: v for k, v in g.items() if k in zostaja}, "pilka": p, "fazy": [tnij(f) for f in c["fazy"][od:]], "rozwiazania": [{"nr": i, "fazy": [tnij(f) for f in c["rozwiazania"][i]["fazy"]]} for i in ktore], "od": od}


def _dobre(baza, druzyna, trasy, dodani):
    for t in trasy:
        for i, (g, p) in enumerate(t):
            b = gdzie(g, p)
            ja = _za_pilka(baza, b)
            wszyscy = list(g.values()) + [_za_pilka(x, b) for x, _ in dodani]
            if any(math.dist(ja, x) < 4 for x in wszyscy) or math.dist(ja, b) < 4:
                return False
            if i:
                stad = gdzie(*t[i - 1])
                if math.dist(stad, b) > 3 and _od_odcinka(ja, stad, b) < (2.6 if druzyna == "b" else 1.8):
                    return False
                if druzyna == "b" and isinstance(p, str) and p[0] == "a" and math.dist(ja, b) < 5:
                    return False                  # dostawiony rywal nie kryje zawodnika, który ma być wolny
    return True


def duza(c):
    """Dostawia zawodników do 10 z pola w każdej drużynie. None, gdy nie da się tego zrobić czysto."""
    broni = bool(c["bramki"])                          # niebiescy bronią dużej bramki
    trasy, dodani = list(drogi(c)), []
    for druzyna, wzor in (("a", BLOK if broni else ATAK), ("b", ATAK if broni else BLOK)):
        obecni = [v for k, v in c["gracze"].items() if k[0] == druzyna]
        nr = max([int(k[1:]) for k in c["gracze"] if k[0] == druzyna], default=0)
        wolne = list(wzor)
        for v in obecni:                               # każdy obecny zajmuje najbliższą pozycję w ustawieniu
            if wolne:
                wolne.remove(min(wolne, key=lambda w: math.dist(w, v)))
        for w in wolne[:10 - len(obecni)]:
            miejsce = next(((w[0] - dx, w[1] - dy) for dx, dy in SKALA if 2 <= w[0] - dx <= 66 and 4 <= w[1] - dy <= 51 and _dobre((w[0] - dx, w[1] - dy), druzyna, trasy, dodani)), None)
            if not miejsce:
                return None
            nr += 1
            dodani.append((miejsce, f"{druzyna}{nr}"))
    start = gdzie(c["gracze"], c["pilka"])
    g = dict(c["gracze"]) | {k: list(_za_pilka(m, start)) for m, k in dodani}

    def dodaj(f, stan):
        stan |= f["ruchy"]
        b = gdzie(stan, f["pilka"])
        return {"ruchy": {**f["ruchy"], **{k: list(_za_pilka(m, b)) for m, k in dodani}}, "pilka": f["pilka"]}
    stan = dict(c["gracze"])
    wsp = [dodaj(f, stan) for f in c["fazy"]]
    roz = []
    for i, r in enumerate(c["rozwiazania"]):
        s = dict(stan)
        roz.append({"nr": i, "fazy": [dodaj(f, s) for f in r["fazy"]]})
    return {"gracze": g, "pilka": c["pilka"], "fazy": wsp, "rozwiazania": roz, "od": 0}


def standard(c):
    return mala(c, None, 0, range(len(c["rozwiazania"])))


def bledy(c, w=None):
    """Kontrola ruchu: piłka kończy w bramce, nikt nie jest na spalonym, zawodnicy na siebie nie wchodzą."""
    c = {**c, **(w or {})}
    zle = []
    for r, t in zip(c["rozwiazania"], drogi(c)):
        k = t[-1][1]
        if isinstance(k, str) or not ((30.3 < k[0] < 37.7 and k[1] < 0) or any(abs(k[0] - x) < 2.2 and k[1] > y for x, y in c["bramki"])):
            zle.append("koniec poza bramką")
        for (g, p), (h, q) in zip(t, t[1:]):
            if isinstance(q, str) and q not in h or isinstance(p, str) and p not in g:
                zle.append("piłka u nieobecnego")
                continue
            srodek = {x: (g[x][0] + (h[x][0] - g[x][0]) * 0.18, g[x][1] + (h[x][1] - g[x][1]) * 0.18) for x in g}
            if isinstance(p, str) and isinstance(q, str) and p != q and p[0] == q[0] == "a" and not c["bramki"] and g[p][1] > 0.5:
                obrona = sorted(srodek[x][1] for x in g if x[0] == "b" or x == "gk")
                if len(obrona) > 1 and srodek[q][1] < min(obrona[1], srodek[p][1]) - 0.3:
                    zle.append(f"spalony {q}")
            n = sorted(h)
            zle += [f"{x} wchodzi na {y}" for i, x in enumerate(n) for y in n[i + 1:] if math.dist(h[x], h[y]) < 2.2]
    return zle


def _licz(w):
    a, b = (sum(k[0] == z and k != "gk" for k in w["gracze"]) for z in "ab")
    n = len(w["gracze"])
    return f"{n} osób: {a} na {b}" + (" plus bramkarz" if "gk" in w["gracze"] else "") if n >= 5 else f"{n} osoby: {a} na {b} plus bramkarz"


def dolacz(klucz, c, wersje=None):
    """Dokłada do ćwiczenia trzy wielkości z opisami. Wersja 11 na 11 pokazuje 21 osób: drugi bramkarz stoi poza kadrem."""
    w = wersje or {"mala": mala(c, *MALE[klucz]), "std": standard(c), "duza": duza(c)}
    (kto, jak), pelne = OPISY.get(klucz) or ((_licz(w["mala"]), c["opisy"]["mala"]), c["opisy"]["duza"])
    opis = {"mala": ("Mała grupa", [("Ilu was trzeba", kto), ("Organizacja", jak)]), "std": ("Pół drużyny", [("Organizacja", c["organizacja"]), ("Dla całej grupy", c["kadra"]), ("Trudniejsza wersja", c["wariant"])]),
            "duza": ("11 na 11", [("Ilu was trzeba", "22 osoby. Animacja pokazuje połowę boiska, więc drugi bramkarz jest poza kadrem"), ("Organizacja", pelne)])}
    return {**c, "wersje": {k: v for k, v in w.items() if v}, "opis_wersji": {k: opis[k] for k in w if w[k]}}
