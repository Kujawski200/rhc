"""Baza SQLite (dane/rhc.sqlite). Zostaje na komputerze i służy do zadań SQL.

Licencja BSD nie pozwala publikować surowych danych, dlatego baza nie trafia
do repozytorium. Publiczne są tylko gotowe posty z folderu posty/.
"""
import json
import sqlite3

from .wspolne import DANE

SCHEMAT = """
CREATE TABLE IF NOT EXISTS leagues (key TEXT PRIMARY KEY, name TEXT, bsd_id INTEGER);
CREATE TABLE IF NOT EXISTS teams (team_id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE IF NOT EXISTS players (player_id INTEGER PRIMARY KEY, name TEXT, position TEXT);
CREATE TABLE IF NOT EXISTS matches (match_id INTEGER PRIMARY KEY, league TEXT REFERENCES leagues(key), date TEXT, round TEXT,
  home_id INTEGER REFERENCES teams(team_id), away_id INTEGER REFERENCES teams(team_id), home_goals INTEGER, away_goals INTEGER,
  home_xg REAL, away_xg REAL);
CREATE TABLE IF NOT EXISTS shots (match_id INTEGER REFERENCES matches(match_id), nr INTEGER, team_id INTEGER, player_id INTEGER,
  minute INTEGER, x REAL, y REAL, xg REAL, goal INTEGER, own_goal INTEGER, penalty INTEGER, situation TEXT, PRIMARY KEY (match_id, nr));
CREATE TABLE IF NOT EXISTS events (match_id INTEGER REFERENCES matches(match_id), nr INTEGER, type TEXT, team_id INTEGER,
  minute INTEGER, player TEXT, detail TEXT, PRIMARY KEY (match_id, nr));
CREATE TABLE IF NOT EXISTS appearances (match_id INTEGER REFERENCES matches(match_id), team_id INTEGER, player_id INTEGER,
  starter INTEGER, minutes INTEGER, PRIMARY KEY (match_id, player_id));
CREATE TABLE IF NOT EXISTS anomalies (match_id INTEGER PRIMARY KEY, score REAL, components TEXT);
CREATE TABLE IF NOT EXISTS posts (post_id TEXT PRIMARY KEY, type TEXT, date TEXT, title TEXT, tags TEXT);
DROP TABLE IF EXISTS coaching_lessons;
CREATE TABLE IF NOT EXISTS coaching (post_id TEXT, nr INTEGER, cause TEXT, evidence TEXT, advice_for TEXT, advice_against TEXT, training TEXT, metric TEXT, drill TEXT, PRIMARY KEY (post_id, nr));
DROP TABLE IF EXISTS engineer_lessons;
CREATE TABLE IF NOT EXISTS engineering (post_id TEXT PRIMARY KEY, question TEXT, sql TEXT, answer TEXT, pitfalls TEXT);
CREATE TABLE IF NOT EXISTS source_ids (source TEXT, kind TEXT, source_id TEXT, name TEXT, PRIMARY KEY (source, kind, source_id));
"""


def otworz():
    DANE.mkdir(parents=True, exist_ok=True)
    b = sqlite3.connect(DANE / "rhc.sqlite")
    b.executescript(SCHEMAT)
    return b


def zapisz_mecze(b, liga, mecze):
    from .zawodnik import na_boisku
    b.execute("INSERT OR REPLACE INTO leagues VALUES (?,?,?)", (liga["klucz"], liga["nazwa"], liga["bsd_id"]))
    for m in mecze:
        strona = {True: m.dom_id, False: m.gosc_id}
        for i, n in ((m.dom_id, m.dom), (m.gosc_id, m.gosc)):
            b.execute("INSERT OR REPLACE INTO teams VALUES (?,?)", (i, n))
            b.execute("INSERT OR REPLACE INTO source_ids VALUES ('bsd','team',?,?)", (str(i), n))
        b.execute("INSERT OR REPLACE INTO matches VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (m.id, m.liga, m.data[:10], m.kolejka, m.dom_id, m.gosc_id, m.gole_dom, m.gole_gosc, round(m.xg(True), 3), round(m.xg(False), 3)))
        for t in ("shots", "events", "appearances"):
            b.execute(f"DELETE FROM {t} WHERE match_id=?", (m.id,))
        b.executemany("INSERT INTO shots VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                      [(m.id, i, strona[s.dom], s.zawodnik, s.minuta, s.x, s.y, s.xg, s.gol, s.samobojczy, s.karny, s.sytuacja)
                       for i, s in enumerate(m.strzaly)])
        z = ([("goal", g["dom"], g["minuta"], g["zawodnik"], g["stan"]) for g in m.gole]
             + [("red_card" if k["czerwona"] else "yellow_card", k["dom"], k["minuta"], k["zawodnik"], "") for k in m.kartki])
        b.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?)",
                      [(m.id, i, t, strona[d], mi, str(p), s) for i, (t, d, mi, p, s) in enumerate(sorted(z, key=lambda e: e[2]))])
        for s, dom in (("home", True), ("away", False)):
            for grupa, od_poczatku in (("xi", 1), ("lawka", 0)):
                for p in m.sklady[s][grupa]:
                    czas = na_boisku(m, p["id"], dom)
                    b.execute("INSERT OR REPLACE INTO players VALUES (?,?,?)", (p["id"], p["nazwisko"], p["poz"]))
                    if czas:
                        b.execute("INSERT OR REPLACE INTO appearances VALUES (?,?,?,?,?)",
                                  (m.id, strona[dom], p["id"], od_poczatku, czas[1] - czas[0]))
    b.commit()


def zapisz_anomalie(b, lista):
    b.executemany("INSERT OR REPLACE INTO anomalies VALUES (?,?,?)",
                  [(a["mecz_id"], a["wynik"], json.dumps(a["skladniki"], ensure_ascii=False)) for a in lista])
    b.commit()


def zapisz_post(b, p):
    b.execute("INSERT OR REPLACE INTO posts VALUES (?,?,?,?,?)", (p["id"], p["typ"], p["data"], p["tytul"], ", ".join(p["tagi"])))
    b.execute("DELETE FROM coaching WHERE post_id=?", (p["id"],))
    b.executemany("INSERT INTO coaching VALUES (?,?,?,?,?,?,?,?,?)",
                  [(p["id"], n, c["tytul"], c["fakt"], c["zysk"], c["strata"], c["trening"], c["miernik"], c["cwiczenie"]) for n, c in enumerate(p["trener"]["wnioski"], 1)])
    i = p["inzynier"]
    b.execute("INSERT OR REPLACE INTO engineering VALUES (?,?,?,?,?)", (p["id"], i["pytanie"], i["sql"], i["odczyt"], json.dumps(i["pulapki"], ensure_ascii=False)))
    b.commit()
