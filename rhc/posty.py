"""Składa posty z policzonych faktów. Każdy akapit jest FAKTEM, HIPOTEZĄ albo KONTEKSTEM."""
import math
from collections import Counter

from pydantic import BaseModel, field_validator

from . import anomalia, lab, przebieg, wiadomosci
from .kluby import klub
from .mecz import POLE_KARNE_X, POLE_KARNE_Y
from .wspolne import data_pl, dzis, l, lz, odmiana

WERSJA = 2          # zmiana formatu posta: starsze posty program napisze od nowa

TAGI = {"bramkarz": "bramkarz", "precyzja": "skuteczność", "bledy": "błędy w rozegraniu", "zmiany": "wpływ zmian", "sfg": "stałe fragmenty", "kontra": "kontratak", "budowanie": "atak pozycyjny",
        "dominacja": "atak pozycyjny", "teren": "niski blok", "pressing": "pressing", "powietrze": "gra w powietrzu", "zwrot": "punkt zwrotny", "kartka": "gra 10 na 11", "koncowka": "końcówka"}

ZRODLO_BSD = {"nazwa": "Bzzoiro Sports Data (BSD)", "url": "https://sports.bzzoiro.com/"}
ZRODLO_FD = {"nazwa": "Football-Data.co.uk (kontrola wyników)", "url": "https://www.football-data.co.uk/"}
ZRODLO_ARCH = {"nazwa": "Understat, przez archiwum xGTables (2017/18–2025/26)", "url": "https://www.xgtables.io/understat-archive/"}


class Post(BaseModel):
    """Schemat posta. Post, który go nie spełnia, nie trafia na stronę."""
    id: str
    typ: str
    data: str
    tytul: str
    lead: str
    tagi: list[str]
    druzyny: list[str]
    klucz: str
    bloki: list[dict]
    trener: dict
    inzynier: dict
    zrodla: list[dict]
    zawodnik: dict | None = None
    mecz: dict | None = None
    napis: str | None = None
    redakcja: str = "program"
    wersja: int = WERSJA

    @field_validator("bloki")
    @classmethod
    def pelny(cls, b):
        if sum(x["rodzaj"] == "tekst" and x.get("etykieta") == "fakt" for x in b) < 2:
            raise ValueError("za mało faktów")
        if not any(x["rodzaj"] == "wykres" for x in b):
            raise ValueError("brak wykresu")

        def sprawdz(x):
            if isinstance(x, float) and not math.isfinite(x):
                raise ValueError("nieprawidłowa liczba na wykresie")
            for y in (x.values() if isinstance(x, dict) else x if isinstance(x, (list, tuple)) else ()):
                sprawdz(y)
        sprawdz(b)
        return b


def fakt(t):
    return {"rodzaj": "tekst", "etykieta": "fakt", "tekst": t}


def hipoteza(t):
    return {"rodzaj": "tekst", "etykieta": "hipoteza", "tekst": t}


def kontekst(t):
    return {"rodzaj": "tekst", "etykieta": "kontekst", "tekst": t}


def naglowek(t):
    return {"rodzaj": "naglowek", "tekst": t}


def wykres(typ, tytul, opis, dane):
    return {"rodzaj": "wykres", "typ": typ, "tytul": tytul, "opis": opis, "dane": dane}


def slug(t):
    from .wspolne import uprosc
    return "-".join(uprosc(t).split())[:70]


def z_pola(s):
    return s.x >= POLE_KARNE_X and POLE_KARNE_Y[0] <= s.y <= POLE_KARNE_Y[1]


# --- dane do wykresów ------------------------------------------------------
def momentum(m):
    zd = [{"m": g["minuta"], "t": f"Gol na {g['stan']}: {g['zawodnik']}", "r": "gol", "d": g["dom"]} for g in m.gole]
    zd += [{"m": k["minuta"], "t": f"Czerwona kartka: {k['zawodnik']}", "r": "kartka", "d": k["dom"]} for k in m.czerwone]
    gr = {}
    for z in m.zmiany:
        gr.setdefault((z["minuta"], z["dom"]), []).append(z["wszedl_n"])
    zd += [{"m": mi, "t": f"Zmiana ({m.nazwa(d)}): {przebieg.nazwiska(k)}", "r": "zmiana", "d": d} for (mi, d), k in gr.items()]
    return {"dom": m.dom, "gosc": m.gosc, "wartosci": [[a, round(b)] for a, b in m.momentum], "zdarzenia": sorted(zd, key=lambda z: z["m"])}


def akcje(m):
    return {"dom": m.dom, "gosc": m.gosc, "akcje": [{"d": g["dom"], "t": przebieg.opis_gola(g), "stan": g["stan"], "kroki": g["akcja"]} for g in m.gole if len(g.get("akcja") or []) >= 2 and g["typ"] != "own"]}


def bilans_goli(m):
    a, b = przebieg.bilans(m, True), przebieg.bilans(m, False)
    return {"serie": [m.dom, m.gosc], "miejsca": 2, "grupy": [{"n": n, "w": [round(a[k], 2), round(b[k], 2)]} for k, n in
            (("sytuacje", "Sytuacje (xG)"), ("precyzja", "Precyzja"), ("bramkarz", "Bramkarz rywala"), ("samobojcze", "Samobóje")) if k != "samobojcze" or a[k] or b[k]]}


def sekcja_trenera(p, pewnosc, etykiety=None):
    return {"wnioski": p, "pewnosc": pewnosc, "etykiety": etykiety, "cwiczenie": p[0]["cwiczenie"] if p else "wykonczenie"}


def os_xg(m):
    def linia(dom):
        w, suma = [[0, 0]], 0
        for s in m.zgry(dom):
            suma += s.xg
            w.append([s.minuta + min(s.doliczone, 9) / 10, round(suma, 3)])
        return w + [[90, round(suma, 3)]] if w[-1][0] < 90 else w
    return {"dom": m.dom, "gosc": m.gosc, "linia_dom": linia(True), "linia_gosc": linia(False),
            "gole": [{"m": g["minuta"], "d": g["dom"], "kto": g["zawodnik"], "stan": g["stan"], "sam": g["typ"] == "own"} for g in m.gole],
            "czerwone": [{"m": k["minuta"], "d": k["dom"], "kto": k["zawodnik"]} for k in m.czerwone]}


def mapa(m):
    return {"dom": m.dom, "gosc": m.gosc, "strzaly": [
        {"d": s.dom, "x": round(s.x, 1), "y": round(s.y, 1), "xg": round(s.xg, 3), "g": s.gol, "m": s.minuta, "kto": s.nazwisko, "s": s.sytuacja}
        for s in m.strzaly if not s.samobojczy]}


SKLADNIKI = {"nieprawdopodobny_wynik": "Wynik mało prawdopodobny przy takich strzałach", "zaskoczenie": "Zaskoczenie względem siły drużyn",
             "przewaga_bez_wygranej": "Przewaga bez wygranej", "koncowka": "Zwrot po 70. minucie", "czerwona_kartka": "Czerwona kartka"}


def skladniki(a, wagi):
    return {"wynik": a["wynik"], "czesci": [{"n": SKLADNIKI[k], "w": round(100 * wagi[k] * a["skladniki"][k], 1), "max": round(100 * wagi[k])} for k in wagi]}


def raz_na(p):
    if p >= 0.25:
        return None
    n = 1 / max(p, 0.0005)
    return round(n) if n < 20 else round(n / 5) * 5 if n < 100 else round(n / 50) * 50


def jakosc(m, dom):
    s = [x for x in m.zgry(dom) if not x.karny]
    return (sum(x.xg for x in s) / len(s), sum(z_pola(x) for x in s) / len(s), len(s)) if s else (0, 0, 0)


def nieobecni(m):
    w = []
    for strona, nazwa in (("home", m.dom), ("away", m.gosc)):
        n = [p.get("name") or p.get("player") for p in m.nieobecni[strona] if isinstance(p, dict)]
        n = [x for x in n if x]
        if n:
            w.append(f"{nazwa}: {', '.join(n[:6])}{' i inni' if len(n) > 6 else ''}")
    return w


# --- 1. dziwny mecz ----------------------------------------------------------
def post_anomalia(m, a, ranking, wagi, liga, st, tlo, b_sql):
    lep, gor = (m.dom, m.gosc) if a["lepszy_dom"] else (m.gosc, m.dom)
    glowny = max(wagi, key=lambda k: wagi[k] * a["skladniki"][k])
    zdobyte = m.punkty(a["lepszy_dom"])
    para = f"{m.dom} – {m.gosc} {m.wynik}"
    if zdobyte == 0 and glowny in ("nieprawdopodobny_wynik", "przewaga_bez_wygranej"):
        tytul = f"{para}: przegrał zespół, który miał lepsze sytuacje"
    elif glowny == "koncowka":
        tytul = f"{para}: mecz odwrócony po 70. minucie"
    elif glowny == "czerwona_kartka":
        tytul = f"{para}: co się stało po czerwonej kartce"
    elif glowny == "zaskoczenie":
        tytul = f"{para}: wynik wbrew sile drużyn"
    elif m.gole_dom + m.gole_gosc > m.xg(True) + m.xg(False) + 1:
        tytul = f"{para}: więcej goli, niż zapowiadały sytuacje"
    else:
        tytul = f"{para}: wynik nie pasuje do sytuacji"
    lead = (f"{liga['nazwa']}, {data_pl(m.data)}. Anomaly Score {l(a['wynik'], 0)} na 100, " + (f"najwyższy z {odmiana(len(ranking), 'ocenionego meczu', 'ocenionych meczów', 'ocenionych meczów')}." if ranking[0]["mecz_id"] == a["mecz_id"] else
               f"{next(i for i, r in enumerate(ranking, 1) if r['mecz_id'] == a['mecz_id'])}. miejsce wśród {len(ranking)} ocenionych meczów."))
    w, r, p = a["szanse_strzaly"]
    nd, ng = len(m.zgry(True)), len(m.zgry(False))
    b = [wykres("os_xg", "Jak narastały sytuacje", "Im wyżej linia, tym więcej i lepszych sytuacji miała drużyna. Kropki to gole.", os_xg(m)),
         fakt(f"Suma xG: {m.dom} {l(m.xg(True))}, {m.gosc} {l(m.xg(False))}. Strzały: {nd} do {ng}. Wynik meczu: {m.wynik}."),
         fakt(f"Przy dokładnie takich strzałach {m.dom} wygrywa w {l(100 * w, 0)}% symulacji, remis pada w {l(100 * r, 0)}%, a {m.gosc} wygrywa w {l(100 * p, 0)}%."
              + (f" Wynik równie odległy od oczekiwań trafia się mniej więcej raz na {raz_na(a['ogon'])} takich meczów." if raz_na(a["ogon"]) else ""))]
    if a["szansa_przed"] < 0.3:
        b.append(fakt(f"Przed meczem, na podstawie siły obu drużyn w tym sezonie, takie rozstrzygnięcie miało {l(100 * a['szansa_przed'], 0)}% szans."))
    kon = a["koncowka"]
    if a["skladniki"]["koncowka"]:
        b.append(fakt(f"Po 70 minutach było {kon['stan70']}. {m.dom if kon['dom'] else m.gosc} od tego momentu traci "
                      f"{odmiana(kon['strata'], 'punkt', 'punkty', 'punktów')}."))
    k = a["kartka"]
    if k:
        oslabiony = m.dom if k["dom"] else m.gosc
        bil = k["bilans_po"]
        b.append(fakt(f"Czerwona kartka: {k['minuta']}. minuta, {k['zawodnik'] or 'zawodnik'} ({oslabiony}), przy stanie {k['stan']}. "
                      f"Bilans bramek osłabionej drużyny od tej chwili: {lz(bil, 0) if bil else '0'}."))
    b += [naglowek("Skąd padały strzały"),
          wykres("mapa_strzalow", "Mapa strzałów", "Wielkość pola to xG, czyli szansa na gola. Wypełnione pole oznacza gola.", mapa(m))]
    jl, jg = jakosc(m, a["lepszy_dom"]), jakosc(m, not a["lepszy_dom"])
    b.append(fakt(f"Średnia jakość strzału bez karnych: {lep} {l(jl[0])} xG, {gor} {l(jg[0])} xG. "
                  f"Z pola karnego: {lep} {l(100 * jl[1], 0)}% strzałów, {gor} {l(100 * jg[1], 0)}%."))
    prz = przebieg.przyczyny(m, st, tlo)
    if m.momentum:
        b += [naglowek("Kto miał przewagę i kiedy"),
              wykres("momentum", "Przewaga minuta po minucie", f"Słupki w górę: {m.dom}. W dół: {m.gosc}. Znaczniki to gole, kartki i zmiany.", momentum(m))]
    if prz:
        b += [naglowek("Dlaczego tak się skończyło"), {"rodzaj": "przyczyny", "pozycje": [{"tytul": c["tytul"], "fakt": c["fakt"], "sila": c["sila"]} for c in prz]}]
    b += [wykres("slupki", "Z czego wzięły się gole", "Suma słupków jednej drużyny to jej gole. Minus przy bramkarzu rywala oznacza, że ratował wynik.", bilans_goli(m))]
    ak = akcje(m)
    if ak["akcje"]:
        b += [naglowek("Jak padły gole"), wykres("akcje", "Akcje bramkowe krok po kroku", "Ciągła linia to podanie, przerywana to bieg z piłką. Źródło zapisuje najwyżej kilka ostatnich zagrań.", ak)]
    b.append(naglowek("Czego nie wiemy na pewno"))
    if a["udzial"] > 0.55 and zdobyte < 3:
        b.append(hipoteza(f"{lep} mogło zabraknąć szczęścia, a nie jakości. Po jednym meczu nie da się tego odróżnić, dlatego warto sprawdzić te same liczby za pięć kolejek." if lep[-1] == "o" else
                          f"Przewaga po stronie {lep} mogła przegrać ze zwykłym pechem. Po jednym meczu nie da się tego odróżnić, dlatego warto sprawdzić te same liczby za pięć kolejek."))
    else:
        b.append(hipoteza("Rozmiar wyniku może zawyżać różnicę między drużynami. Dane o strzałach nie pokazują ruchu bez piłki ani poleceń z ławki."))
    if any(c["kat"] == "zwrot" for c in prz):
        b.append(hipoteza("Zbieżność w czasie nie dowodzi przyczyny. Odwrócenie gry mogło zacząć się wcześniej, a zmiany albo gol tylko je przyspieszyły."))
    nb = nieobecni(m)
    if nb:
        b.append(kontekst("Nieobecni według źródła danych. " + ". ".join(nb) + "."))
    newsy = wiadomosci.o_meczu(m)
    if newsy:
        b.append({"rodzaj": "linki", "tekst": "Relacje z dni po meczu", "pozycje": newsy})
    b += [naglowek("Skąd taka ocena"), wykres("skladniki", "Składniki Anomaly Score", "Ile punktów dołożył każdy składnik i ile maksymalnie mógł.", skladniki(a, wagi))]

    pulapki = ["Jeden mecz to mała próbka. Anomaly Score wskazuje mecz do obejrzenia, a nie dowodzi przyczyny."]
    if any(s.samobojczy for s in m.strzaly):
        pulapki.append("W meczu padł gol samobójczy. Źródło przypisuje mu xG, a my liczymy 0, bo nikt nie oddał strzału na tę bramkę.")
    if any(s.karny for s in m.strzaly):
        pulapki.append("Rzut karny to około 0,8 xG z jednego kopnięcia. Jakość strzałów liczymy bez karnych.")
    if m.czerwone:
        pulapki.append("Minuty 10 na 11 zaburzają średnie. W porównaniach sezonowych trzeba je oddzielić.")
    if any(s.szacowane for s in m.strzaly):
        pulapki.append("Część xG w tym meczu to szacunek dostawcy z geometrii strzału, a nie pomiar.")
    tagi = list(dict.fromkeys(TAGI[c["kat"]] for c in prz))[:3]
    return {"id": f"{m.data[:10]}-{slug(m.dom + ' ' + m.gosc)}", "typ": "anomalia", "data": dzis().isoformat(), "tytul": tytul, "lead": lead,
            "tagi": [liga["nazwa"], *tagi] + (["gra 10 na 11"] if m.czerwone and "gra 10 na 11" not in tagi else []), "druzyny": [m.dom, m.gosc],
            "klucz": f"mecz:{m.id}", "bloki": b, "trener": sekcja_trenera(prz[:3], "średnia: fakty są pewne, ale to jeden mecz"),
            "inzynier": lab.dla_meczu(b_sql, m, a, [r["mecz_id"] for r in ranking], pulapki),
            "zrodla": [ZRODLO_BSD] + ([ZRODLO_FD] if liga.get("football_data") else []),
            "mecz": {"dom": m.dom, "gosc": m.gosc, "gole": [m.gole_dom, m.gole_gosc], "xg": [round(m.xg(True), 2), round(m.xg(False), 2)],
                     "liga": liga["nazwa"], "score": a["wynik"]}}


# --- 2. analiza drużyny -------------------------------------------------------
def _miejsca(tabela, wartosc, odwrotnie=False):
    s = sorted(tabela, key=wartosc, reverse=not odwrotnie)
    return {t["team_id"]: i for i, t in enumerate(s, 1)}


def post_druzyna(nazwa, mecze, tabela, liga, historia, prognoza, b_sql):
    ja = next(t for t in tabela if klub(t["team_name"])["nazwa"] == nazwa)
    i, n = ja["team_id"], ja["played"]
    mecze = sorted(mecze, key=lambda m: m.data)
    wiersze = [{"za": m.xg(m.czy_dom(i)), "przeciw": m.xg(not m.czy_dom(i)), "gz": m.gole_strony(m.czy_dom(i)), "gs": m.gole_strony(not m.czy_dom(i)),
                "pkt": m.punkty(m.czy_dom(i)), "xpts": anomalia.xpts(m, m.czy_dom(i))} for m in mecze]
    k = len(wiersze)
    suma = {c: sum(w[c] for w in wiersze) for c in wiersze[0]}
    nadwyzka = suma["pkt"] - suma["xpts"]
    ma_xg = all((t.get("xg_games") or 0) > 0 and t.get("xgf") is not None for t in tabela)
    na_mecz = lambda t, c: (t[c] or 0) / max(1, t["xg_games"] if c.startswith("xg") else t["played"])
    m_atak = _miejsca(tabela, lambda t: na_mecz(t, "xgf" if ma_xg else "gf"))[i]
    m_obrona = _miejsca(tabela, lambda t: na_mecz(t, "xga" if ma_xg else "ga"), True)[i]
    wyzej = ja["position"] <= len(tabela) / 2
    tytul = f"{nazwa} na {ja['position']}. miejscu: " + ("skąd ten wynik?" if wyzej else "co poszło nie tak?")
    lead = (f"{liga['nazwa']} po {n} meczach: {odmiana(ja['pkt' if 'pkt' in ja else 'pts'], 'punkt', 'punkty', 'punktów')}, bramki {ja['gf']}:{ja['ga']}. "
            f"Sprawdzamy, ile w tym gry, a ile szczęścia.")
    b = [naglowek("Krótka odpowiedź")]
    if abs(nadwyzka) <= 3:
        b.append(fakt(f"Punkty zgadzają się z grą. Z jakości sytuacji w {k} meczach wychodzi {l(suma['xpts'], 1)} punktu oczekiwanego, a na koncie jest {suma['pkt']}."))
    else:
        b.append(fakt(f"Punktów jest {'więcej' if nadwyzka > 0 else 'mniej'}, niż wynika z sytuacji. W {k} meczach drużyna zdobyła {suma['pkt']}, "
                      f"a jakość strzałów wskazuje na {l(suma['xpts'], 1)}. Różnica: {lz(nadwyzka, 1)}."))
    co = "xG" if ma_xg else "goli"
    b.append(fakt(f"Atak: {m_atak}. miejsce w lidze pod względem {co} na mecz. Obrona: {m_obrona}. miejsce pod względem {'xG' if ma_xg else 'goli'} oddanego rywalom."))
    b.append(wykres("rozrzut", f"{nazwa} na tle ligi", "Prawy górny róg to drużyny, które dużo tworzą i mało oddają.",
                    {"os_x": f"{'xG' if ma_xg else 'Gole'} na mecz", "os_y": f"{'xG' if ma_xg else 'Gole'} rywali na mecz", "odwroc_y": True,
                     "punkty": [{"n": klub(t["team_name"])["nazwa"], "s": klub(t["team_name"])["skrot"], "x": round(na_mecz(t, "xgf" if ma_xg else "gf"), 2),
                                 "y": round(na_mecz(t, "xga" if ma_xg else "ga"), 2), "w": t["team_id"] == i} for t in tabela]}))
    b.append(naglowek("Gra czy skuteczność"))
    b.append(fakt(f"Gole strzelone: {suma['gz']} przy {l(suma['za'], 1)} xG. Gole stracone: {suma['gs']} przy {l(suma['przeciw'], 1)} xG rywali."))
    da, do = suma["gz"] - suma["za"], suma["przeciw"] - suma["gs"]
    if do > 3 and do >= da:
        b.append(hipoteza("Największa nadwyżka jest z tyłu. Rywale mogli pudłować częściej niż zwykle albo bramkarz mógł grać ponad normę. Takie serie często słabną."))
    elif da > 3:
        b.append(hipoteza("Skuteczność z przodu wyprzedza jakość sytuacji. To może być klasa strzelców, ale może też wrócić do średniej."))
    elif da < -3:
        b.append(hipoteza("Drużyna tworzy więcej, niż strzela. Jeśli sytuacje się utrzymają, gole mogą przyjść same."))
    elif m_obrona < m_atak:
        b.append(hipoteza("Fundamentem może być obrona: drużyna oddaje rywalom mniej, niż wynikałoby z samej siły ataku."))
    else:
        b.append(hipoteza("Wynik może opierać się na ataku, bo pod tym względem drużyna wypada w lidze najlepiej."))
    if k >= 8:
        okno = 5
        kr = [round(sum(w[c] for w in wiersze[j - okno + 1:j + 1]) / okno, 2) for c in ("za", "przeciw") for j in range(okno - 1, k)]
        pol = len(kr) // 2
        b += [naglowek("Czy forma się utrzymuje"),
              wykres("trend", "xG w kolejnych meczach", f"Średnia z ostatnich {okno} meczów. Odstęp między liniami pokazuje przewagę.",
                     {"etykiety": [f"mecz {j + 1}" for j in range(okno - 1, k)], "serie": [{"n": nazwa, "w": kr[:pol]}, {"n": "Rywale", "w": kr[pol:]}]})]
        ost, wcz = wiersze[-5:], wiersze[:-5]
        bo, bw = (sum(w["za"] - w["przeciw"] for w in g) / len(g) for g in (ost, wcz))
        b.append(fakt(f"Bilans xG na mecz w ostatnich 5 spotkaniach: {lz(bo)}. Wcześniej w sezonie: {lz(bw)}."))
        if bo < bw - 0.4:
            b.append(hipoteza("Ostatnie tygodnie wyglądają słabiej. Mogły na to wpłynąć trudniejsi rywale albo gęsty terminarz, bo pięć meczów to mała próbka."))
        elif bo > bw + 0.4:
            b.append(hipoteza("Trend idzie w górę, ale pięć meczów to mała próbka i mogli się trafić słabsi rywale."))
    # sytuacje bramkowe
    typy, gole = Counter(), Counter()
    for m in mecze:
        for s in m.zgry(m.czy_dom(i)):
            t = {"rzut rożny": "stałe fragmenty", "stały fragment": "stałe fragmenty", "rzut wolny": "stałe fragmenty", "rzut karny": "karne"}.get(s.sytuacja, s.sytuacja)
            typy[t] += s.xg
            gole[t] += s.gol
    kol = [t for t in ("gra otwarta", "kontratak", "stałe fragmenty", "karne") if typy[t] or gole[t]]
    b += [naglowek("Jak padają gole"),
          wykres("slupki", "Gole i xG według rodzaju akcji", "Słupek goli wyższy od xG oznacza skuteczność ponad jakość sytuacji.",
                 {"serie": ["Gole", "xG"], "grupy": [{"n": t, "w": [gole[t], round(typy[t], 1)]} for t in kol]})]
    if suma["gz"]:
        udz = gole["stałe fragmenty"] / suma["gz"]
        b.append(fakt(f"Stałe fragmenty dały {gole['stałe fragmenty']} z {suma['gz']} goli, czyli {l(100 * udz, 0)}%."))
    zrodla = [ZRODLO_BSD] + ([ZRODLO_FD] if liga.get("football_data") else [])
    if len(historia) >= 3:
        zrodla.append(ZRODLO_ARCH)
        teraz = suma["pkt"] / k
        b += [naglowek("Na tle poprzednich sezonów"),
              wykres("trend", "Punkty na mecz, sezon po sezonie", "Punkty można porównywać między sezonami. xG już nie, bo archiwum liczy je innym modelem.",
                     {"etykiety": [f"{h['sezon']}/{str(h['sezon'] + 1)[2:]}" for h in historia] + ["teraz"],
                      "serie": [{"n": nazwa, "w": [round(h["pkt"] / h["mecze"], 2) for h in historia] + [round(teraz, 2)]}]})]
        naj = max(historia, key=lambda h: h["pkt"] / h["mecze"])
        b.append(fakt(f"Teraz: {l(teraz)} punktu na mecz. Najlepszy sezon w archiwum od 2017 roku to {naj['sezon']}/{str(naj['sezon'] + 1)[2:]}: "
                      f"{l(naj['pkt'] / naj['mecze'])} i {naj['miejsce']}. miejsce."))
    newsy = wiadomosci.o_klubie(nazwa)
    if newsy:
        b.append({"rodzaj": "linki", "tekst": "Świeże artykuły o klubie", "pozycje": newsy})
    prz = przebieg.sezon(mecze, i)
    if prz:
        nr = next(j for j, x in enumerate(b) if x["rodzaj"] == "naglowek" and x["tekst"] == "Czy forma się utrzymuje") if k >= 8 else len(b)
        b[nr:nr] = [naglowek("Na czym stoi ten wynik"), {"rodzaj": "przyczyny", "pozycje": [{"tytul": c["tytul"], "fakt": c["fakt"], "sila": c["sila"]} for c in prz]}]
    if prognoza:
        top = sorted(prognoza["miejsca"].items(), key=lambda x: -x[1])[0]
        b += [naglowek("Gdzie skończy sezon"),
              wykres("miejsca", "Szansa na każde miejsce", f"Symulacja pozostałych {prognoza['zostalo']} meczów, 4000 powtórzeń.", {"druzyny": [{"n": nazwa, "miejsca": [[x, round(y, 4)] for x, y in prognoza["miejsca"].items() if y >= 0.005]}]}),
              fakt(f"Najczęstszy wynik symulacji: {top[0]}. miejsce ({l(100 * top[1], 0)}%). Punkty na koniec: średnio {l(prognoza['pkt'], 0)}, zwykle od {prognoza['zakres'][0]} do {prognoza['zakres'][1]}."),
              hipoteza("Symulacja zakłada, że siła drużyn się nie zmieni. Zimowe transfery i kontuzje mogą to przesunąć.")]
    tagi = list(dict.fromkeys(TAGI[c["kat"]] for c in prz))[:3]
    pulapki = ["Średnia z 5 meczów mocno zależy od kalendarza. Następny krok to poprawka na siłę rywala.",
               "Liczby strzałów w statystykach drużynowych i na mapie strzałów mogą się różnić, bo to dwa kanały danych. Używamy mapy."]
    if k < n:
        pulapki.append(f"Policzyliśmy {k} z {n} meczów, reszta nie przeszła kontroli jakości.")
    return {"id": f"{dzis().isoformat()}-{slug(nazwa)}", "typ": "druzyna", "data": dzis().isoformat(), "tytul": tytul, "lead": lead,
            "tagi": [liga["nazwa"], *tagi], "druzyny": [nazwa], "klucz": f"druzyna:{nazwa}", "bloki": b,
            "trener": sekcja_trenera(prz[:3], f"dobra: {odmiana(k, 'mecz', 'mecze', 'meczów')} w próbce", ["Chcesz grać podobnie", "Grasz przeciwko nim"]),
            "inzynier": lab.dla_druzyny(b_sql, i, liga["klucz"], nazwa, suma, k, pulapki), "zrodla": zrodla}


# --- 3. wpływ zawodnika --------------------------------------------------------
ROLE = {"D": "obrońców", "M": "pomocników", "F": "napastników"}


def post_zawodnik(osoba, nazwa, liga, teraz, hist, perc, mecze_hist, zmiana, ust, sez, b_sql):
    """teraz: bieżący sezon z BSD, hist/perc/zmiana: archiwum. Każda część może być pusta."""
    n = osoba["nazwisko"]
    b, dow, pewnosc, istotne = [], None, "niska", None
    tytul = f"{nazwa} z nim i bez niego: ile znaczy {n}?"
    zrodla = []
    if hist:
        zrodla.append(ZRODLO_ARCH)
        z, bz, (dolny, gorny) = hist["z"], hist["bez"], hist["przedzial"]
        istotne = dolny > 0 or gorny < 0
        b += [naglowek("Z nim i bez niego"),
              fakt(f"W sezonach, w których był w klubie, {nazwa} ma z nim (co najmniej 60 minut gry) bilans xG {lz(z['xgd'])} na mecz w {odmiana(z['n'], 'spotkaniu', 'spotkaniach', 'spotkaniach')}. "
                   f"Bez niego: {lz(bz['xgd'])} w {odmiana(bz['n'], 'spotkaniu', 'spotkaniach', 'spotkaniach')}."),
              wykres("slupki", "Bilans xG i punkty na mecz", "Dane z archiwum 2017/18–2025/26.",
                     {"serie": ["Z nim", "Bez niego"], "grupy": [{"n": "bilans xG", "w": [round(z["xgd"], 2), round(bz["xgd"], 2)]},
                                                                {"n": "punkty", "w": [round(z["pkt"], 2), round(bz["pkt"], 2)]}]}),
              fakt(f"Różnica w bilansie xG: {lz(hist['roznica'])} na mecz. Przedział 90%: od {lz(dolny)} do {lz(gorny)}.")]
        if istotne:
            b.append(hipoteza(f"Zero leży poza przedziałem, więc związek może być prawdziwy. Nadal nie wiemy, czy to sam {n}, czy to, że zwykle gra z najmocniejszym składem."))
        else:
            b.append(hipoteza("Zero mieści się w przedziale. Ta różnica może być przypadkiem i nie dowodzi wpływu."))
        dow = f"Bilans xG na mecz: z nim {lz(z['xgd'])}, bez niego {lz(bz['xgd'])}."
        pewnosc = "średnia: różnica większa niż przypadek" if istotne else "niska: różnica w granicach przypadku"
    if zmiana:
        b += [naglowek("Przed debiutem i po nim"),
              fakt(f"Pierwszy występ: {data_pl(zmiana['data'])}. W {zmiana['n']} meczach ligowych przed nim bilans xG wynosił {lz(zmiana['przed']['xgd'])} na mecz, w {zmiana['n']} kolejnych {lz(zmiana['po']['xgd'])}."),
              hipoteza("Między tymi okresami mogli zmienić się też trener, rywale i reszta składu, dlatego nie można przypisać całej różnicy jednemu zawodnikowi.")]
    if len(mecze_hist) >= 40:
        okno = 10
        pkt = [{"d": mecze_hist[j]["data"], "w": round(sum(m["xgd"] for m in mecze_hist[j - okno + 1:j + 1]) / okno, 2),
                "min": mecze_hist[j]["min"]} for j in range(okno - 1, len(mecze_hist))]
        b.append(wykres("obecnosc", f"{nazwa}: bilans xG przez lata", f"Średnia z {okno} meczów. Pasek pod wykresem pokazuje, kiedy {n} był na boisku.",
                        {"punkty": pkt, "zawodnik": n}))
    if len(perc) >= 2:
        p = perc[-1]
        b += [naglowek("Na tle ligi"),
              wykres("trend", f"Percentyl wśród {ROLE.get(p['rola'], 'zawodników')} ligi", "100 oznacza najlepszy wynik. Liczone na 90 minut, od 900 minut w sezonie.",
                     {"etykiety": [f"{x['sezon']}/{str(x['sezon'] + 1)[2:]}" for x in perc], "maks": 100, "miejsca": 0,
                      "serie": [{"n": "Udział w akcjach (xGChain)", "w": [x["udzial"] for x in perc]}, {"n": "Kreacja (xA)", "w": [x["kreacja"] for x in perc]}]}),
              fakt(f"Sezon {p['sezon']}/{str(p['sezon'] + 1)[2:]}: kreacja lepsza niż u {p['kreacja']}% {ROLE.get(p['rola'], 'zawodników')}, udział w akcjach bramkowych lepszy niż u {p['udzial']}%.")]
        sr = sum(x["kreacja"] for x in perc) / len(perc)
        if sr >= 75:
            b.append(hipoteza(f"Średni percentyl kreacji z {odmiana(len(perc), 'sezonu', 'sezonów', 'sezonów')} to {l(sr, 0)}. Jeśli mało się o nim mówi, może być niedoceniany."))
    if teraz:
        zrodla.insert(0, ZRODLO_BSD)
        z, bz = teraz["z"], teraz["bez"]
        b += [naglowek("Bieżący sezon"),
              fakt(f"Z nim na boisku {nazwa} ma bilans {lz(z['bilans'])} xG na 90 minut ({z['minuty']} minut gry w pełnych składach, bez karnych).")]
        if bz and bz["minuty"] >= ust["min_minut_poza_boiskiem"] and z["minuty"] >= ust["min_minut_na_boisku"]:
            pr = teraz["przedzial"]
            b.append(fakt(f"Bez niego: {lz(bz['bilans'])} xG na 90 minut ({bz['minuty']} minut)."
                          + (f" Przedział 90% dla różnicy: od {lz(pr[0])} do {lz(pr[1])}." if pr else "")))
            b.append(wykres("slupki", "Bieżący sezon na 90 minut", "xG bez karnych, tylko gra 11 na 11.",
                            {"serie": ["Z nim", "Bez niego"], "grupy": [{"n": "xG drużyny", "w": [round(z["za"], 2), round(bz["za"], 2)]},
                                                                       {"n": "xG rywali", "w": [round(z["przeciw"], 2), round(bz["przeciw"], 2)]}]}))
            dow = dow or f"Bilans xG na 90 minut: z nim {lz(z['bilans'])}, bez niego {lz(bz['bilans'])}."
        else:
            ile = bz["minuty"] if bz else 0
            b.append(fakt(f"Bez niego drużyna zagrała w pełnych składach {ile} minut. To za mało na porównanie w tym sezonie, próg wynosi {ust['min_minut_poza_boiskiem']}."))
        if teraz.get("udzial"):
            u = teraz["udzial"]
            b.append(fakt(f"W tym sezonie w lidze: {odmiana(u['gole'], 'gol', 'gole', 'goli')} i {odmiana(u['asysty'], 'asysta', 'asysty', 'asyst')}. Jego strzały i ostatnie podania to {l(100 * u['czesc'], 0)}% xG drużyny z minut, w których grał."))
    if not b or not any(x["rodzaj"] == "wykres" for x in b):
        return None
    ma = [x for x in (hist and "historia", teraz and "bieżący sezon") if x]
    lead = f"Porównujemy drużynę z nim na boisku i bez niego ({' oraz '.join(ma) if ma else 'archiwum'}). To opis zależności, nie dowód przyczyny."
    prz = wnioski_zawodnika(n, nazwa, sez, dow, teraz)
    return {"id": f"{dzis().isoformat()}-{slug(n)}", "typ": "zawodnik", "data": dzis().isoformat(), "tytul": tytul, "lead": lead,
            "tagi": [liga["nazwa"], "wpływ zawodnika"], "druzyny": [nazwa], "klucz": f"zawodnik:{n}", "bloki": b, "trener": sekcja_trenera(prz, pewnosc, ["Masz takiego zawodnika", "Grasz przeciwko niemu"]),
            "inzynier": lab.dla_zawodnika(b_sql, osoba["druzyna_id"], n, osoba.get("id"), [
                "Zawodnik opuszcza mecze z powodu kontuzji, rotacji albo słabszego rywala. To nie jest losowy eksperyment.",
                "Archiwum i bieżące dane mają różne modele xG, dlatego są na osobnych wykresach."], teraz, hist),
            "zrodla": zrodla, "zawodnik": {"nazwisko": n, "nr": osoba.get("nr"), "druzyna": nazwa}}


def wnioski_zawodnika(n, nazwa, s, dow, teraz):
    """Wnioski z profilu zawodnika. s: sumy z bieżącego sezonu (barca_real.zsumuj)."""
    w = []

    def dodaj(kat, tytul, fakt_, zysk, strata, trening, cw, miernik):
        w.append({"kat": kat, "zyskal": nazwa, "stracil": "", "sila": 1, "tytul": tytul, "fakt": fakt_, "zysk": zysk, "strata": strata, "trening": trening, "cwiczenie": cw, "miernik": miernik})
    if s and s["minutes_played"] >= 300:
        na = lambda k: 90 * s[k] / s["minutes_played"]
        if s["poz"] == "G":
            dodaj("bramkarz", "Bramkarz, który zmienia wynik", f"{odmiana(s['saves'], 'obrona', 'obrony', 'obron')} w sezonie, bilans w bramce {lz(s['goals_prevented'], 1)} gola.", "Ustaw linię obrony wyżej, bo masz polisę za plecami.",
                  "Strzelaj po odbitce i zza zasłony, nie z czystej pozycji z dystansu.", "15 minut: strzał, odbicie, dobitka 2 na 2.", "obrona_pola", "Gole stracone minus wartość strzałów celnych.")
        if na("key_pass") + 5 * na("expected_assists") >= 2.2:
            dodaj("budowanie", f"{n} tworzy sytuacje podaniem", f"Kluczowe podania na 90 minut: {l(na('key_pass'), 1)}, xA: {l(na('expected_assists'))}. Asysty: {s['goal_assist']} w {odmiana(s['mecze'], 'meczu', 'meczach', 'meczach')}.",
                  "Dostarczaj mu piłkę przodem do bramki. Napastnik schodzi, zgrywa, a on przyjmuje w biegu.", "Kryj go od strony piłki i oddaj mu strefę daleko od bramki. Najgorsze to dać mu się odwrócić.",
                  "5 na 4 w kwadracie 35 na 35 metrów, 6 serii po 3 minuty. Punkt za podanie do trzeciego zawodnika przodem do bramki.", "trzeci", "Przyjęcia przodem do bramki w środkowej strefie. Cel: 10 na mecz.")
        if na("goals") >= 0.3 or na("expected_goals") >= 0.3:
            dodaj("precyzja", f"{n} daje gole", f"Gole: {s['goals']} przy {l(s['expected_goals'], 1)} xG. Strzały na 90 minut: {l(na('total_shots'), 1)}.",
                  "Zaplanuj jego wejście w pole karne w drugim tempie, kiedy obrońcy patrzą na piłkę.", "Ktoś musi odpowiadać za niego przy wejściach z głębi. Ustal to przed meczem, nie w trakcie.",
                  "Pole karne, 3 na 3 plus wchodzący z głębi, 4 serie po 5 minut.", "wykonczenie", "Strzały z pola karnego na mecz. Cel: co najmniej 2.")
        if na("progressive_ball_carries_count") >= 2.5 or na("won_contest") >= 1.5:
            dodaj("kontra", f"{n} przenosi piłkę do przodu", f"Wejścia z piłką do przodu na 90 minut: {l(na('progressive_ball_carries_count'), 1)}. Udane dryblingi: {l(na('won_contest'), 1)}.",
                  "Zostawiaj mu wolny korytarz: partnerzy odbiegają, nie podchodzą po piłkę.", "Spychaj go do boku i podwajaj dopiero przy linii. W środku podwojenie otwiera komuś drogę.",
                  "1 na 1 i 2 na 2 w korytarzach 15 na 30 metrów, 10 powtórzeń na stronę.", "przerzut", "Udane wejścia z piłką w ostatnią tercję. Cel: 3 na mecz.")
        if na("ball_recovery") >= 5 or na("total_tackle") + na("interception") >= 3:
            dodaj("pressing", f"{n} odzyskuje piłkę", f"Odzyskane piłki na 90 minut: {l(na('ball_recovery'), 1)}, odbiory i przechwyty razem: {l(na('total_tackle') + na('interception'), 1)}.",
                  "Ustaw go tam, gdzie spychasz rywala. Odbiór ma od razu dawać podanie do przodu.", "Nie graj przez jego strefę po przyjęciu tyłem. Omiń ją podaniem przez linię.",
                  "Pressing 6 na 5 przy linii bocznej, 5 serii po 4 minuty.", "pulapka", "Odbiory na połowie rywala. Cel drużyny: 8 na mecz.")
    if dow:
        dodaj("budowanie", "Plan na mecz bez niego", dow + (f" W tym sezonie gra {l(100 * teraz['z']['minuty'] / max(1, teraz['z']['minuty'] + (teraz['bez'] or {}).get('minuty', 0)), 0)}% minut drużyny." if teraz else ""),
              "Przygotuj drugi sposób budowania ataku. Jeden trening w tygodniu bez niego w pierwszym składzie.", "Gdy go zabraknie, naciskaj wyżej. Drużyna traci stałego adresata podań.",
              "Gra 8 na 8, w której rozgrywający może zagrać tylko dwa kontakty. Rolę przejmuje drugi pomocnik.", "przerzut", "Bilans xG w meczach bez niego. Cel: nie gorszy niż o 0,3 od średniej.")
    return w[:3]
