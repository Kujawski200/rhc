"""Nowe ćwiczenie z prawdziwej akcji bramkowej. Powstaje razem z każdym postem o dziwnym meczu.

Z danych pochodzą: kto miał piłkę, skąd podał i skąd strzelił. Źródło nie zna ustawienia pozostałych zawodników,
dlatego obrońców, drugiego nabiegającego i dodatkowe rozwiązania dokłada program. Strona mówi o tym wprost.
"""
import math
from itertools import permutations

from . import przyklady, wielkosci
from .cwiczenia import CWICZENIA
from .wspolne import POSTY, dzis, l, log, odmiana, wczytaj_json, zapisz_json

PLIK = POSTY / "schematy-z-meczow.json"
ILE = 12
BIEG = 12                 # najdłuższy bieg obrońcy w jednej fazie, w metrach


def _pkt(x, y):
    """Układ źródła (x w stronę bramki, y od prawej) na metry połowy boiska z bramką u góry."""
    return (round(max(2, min(66, 68 * (1 - y / 100))), 1), round(max(1.5, min(50, 105 * (1 - x / 100))), 1))


def _posiadania(akcja):
    """Scala zdarzenia w posiadania: [nazwisko, gdzie przyjął, gdzie oddał]."""
    w = []
    for k in akcja:
        p = _pkt(k["x"], k["y"])
        if w and w[-1][0] == k["kto"]:
            w[-1][2] = p
        elif k["kto"] and k["e"] != "save":
            w.append([k["kto"], p, p])
    return w


def _obrona(pilka, a, wolny=None, x=None):
    """Czterech obrońców od strony bramki. „wolny” nie ma krycia, x to numer zawodnika z piłką."""
    kryci = sorted((k for k in a if k not in (wolny, x)), key=lambda k: a[k][1])      # najpierw ci najbliżej bramki
    cel = lambda p, o: (p[0] + (34 - p[0]) * o / max(1, math.dist(p, (34, 0))), p[1] - p[1] * o / max(1, math.dist(p, (34, 0))))
    m = [cel(pilka, 3.4)] + [cel(a[k], 3.0) for k in kryci[:3]]
    while len(m) < 4:
        m.append((34 + (pilka[0] - 34) * 0.3, min(v[1] for v in a.values()) - 1))
    return m


def _rozsun(stan, stale):
    """Odsuwa od siebie zawodników, którzy stoją za blisko. Zawodnicy z danych („stale”) zostają na miejscu."""
    for _ in range(60):
        ruch = False
        for p in stan:
            for q in stan:
                d = math.dist(stan[p], stan[q])
                if p >= q or d >= 3.1:
                    continue
                kto, od = (q, p) if q not in stale else (p, q)
                if kto in stale:
                    continue
                k = math.atan2(stan[kto][1] - stan[od][1], stan[kto][0] - stan[od][0]) if d > 0.1 else 1.0
                stan[kto] = (max(2, min(66, stan[od][0] + 3.3 * math.cos(k))), max(1.2, min(50.5, stan[od][1] + 3.3 * math.sin(k))))
                ruch = True
        if not ruch:
            break
    return stan


def _przestaw(st, k, y=None):
    """Przesuwa dołożonego zawodnika w najbliższe wolne miejsce, na wysokości y albo swojej."""
    y = st[k][1] if y is None else y
    inni = [v for q, v in st.items() if q != k]
    zakres = (31.2, 36.8) if k == "gk" else (4, 64)
    for krok in range(0, 90):
        for zn in (1, -1):
            x = st[k][0] + zn * krok * 0.4
            if zakres[0] <= x <= zakres[1] and all(math.dist((x, y), v) >= (2.5 if k == "gk" else 2.9) for v in inni):
                st[k] = [round(x, 1), round(y, 1)]
                return True
    return False


def _ten_sam_obronca(przed, st):
    """Numeruje obrońców tak, żeby każdy biegł najkrócej od poprzedniego ustawienia."""
    b = ["b1", "b2", "b3", "b4"]
    p = min(permutations(b), key=lambda p: sum(math.dist(przed[x], st[y]) ** 2 for x, y in zip(b, p)))
    for x, cel in zip(b, [st[y] for y in p]):
        d = math.dist(przed[x], cel)
        st[x] = cel if d <= BIEG else [round(przed[x][i] + (cel[i] - przed[x][i]) * BIEG / d, 1) for i in (0, 1)]


def _napraw(trasy):
    """trasy: listy [(ustawienie, piłka), ...]. Poprawia tylko obrońców i bramkarza: linię spalonego i zderzenia."""
    for _ in range(6):
        for t in trasy:
            for (g, p), (h, q) in zip(t, t[1:]):
                if isinstance(p, str) and isinstance(q, str) and p != q:
                    cel = min(0.82 * g[q][1] + 0.18 * h[q][1], 99) - 0.3
                    if 0.82 * g[p][1] + 0.18 * h[p][1] <= cel:
                        continue                              # piłka jest bliżej bramki niż odbierający
                    b = min((k for k in g if k[0] == "b"), key=lambda k: g[k][1])
                    if 0.82 * g[b][1] + 0.18 * h[b][1] > cel:
                        _przestaw(g, b, max(1.3, min(g[b][1], (cel - 0.18 * h[b][1]) / 0.82)))
            for st, _ in t:
                for k in sorted(st):
                    if (k[0] == "b" or k == "gk") and any(math.dist(st[k], v) < 2.4 for q, v in st.items() if q != k):
                        _przestaw(st, k)


def zbuduj(m, gol, liga, niedawne=()):
    """Ćwiczenie z jednego gola albo None, gdy zapis akcji jest za krótki lub ruch nie przechodzi kontroli."""
    pos = [p for p in _posiadania(gol.get("akcja") or []) if p[2][1] < 50][-4:]
    if len(pos) < 2 or gol["typ"] == "own" or gol.get("sytuacja") == "rzut karny":
        return None
    nr = {n: f"a{i}" for i, n in enumerate(dict.fromkeys(p[0] for p in pos), 1)}
    if len(nr) < 2:
        return None
    a_nr, s_nr = nr[pos[-2][0]], nr[pos[-1][0]]
    daj, przyj, strzal = pos[-2][2], pos[-1][1], pos[-1][2]
    if a_nr == s_nr or strzal[1] > 32 or math.dist(daj, przyj) < 3:
        return None
    ile = len(nr)
    drugi, wsparcie = f"a{ile + 1}", f"a{ile + 2}"                # dwóch zawodników dołożonych przez program
    lewo = daj[0] < 34                                            # piłka po lewej stronie
    dalszy = (41.0 if lewo else 27.0)
    blisko = daj[1] < 30

    # pozycje atakujących w chwili decyzji
    decyzja = {a_nr: daj, s_nr: (przyj[0] + (przyj[0] - daj[0]) * 0.1, min(50, przyj[1] + 5)), drugi: (dalszy, max(11, min(40, daj[1] + 3, przyj[1] + 9))), wsparcie: (34 + (6 if lewo else -6) * (0.3 if blisko else -1.6), min(46, max(21, daj[1] + 8)))}
    for n, k in nr.items():
        if k not in decyzja:
            ost = [p for p in pos if nr[p[0]] == k][-1][2]
            decyzja[k] = (ost[0], min(50, max(ost[1], daj[1] + 4)))
    stale = {a_nr}

    z_rogu = gol.get("sytuacja") == "rzut rożny"

    def klatka(at, pilka, wolny=None, z_pilka=None, gk=None, cofnij=0, przesun=0.0, trzymaj=()):
        """Pełne ustawienie dla danej chwili: atak + obrona + bramkarz. Najgłębszy obrońca pilnuje linii spalonego."""
        a = {k: tuple(v) for k, v in at.items()}
        b = _obrona(pilka, a, wolny, z_pilka)
        b = [(x + przesun, max(2.5, y - cofnij)) for x, y in b]
        przed = [v[1] for k, v in a.items() if k != z_pilka] or [20]
        i = min(range(4), key=lambda j: b[j][1])
        b[i] = (b[i][0], max(2.2, min(b[i][1], min(przed) - 0.6)))
        st = {**a, **{f"b{j + 1}": v for j, v in enumerate(b)}, "gk": gk or (34 + (pilka[0] - 34) * 0.12, 1.4)}
        st = _rozsun(st, {*stale, *(trzymaj or ()), *( [z_pilka] if z_pilka else [])})
        if z_rogu and pilka[1] < 4 and abs(pilka[0] - 34) > 24:       # przepisy: przy rzucie rożnym obrońca stoi co najmniej 9,15 m od piłki
            d = math.dist(pilka, (34, 12))
            for k in [k for k in st if k[0] == "b" and math.dist(st[k], pilka) < 9.6]:
                st[k] = (pilka[0] + (34 - pilka[0]) * 9.8 / d, pilka[1] + (12 - pilka[1]) * 9.8 / d)
                st = _rozsun(st, {*stale, *(trzymaj or ()), k})
        return {k: [round(v[0], 1), round(v[1], 1)] for k, v in st.items()}

    # wspólny początek: prawdziwe podania aż do chwili przed ostatnim zagraniem
    pierwsze = {}
    for p in pos:
        pierwsze.setdefault(nr[p[0]], p[1])
    at = {**decyzja, **{k: (v[0], min(50, v[1] + (0 if i == 0 else 7))) for i, (k, v) in enumerate(pierwsze.items())}}
    at[drugi], at[wsparcie] = (dalszy, min(48, decyzja[drugi][1] + 10)), (decyzja[wsparcie][0], min(50, decyzja[wsparcie][1] + 6))
    at = {k: (v[0], min(50, v[1])) for k, v in at.items()}
    start = klatka(at, pos[0][1], z_pilka=nr[pos[0][0]])
    fazy = [(None, start, nr[pos[0][0]])]                         # (opis, pełne ustawienie, piłka)

    def faza(opis, pilka, nowy, lista):
        lista.append((opis, {k: list(v) for k, v in nowy.items()}, pilka))

    for i, (n, przyjecie, oddanie) in enumerate(pos[:-1]):
        k = nr[n]
        ostatnie = i == len(pos) - 2
        if i:
            at = {**at, k: przyjecie, nr[pos[i - 1][0]]: pos[i - 1][2]}
            faza(f"{pos[i - 1][0]} podaje do: {n}.", k, klatka(decyzja if ostatnie and math.dist(przyjecie, oddanie) <= 4 else at, przyjecie, z_pilka=k), fazy)
        if math.dist(przyjecie, oddanie) > 4 or (ostatnie and not i):
            at = decyzja if ostatnie else {**at, k: oddanie}
            faza(f"{n} prowadzi piłkę {l(math.dist(przyjecie, oddanie), 0)} m." if math.dist(przyjecie, oddanie) > 4 else f"{n} ma piłkę i podnosi głowę.", k, klatka(at, oddanie, z_pilka=k), fazy)
    kto, strz = pos[-2][0], pos[-1][0]
    wys = math.dist(daj, przyj)
    rog_boiska = daj[1] < 4 and abs(daj[0] - 34) > 24 and z_rogu
    if rog_boiska:
        nazwa, zagranie = "Dośrodkowanie z rogu", "dośrodkowuje z rzutu rożnego"
    elif daj[1] < 14 and przyj[1] > daj[1] + 1.5:
        nazwa, zagranie = "Wycofanie piłki", "cofa piłkę do kolegi"
    elif abs(daj[0] - 34) > 16 and abs(przyj[0] - 34) < 13:
        nazwa, zagranie = "Zagranie z boku w pole karne", "zagrywa z boku w pole karne"
    elif daj[1] - przyj[1] > 7:
        nazwa, zagranie = "Podanie za linię obrony", "podaje za linię obrony"
    else:
        nazwa, zagranie = "Podanie do wolnego kolegi", "podaje do wolnego kolegi"
    rog = lambda x: 36.6 if x < 34 else 31.4                       # strzał w dalszy róg
    roz = []

    def rozwiazanie(nazwa, pkt, sygnal, kroki):
        lista = []
        for opis, pilka, nowy in kroki:
            faza(opis, pilka, nowy, lista)
        roz.append({"nazwa": nazwa, "pkt": pkt, "sygnal": sygnal, "fazy": lista})

    # 1. tak padł gol
    a1 = {**decyzja, s_nr: decyzja[s_nr]}
    a2 = {**decyzja, s_nr: przyj}
    kr = [("Przed bramką robi się wolne miejsce.", a_nr, klatka(a1, daj, wolny=s_nr, z_pilka=a_nr)),
          (f"{kto} {zagranie}, odległość {l(wys, 0)} m. Piłkę dostaje {strz}.", s_nr, klatka(a2, przyj, wolny=s_nr, z_pilka=s_nr, trzymaj=(s_nr,)))]
    if math.dist(przyj, strzal) > 4:
        kr.append((f"{strz} zbliża się do bramki o {l(max(0, przyj[1] - strzal[1]), 0)} m." if przyj[1] - strzal[1] > 2 else f"{strz} szuka pozycji do strzału.", s_nr, klatka({**a2, s_nr: strzal}, strzal, z_pilka=s_nr, trzymaj=(s_nr,))))
    kr.append((f"Strzał z {l(math.dist(strzal, (34, 0)), 0)} m. Tak padł gol w meczu.", [rog(strzal[0]), -0.9], {**kr[-1][2], "gk": [33.2 if strzal[0] < 34 else 34.8, 1.5]}))
    rozwiazanie(nazwa, 3, "Obrońca strzelca patrzy na piłkę i zostawia mu miejsce.", kr)

    # inne zakończenia: program wybiera te, których dawno nie było w ćwiczeniach z meczów
    st_ = 1 if lewo else -1                                       # kierunek od piłki do środka boiska
    dalekie = math.dist(daj, (34, 0))

    def wejscie():
        cel = (34 + (daj[0] - 34) * 0.42, max(9.5, min(daj[1] * 0.6, 14)))
        if math.dist(cel, daj) > 21:
            cel = (daj[0] + (cel[0] - daj[0]) * 21 / math.dist(cel, daj), daj[1] + (cel[1] - daj[1]) * 21 / math.dist(cel, daj))
        k1 = klatka({**decyzja}, (daj[0], daj[1]), z_pilka=None)
        k1["b1"] = [round(34 + (daj[0] - 34) * 0.2, 1), round(max(4.5, cel[1] - 6), 1)]
        k1 = {k: [round(v[0], 1), round(v[1], 1)] for k, v in _rozsun({k: tuple(v) for k, v in k1.items()}, {a_nr}).items()}
        k2 = klatka({**decyzja, a_nr: cel}, cel, z_pilka=a_nr, trzymaj=(a_nr,), gk=(34 + (cel[0] - 34) * 0.2, 3))
        return "Samodzielne wejście", 2, "Obrońcy kryją wszystkie podania i nikt nie wychodzi do piłki.", [
            ("Każdy atakujący ma przy sobie rywala, ale droga z piłką jest otwarta.", a_nr, k1), (f"Zawodnik z piłką wchodzi {l(math.dist(cel, daj), 0)} m w stronę bramki.", a_nr, k2),
            ("Strzał, zanim ktoś doskoczy.", [rog(cel[0]), -0.9], {**k2, "gk": [33.4 if cel[0] < 34 else 34.6, 1.8]})]

    def druga_strona():
        kon = (dalszy, max(6, min(decyzja[drugi][1] - 5, 13)))
        k1 = klatka(decyzja, daj, wolny=drugi, z_pilka=a_nr, przesun=-3 * st_)
        k2 = klatka({**decyzja, drugi: kon, s_nr: (przyj[0], max(przyj[1], kon[1] + 3))}, kon, wolny=drugi, z_pilka=drugi, przesun=-3 * st_, trzymaj=(drugi,))
        return "Piłka na drugą stronę", 3, "Cała obrona przesuwa się w stronę piłki.", [
            ("Po drugiej stronie boiska jeden zawodnik zostaje sam.", a_nr, k1), ("Podanie nad obroną albo za jej plecami.", drugi, k2),
            ("Wykończenie z pierwszej piłki.", [rog(kon[0]), -0.9], {**k2, "gk": [33.3 if kon[0] < 34 else 34.7, 1.6]})]

    def cofniecie():
        if not blisko:
            return None
        cel = (decyzja[wsparcie][0], max(16.5, min(decyzja[wsparcie][1] - 4, 24)))
        k1 = klatka(decyzja, daj, wolny=wsparcie, z_pilka=a_nr, cofnij=4)
        k2 = klatka({**decyzja, wsparcie: cel}, cel, wolny=wsparcie, z_pilka=wsparcie, trzymaj=(wsparcie,), cofnij=3)
        return "Cofnięcie przed pole karne", 2, "Obrona cofa się pod samą bramkę.", [
            ("Przed polem karnym robi się pusto.", a_nr, k1), ("Podanie do nadbiegającego pomocnika.", wsparcie, k2), ("Strzał, zanim obrona wyjdzie do piłki.", [rog(cel[0]), -0.9], {**k2, "gk": [33.4 if cel[0] < 34 else 34.6, 1.5]})]

    def klepka():
        if not 9 < daj[1] < 40:
            return None
        partner = (max(4, min(64, daj[0] + 8 * st_)), max(9, daj[1] - 1))
        cel = (max(6, min(62, daj[0] + 3 * st_)), max(7, daj[1] - 11))
        k1 = klatka({**decyzja, wsparcie: (partner[0], partner[1] + 2)}, daj, wolny=wsparcie, z_pilka=a_nr)
        k1["b1"] = [round(daj[0] + 0.4 * st_, 1), round(daj[1] - 2.9, 1)]
        k2 = klatka({**decyzja, wsparcie: partner, a_nr: (daj[0] - 0.5 * st_, daj[1] - 0.8)}, partner, wolny=a_nr, z_pilka=wsparcie, trzymaj=(wsparcie, a_nr))
        k3 = klatka({**decyzja, wsparcie: partner, a_nr: cel}, cel, wolny=a_nr, z_pilka=a_nr, trzymaj=(wsparcie, a_nr))
        return "Klepka", 3, "Obrońca wychodzi wysoko do zawodnika z piłką.", [
            ("Za jego plecami zostaje wolne miejsce, a partner podchodzi bliżej.", a_nr, k1), ("Krótkie podanie do partnera i start za obrońcę.", wsparcie, k2), ("Piłka wraca w bieg.", a_nr, k3),
            ("Strzał z wejścia.", [rog(cel[0]), -0.9], {**k3, "gk": [33.4 if cel[0] < 34 else 34.6, 1.8]})]

    def dystans():
        if not 16 < dalekie < 29 or abs(daj[0] - 34) > 15:
            return None
        cel = (daj[0] + 1.5 * st_, daj[1] - 2)
        k1 = klatka(decyzja, daj, wolny=None, z_pilka=a_nr, cofnij=3)
        k1["b1"] = [round(34 + (daj[0] - 34) * 0.5, 1), round(max(5, daj[1] - 9), 1)]
        k2 = klatka({**decyzja, a_nr: cel}, cel, z_pilka=a_nr, trzymaj=(a_nr,), cofnij=3)
        return "Strzał z dystansu", 2, "Nikt nie doskakuje do zawodnika przed polem karnym.", [
            ("Obrona pilnuje podań i zostawia czas na przygotowanie strzału.", a_nr, k1), ("Jeden kontakt w bok, żeby odsłonić bramkę.", a_nr, k2), (f"Strzał z {l(math.dist(cel, (34, 0)), 0)} m.", [rog(cel[0]), -0.9], {**k2, "gk": [33.2 if cel[0] < 34 else 34.8, 1.6]})]

    def blizszy():
        if abs(daj[0] - 34) < 11 or daj[1] > 30:
            return None
        cel = (34 - 4.6 * st_, 5.6)
        k1 = klatka({**decyzja, s_nr: (34 - 3 * st_, max(11.5, min(18, decyzja[s_nr][1])))}, daj, wolny=s_nr, z_pilka=a_nr, przesun=2.5 * st_)
        k2 = klatka({**decyzja, s_nr: cel}, cel, wolny=s_nr, z_pilka=s_nr, trzymaj=(s_nr,), przesun=2.5 * st_)
        return "Wyprzedzenie na bliższym słupku", 3, "Obrońcy czekają na piłkę przy dalszym słupku.", [
            ("Miejsce przed bliższym słupkiem jest puste.", a_nr, k1), ("Mocna, niska piłka przed bramkę. Napastnik wyprzedza obrońcę.", s_nr, k2), ("Dołożenie nogi w krótki róg.", [round(34 - 2.6 * st_, 1), -0.9], {**k2, "gk": [round(34 - 0.4 * st_, 1), 1.3]})]

    def przepuszczenie():
        if abs(daj[0] - 34) < 9 or daj[1] > 30:
            return None
        cel = (34 + 2.5 * st_, 12.5)
        przed = (34 - 3 * st_, 9.8)
        k1 = klatka({**decyzja, s_nr: (przed[0], przed[1] + 6), drugi: (dalszy, 18)}, daj, wolny=drugi, z_pilka=a_nr)
        k2 = klatka({**decyzja, s_nr: przed, drugi: cel}, cel, wolny=drugi, z_pilka=drugi, trzymaj=(drugi, s_nr))
        return "Przepuszczenie piłki", 4, "Dwóch obrońców idzie za pierwszym napastnikiem.", [
            ("Pierwszy ściąga na siebie uwagę, drugi zostaje krok z tyłu.", a_nr, k1), ("Niska piłka. Pierwszy ją przepuszcza, drugi przyjmuje.", drugi, k2), ("Strzał obok zmylonych obrońców.", [rog(cel[0]), -0.9], {**k2, "gk": [33.5 if cel[0] < 34 else 34.5, 1.5]})]

    def krotko():
        if not rog_boiska:
            return None
        blizej = (daj[0] + 9 * st_, 8.5)
        kon = (34 + 3 * st_, 7.5)
        k1 = klatka({**decyzja, wsparcie: (daj[0] + 15 * st_, 14)}, daj, wolny=wsparcie, z_pilka=a_nr)
        k2 = klatka({**decyzja, wsparcie: blizej, drugi: (dalszy, 12)}, blizej, wolny=wsparcie, z_pilka=wsparcie, trzymaj=(wsparcie,))
        k3 = klatka({**decyzja, wsparcie: blizej, drugi: kon}, kon, wolny=drugi, z_pilka=drugi, trzymaj=(wsparcie, drugi))
        return "Krótkie rozegranie", 3, "Do wykonawcy rzutu rożnego nikt nie wychodzi.", [
            ("Jeden zawodnik podchodzi do rogu po krótkie podanie.", a_nr, k1), ("Krótkie podanie zmienia kąt dośrodkowania.", wsparcie, k2), ("Dośrodkowanie w ruch.", drugi, k3), ("Strzał z bliska.", [rog(kon[0]), -0.9], {**k3, "gk": [33.4 if kon[0] < 34 else 34.6, 1.3]})]

    przed_, ile_razy = fazy[-1][1], list(niedawne)
    mozliwe = [x for f_ in ((krotko, blizszy, przepuszczenie, druga_strona, cofniecie) if rog_boiska else (klepka, dystans, blizszy, przepuszczenie, druga_strona, cofniecie, wejscie)) if (x := f_())]
    for x in sorted(mozliwe, key=lambda x: ile_razy.count(x[0])):
        if len(roz) == 4:
            break
        rozwiazanie(*x)
        # każde rozwiązanie sprawdzamy osobno; to, którego nie da się czysto ustawić, odpada
        r_ = roz[-1]
        q = przed_
        for _, u, _ in r_["fazy"]:
            _ten_sam_obronca(q, u)
            q = u
        kopia = [(o, {k: list(v) for k, v in u.items()}, p) for o, u, p in fazy]
        _napraw([[(u, p) for _, u, p in kopia + r_["fazy"]]])
        proba = {"gracze": kopia[0][1], "pilka": kopia[0][2], "bramki": [], "fazy": [{"opis": "", "ruchy": u, "pilka": p} for _, u, p in kopia[1:]], "rozwiazania": [{"fazy": [{"opis": "", "ruchy": u, "pilka": p} for _, u, p in r_["fazy"]]}]}
        if wielkosci.bledy(proba):
            roz.pop()
    for lista, przed in [(fazy[1:], start), *((r["fazy"], None) for r in roz)]:
        przed = przed or fazy[-1][1]
        for _, u, _ in lista:
            _ten_sam_obronca(przed, u)
            przed = u
    _napraw([[(u, p) for _, u, p in fazy + r["fazy"]] for r in roz])

    def zmiany(lista, przed):
        w = []
        for opis, u, p in lista:
            w.append({"opis": opis, "ruchy": {k: v for k, v in u.items() if v != przed[k]}, "pilka": p})
            przed = u
        return w
    for r in roz:
        r["fazy"] = zmiany(r["fazy"], fazy[-1][1])
    fazy = zmiany(fazy[1:], start)
    c = {"sekcja": "mecze", "gracze": start, "pilka": nr[pos[0][0]], "fazy": fazy, "rozwiazania": roz, "bramki": []}
    if len(roz) < 3 or wielkosci.bledy(c):
        return None
    typy = sorted(((sila, k) for k, (sila, _) in przyklady.z_gola(gol).items() if k in CWICZENIA), reverse=True)
    wzor = CWICZENIA[typy[0][1] if typy else "wykonczenie"]
    para = f"{m.dom} – {m.gosc} {m.wynik}"
    druz = m.nazwa(gol["dom"])
    ob = f"{sum(k[0] == 'a' for k in start)} na 4 plus bramkarz"
    punkty = sorted({r["pkt"] for r in roz}, reverse=True)
    c |= {"klucz": f"mecz-{m.id}", "mecz_id": m.id, "data": dzis().isoformat(), "tytul": f"Z meczu {m.dom} – {m.gosc}: {nazwa.lower()}",
          "cel": f"Akcja z {gol['minuta']}. minuty, po której dla {druz} trafił {strz}, oraz {odmiana(len(roz) - 1, 'inny sposób', 'inne sposoby', 'innych sposobów')} jej zakończenia.",
          "uwaga": "Miejsca zawodników przy piłce pochodzą z danych meczu. Obrońców, drugiego nabiegającego i pozostałe rozwiązania dołożył program.",
          "organizacja": f"Połowa boiska, {ob}. Akcja zaczyna się zawsze z tego samego miejsca, co w meczu.", "kadra": "Dla 16–20 osób: dwie grupy na zmianę, atakująca wraca z piłką bokiem boiska.",
          "wariant": "Obrońcy umawiają się po cichu, na którą sytuację ustawią zawodnika z piłką.", "wskazowki": [f"Decyzja zapada w chwili, gdy {kto} podnosi głowę. Patrzy na obrońcę strzelca, nie na piłkę.", *wzor["wskazowki"][:2]],
          "gra": {"zakonczenie": "Gol jednym z rozwiązań", "punkty": [*((n, "gol: " + ", ".join(r["nazwa"][0].lower() + r["nazwa"][1:] for r in roz if r["pkt"] == n)) for n in punkty), (1, "dla obrony za odbiór")],
                  "koniec": "Gra do 12 punktów albo 5 minut.", "final": "Od 9 punktów każdy gol musi paść innym sposobem niż poprzedni."},
          "opisy": {"mala": "Boisko 40 na 40 metrów z jedną bramką. Trener może stanąć jako obrońca i sam wybierać sygnał.", "duza": "Całe boisko. Gol po rozwiązaniu z tego meczu liczy się za 3, każdy inny za 1."},
          "przyklad": {"mecz": para, "id": m.id, "minuta": gol["minuta"], "data": m.data[:10], "liga": liga["nazwa"], "dom": m.dom, "gosc": m.gosc, "druzyna": druz, "akcja": gol["akcja"], "opis": przyklady.opis_gola(gol) + "."}}
    return c


def _mala(c):
    """Bez jednego obrońcy, a przy czterech rozwiązaniach także bez zawodnika dołożonego do ostatniego z nich."""
    a = sorted((k for k in c["gracze"] if k[0] == "a"), key=lambda k: int(k[1:]))
    ile = min(3, len(c["rozwiazania"]))
    bez = {a[-1]} if len(c["rozwiazania"]) > 3 else set()
    for b in ("b4", "b3", "b2", None):
        w = wielkosci.mala(c, " ".join(set(c["gracze"]) - bez - {b}), 0, range(ile))
        if not wielkosci.bledy(c, w):
            return w
    return wielkosci.standard(c)


def wersje(c):
    return {"mala": _mala(c), "std": wielkosci.standard(c), "duza": wielkosci.duza(c)}


def najlepszy(m, liga, lista=()):
    """Najciekawsza akcja meczu. Najpierw taka, jakiej nie było w ostatnich ćwiczeniach, potem najdłuższa."""
    ostatnie = [r["nazwa"] for c in lista[:4] for r in c["rozwiazania"]]
    typy = [c["rozwiazania"][0]["nazwa"] for c in lista[:3]]
    gole = [c for g in m.gole if g["typ"] != "own" and (c := zbuduj(m, g, liga, ostatnie))]
    return max(gole, key=lambda c: (c["rozwiazania"][0]["nazwa"] not in typy, len(c["fazy"]), c["przyklad"]["minuta"]), default=None)


def wczytaj():
    return wczytaj_json(PLIK, []) or []


def usun(post_klucz):
    zapisz_json(PLIK, [c for c in wczytaj() if c.get("dla") != post_klucz])


def dopisz(post_klucz, kandydaci, ligi):
    """Jedno nowe ćwiczenie do posta. Gdy w tym meczu nie ma pełnej akcji, bierzemy następny najdziwniejszy."""
    lista = wczytaj()
    if any(c.get("dla") == post_klucz for c in lista):
        return None
    zajete = {c["klucz"] for c in lista}
    for m in kandydaci:
        c = None if f"mecz-{m.id}" in zajete else najlepszy(m, ligi[m.liga], lista)
        if c:
            c["dla"] = post_klucz
            zapisz_json(PLIK, [c, *lista][:ILE])
            log.info(f"  + ćwiczenie: {c['tytul']}")
            return c
    return None
