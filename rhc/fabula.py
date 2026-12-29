"""Każdy dziwny mecz dostaje własną opowieść: inny tytuł, inne otwarcie i inną kolejność wykresów.

Program sprawdza, co w meczu było najważniejsze (bramkarz, stałe fragmenty, zmarnowane okazje, końcówka...),
i buduje tekst wokół tego jednego wątku. Wątki z ostatnich postów mają mniejszą szansę, więc teksty się nie powtarzają.
Reszta danych nie znika: trafia do rozwijanej części pod tekstem.
"""
from . import przebieg
from .jedenastka import _dlaczego, ocena
from .wspolne import l, odmiana

PAMIEC = 4               # tyle ostatnich postów obniża szansę na ten sam wątek
KARA = 0.35

# wątek: (kolejność głównych części, nagłówek przyczyn)
UKLAD = {
    "bramkarz": (["bohater", "bilans", "mapa", "przyczyny"], "Co jeszcze zdecydowało"),
    "sfg": (["akcje", "os_czasu", "przyczyny"], "Co działo się poza stałymi fragmentami"),
    "precyzja": (["mapa", "bilans", "przyczyny"], "Dlaczego okazje nie wystarczyły"),
    "zwrot": (["momentum", "os_czasu", "przyczyny"], "Co stało za zmianą"),
    "koncowka": (["os_czasu", "strzaly", "przyczyny"], "Skąd taki finisz"),
    "kartka": (["os_czasu", "momentum", "przyczyny"], "Co zmieniło osłabienie"),
    "kontra": (["akcje", "porownanie", "przyczyny"], "Dlaczego kontrataki wystarczyły"),
    "zmiany": (["os_czasu", "bohater", "przyczyny"], "Co jeszcze pomogło"),
    "bledy": (["akcje", "os_czasu", "przyczyny"], "Co jeszcze poszło nie tak"),
    "teren": (["porownanie", "momentum", "przyczyny"], "Dlaczego przewaga nic nie dała"),
    "pressing": (["porownanie", "momentum", "przyczyny"], "Co dał nacisk"),
    "powietrze": (["porownanie", "mapa", "przyczyny"], "Co jeszcze się liczyło"),
    "budowanie": (["akcje", "porownanie", "przyczyny"], "Co otworzyło obronę"),
    "dominacja": (["mapa", "porownanie", "przyczyny"], "Z czego wzięła się przewaga"),
    "zaskoczenie": (["szanse", "bohater", "porownanie", "przyczyny"], "Jak do tego doszło"),
    "strzelanina": (["os_czasu", "akcje", "przyczyny"], "Dlaczego padło tyle goli"),
}

HIPOTEZY = {
    "bramkarz": "Różnica przy bramkarzu może oznaczać świetny albo słaby dzień, ale też zasłonięty strzał lub rykoszet. Tego dane nie rozróżniają.",
    "sfg": "Gole po stałych fragmentach mogą być efektem treningu albo jednego błędu w kryciu. Rozstrzygnąłby to dopiero zapis kilku meczów.",
    "precyzja": "Za nieskutecznością może stać pośpiech, nacisk obrońcy albo zwykły pech. Jeden mecz nie pozwala wybrać.",
    "zwrot": "Zbieżność w czasie nie dowodzi przyczyny. Obraz gry mógł zmieniać się już wcześniej.",
    "koncowka": "O końcówce mogło zdecydować zmęczenie, ryzyko przegrywającego albo jedna zmiana. Dane pokazują moment, a nie powód.",
    "kartka": "Bez kartki mecz mógł potoczyć się podobnie. Nie ma drugiej wersji tego samego spotkania, z którą dałoby się porównać.",
    "kontra": "Kontrataki mogły być planem albo skutkiem tego, że rywal musiał gonić wynik.",
    "zmiany": "Zmiennik mógł trafić dzięki świeżości, ale mógł też po prostu wejść w dobrym momencie.",
    "bledy": "Błąd mógł wynikać z nacisku rywala albo ze złej decyzji. Do odpowiedzi potrzebne jest wideo.",
    "teren": "Obrona blisko własnej bramki mogła być planem od początku albo reakcją na prowadzenie.",
    "pressing": "Mała liczba podań rywala może wynikać z pressingu, ale też z jego wyboru, żeby grać długą piłką.",
    "powietrze": "Przewaga w powietrzu może mówić więcej o stylu obu drużyn niż o przyczynie wyniku.",
    "budowanie": "Długie akcje mogły się udać, bo rywal cofnął się po stracie gola.",
    "dominacja": "Wysokie prowadzenie mogło jeszcze powiększyć różnicę w sytuacjach, bo przegrywający musiał się odkryć.",
    "zaskoczenie": "Szanse przed meczem liczymy z tabeli i xG. Nie znają one zmęczenia, rotacji ani motywacji, więc niespodzianka mogła być mniejsza, niż wygląda.",
    "strzelanina": "Każdy gol mógł otwierać mecz jeszcze bardziej, bo przegrywający ryzykował. Średnia ze strzałów tego nie uwzględnia.",
}


def _ile_goli(n):
    return odmiana(n, "gol", "gole", "goli")


def watki(m, a, prz):
    """Możliwe wątki z wagą: (nazwa, waga, przyczyna albo None)."""
    w = [(c["kat"], c["sila"], c) for c in prz if c["kat"] in UKLAD]
    if a["skladniki"]["koncowka"]:
        w.append(("koncowka", 1.7 * a["skladniki"]["koncowka"], None))
    if a["szansa_przed"] < 0.22:
        w.append(("zaskoczenie", 0.7 + 1.6 * a["skladniki"]["zaskoczenie"], None))
    if m.gole_dom + m.gole_gosc >= 6:
        w.append(("strzelanina", 0.9 + 0.25 * (m.gole_dom + m.gole_gosc - 5), None))
    return w


def wybierz(kandydaci, ostatnie):
    """Najmocniejszy wątek, po odjęciu kary za to, że był niedawno. ostatnie: od najnowszego posta."""
    kara = {}
    for i, k in enumerate(ostatnie[:PAMIEC]):
        kara.setdefault(k, KARA + (1 - KARA) * i / PAMIEC)
    return max(kandydaci, key=lambda x: x[1] * kara.get(x[0], 1), default=None)


def tytul(m, a, kat, c):
    para = f"{m.dom} – {m.gosc} {m.wynik}"
    dom = c["zyskal"] == m.dom if c else a["lepszy_dom"]          # komu wątek pomógł
    gole = m.gole_dom if dom else m.gole_gosc
    b = przebieg.bilans(m, dom)
    if kat == "bramkarz":
        if "obronił wynik" in c["tytul"]:
            return f"{para}: bramkarz, który zmienił wynik"
        xgot = sum(s.xgot for s in m.zgry(dom))
        return f"{para}: strzały warte {l(xgot)} gola dały {gole}"
    if kat == "sfg":
        n = sum(g["dom"] == dom and g.get("sytuacja") in przebieg.STALE and g["typ"] != "own" for g in m.gole)
        rogi = all(g.get("sytuacja") == "rzut rożny" for g in m.gole if g["dom"] == dom and g.get("sytuacja") in przebieg.STALE)
        return f"{para}: {_ile_goli(n)} po {'rzutach rożnych' if rogi and n > 1 else 'rzucie rożnym' if rogi else 'stałych fragmentach'}"
    if kat == "precyzja":
        if "marnuje" in c["tytul"]:
            t, g = przebieg.bilans(m, not dom)["sytuacje"], m.gole_gosc if dom else m.gole_dom
            return f"{para}: {l(t)} xG i {'ani jednego gola' if not g else 'tylko ' + _ile_goli(g)}"
        return f"{para}: {_ile_goli(gole)} z sytuacji wartych {l(b['sytuacje'])}"
    if kat == "zwrot":
        return f"{para}: mecz, który miał dwie różne części"
    if kat == "koncowka":
        ost = m.gole[-1]["minuta"] if m.gole else 90
        return f"{para}: wszystko zmieniło się w {ost}. minucie" if ost > 70 else f"{para}: punkty uciekły w końcówce"
    if kat == "kartka":
        return f"{para}: dziesięciu na jedenastu od {m.czerwone[0]['minuta']}. minuty"
    if kat == "kontra":
        return f"{para}: jak wygrywa się kontratakiem" if m.punkty(dom) == 3 else f"{para}: kontratak, który uratował punkty"
    if kat == "zmiany":
        return f"{para}: gol z ławki rezerwowych"
    if kat == "bledy":
        return f"{para}: własny błąd droższy niż akcje rywala"
    if kat == "teren":
        k = przebieg.liczba(m.stat(not dom, "touches_in_penalty_area"))
        return f"{para}: {k} kontaktów w polu karnym rywala i za mało goli"
    if kat == "pressing":
        return f"{para}: nacisk, który odebrał rywalowi piłkę"
    if kat == "powietrze":
        return f"{para}: mecz rozegrany w powietrzu"
    if kat == "budowanie":
        return f"{para}: gole z cierpliwych akcji"
    if kat == "dominacja":
        return f"{para}: przewaga, którą widać w każdej liczbie"
    if kat == "zaskoczenie":
        return f"{para}: wynik, który miał {l(100 * a['szansa_przed'], 0)}% szans"
    n = m.gole_dom + m.gole_gosc
    return f"{para}: {_ile_goli(n)} z sytuacji wartych {l(m.xg(True) + m.xg(False), 1)}"


def otwarcie(m, a, kat, c):
    """Pierwszy fakt posta. Od niego zaczyna się opowieść."""
    if c:
        return c["fakt"]
    if kat == "koncowka":
        k = a["koncowka"]
        poz = [przebieg.opis_gola(g) for g in m.gole if g["minuta"] > 70]
        return f"Po 70 minutach było {k['stan70']}, a skończyło się {m.wynik}. {m.dom if k['dom'] else m.gosc} traci w tym czasie {odmiana(k['strata'], 'punkt', 'punkty', 'punktów')}." + (f" Gole w końcówce: {'; '.join(poz)}." if poz else "")
    if kat == "zaskoczenie":
        return f"Przed meczem, na podstawie siły obu drużyn w tym sezonie, takie rozstrzygnięcie miało {l(100 * a['szansa_przed'], 0)}% szans."
    return f"W meczu padło {_ile_goli(m.gole_dom + m.gole_gosc)}. Sytuacje obu drużyn były warte razem {l(m.xg(True) + m.xg(False))}."


def os_czasu(m):
    """Najważniejsze minuty meczu: gole, czerwone kartki i zmiany, po których zmiennik trafił."""
    strzelcy = {g.get("id") for g in m.gole}
    w = [{"m": g["minuta"], "stan": g["stan"], "d": g["dom"], "t": (f"{g['zawodnik'] or 'gol samobójczy'}" + (" (samobójczy)" if g["typ"] == "own" and g["zawodnik"] else "")
                                                                    + (f", podanie: {g['asysta']}" if g.get("asysta") else "") + (f". {g['sytuacja'].capitalize()}" if g.get("sytuacja") not in ("", "gra otwarta", None) else ""))} for g in m.gole]
    w += [{"m": k["minuta"], "stan": "", "d": k["dom"], "t": f"Czerwona kartka: {k['zawodnik']}"} for k in m.czerwone]
    w += [{"m": z["minuta"], "stan": "", "d": z["dom"], "t": f"Wchodzi {z['wszedl_n']}, schodzi {z['zszedl_n']}"} for z in m.zmiany if z["wszedl"] in strzelcy and z["wszedl"]]
    return {"rodzaj": "os_czasu", "dom": m.dom, "gosc": m.gosc, "pozycje": sorted(w, key=lambda x: (x["m"], bool(x["stan"])))} if w else None


PORÓWNANIE = [("ball_possession", "Posiadanie piłki, %"), ("total_shots", "Strzały"), ("shots_inside_box", "Strzały z pola karnego"), ("big_chances", "Wielkie okazje"), ("touches_in_penalty_area", "Kontakty w polu karnym"),
              ("final_third_entries", "Wejścia w ostatnią tercję"), ("corner_kicks", "Rzuty rożne"), ("aerial_duels", "Wygrane główki, %"), ("recoveries", "Odzyskane piłki")]
WAZNE = {"teren": "touches_in_penalty_area final_third_entries ball_possession big_chances total_shots", "pressing": "recoveries ball_possession final_third_entries total_shots big_chances", "powietrze": "aerial_duels corner_kicks shots_inside_box total_shots recoveries",
         "kontra": "ball_possession total_shots big_chances recoveries final_third_entries"}


def porownanie(m, kat):
    klucze = (WAZNE.get(kat) or "total_shots shots_inside_box big_chances touches_in_penalty_area ball_possession").split()
    w = []
    for k, n in sorted((x for x in PORÓWNANIE if x[0] in klucze), key=lambda x: klucze.index(x[0])):
        f = przebieg.procent if k == "aerial_duels" else przebieg.liczba
        a, b = f(m.stat(True, k)), f(m.stat(False, k))
        if a is not None and b is not None:
            w.append({"n": n, "a": a, "b": b, "m": 0})
    return {"rodzaj": "porownanie", "dom": m.dom, "gosc": m.gosc, "wiersze": w} if len(w) >= 3 else None


def bohater(m, kat, c, st):
    """Zawodnik, który najlepiej pasuje do wątku: bramkarz, zmiennik albo najwyżej oceniony."""
    kto = {p["id"]: (p, dom) for s, dom in (("home", True), ("away", False)) for p in m.sklady[s]["xi"] + m.sklady[s]["lawka"]}
    w = [r for r in st or [] if r["player_id"] in kto and (r.get("minutes_played") or 0) >= 15 and ocena(r)]
    if kat == "bramkarz" and c:
        dom = (c["zyskal"] == m.dom) == ("obronił wynik" in c["tytul"])
        w = [r for r in w if kto[r["player_id"]][0]["poz"] == "G" and kto[r["player_id"]][1] == dom]
    elif kat == "zmiany":
        weszli = {z["wszedl"] for z in m.zmiany}
        w = [r for r in w if r["player_id"] in weszli and r.get("goals")] or w
    elif m.gole_dom != m.gole_gosc:
        w = [r for r in w if kto[r["player_id"]][1] == (m.gole_dom > m.gole_gosc)]
    if not w:
        return None
    r = max(w, key=ocena)
    p, dom = kto[r["player_id"]]
    return {"rodzaj": "bohater", "n": p["nazwisko"], "nr": p["nr"], "klub": m.nazwa(dom), "ocena": round(ocena(r), 1), "min": r["minutes_played"], "za": _dlaczego(r, p["poz"]),
            "opis": "Bramkarz pod lupą" if kat == "bramkarz" else "Bohater z ławki" if kat == "zmiany" else "Najwyżej oceniony zawodnik zwycięzcy" if m.gole_dom != m.gole_gosc else "Najwyżej oceniony zawodnik meczu"}
