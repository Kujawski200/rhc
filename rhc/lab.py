"""Laboratorium danych: program sam dodaje cechy do bazy, wykonuje zapytanie SQL i opisuje wynik."""

from . import anomalia, przebieg
from .wspolne import l, lz

SCHEMAT = "CREATE TABLE IF NOT EXISTS features (match_id INTEGER, team_id INTEGER, feature TEXT, value REAL, PRIMARY KEY (match_id, team_id, feature))"


def zapisz_cechy(b, mecze):
    """Cechy liczone z surowych danych. Trafiają do tabeli features w dane/rhc.sqlite."""
    b.execute(SCHEMAT)
    w = []
    for m in mecze:
        for dom in (True, False):
            x = przebieg.bilans(m, dom)
            d70, g70 = anomalia._stan(m, 70)
            p70 = 3 if (d70 > g70) == dom and d70 != g70 else 1 if d70 == g70 else 0
            c = {"xg": x["sytuacje"], "precyzja": x["precyzja"], "bramkarz_rywala": x["bramkarz"], "xpts": anomalia.xpts(m, dom), "pkt": m.punkty(dom),
                 "pkt_po_70": m.punkty(dom) - p70, "ppda": przebieg.ppda(m, dom), "kontakty_pole_karne": przebieg.liczba(m.stat(dom, "touches_in_penalty_area")),
                 "gole_ze_stalych": sum(g["dom"] == dom and g.get("sytuacja") in przebieg.STALE for g in m.gole)}
            w += [(m.id, m.dom_id if dom else m.gosc_id, k, round(v, 4)) for k, v in c.items() if v is not None]
    b.executemany("INSERT OR REPLACE INTO features VALUES (?,?,?,?)", w)
    b.commit()


def zapytanie(b, sql):
    k = b.execute(sql)
    return [c[0] for c in k.description], [[(l(x) if isinstance(x, float) else x) for x in r] for r in k.fetchall()[:10]]


def _sekcja(b, cechy, pytanie, sql, odczyt, pulapki):
    kol, wiersze = zapytanie(b, sql)
    return {"cechy": cechy, "pytanie": pytanie, "sql": sql, "kolumny": kol, "wiersze": wiersze, "odczyt": odczyt(wiersze), "pulapki": pulapki}


def _z_cechy(cecha, nazwa, dodatek, porzadek):
    return ("SELECT t.name AS druzyna, r.name AS rywal, " + f"f.value AS {nazwa}, {dodatek}\nFROM features f\nJOIN matches m USING (match_id)\nJOIN teams t ON t.team_id = f.team_id\n"
            "JOIN teams r ON r.team_id = CASE WHEN m.home_id = f.team_id THEN m.away_id ELSE m.home_id END\nJOIN features x ON x.match_id = f.match_id AND x.team_id = f.team_id AND x.feature = 'xg'\n"
            f"JOIN features p ON p.match_id = f.match_id AND p.team_id = f.team_id AND p.feature = 'pkt'\nWHERE f.feature = '{cecha}' AND f.match_id IN ({{idki}})\nORDER BY {porzadek}\nLIMIT 8;")


PYTANIA = {
    "stale": ("Kto w ostatnich kolejkach strzelał ze stałych fragmentów?", _z_cechy("gole_ze_stalych", "gole_ze_stalych", "ROUND(x.value, 2) AS xg_w_meczu, p.value AS punkty", "f.value DESC, x.value"),
              "Na górze są drużyny, którym stałe fragmenty dały najwięcej przy najmniejszym xG. Kolumna z punktami pokazuje, czy to wystarczyło."),
    "koncowka": ("Kto w ostatnich kolejkach zyskał najwięcej po 70. minucie?", _z_cechy("pkt_po_70", "punkty_po_70_minucie", "ROUND(x.value, 2) AS xg_w_meczu, p.value AS punkty", "f.value DESC, x.value"),
                 "Plus oznacza punkty zdobyte dopiero w końcówce. Ten sam mecz widziany od strony rywala to taki sam minus."),
    "pole": ("Kto w ostatnich kolejkach najgorzej zamieniał pole karne na sytuacje?", _z_cechy("kontakty_pole_karne", "kontakty_w_polu_karnym", "ROUND(x.value, 2) AS xg_w_meczu, ROUND(x.value / f.value, 3) AS xg_na_kontakt, p.value AS punkty", "CASE WHEN f.value >= 20 THEN x.value / f.value ELSE 9 END"),
             "To drużyny, które często były w polu karnym, ale mało z tego miały. Liczymy tylko mecze z co najmniej 20 kontaktami."),
    "bramkarz": ("Komu w ostatnich kolejkach bramkarz rywala zabrał najwięcej goli?", _z_cechy("bramkarz_rywala", "gole_minus_wartosc_strzalow", "ROUND(x.value, 2) AS xg_w_meczu, p.value AS punkty", "f.value"),
                 "Minus oznacza, że bramkarz rywala zatrzymał więcej, niż wynikało z jakości strzałów."),
}
WATKI = {"sfg": "stale", "powietrze": "stale", "koncowka": "koncowka", "zwrot": "koncowka", "kartka": "koncowka", "zmiany": "koncowka", "teren": "pole", "pressing": "pole", "budowanie": "pole", "dominacja": "pole", "bramkarz": "bramkarz"}


def dla_meczu(b, m, a, idki, pulapki, watek=""):
    x, y = przebieg.bilans(m, True), przebieg.bilans(m, False)
    cechy = [{"n": "Rzadkość wyniku", "w": f"{l(100 * a['ogon'], 0)}%", "po": "Jak często takie strzały dają wynik równie odległy od oczekiwań. Odsiewa mecze dziwne od zwykłych."},
             {"n": "Precyzja strzałów", "w": f"{m.dom} {lz(x['precyzja'])}, {m.gosc} {lz(y['precyzja'])}", "po": "Wartość strzału po oddaniu minus xG. Oddziela jakość pozycji od jakości uderzenia."},
             {"n": "Wpływ bramkarza rywala", "w": f"{m.dom} {lz(x['bramkarz'])}, {m.gosc} {lz(y['bramkarz'])}", "po": "Gole minus wartość strzałów celnych. Na minusie: bramkarz rywala ratował."},
             {"n": "Punkty po 70. minucie", "w": f"{m.dom} {lz(m.punkty(True) - _p70(m, True), 0)}, {m.gosc} {lz(m.punkty(False) - _p70(m, False), 0)}", "po": "Mierzy, kto zyskał w końcówce."}]
    sql = ("SELECT h.name || ' ' || home_goals || ':' || away_goals || ' ' || a.name AS mecz,\n       ROUND(an.score, 0) AS ocena,\n       ROUND(home_xg - away_xg, 2) AS roznica_xg,\n"
           "       ROUND(fh.value - fa.value, 2) AS roznica_precyzji,\n       ROUND(gh.value - ga.value, 2) AS roznica_bramkarzy\nFROM anomalies an\nJOIN matches m USING (match_id)\nJOIN teams h ON h.team_id = m.home_id\n"
           "JOIN teams a ON a.team_id = m.away_id\nJOIN features fh ON fh.match_id = m.match_id AND fh.team_id = m.home_id AND fh.feature = 'precyzja'\n"
           "JOIN features fa ON fa.match_id = m.match_id AND fa.team_id = m.away_id AND fa.feature = 'precyzja'\n"
           "JOIN features gh ON gh.match_id = m.match_id AND gh.team_id = m.home_id AND gh.feature = 'bramkarz_rywala'\n"
           "JOIN features ga ON ga.match_id = m.match_id AND ga.team_id = m.away_id AND ga.feature = 'bramkarz_rywala'\n"
           f"WHERE an.match_id IN ({', '.join(map(str, idki))})\nORDER BY an.score DESC\nLIMIT 6;")
    if watek in WATKI:
        pytanie, sql, odczyt = PYTANIA[WATKI[watek]]
        return _sekcja(b, cechy, pytanie, sql.format(idki=", ".join(map(str, idki))), lambda w: odczyt, pulapki)
    bez = b.execute(f"SELECT SUM((home_xg - away_xg) * (home_goals - away_goals) <= 0), COUNT(*) FROM matches WHERE match_id IN ({','.join(map(str, idki))})").fetchone()
    return _sekcja(b, cechy, "Czy dziwne wyniki biorą się z sytuacji, precyzji czy bramkarzy?", sql,
                   lambda w: f"W {bez[0]} z {bez[1]} ocenionych meczów drużyna z wyższym xG nie wygrała. Plus w kolumnie oznacza korzyść gospodarza: gdy różnica xG idzie w jedną stronę, a precyzja i bramkarze w drugą, wynik rozmija się z grą.", pulapki)


def _p70(m, dom):
    d, g = anomalia._stan(m, 70)
    return 1 if d == g else 3 if (d > g) == dom else 0


def dla_druzyny(b, tid, klucz, nazwa, suma, k, pulapki):
    pp = b.execute("SELECT AVG(f.value), (SELECT AVG(g.value) FROM features g JOIN features h ON h.match_id = g.match_id WHERE h.team_id = ? AND g.team_id <> h.team_id AND g.feature = 'ppda' AND h.feature = 'ppda') "
                   "FROM features f WHERE f.team_id = ? AND f.feature = 'ppda'", (tid, tid)).fetchone()
    ost = b.execute(f"SELECT AVG(x) FROM (SELECT CASE WHEN home_id = {tid} THEN home_xg - away_xg ELSE away_xg - home_xg END AS x FROM matches WHERE {tid} IN (home_id, away_id) AND league = '{klucz}' ORDER BY date DESC LIMIT 5)").fetchone()[0]
    cechy = [{"n": "Punkty oczekiwane", "w": f"{l(suma['xpts'], 1)} (na koncie {suma['pkt']})", "po": "Średnia punktów z symulacji strzałów każdego meczu. Pokazuje, ile w wyniku jest gry."},
             {"n": "Bilans xG w oknie 5 meczów", "w": f"teraz {lz(ost)}", "po": "Wygładza pojedyncze mecze i pokazuje kierunek formy."},
             {"n": "Przybliżone PPDA", "w": f"{l(pp[0], 1)}, rywale {l(pp[1], 1)}" if pp[0] and pp[1] else "brak danych", "po": "Podania rywala na jedną próbę odbioru. Zastępuje PPDA liczone tylko na połowie rywala."}]
    sql = (f"WITH m AS (\n  SELECT date, CASE WHEN home_id = {tid} THEN a.name ELSE h.name END AS rywal,\n         CASE WHEN home_id = {tid} THEN home_goals || ':' || away_goals ELSE away_goals || ':' || home_goals END AS wynik,\n"
           f"         CASE WHEN home_id = {tid} THEN home_xg - away_xg ELSE away_xg - home_xg END AS bilans\n  FROM matches\n  JOIN teams h ON h.team_id = home_id JOIN teams a ON a.team_id = away_id\n"
           f"  WHERE {tid} IN (home_id, away_id) AND league = '{klucz}'\n)\nSELECT date AS data, rywal, wynik, ROUND(bilans, 2) AS bilans_xg,\n       ROUND(AVG(bilans) OVER (ORDER BY date ROWS 4 PRECEDING), 2) AS srednia_5\nFROM m ORDER BY date DESC LIMIT 8;")
    r = b.execute(f"SELECT SUM(bilans > 0), COUNT(*) FROM (SELECT CASE WHEN home_id = {tid} THEN home_xg - away_xg ELSE away_xg - home_xg END AS bilans FROM matches WHERE {tid} IN (home_id, away_id) AND league = '{klucz}')").fetchone()
    return _sekcja(b, cechy, "Jak zmienia się forma w oknie pięciu meczów?", sql, lambda w: f"{nazwa} ma lepsze xG od rywala w {r[0]} z {r[1]} meczów. Kolumna srednia_5 to ta sama linia, którą widać na wykresie formy.", pulapki)


def dla_zawodnika(b, tid, n, pid, pulapki, teraz=None, hist=None):
    p = (hist or {}).get("przedzial") or (teraz or {}).get("przedzial")
    cechy = [{"n": "Minuty 11 na 11", "w": f"z nim {teraz['z']['minuty']}, bez niego {(teraz['bez'] or {}).get('minuty', 0)}" if teraz else "brak w tym sezonie", "po": "Osłabienie zmienia obraz gry, więc porównanie z nim i bez niego pomija minuty po czerwonej kartce."},
             {"n": "Udział w ataku", "w": f"{l(100 * teraz['udzial']['czesc'], 0)}%" if teraz and teraz.get("udzial") else "brak w tym sezonie", "po": "xG i xA zawodnika podzielone przez xG drużyny z jego minut."},
             {"n": "Przedział niepewności", "w": f"od {lz(p[0])} do {lz(p[1])} xG" if p else "za mała próbka", "po": "Zakres 90% dla różnicy z nim i bez niego. Losowanie całych meczów. Chroni przed wnioskiem z kilku spotkań."}]
    sql = (f"SELECT p.name AS zawodnik, SUM(a.minutes) AS minuty, SUM(a.starter) AS pierwszy_sklad,\n       COALESCE((SELECT SUM(goal) FROM shots s WHERE s.player_id = p.player_id AND own_goal = 0 AND s.team_id = {tid}), 0) AS gole,\n"
           f"       ROUND(COALESCE((SELECT SUM(xg) FROM shots s WHERE s.player_id = p.player_id AND s.team_id = {tid}), 0), 2) AS xg\nFROM appearances a JOIN players p USING (player_id)\nWHERE a.team_id = {tid}\nGROUP BY p.player_id ORDER BY minuty DESC LIMIT 8;")
    ile = b.execute("SELECT SUM(minutes) FROM appearances WHERE team_id=? AND player_id=?", (tid, pid)).fetchone()[0] if pid else None
    wiecej = b.execute("SELECT COUNT(*) FROM (SELECT SUM(minutes) s FROM appearances WHERE team_id=? GROUP BY player_id) WHERE s > ?", (tid, ile or 0)).fetchone()[0]
    return _sekcja(b, cechy, "Kto gra w tej drużynie najwięcej i co z tego ma?", sql,
                   lambda w: f"{n}: {ile} minut, {wiecej + 1}. miejsce w drużynie. Im więcej ktoś gra, tym mniejsza próbka meczów bez niego i tym szerszy przedział niepewności." if ile else f"{n} nie ma jeszcze minut w bieżącym sezonie w bazie.", pulapki)


