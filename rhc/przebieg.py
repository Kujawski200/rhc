"""Dlaczego mecz tak się potoczył.

Każda przyczyna to fakt z danych z siłą wyrażoną w bramkach, a do tego wskazówki
dla obu drużyn, ćwiczenie i miernik postępu. Program sprawdza kilkanaście możliwych
przyczyn i zostawia te, które w tym meczu ważyły najwięcej.
"""
from collections import Counter
from statistics import mean

from .mecz import POLE_KARNE_X, POLE_KARNE_Y
from .wspolne import l, lz, odmiana

STALE = ("rzut rożny", "stały fragment", "rzut wolny")


def liczba(x):
    return x.get("value") if isinstance(x, dict) else x


def procent(x):
    return x.get("pct") if isinstance(x, dict) else None


def ppda(m, dom):
    """Przybliżone PPDA: podania rywala na jedną próbę odbioru. Im mniej, tym mocniejszy pressing."""
    podania = m.stat(not dom, "passes")
    odbiory = sum(liczba(m.stat(dom, k)) or 0 for k in ("total_tackles", "interceptions", "fouls"))
    return podania / odbiory if podania and odbiory else None


def bilans(m, dom):
    """Dokładny rozkład goli: sytuacje + precyzja strzałów + (nie)obrony bramkarza rywala + samobóje."""
    s = m.zgry(dom)
    xg, xgot, gole = sum(x.xg for x in s), sum(x.xgot for x in s), sum(x.gol for x in s)
    return {"sytuacje": xg, "precyzja": xgot - xg, "bramkarz": gole - xgot, "samobojcze": m.gole_strony(dom) - gole}


def tlo(mecze):
    """Rozkład różnic w statystykach w tej kolejce, żeby ocenić, co było naprawdę nietypowe."""
    t = {k: [] for k in ("tercja", "pole", "powietrze", "dystans", "ppda")}
    for m in mecze:
        for k, w in _roznice(m).items():
            if w is not None:
                t[k].append(abs(w))
    return t


def _roznice(m):
    def r(k, f=liczba):
        a, b = f(m.stat(True, k)), f(m.stat(False, k))
        return a - b if a is not None and b is not None else None

    def km(x):
        try:
            return float(str(x).split()[0])
        except (ValueError, IndexError):
            return None
    a, b = ppda(m, True), ppda(m, False)
    return {"tercja": r("final_third_entries"), "pole": r("touches_in_penalty_area"), "powietrze": r("aerial_duels", procent), "dystans": r("distance_covered", km),
            "ppda": a - b if a and b else None}


def jakosc(m, dom):
    """Średnie xG na strzał, udział strzałów z pola karnego i liczba strzałów, bez karnych."""
    s = [x for x in m.zgry(dom) if not x.karny]
    z_pola = lambda x: x.x >= POLE_KARNE_X and POLE_KARNE_Y[0] <= x.y <= POLE_KARNE_Y[1]
    return (sum(x.xg for x in s) / len(s), sum(z_pola(x) for x in s) / len(s), len(s)) if s else (0, 0, 0)


def _rzadkosc(t, k, w):
    d = (t or {}).get(k) or []
    if len(d) < 8:
        return ""
    p = round(100 * sum(abs(w) > x for x in d) / len(d))
    return f" To większa różnica niż w {p}% ocenionych meczów." if p >= 70 else ""


def nazwiska(lista):
    lista = [x for x in dict.fromkeys(lista) if x]
    return " i ".join([", ".join(lista[:-1]), lista[-1]]) if len(lista) > 1 else (lista[0] if lista else "")


def opis_gola(g):
    a = g.get("akcja") or []
    pod = sum(k["e"] in ("pass", "cross") for k in a)
    s = f"{g['minuta']}. minuta, {g['zawodnik'] or 'gol samobójczy'}"
    if g["typ"] == "own":
        return s + " (samobójczy)"
    if g.get("sytuacja") == "rzut karny":
        return s + " z rzutu karnego"
    if g.get("sytuacja") in STALE:
        return s + {"rzut rożny": " po rzucie rożnym", "rzut wolny": " bezpośrednio z rzutu wolnego"}.get(g["sytuacja"], " po stałym fragmencie")
    if g.get("sytuacja") == "kontratak":
        return s + " po kontrataku"
    if pod >= 5:
        return s + " po akcji złożonej z co najmniej 5 podań"
    if pod >= 2:
        return s + f" po {pod} podaniach"
    return s


def zwrot(m):
    """Moment, po którym gra najbardziej się odwróciła: 15 minut przed i 15 minut po."""
    if len(m.momentum) < 60:
        return None
    skala = mean(abs(v) for _, v in m.momentum) or 1
    zdarzenia = {}
    for g in m.gole:
        zdarzenia[g["minuta"]] = f"golu na {g['stan']}"
    for k in m.czerwone:
        zdarzenia[k["minuta"]] = f"czerwonej kartce ({k['zawodnik']})"
    grupy = {}
    for z in m.zmiany:
        grupy.setdefault((z["minuta"], z["dom"]), []).append(z["wszedl_n"])
    for (mi, dom), kto in grupy.items():
        zdarzenia.setdefault(mi, f"zmianach ({m.nazwa(dom)}: {'wchodzą' if len(kto) > 1 else 'wchodzi'} {nazwiska(kto)})")
    zdarzenia.setdefault(45, "przerwie")
    naj = None
    for t, opis in zdarzenia.items():
        if not 15 <= t <= 78:
            continue
        przed = [v for mi, v in m.momentum if t - 15 < mi <= t]
        po = [v for mi, v in m.momentum if t < mi <= t + 15]
        if len(przed) < 8 or len(po) < 8:
            continue
        x = {(d, o): sum(s.xg for s in m.zgry(d) if a < s.minuta <= b) for d in (True, False) for o, a, b in (("przed", t - 15, t), ("po", t, t + 15))}
        dm = mean(po) - mean(przed)
        dx = (x[True, "po"] - x[False, "po"]) - (x[True, "przed"] - x[False, "przed"])
        if dm * dx <= 0 or abs(dx) < 0.25 or abs(dm) < 0.7 * skala:
            continue
        if x[dx > 0, "po"] < 0.3:
            continue
        if not naj or abs(dx) > abs(naj["dx"]):
            naj = {"t": t, "opis": opis, "dom": dx > 0, "dx": dx, "x": x}
    return naj


def przyczyny(m, statystyki=None, t=None, ile=4):
    """Lista przyczyn od najważniejszej. statystyki: wiersze zawodników (opcjonalnie, dają nazwiska)."""
    w = []
    kto = {p["id"]: p["nazwisko"] for s in m.sklady.values() for p in s["xi"] + s["lawka"]}
    zaw = [p for p in statystyki or [] if p.get("minutes_played")]

    def dodaj(kat, dom, sila, tytul, fakt, zysk, strata, trening, cw, miernik):
        if sila > 0:
            w.append({"kat": kat, "zyskal": m.nazwa(dom), "stracil": m.nazwa(not dom), "sila": round(sila, 2), "tytul": tytul, "fakt": fakt,
                      "zysk": zysk, "strata": strata, "trening": trening, "cwiczenie": cw, "miernik": miernik})

    for dom in (True, False):
        ja, on, b = m.nazwa(dom), m.nazwa(not dom), bilans(m, dom)
        moje = [g for g in m.gole if g["dom"] == dom]
        # bramkarz rywala
        gk = m.bramkarz(not dom) or f"bramkarz ({on})"
        if b["bramkarz"] <= -0.6:
            dodaj("bramkarz", not dom, -b["bramkarz"], f"{gk} obronił wynik",
                  f"Strzały celne drużyny {ja} były warte {l(sum(s.xgot for s in m.zgry(dom)))} gola, a wpadło {sum(s.gol for s in m.zgry(dom))}. {gk} zatrzymał o {l(-b['bramkarz'])} gola więcej, niż wynikało z ich jakości.",
                  "Nie licz na powtórkę. Taki mecz bramkarza zdarza się rzadko, więc trzeba ograniczyć liczbę strzałów z pola karnego.",
                  "Zmień miejsce i moment strzału: szybciej, po ziemi, w długi róg i z dobitką drugiego zawodnika.",
                  "4 serie po 6 strzałów na zawodnika. Strzał najpóźniej w drugim kontakcie, partner zawsze idzie na dobitkę.", "wykonczenie",
                  "Odsetek strzałów celnych z pola karnego. Cel: ponad 45% w pięciu meczach.")
        elif b["bramkarz"] >= 0.7:
            dodaj("bramkarz", dom, b["bramkarz"], f"{on} traci gole ze strzałów do obrony",
                  f"Strzały celne drużyny {ja} były warte {l(sum(s.xgot for s in m.zgry(dom)))} gola, a wpadło {sum(s.gol for s in m.zgry(dom))}. W bramce stał {gk}.",
                  "Strzelaj z każdej czystej pozycji w polu karnym i od razu atakuj odbitą piłkę.",
                  "Sprawdź na wideo ustawienie bramkarza i to, czy obrońcy go nie zasłaniali. Dane tego nie pokażą.",
                  "15 minut pracy bramkarza z dwoma obrońcami: strzał zza zasłony, odbicie do boku, asekuracja dobitki.", "obrona_pola",
                  "Gole stracone minus wartość strzałów celnych. Cel: nie więcej niż +1 na pięć meczów.")
        # precyzja
        if b["precyzja"] <= -0.7 and b["sytuacje"] >= 1.2:
            zm = sorted(((p.get("big_chance_missed") or 0, kto.get(p["player_id"], "")) for p in zaw if p["player_id"] in kto
                         and any(q["id"] == p["player_id"] for q in m.sklady["home" if dom else "away"]["xi"] + m.sklady["home" if dom else "away"]["lawka"])), reverse=True)
            zm = [n for ile_, n in zm if ile_]
            dodaj("precyzja", not dom, -b["precyzja"], f"{ja} marnuje dobre pozycje",
                  f"Sytuacje były warte {l(b['sytuacje'])} xG, ale strzały po oddaniu już tylko {l(b['sytuacje'] + b['precyzja'])}. Reszta poszła obok, w środek bramki albo w obrońcę."
                  + (f" Zmarnowane wielkie okazje: {nazwiska(zm[:3])}." if zm else ""),
                  "Blokowanie strzałów i zamykanie kąta zadziałało. Obrońca ma dojść do strzelca przed jego drugim kontaktem.",
                  "Problem nie leży w budowaniu akcji, tylko w ostatnim kontakcie. Nie zmieniaj ustawienia, popraw przygotowanie strzału.",
                  "Pole karne, 2 na 1 z obrońcą goniącym od tyłu, 3 serie po 6 strzałów. Punkt tylko za strzał celny.", "wykonczenie",
                  "Wartość strzałów po oddaniu podzielona przez xG. Cel: co najmniej 0,9.")
        elif b["precyzja"] >= 0.8:
            dodaj("precyzja", dom, b["precyzja"] * 0.8, f"{ja} strzela lepiej, niż pozwalały pozycje",
                  f"Pozycje były warte {l(b['sytuacje'])} xG, a precyzja strzałów podniosła tę wartość do {l(b['sytuacje'] + b['precyzja'])}.",
                  "Dobry wynik, ale zły punkt odniesienia. Taka precyzja zwykle wraca do średniej, więc dalej szukaj lepszych pozycji.",
                  "Nie przebudowuj obrony po takim meczu. Sprawdź najpierw, czy strzelcy mieli czas na przyjęcie i spojrzenie.",
                  "Pole karne, 2 na 1, strzał najpóźniej w drugim kontakcie, 3 serie po 6 na zawodnika.", "wykonczenie", "Liczba strzałów rywala bez nacisku obrońcy (z wideo). Cel: najwyżej 3 na mecz.")
        # błędy
        bl = liczba(m.stat(not dom, "errors_lead_to_a_goal")) or 0
        if bl:
            on_ids = {p["id"] for p in m.sklady["away" if dom else "home"]["xi"] + m.sklady["away" if dom else "home"]["lawka"]}
            win = nazwiska([kto.get(p["player_id"], "") for p in zaw if p.get("error_lead_to_a_goal") and p["player_id"] in on_ids])
            dodaj("bledy", dom, 0.9 * bl, f"{on}: własny błąd kończy się golem",
                  f"Źródło zapisało {odmiana(bl, 'błąd prowadzący', 'błędy prowadzące', 'błędów prowadzących')} bezpośrednio do gola" + (f" ({win})." if win else "."),
                  "Naciskaj podanie wszerz i do tyłu. To w nich najłatwiej o przechwyt blisko bramki.",
                  "Ustal, kiedy grać krótko, a kiedy wybić. Przy nacisku dwóch rywali piłka idzie długo i za linię.",
                  "Wyprowadzenie 6 na 5 od własnej bramki, 4 serie po 5 minut. Strata w środku to minus dwa punkty.", "pulapka", "Straty na własnej połowie zakończone strzałem. Cel: najwyżej 1 na mecz.")
        # zmiennicy
        ze_zmian = {z["wszedl"]: z for z in m.zmiany if z["dom"] == dom and z["wszedl"]}
        gz = [(g, ze_zmian[g["id"]]) for g in moje if g.get("id") in ze_zmian and g["typ"] != "own"]
        if gz:
            g, z = gz[-1]
            szczeg = " ".join(f"{z['wszedl_n']} (od {z['minuta']}. minuty, zmienił: {z['zszedl_n']}) trafia w {g['minuta']}. minucie." for g, z in gz)
            on_zm = [q for q in m.zmiany if q["dom"] != dom]
            on_gol = any(h["dom"] != dom and h.get("id") in {q["wszedl"] for q in on_zm} for h in m.gole)
            rozstrz = abs(m.gole_dom - m.gole_gosc) <= len(gz)
            dodaj("zmiany", dom, (1.3 if rozstrz else 0.7) * len(gz), f"Gol z ławki {'rozstrzyga mecz' if rozstrz and m.punkty(dom) == 3 else 'zmienia wynik'}",
                  szczeg + (f" Zmiany po stronie {on}: {len(on_zm)}, bez gola." if on_zm and not on_gol else ""),
                  "Zaplanuj zmianę pod zmęczonego obrońcę: świeży i szybki zawodnik na stronę, po której rywal ma już kartkę albo dużo biegania.",
                  "Odpowiedz na zmianę rywala od razu, choćby przesunięciem asekuracji. Dziesięć minut zwłoki to najczęściej jedna sytuacja za dużo.",
                  "Gra 8 na 8, ostatnie 12 minut: po 6. minucie wchodzi dwóch świeżych zawodników, broniący mają 30 sekund na nowe ustawienie.", "koncowka",
                  "Bilans strzałów w 15 minut po pierwszej zmianie. Cel: co najmniej zero.")
        # stałe fragmenty
        sfg = [g for g in moje if g.get("sytuacja") in STALE and g["typ"] != "own"]
        if sfg:
            xs = sum(s.xg for s in m.zgry(dom) if s.sytuacja in STALE)
            dodaj("sfg", dom, 0.75 * len(sfg) + 0.2 * (len(sfg) >= abs(m.gole_dom - m.gole_gosc)), f"{ja}: {odmiana(len(sfg), 'gol', 'gole', 'goli')} ze stałych fragmentów",
                  f"{ja}: " + "; ".join(opis_gola(g) for g in sfg) + f". Wszystkie stałe fragmenty tej drużyny były warte {l(xs)} xG.",
                  "Powtarzaj ten sam start w polu karnym i zmieniaj tylko miejsce dośrodkowania. Rywal broni schematu, który zna z wideo.",
                  "Przypisz krycie najgroźniejszym głową, a bliższy słupek obstaw strefą. Pierwszy kontakt musi należeć do obrońcy.",
                  "20 minut na koniec treningu: 10 rzutów rożnych w ataku i 10 w obronie, zawsze z drugą piłką.", "rozny",
                  "xG stracone po stałych fragmentach. Cel: poniżej 0,3 na mecz.")
        # kontrataki
        kon = [g for g in moje if g.get("sytuacja") == "kontratak"]
        if kon:
            sk = [g["akcja"][0] for g in kon if len(g.get("akcja") or []) >= 3]
            dodaj("kontra", dom, 0.75 * len(kon), f"{ja} karze za straty kontratakiem",
                  f"{ja}: " + "; ".join(opis_gola(g) for g in kon) + "." + (f" Najdłuższa akcja zaczęła się {round(105 * (100 - min(s['x'] for s in sk)) / 100)} m od bramki." if sk else ""),
                  "Po odbiorze pierwsze podanie do przodu i dwóch biegnących szeroko. Akcja ma się skończyć w 10 sekund.",
                  "Trzymaj trzech zawodników za piłką, gdy atakujesz. Najbliższy po stracie naciska od razu, nawet kosztem faulu daleko od bramki.",
                  "7 na 5 na połowie boiska, 6 serii po 3 minuty. Po stracie drużyna atakująca ma 5 sekund na odbiór.", "zabezpieczenie", "Strzały rywala po kontratakach. Cel: najwyżej 2 na mecz.")
        # budowanie
        dlugie = [g for g in moje if g["typ"] != "own" and sum(k["e"] in ("pass", "cross") for k in g.get("akcja") or []) >= 4 and g.get("sytuacja") not in (*STALE, "kontratak")]
        if dlugie:
            dodaj("budowanie", dom, 0.55 * len(dlugie), f"{ja} rozrywa ustawioną obronę podaniami",
                  f"{ja}: " + "; ".join(opis_gola(g) for g in dlugie) + ".",
                  "Cierpliwość działa, jeśli kończy się przyspieszeniem. Szukaj podania między linie po zmianie strony.",
                  "Przesuwaj blok za piłką i nie wychodź pojedynczo. Obrońca wyciągnięty z linii to miejsce, w które idzie ostatnie podanie.",
                  "10 na 8 na połowie, 4 serie po 5 minut. Gol liczy się podwójnie po zmianie strony i podaniu między linie.", "trzeci", "Wejścia w pole karne z podaniem, nie z dryblingiem. Cel: 8 na mecz.")
        if m.punkty(dom) == 3 and m.xg(dom) - m.xg(not dom) >= 0.8:
            (ql, pl_, _), nr = jakosc(m, dom), len(m.zgry(not dom))
            dodaj("dominacja", dom, 0.4 + (m.xg(dom) - m.xg(not dom)) / 3, f"{ja} tworzy po prostu lepsze sytuacje",
                  f"xG: {l(m.xg(dom))} do {l(m.xg(not dom))}. Z pola karnego {l(100 * pl_, 0)}% strzałów, średnio {l(ql)} xG na strzał bez karnych. {on}: {odmiana(nr, 'strzał', 'strzały', 'strzałów')} w całym meczu.",
                  "Powtarzaj drogę do strzału z okolic 11. metra, a nie sam wynik. To najtrwalszy element gry.",
                  "Zacznij od liczby strzałów z pola karnego, które oddajesz. Najpierw zamknij środek, dopiero potem boki.",
                  "8 na 8 w okrojonym polu, 5 serii po 4 minuty. Liczą się tylko gole z pola karnego.", "wycofanie", "Średnie xG na strzał. Dobry poziom: ponad 0,12.")
    r = _roznice(m)
    # przewaga terytorialna, która nic nie dała
    for dom in (True, False):
        zn = 1 if dom else -1
        ja, on = m.nazwa(dom), m.nazwa(not dom)
        if r["pole"] is not None and zn * r["pole"] >= 12 and m.punkty(dom) < 3:
            dodaj("teren", not dom, 0.5 + zn * r["pole"] / 60, f"Przewaga na połowie rywala bez zysku ({ja})",
                  f"Kontakty z piłką w polu karnym rywala: {ja} {liczba(m.stat(dom, 'touches_in_penalty_area'))}, {on} {liczba(m.stat(not dom, 'touches_in_penalty_area'))}. "
                  f"Wejścia w ostatnią tercję: {liczba(m.stat(dom, 'final_third_entries'))} do {liczba(m.stat(not dom, 'final_third_entries'))}." + _rzadkosc(t, "pole", r["pole"]),
                  "Niski blok się opłacił, bo rywal miał piłkę, ale nie miał przestrzeni. Warunek: odległość między liniami do 12 metrów.",
                  "Przy zagęszczonym polu karnym dośrodkowanie z miejsca to strata. Szukaj wejścia za linię i podania wstecznego.",
                  "8 na 8 w okrojonym polu, 5 serii po 4 minuty. Gol po podaniu wstecznym liczy się podwójnie.", "wycofanie", "xG na jeden kontakt w polu karnym. Cel: ponad 0,05.")
        if r["ppda"] is not None and zn * r["ppda"] <= -4 and m.punkty(dom) >= 1 and m.xg(dom) > m.xg(not dom):
            dodaj("pressing", dom, 0.45 + min(0.5, abs(r["ppda"]) / 25), f"Pressing drużyny {ja} odbiera rywalowi spokój",
                  f"Na jedną próbę odbioru {on} wymienia {l(ppda(m, dom), 1)} podania, {ja} {l(ppda(m, not dom), 1)}. Mniejsza liczba po stronie rywala oznacza mocniejszy nacisk." + _rzadkosc(t, "ppda", r["ppda"]),
                  "Naciskaj po jasnym sygnale: podanie do bocznego obrońcy albo przyjęcie tyłem.",
                  "Przeciw takiemu naciskowi jedno podanie musi ominąć pierwszą linię. Wykorzystaj bramkarza jako dodatkowego zawodnika.",
                  "Wyprowadzenie 7 na 6, 5 serii po 4 minuty. Punkt za podanie, które omija pierwszą linię pressingu.", "pulapka", "Przybliżone PPDA. Cel przy wysokim pressingu: poniżej 10.")
        if r["powietrze"] is not None and zn * r["powietrze"] >= 24 and (liczba(m.stat(dom, "aerial_duels")) or 0) >= 12:
            dodaj("powietrze", dom, 0.4 + zn * r["powietrze"] / 120, f"{ja} wygrywa grę w powietrzu",
                  f"Pojedynki główkowe: {ja} {procent(m.stat(dom, 'aerial_duels'))}% wygranych, {on} {procent(m.stat(not dom, 'aerial_duels'))}%." + _rzadkosc(t, "powietrze", r["powietrze"]),
                  "Długie podanie ma sens tylko z ustawioną drugą piłką. Trzech zawodników w promieniu 10 metrów od zgrania.",
                  "Nie walcz o każdą piłkę w powietrzu. Zagęść miejsce, w które spadnie, i odbierz drugą.",
                  "6 na 6 plus bramkarze, wznowienie zawsze długim podaniem, 6 serii po 3 minuty.", "obrona_pola", "Wygrane drugie piłki po długim podaniu. Cel: ponad połowa.")
    # prowadzenie i zwrot
    z = zwrot(m)
    if z:
        x = z["x"]
        dodaj("zwrot", z["dom"], 0.35 + abs(z["dx"]), f"Obraz gry zmienia się po {z['opis'].split(' (')[0]}",
              f"15 minut przed {z['t']}. minutą: xG {m.dom} {l(x[True, 'przed'])}, {m.gosc} {l(x[False, 'przed'])}. 15 minut później: {l(x[True, 'po'])} i {l(x[False, 'po'])}. Punkt zwrotny nastąpił po {z['opis']}.",
              "Rozpoznaj swój dobry moment i przyspiesz. Kolejne trzy akcje rozegraj z pełnym zaangażowaniem ataku.",
              "Przerwij serię rywala: dłuższe posiadanie, faul taktyczny daleko od bramki, zmiana albo rozmowa z ławką w ciągu trzech minut.",
              "Gra 8 na 8 z sygnałem trenera: przez 5 minut jedna drużyna ma przewagę zawodnika, druga musi przetrwać i wrócić do gry.", "koncowka", "xG rywala w 10 minut po stracie lub strzeleniu gola. Cel: poniżej 0,3.")
    if m.czerwone:
        k = m.czerwone[0]
        d, g = (sum(1 for y in m.gole if y["dom"] == s and y["minuta"] > k["minuta"]) for s in (True, False))
        oslab = k["dom"]
        po = (d - g) * (1 if oslab else -1)
        xo, xr = (sum(s.xg for s in m.zgry(s_) if s.minuta > k["minuta"]) for s_ in (oslab, not oslab))
        dodaj("kartka", not oslab if po < 0 or xo < xr else oslab, 0.5 + 0.35 * abs(po) + 0.2 * abs(xo - xr) if k["minuta"] <= 80 else 0, f"Czerwona kartka w {k['minuta']}. minucie zmienia plan",
              f"{k['zawodnik']} ({m.nazwa(oslab)}) schodzi z boiska. Od tego momentu bramki {m.dom} – {m.gosc}: {d}:{g}, xG grających w dziesięciu {l(xo)}, xG rywala {l(xr)}.",
              "W przewadze graj szeroko i szybko zmieniaj stronę. Dziesięciu zawodników nie zamknie obu skrzydeł.",
              "Od razu 4-4-1, środek zamknięty, jeden zawodnik z przodu do utrzymania piłki.",
              "9 na 8 plus bramkarz, 4 serie po 6 minut. Broniący w układzie 4-4-1, po odbiorze 8 sekund na wyjście.", "blok", "Strzały z pola karnego stracone w osłabieniu. Cel: najwyżej jeden na 10 minut.")
    for c in w:                                  # przyczyny zgodne z wynikiem ważą więcej
        dom = c["zyskal"] == m.dom
        if m.gole_dom != m.gole_gosc:
            c["sila"] = round(c["sila"] * (1.25 if m.punkty(dom) == 3 else 0.65), 2)
        else:
            c["sila"] = round(c["sila"] * (1.15 if m.xg(dom) < m.xg(not dom) else 0.9), 2)
    w.sort(key=lambda c: -c["sila"])
    # nie powtarzamy tego samego ćwiczenia ani kategorii
    wybrane, cw = [], set()
    for c in w:
        if c["kat"] in {x["kat"] for x in wybrane}:
            continue
        if c["cwiczenie"] in cw:
            c = {**c, "cwiczenie": ZAMIENNE.get(c["kat"], c["cwiczenie"])}
        cw.add(c["cwiczenie"])
        wybrane.append(c)
        if len(wybrane) == ile:
            break
    return wybrane


ZAMIENNE = {"bramkarz": "wycofanie", "precyzja": "wycofanie", "zmiany": "szybki_atak", "zwrot": "zabezpieczenie", "teren": "przerzut", "budowanie": "przerzut",
            "pressing": "zabezpieczenie", "powietrze": "rozny_obrona", "bledy": "zabezpieczenie", "sfg": "wolny", "kontra": "kontra"}


def sezon(mecze, tid):
    """Co stoi za wynikami drużyny w całym sezonie. Zwraca przyczyny od najważniejszej (siła w bramkach na mecz)."""
    n = len(mecze)
    nazwa = mecze[0].nazwa(mecze[0].czy_dom(tid))
    w = []

    def dodaj(kat, sila, tytul, fakt, tak, przeciw, trening, cw, miernik):
        w.append({"kat": kat, "zyskal": nazwa, "stracil": "", "sila": round(sila, 2), "tytul": tytul, "fakt": fakt, "zysk": tak, "strata": przeciw,
                  "trening": trening, "cwiczenie": cw, "miernik": miernik})
    M = [(m, m.czy_dom(tid)) for m in mecze]
    # bramkarz
    ob = sum(-bilans(m, not d)["bramkarz"] for m, d in M)
    gk = Counter_(m.bramkarz(d) for m, d in M)
    if abs(ob) >= 2:
        dodaj("bramkarz", abs(ob) / n, f"{gk}: {'gole uratowane' if ob > 0 else 'gole do obrony'}",
              f"Rywale oddali strzały celne warte {l(sum(sum(s.xgot for s in m.zgry(not d)) for m, d in M), 1)} gola, a trafili {sum(sum(s.gol for s in m.zgry(not d)) for m, d in M)} razy. "
              f"Różnica w bramce: {lz(ob, 1)} gola w {odmiana(n, 'meczu', 'meczach', 'meczach')}.",
              "Skorzystaj z tego jak z polisy: linia obrony może stać wyżej, bo bramkarz ratuje sytuacje sam na sam.",
              "Szukaj dobitek i strzałów zza zasłony. Czyste uderzenia z dystansu tylko budują jego pewność.",
              "15 minut: strzał, odbicie, dobitka 2 na 2 w polu bramkowym.", "obrona_pola", "Gole stracone minus wartość strzałów celnych, liczone co pięć meczów.")
    # stałe fragmenty
    za, pr = (sum(g["dom"] == (d if s else not d) and g.get("sytuacja") in STALE and g["typ"] != "own" for m, d in M for g in m.gole) for s in (True, False))
    if za >= 0.35 * n or za - pr >= 3:
        xs = sum(s.xg for m, d in M for s in m.zgry(d) if s.sytuacja in STALE)
        dodaj("sfg", (za - 0.5 * pr) / n, "Stałe fragmenty jako stałe źródło goli",
              f"Gole po stałych fragmentach: {za} strzelonych, {pr} straconych. Ich wartość w ataku to {l(xs / n)} xG na mecz.",
              "Wybierz dwa warianty i powtarzaj je co tydzień. Powtarzalność startu jest ważniejsza niż liczba schematów.",
              "Nie faulować między 20. a 35. metrem i wybijać piłkę w aut zamiast na rzut rożny.",
              "20 minut na koniec treningu, dwa razy w tygodniu, zawsze z drugą piłką.", "rozny", "xG ze stałych fragmentów na mecz. Dobry poziom: ponad 0,4.")
    # kontrataki
    kz, kp = (sum(g["dom"] == (d if s else not d) and g.get("sytuacja") == "kontratak" for m, d in M for g in m.gole) for s in (True, False))
    if kz >= 0.25 * n and kz > kp:
        dodaj("kontra", kz / n, "Kontratak po odbiorze", f"Gole po kontratakach: {kz} strzelonych, {kp} straconych w {odmiana(n, 'meczu', 'meczach', 'meczach')}.",
              "Zostaw z przodu dwóch szybkich, nawet kosztem jednego obrońcy pola karnego.", "Trzech zawodników za piłką i faul taktyczny daleko od bramki.",
              "3 na 2 z goniącym obrońcą, 10 akcji na każdą trójkę.", "kontra", "Czas od odbioru do strzału. Cel: poniżej 12 sekund.")
    # terytorium
    for klucz, nz in (("touches_in_penalty_area", "Kontakty z piłką w polu karnym rywala"),):
        a = [liczba(m.stat(d, klucz)) for m, d in M]
        b = [liczba(m.stat(not d, klucz)) for m, d in M]
        if None not in a and None not in b and a:
            r = mean(a) - mean(b)
            if abs(r) >= 5:
                e = [liczba(m.stat(d, "final_third_entries")) or 0 for m, d in M]
                dodaj("teren", 0.25 + abs(r) / 30, "Gra toczy się na połowie rywala" if r > 0 else "Drużyna broni blisko własnej bramki",
                      f"{nz}: średnio {l(mean(a), 0)} na mecz, rywale {l(mean(b), 0)}. Wejścia w ostatnią tercję: {l(mean(e), 0)} na mecz.",
                      "Przenieś ciężar na wejścia za linię i podania wsteczne, bo sama obecność w polu karnym nie daje goli.",
                      "Wyjdź z własnej tercji pierwszym podaniem do bocznego sektora, nie środkiem.", "8 na 8 w okrojonym polu, gol po podaniu wstecznym liczy się podwójnie.", "wycofanie",
                      "Różnica kontaktów w polu karnym. Dobry poziom: +8 na mecz.")
    # pressing
    a = [x for x in (ppda(m, d) for m, d in M) if x]
    b = [x for x in (ppda(m, not d) for m, d in M) if x]
    if len(a) >= 5 and len(b) >= 5 and abs(mean(a) - mean(b)) >= 1.5:
        mocny = mean(a) < mean(b)
        dodaj("pressing", 0.3 + abs(mean(a) - mean(b)) / 15, "Pressing mocniejszy niż u rywali" if mocny else "Świadome oddanie piłki rywalowi",
              f"Rywale wymieniają {l(mean(a), 1)} podania na jedną próbę odbioru tej drużyny. Ona sama gra pod naciskiem {l(mean(b), 1)}. Mniej podań oznacza mocniejszy pressing.",
              "Ustal jeden sygnał do nacisku i jedną stronę boiska, na którą spychasz rywala." if mocny else "Trzymaj linie w odległości 10–12 metrów i ruszaj dopiero po podaniu do boku.",
              "Omijaj pierwszą linię jednym podaniem i wykorzystaj bramkarza w rozegraniu." if mocny else "Szybko zmieniaj stronę, zanim blok się przesunie.",
              "Wyprowadzenie 7 na 6, 5 serii po 4 minuty, punkt za odbiór w ciągu 5 sekund.", "pulapka" if mocny else "blok", "Przybliżone PPDA, średnia z pięciu meczów.")
    # końcówki
    fz, fp = (sum(g["dom"] == (d if s else not d) and g["minuta"] > 75 for m, d in M for g in m.gole) for s in (True, False))
    if abs(fz - fp) >= 3:
        dodaj("koncowka", abs(fz - fp) / n, "Ostatni kwadrans na plus" if fz > fp else "Ostatni kwadrans na minus", f"Bramki od 76. minuty: {fz}:{fp} w {odmiana(n, 'meczu', 'meczach', 'meczach')}.",
              "Zostaw jedną ofensywną zmianę na ostatnie 20 minut." if fz > fp else "Zrób zmiany w środku pola przed 70. minutą, zanim spadnie intensywność.",
              "Do 75. minuty trzeba mieć już co najmniej dwie wykorzystane zmiany." if fz > fp else "Przyspiesz grę po 75. minucie, bo ta drużyna wtedy słabnie.",
              "10 minut gry z prowadzeniem 1:0 na koniec jednostki, na zmęczeniu.", "koncowka", "Bilans xG po 75. minucie, średnia z pięciu meczów.")
    w.sort(key=lambda c: -c["sila"])
    return w[:4]


def Counter_(x):
    c = Counter(filter(None, x)).most_common(1)
    return c[0][0] if c else "Bramkarz"
