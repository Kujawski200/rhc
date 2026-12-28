"""Ciekawostki z archiwum 2017/18–2025/26. To dodatek: ukazują się tylko wtedy, gdy w piłce klubowej mało się dzieje.

Każdy rodzaj ciekawostki sam szuka w archiwum najciekawszych przypadków. Program bierze rodzaj, którego
najdawniej nie było, a z niego najmocniejszy przypadek, o którym jeszcze nie pisał.
"""
import datetime as dt
import random
import sqlite3
from collections import defaultdict

from . import archiwum, lab
from .kluby import klub
from .posty import ZRODLO_ARCH, fakt, hipoteza, kontekst, naglowek, slug, wykres
from .wspolne import data_meczu, data_pl, dzis, l, log, lz, odmiana

KOLEJNOSC = ["mistrz", "trybuny", "pech", "strzelec", "kalendarz", "spadek", "asysty", "niemozliwy", "gole", "pudla", "pogrom"]
f = archiwum.f


def sez(s):
    return f"{s}/{str(s + 1)[2:]}"


def baza(ligi):
    """Archiwum w pamięci jako trzy tabele SQL. ligi: {nazwa w archiwum: nazwa na stronie}"""
    b = sqlite3.connect(":memory:")
    b.execute("CREATE TABLE druzyny (liga, sezon INT, klub, pkt INT, xpts REAL, gole INT, stracone INT, miejsce INT)")
    b.execute("CREATE TABLE mecze (id, liga, sezon INT, data, dom, gosc, gole_dom INT, gole_gosc INT, xg_dom REAL, xg_gosc REAL, szansa_dom REAL, szansa_gosc REAL)")
    b.execute("CREATE TABLE zawodnicy (id, zawodnik, klub, liga, sezon INT, minuty INT, gole INT, xg REAL, asysty INT, xa REAL)")
    for arch, liga in ligi.items():
        for s in range(archiwum.PIERWSZY, archiwum.OSTATNI + 1):
            try:
                xp = {klub(r["club"])["nazwa"]: f(r.get("xpts")) for r in archiwum._plik(arch, s, "standings")}
                b.executemany("INSERT INTO druzyny VALUES (?,?,?,?,?,?,?,?)", [(liga, s, t["klub"], t["pkt"], xp[t["klub"]] or None, t["gz"], t["gs"], t["miejsce"]) for t in archiwum.tabela(arch, s)])
                pr = {r["fixture_id"]: (f(r.get("home_win_probability")), f(r.get("away_win_probability"))) for r in archiwum._plik(arch, s, "fixtures")}
                b.executemany("INSERT INTO mecze VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [(m["id"], liga, s, m["data"], m["dom"], m["gosc"], m["gd"], m["gg"], m["xgd"], m["xgg"], *(p if sum(p := pr[m["id"]]) else (None, None)))
                                                                                    for m in archiwum.mecze(arch, s)])
                b.executemany("INSERT INTO zawodnicy VALUES (?,?,?,?,?,?,?,?,?,?)", [(r["player_id"], r["player"], " / ".join(klub(k.strip())["nazwa"] for k in r["club"].split(",")), liga, s, int(f(r.get("minutes"))), int(f(r.get("goals"))), f(r.get("xg")), int(f(r.get("assists"))), f(r.get("xa")))
                                                                                    for r in archiwum.zawodnicy(arch, s)])
            except archiwum.BladArchiwum as e:
                log.warning(f"  ! archiwum: {e}")
    b.commit()
    return b


def _w(b, sql, *p):
    k = b.execute(sql, p)
    n = [c[0] for c in k.description]
    return [dict(zip(n, r)) for r in k.fetchall()]


def _zagadka(pytanie, dobra, inne, klucz):
    """Cztery odpowiedzi w kolejności losowej, ale zawsze tej samej dla danego tematu."""
    o = [dobra, *[x for x in dict.fromkeys(inne) if x != dobra][:3]]
    random.Random(klucz).shuffle(o)
    return {"rodzaj": "zagadka", "pytanie": pytanie, "odpowiedzi": o, "dobra": o.index(dobra)}


def _z(d):
    return f"{d['klub']} {sez(d['sezon'])}"


def _para(m):
    return f"{m['dom']} – {m['gosc']} {m['gole_dom']}:{m['gole_gosc']}"


def _pelne(b):
    """Sezony, w których wszystkie drużyny mają punkty z gry. Bez tego nie wolno liczyć miejsc."""
    return {(r["liga"], r["sezon"]) for r in _w(b, "SELECT liga, sezon FROM druzyny GROUP BY liga, sezon HAVING COUNT(*) = COUNT(xpts)")}


XPTS = "Punkty z gry to średnia punktów, jaką dają takie same strzały po wielu powtórzeniach każdego meczu."


# --- rodzaje: każdy zwraca listę tematów od najmocniejszego ------------------
def mistrz(b):
    for liga, s in sorted(_pelne(b)):
        t = _w(b, "SELECT * FROM druzyny WHERE liga = ? AND sezon = ? ORDER BY miejsce", liga, s)
        m, lepszy = t[0], max(t, key=lambda x: x["xpts"])
        if lepszy["klub"] == m["klub"] or m["pkt"] == t[1]["pkt"]:
            continue
        r = m["pkt"] - m["xpts"]
        yield r, {"id": f"{liga}-{s}", "tytul": f"{liga} {sez(s)}: mistrz, który nie grał najlepiej", "lead": "Mistrzem został zespół, który według jakości sytuacji nie był najlepszy w lidze. Sprawdź, czy pamiętasz ten sezon.",
                  "druzyny": [x["klub"] for x in t[:4]],
                  "zagadka": _zagadka(f"Kto w sezonie {sez(s)} miał najwięcej punktów z gry, a mimo to nie zdobył mistrzostwa?", lepszy["klub"], [x["klub"] for x in t if x is not m][:4], f"{liga}{s}"),
                  "bloki": [fakt(f"Mistrz: {m['klub']}, {m['pkt']} pkt. Jakość sytuacji wskazywała na {l(m['xpts'], 0)} pkt, więc różnica to {lz(r, 0)}."),
                            fakt(f"Najwięcej punktów z gry: {lepszy['klub']}, {l(lepszy['xpts'], 0)}. W tabeli dało to {lepszy['pkt']} pkt i {lepszy['miejsce']}. miejsce."),
                            wykres("slupki", "Tabela a jakość gry", XPTS, {"serie": ["Punkty w tabeli", "Punkty z gry"], "grupy": [{"n": x["klub"], "w": [x["pkt"], round(x["xpts"], 1)]} for x in t[:5]]}),
                            hipoteza("Mistrz mógł wygrywać mecze na styku dzięki skuteczności, bramkarzowi albo spokojnej grze przy prowadzeniu. Jeden sezon nie rozstrzyga, ile było w tym umiejętności, a ile szczęścia.")],
                  "pytanie": "Którzy mistrzowie najbardziej wyprzedzili własną grę?",
                  "sql": "SELECT liga, sezon, klub, pkt, ROUND(xpts, 1) AS punkty_z_gry, ROUND(pkt - xpts, 1) AS roznica\nFROM druzyny\nWHERE miejsce = 1 AND xpts IS NOT NULL\nORDER BY roznica DESC\nLIMIT 8;",
                  "odczyt": "Prawie każdy mistrz ma więcej punktów, niż wynika z sytuacji. To normalne: żeby wygrać ligę, trzeba grać dobrze i jeszcze trafić na dobry rok."}


def _trend(b, liga, pole):
    return _w(b, f"SELECT sezon, {pole} FROM mecze WHERE liga = ? GROUP BY sezon HAVING COUNT(*) >= 300 ORDER BY sezon", liga)


def trybuny(b):
    for liga in [r["liga"] for r in _w(b, "SELECT DISTINCT liga FROM mecze ORDER BY liga")]:
        t = _trend(b, liga, "100.0 * AVG(gole_dom > gole_gosc) AS dom, 100.0 * AVG(gole_dom < gole_gosc) AS gosc")
        cel = next((x for x in t if x["sezon"] == 2020), None)
        if not cel or len(t) < 6 or min(t, key=lambda x: x["dom"] - x["gosc"]) is not cel:
            continue
        reszta = [x for x in t if x is not cel]
        sr = sum(x["dom"] for x in reszta) / len(reszta)
        yield sr - cel["dom"] + (cel["gosc"] > cel["dom"]) * 5, {
            "id": f"{liga}-2020", "tytul": f"{liga}: sezon, w którym własny stadion przestał pomagać", "lead": "Gospodarze wygrywają częściej niż goście. Tak jest co roku, z jednym wyjątkiem w ostatnich dziewięciu sezonach." if cel["gosc"] > cel["dom"] and all(x["dom"] > x["gosc"] for x in reszta) else "Gospodarze wygrywają częściej niż goście, ale w jednym sezonie ich przewaga prawie zniknęła.",
            "druzyny": [], "napis": liga,
            "zagadka": _zagadka("W którym sezonie gospodarze mieli najmniejszą przewagę nad gośćmi?", sez(2020), [sez(x["sezon"]) for x in sorted(reszta, key=lambda x: x["dom"] - x["gosc"])], liga),
            "bloki": [fakt(f"Sezon {sez(2020)}: gospodarze wygrali {l(cel['dom'], 1)}% meczów, goście {l(cel['gosc'], 1)}%."), fakt(f"W pozostałych {len(reszta)} sezonach gospodarze wygrywali średnio {l(sr, 1)}% meczów."),
                      wykres("trend", "Kto wygrywa mecze", "Procent zwycięstw gospodarzy i gości w każdym sezonie.", {"etykiety": [sez(x["sezon"]) for x in t], "serie": [{"n": "Gospodarze", "w": [round(x["dom"], 1) for x in t]}, {"n": "Goście", "w": [round(x["gosc"], 1) for x in t]}], "miejsca": 1}),
                      kontekst(f"W sezonie {sez(2020)} mecze odbywały się z powodu pandemii w większości bez publiczności."), hipoteza("Kibice mogą być dużą częścią przewagi własnego boiska. Ten sam sezon miał jednak też gęstszy terminarz, więc nie da się oddzielić obu przyczyn.")],
            "pytanie": "Jak zmieniała się przewaga gospodarzy?",
            "sql": f"SELECT sezon, ROUND(100.0 * AVG(gole_dom > gole_gosc), 1) AS wygrane_gospodarzy,\n       ROUND(100.0 * AVG(gole_dom < gole_gosc), 1) AS wygrane_gosci,\n       ROUND(AVG(gole_dom - gole_gosc), 2) AS srednia_roznica_bramek\nFROM mecze\nWHERE liga = '{liga}'\nGROUP BY sezon\nORDER BY sezon;",
            "odczyt": "Kolumna z różnicą bramek mówi to samo co procent zwycięstw, tylko dokładniej: liczy też rozmiar wyniku."}


def pech(b):
    t = _w(b, "SELECT * FROM druzyny WHERE xpts IS NOT NULL ORDER BY pkt - xpts LIMIT 12")
    pelne = _pelne(b)
    for d in t:
        r = d["xpts"] - d["pkt"]
        tab = sorted(_w(b, "SELECT * FROM druzyny WHERE liga = ? AND sezon = ?", d["liga"], d["sezon"]), key=lambda x: -(x["xpts"] or 0))
        m = next(i for i, x in enumerate(tab, 1) if x["klub"] == d["klub"])
        gorsi = [x for x in t if x["xpts"] - x["pkt"] < r]
        if len(gorsi) < 3:
            continue
        yield r, {"id": f"{d['klub']}-{d['sezon']}", "tytul": f"Najwięksi pechowcy: kto stracił {l(r, 0)} punktów, na które zapracował?", "lead": f"{d['liga']}, sezon {sez(d['sezon'])}. Drużyna tworzyła dobre sytuacje, a tabela tego nie pokazała.",
                  "druzyny": list(dict.fromkeys([d["klub"], *(x["klub"] for x in gorsi)]))[:4],
                  "zagadka": _zagadka("Której drużynie zabrakło najwięcej punktów w stosunku do gry?", _z(d), [_z(x) for x in gorsi], _z(d)),
                  "bloki": [fakt(f"{d['klub']} w sezonie {sez(d['sezon'])}: {d['pkt']} pkt i {d['miejsce']}. miejsce. Jakość sytuacji wskazywała na {l(d['xpts'], 0)} pkt."),
                            fakt((f"Według punktów z gry byłoby to {m}. miejsce. " if (d["liga"], d["sezon"]) in pelne else "") + f"Bramki: {d['gole']} strzelone, {d['stracone']} stracone."),
                            wykres("slupki", "Najwięksi pechowcy", XPTS, {"serie": ["Punkty w tabeli", "Punkty z gry"], "grupy": [{"n": f"{klub(x['klub'])['skrot']} {sez(x['sezon'])}", "w": [x["pkt"], round(x["xpts"], 1)]} for x in [d, *gorsi][:5]]}),
                            hipoteza("Tak duża różnica może oznaczać słabe wykończenie, znakomitych bramkarzy rywali albo zwykły pech. Dane o strzałach nie rozdzielą tych przyczyn w jednym sezonie.")],
                  "pytanie": "Komu zabrakło najwięcej punktów w stosunku do gry?",
                  "sql": "SELECT klub, liga, sezon, pkt, ROUND(xpts, 1) AS punkty_z_gry, ROUND(pkt - xpts, 1) AS roznica\nFROM druzyny\nWHERE xpts IS NOT NULL\nORDER BY roznica\nLIMIT 8;",
                  "odczyt": "Im dalej od zera, tym mocniej wyniki rozminęły się z grą. Taka różnica rzadko powtarza się rok po roku."}


def _gracze(b, rodzaj, sql_roznica, tytul, lead, pytanie, opis, tekst, hipo, odczyt):
    t = _w(b, f"SELECT *, {sql_roznica} AS r FROM zawodnicy WHERE minuty >= 900 ORDER BY r DESC LIMIT 15")
    for i, d in enumerate(t[:9]):
        inni = [x for x in t[i + 1:] if x["r"] < d["r"] and x["zawodnik"] != d["zawodnik"]]
        n = lambda x: f"{x['zawodnik']} {sez(x['sezon'])}"
        g, xg = ("asysty", "xa") if rodzaj == "asysty" else ("gole", "xg")
        yield d["r"], {"id": f"{d['zawodnik']}-{d['sezon']}", "tytul": tytul(d), "lead": lead(d), "druzyny": list(dict.fromkeys(x["klub"].split(" / ")[0] for x in [d, *inni]))[:4],
                       "zagadka": _zagadka(pytanie, n(d), [n(x) for x in inni], n(d)),
                       "bloki": [*tekst(d), wykres("slupki", opis[0], opis[1], {"serie": opis[2], "grupy": [{"n": f"{x['zawodnik'].split()[-1]} {str(x['sezon'])[2:]}/{str(x['sezon'] + 1)[2:]}", "w": [x[g], round(x[xg], 1)]} for x in [d, *inni][:5]]}), hipoteza(hipo)],
                       "pytanie": "Jak wygląda cała czołówka?",
                       "sql": f"SELECT zawodnik, klub, liga, sezon, {g}, ROUND({xg}, 1) AS {xg}, ROUND({sql_roznica}, 1) AS roznica\nFROM zawodnicy\nWHERE minuty >= 900\nORDER BY roznica DESC\nLIMIT 8;", "odczyt": odczyt}


def strzelec(b):
    yield from _gracze(b, "strzelec", "gole - xg", lambda d: f"Strzelec, który trafiał z niczego: {odmiana(d['gole'], 'gol', 'gole', 'goli')} zamiast {l(d['xg'], 0)}", lambda d: f"{d['liga']}, sezon {sez(d['sezon'])}. Jeden zawodnik wyraźnie przeskoczył jakość swoich sytuacji.",
                       "Kto najbardziej przebił jakość swoich sytuacji?", ("Gole a jakość sytuacji", "xG mówi, ile goli dałyby te same strzały przeciętnemu strzelcowi.", ["Gole", "xG"]),
                       lambda d: [fakt(f"{d['zawodnik']} ({d['klub']}), sezon {sez(d['sezon'])}: {odmiana(d['gole'], 'gol', 'gole', 'goli')} z sytuacji wartych {l(d['xg'], 1)}. Różnica: {lz(d['r'], 1)}."), fakt(f"Potrzebował do tego {d['minuty']} minut, czyli gola co {l(d['minuty'] / max(1, d['gole']), 0)} minut.")],
                       "Taki sezon może wynikać ze świetnego uderzenia, zwłaszcza z dystansu. Większość strzelców w kolejnym roku wraca jednak bliżej xG.", "Wysoka różnica to rzadki sezon, a nie stała cecha. Dlatego przy ocenie napastnika lepiej patrzeć na xG niż na same gole.")


def pudla(b):
    yield from _gracze(b, "pudla", "xg - gole", lambda d: f"Sytuacje na {l(d['xg'], 0)} goli, a w siatce {d['gole']}: najbardziej pechowy sezon napastnika", lambda d: f"{d['liga']}, sezon {sez(d['sezon'])}. Dochodził do świetnych pozycji, ale piłka nie chciała wpaść.",
                       "Kto stracił najwięcej goli w stosunku do sytuacji?", ("Gole a jakość sytuacji", "xG mówi, ile goli dałyby te same strzały przeciętnemu strzelcowi.", ["Gole", "xG"]),
                       lambda d: [fakt(f"{d['zawodnik']} ({d['klub']}), sezon {sez(d['sezon'])}: {odmiana(d['gole'], 'gol', 'gole', 'goli')} z sytuacji wartych {l(d['xg'], 1)}."), fakt(f"Rozegrał {d['minuty']} minut i dołożył do tego asysty: {d['asysty']}.")],
                       "Samo dochodzenie do sytuacji to umiejętność. Skuteczność mogła wrócić w kolejnym sezonie, bo tak duża różnica rzadko się powtarza.", "Zawodnik z wysokim xG i małą liczbą goli często jest wart więcej, niż mówi tabela strzelców.")


def asysty(b):
    yield from _gracze(b, "asysty", "xa - asysty", lambda d: f"Podania warte {l(d['xa'], 0)} asyst, na koncie {d['asysty']}", lambda d: f"{d['liga']}, sezon {sez(d['sezon'])}. Ktoś wypracował kolegom mnóstwo sytuacji, a oni ich nie wykorzystali.",
                       "Któremu zawodnikowi koledzy zabrali najwięcej asyst?", ("Asysty a jakość podań", "xA mówi, ile asyst dałyby te same podania przy przeciętnych strzelcach.", ["Asysty", "xA"]),
                       lambda d: [fakt(f"{d['zawodnik']} ({d['klub']}), sezon {sez(d['sezon'])}: {odmiana(d['asysty'], 'asysta', 'asysty', 'asyst')} przy podaniach wartych {l(d['xa'], 1)}."), fakt(f"Różnica między jakością podań a liczbą asyst: {l(d['r'], 1)}.")],
                       "Asysta zależy od dwóch osób. Niska liczba może mówić więcej o strzelcach niż o podającym.", "Lista pokazuje, kogo tabela asyst najbardziej niedocenia.")


def spadek(b):
    pelne = _pelne(b)
    for liga, s in pelne:
        t = _w(b, "SELECT * FROM druzyny WHERE liga = ? AND sezon = ? ORDER BY miejsce", liga, s)
        wg = sorted(t, key=lambda x: -x["xpts"])
        if len(t) != 20 or t[16]["pkt"] == t[17]["pkt"]:
            continue
        for d in t[17:]:
            m = wg.index(d) + 1
            if m <= 14:
                yield 20 - m + (d["xpts"] - d["pkt"]) / 10, {
                    "id": f"{d['klub']}-{s}", "tytul": f"Spadek, na który nie zasłużyli? {liga} {sez(s)}", "lead": f"Jedna z trzech ostatnich drużyn według jakości gry była {m}. w lidze.", "druzyny": [x["klub"] for x in t[17:]] + [t[16]["klub"]],
                    "zagadka": _zagadka(f"Kto zajął miejsce spadkowe, choć według gry był {m}. w lidze?", d["klub"], [x["klub"] for x in [*t[17:], *t[14:17]]], f"{liga}{s}"),
                    "bloki": [fakt(f"{d['klub']}: {d['pkt']} pkt i {d['miejsce']}. miejsce. Punkty z gry: {l(d['xpts'], 0)}, co dawało {m}. pozycję."), fakt(f"Do bezpiecznego 17. miejsca zabrakło {odmiana(t[16]['pkt'] - d['pkt'], 'punktu', 'punktów', 'punktów')}. Zajął je zespół {t[16]['klub']}, który miał {l(t[16]['xpts'], 0)} pkt z gry."),
                              wykres("slupki", "Dół tabeli", XPTS, {"serie": ["Punkty w tabeli", "Punkty z gry"], "grupy": [{"n": x["klub"], "w": [x["pkt"], round(x["xpts"], 1)]} for x in t[15:]]}),
                              hipoteza("O spadku mogły zdecydować pojedyncze mecze na styku. Przy tak małych różnicach punktowych wystarczą dwa lub trzy inne odbicia piłki.")],
                    "pytanie": "Kto spadł mimo najlepszej gry?", "sql": "SELECT klub, liga, sezon, pkt, miejsce, ROUND(xpts, 1) AS punkty_z_gry\nFROM druzyny\nWHERE miejsce >= 18 AND xpts IS NOT NULL\nORDER BY xpts DESC\nLIMIT 8;",
                    "odczyt": "Drużyny z góry listy miały wystarczającą jakość sytuacji, żeby się utrzymać. Tabela tego nie nagrodziła."}


MECZE = "SELECT *, CASE WHEN gole_dom > gole_gosc THEN szansa_dom ELSE szansa_gosc END AS szansa FROM mecze WHERE gole_dom <> gole_gosc AND szansa_dom IS NOT NULL AND xg_dom IS NOT NULL"


def _mecz(b, rodzaj, m, inni, tytul, lead, pytanie, warunek, sila):
    zw, pok = (m["dom"], m["gosc"]) if m["gole_dom"] > m["gole_gosc"] else (m["gosc"], m["dom"])
    n = lambda x: f"{x['dom']} – {x['gosc']} ({x['data'][:4]})"
    return sila, {"id": f"{m['data']}-{m['dom']}", "tytul": tytul, "lead": lead, "druzyny": [m["dom"], m["gosc"]] if rodzaj == "kalendarz" else list(dict.fromkeys(x[k] for x in [m, *inni] for k in ("dom", "gosc")))[:4],
                  "zagadka": _zagadka(pytanie, n(m), [n(x) for x in inni], n(m)),
                  "bloki": [fakt(f"{data_pl(m['data'])}, {m['liga']}: {_para(m)}. xG: {l(m['xg_dom'])} do {l(m['xg_gosc'])}."), fakt(f"Przy takich strzałach {zw} wygrywa średnio {odmiana(max(1, round(1000 * m['szansa'])), 'raz', 'razy', 'razy')} na tysiąc prób."),
                            wykres("slupki", "Mecze, które wymknęły się logice", "xG zwycięzcy i pokonanego.", {"serie": ["Zwycięzca", "Pokonany"], "grupy": [
                                {"n": f"{klub(x['dom'])['skrot']}–{klub(x['gosc'])['skrot']} {x['gole_dom']}:{x['gole_gosc']}", "w": [round(x["xg_dom"], 2), round(x["xg_gosc"], 2)] if x["gole_dom"] > x["gole_gosc"] else [round(x["xg_gosc"], 2), round(x["xg_dom"], 2)]} for x in [m, *inni][:5]]}),
                            hipoteza(f"{pok}: takie mecze przegrywa się przez nieskuteczność, świetnego bramkarza albo jeden błąd z tyłu. Same liczby mogą wskazać mecz do obejrzenia, ale nie odpowiedzą, co przeważyło.")],
                  "pytanie": "Które wyniki były najmniej prawdopodobne?",
                  "sql": "SELECT data, dom, gole_dom || ':' || gole_gosc AS wynik, gosc,\n       ROUND(xg_dom, 2) AS xg_dom, ROUND(xg_gosc, 2) AS xg_gosc,\n       ROUND(100 * CASE WHEN gole_dom > gole_gosc THEN szansa_dom ELSE szansa_gosc END, 1) AS szansa_zwyciezcy\n"
                         f"FROM mecze\nWHERE gole_dom <> gole_gosc AND szansa_dom IS NOT NULL{warunek}\nORDER BY szansa_zwyciezcy\nLIMIT 8;", "odczyt": "Ostatnia kolumna to procent szans zwycięzcy, policzony z jakości wszystkich strzałów w meczu."}


def niemozliwy(b):
    t = _w(b, MECZE + " ORDER BY szansa LIMIT 14")
    for i, m in enumerate(t[:10]):
        yield _mecz(b, "niemozliwy", m, t[i + 1:], "Zwycięstwo, które nie miało prawa się zdarzyć", f"{m['liga']}, sezon {sez(m['sezon'])}. Zwycięzca miał mniej niż {max(1, int(100 * m['szansa']) + 1)}% szans przy takich strzałach.", "Który z tych wyników był najmniej prawdopodobny?", "", 1 - m["szansa"])


def kalendarz(b):
    dni = [(dzis() + dt.timedelta(days=i)).strftime("%m-%d") for i in range(-3, 4)]
    war = "substr(data, 6) IN (" + ", ".join(f"'{d}'" for d in dni) + ")"
    t = _w(b, MECZE + f" AND {war} ORDER BY szansa LIMIT 8")
    for i, m in enumerate(t[:3]):
        if m["szansa"] <= 0.2 and len(t) - i >= 4:
            ile = dzis().year - int(m["data"][:4])
            yield _mecz(b, "kalendarz", m, t[i + 1:], f"Z kartki w kalendarzu: {m['dom']} – {m['gosc']}", f"{data_pl(m['data'])}, czyli {odmiana(ile, 'rok', 'lata', 'lat')} temu o tej porze. Wynik rozminął się z grą." if ile > 0 else f"{data_pl(m['data'])}. Wynik rozminął się z grą.",
                        "Który z meczów rozegranych o tej porze roku skończył się najbardziej zaskakująco?", "\n  AND " + war, 1 - m["szansa"])


def pogrom(b):
    t = _w(b, "SELECT *, ABS(gole_dom - gole_gosc) AS r FROM mecze WHERE xg_dom IS NOT NULL ORDER BY r DESC, gole_dom + gole_gosc DESC, data LIMIT 12")
    for i, m in enumerate(t[:6]):
        inni = t[i + 1:]
        zw = m["dom"] if m["gole_dom"] > m["gole_gosc"] else m["gosc"]
        xz, xp = (m["xg_dom"], m["xg_gosc"]) if zw == m["dom"] else (m["xg_gosc"], m["xg_dom"])
        g = max(m["gole_dom"], m["gole_gosc"])
        n = lambda x: f"{x['dom']} – {x['gosc']} ({x['data'][:4]})"
        yield m["r"], {"id": f"{m['data']}-{m['dom']}", "tytul": f"Pogrom {m['gole_dom']}:{m['gole_gosc']}. Ile z tych goli naprawdę wynikało z gry?", "lead": f"{m['liga']}, sezon {sez(m['sezon'])}. Jeden z najwyższych wyników ostatnich dziewięciu lat pod lupą.",
                       "druzyny": list(dict.fromkeys(x[k] for x in [m, *inni] for k in ("dom", "gosc")))[:4],
                       "zagadka": _zagadka(f"Który mecz skończył się wynikiem {m['gole_dom']}:{m['gole_gosc']} w sezonie {sez(m['sezon'])}?", n(m), [n(x) for x in inni if (x["gole_dom"], x["gole_gosc"], x["sezon"]) != (m["gole_dom"], m["gole_gosc"], m["sezon"])], n(m)),
                       "bloki": [fakt(f"{data_pl(m['data'])}: {_para(m)}."), fakt(f"{zw}: {odmiana(g, 'gol', 'gole', 'goli')} z sytuacji wartych {l(xz)} xG. Rywal miał {l(xp)} xG."),
                                 wykres("slupki", "Najwyższe wygrane", "Gole zwycięzcy i jakość jego sytuacji.", {"serie": ["Gole", "xG"], "grupy": [{"n": f"{klub(x['dom'])['skrot']}–{klub(x['gosc'])['skrot']} {x['gole_dom']}:{x['gole_gosc']}", "w": [max(x["gole_dom"], x["gole_gosc"]), round(x["xg_dom"] if x["gole_dom"] > x["gole_gosc"] else x["xg_gosc"], 2)]} for x in [m, *inni][:5]]}),
                                 hipoteza("Przy wysokim prowadzeniu przegrywający może się rozsypać, a każda kolejna akcja staje się łatwiejsza. Dlatego pogrom zwykle zawyża różnicę klas między drużynami.")],
                       "pytanie": "Które wygrane były najwyższe?", "sql": "SELECT data, dom, gole_dom || ':' || gole_gosc AS wynik, gosc, ROUND(xg_dom, 2) AS xg_dom, ROUND(xg_gosc, 2) AS xg_gosc\nFROM mecze\nORDER BY ABS(gole_dom - gole_gosc) DESC, gole_dom + gole_gosc DESC\nLIMIT 8;",
                       "odczyt": "Prawie zawsze gole wyraźnie przekraczają xG. Do pogromu potrzeba dobrej gry i wyjątkowej skuteczności jednocześnie."}


def gole(b):
    for liga in [r["liga"] for r in _w(b, "SELECT DISTINCT liga FROM mecze ORDER BY liga")]:
        t = _trend(b, liga, "AVG(gole_dom + gole_gosc) AS gole, SUM(gole_dom + gole_gosc) AS suma, COUNT(*) AS mecze")
        if len(t) < 6:
            continue
        g, d = max(t, key=lambda x: x["gole"]), min(t, key=lambda x: x["gole"])
        yield g["gole"] - d["gole"], {"id": liga, "tytul": f"{liga}: w którym sezonie padało najwięcej goli?", "lead": "Dziewięć sezonów, ta sama liga, a liczba goli potrafi się mocno zmienić.", "druzyny": [], "napis": liga,
                                      "zagadka": _zagadka("Który sezon był najbardziej bramkowy?", sez(g["sezon"]), [sez(x["sezon"]) for x in sorted(t, key=lambda x: -x["gole"])[1:]], liga),
                                      "bloki": [fakt(f"Najwięcej goli: sezon {sez(g['sezon'])}, średnio {l(g['gole'])} na mecz i {g['suma']} w całych rozgrywkach."), fakt(f"Najmniej: sezon {sez(d['sezon'])}, średnio {l(d['gole'])} na mecz."),
                                                wykres("trend", "Gole na mecz", "Średnia ze wszystkich meczów sezonu.", {"etykiety": [sez(x["sezon"]) for x in t], "serie": [{"n": liga, "w": [round(x["gole"], 2) for x in t]}], "miejsca": 2}),
                                                hipoteza("Zmiana może wynikać z taktyki, przepisów o doliczonym czasie albo z tego, jacy napastnicy grali w lidze. Sama średnia nie wskazuje przyczyny.")],
                                      "pytanie": "Jak zmieniała się liczba goli?", "sql": f"SELECT sezon, COUNT(*) AS mecze, SUM(gole_dom + gole_gosc) AS gole, ROUND(AVG(gole_dom + gole_gosc), 2) AS na_mecz\nFROM mecze\nWHERE liga = '{liga}'\nGROUP BY sezon\nORDER BY sezon;",
                                      "odczyt": "Różnica 0,3 gola na mecz wygląda na małą, ale w całym sezonie to ponad 100 goli."}


RODZAJE = {"mistrz": mistrz, "trybuny": trybuny, "pech": pech, "strzelec": strzelec, "kalendarz": kalendarz, "spadek": spadek, "asysty": asysty, "niemozliwy": niemozliwy, "gole": gole, "pudla": pudla, "pogrom": pogrom}


def tematy(b, stare):
    """Tematy w kolejności: najpierw rodzaj, którego najdawniej nie było, w nim najmocniejszy nieużyty przypadek."""
    uzyte, ostatnio = {p["klucz"] for p in stare}, defaultdict(str)
    for p in stare:
        if p["typ"] == "historia":
            r = p["klucz"].split(":")[1]
            ostatnio[r] = max(ostatnio[r], p["data"])
    for r in sorted(KOLEJNOSC, key=lambda r: (ostatnio[r], KOLEJNOSC.index(r))):
        for _, t in sorted(RODZAJE[r](b), key=lambda x: -x[0]):
            t["klucz"] = f"historia:{r}:{slug(t['id'])}"
            if t["klucz"] not in uzyte:
                yield t
                break


def post(t, b):
    pulapki = ["To inny model xG niż w analizach z tego sezonu, więc tych liczb nie wolno łączyć na jednym wykresie.", "Tabelę liczymy z wyników na boisku. Kary punktowe nałożone przez ligę nie są odjęte."]
    lb = lab._sekcja(b, [{"n": "Archiwum w pamięci", "w": f"{b.execute('SELECT COUNT(*) FROM mecze').fetchone()[0]} meczów", "po": "Program wczytuje dziewięć sezonów do trzech tabel, żeby zadać im jedno pytanie SQL."}], t["pytanie"], t["sql"], lambda w: t["odczyt"], pulapki)
    return {"id": f"{dzis().isoformat()}-{slug(t['klucz'].split(':', 1)[1].replace(':', ' '))}", "typ": "historia", "data": dzis().isoformat(), "tytul": t["tytul"], "lead": t["lead"], "tagi": ["ciekawostka"], "druzyny": t["druzyny"], "klucz": t["klucz"], "napis": t.get("napis"),
            "bloki": [t["zagadka"], naglowek("Odpowiedź"), *t["bloki"]], "trener": {"wnioski": [], "pewnosc": "", "etykiety": None, "cwiczenie": "wykonczenie"}, "inzynier": lb, "zrodla": [ZRODLO_ARCH]}


def rozegrane(mecze, dni):
    """Ile meczów czterech rozgrywek skończyło się w ostatnich dniach."""
    od = dzis() - dt.timedelta(days=dni)
    return sum(m["status"] == "finished" and od <= data_meczu(m["event_date"]) <= dzis() for m in mecze)
