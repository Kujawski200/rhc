"""Zakładka Barca vs Real: siła, prognoza sezonu, kluczowi piłkarze, pojedynki, ostatnie mecze i El Clásico."""
from collections import defaultdict

from . import archiwum, przebieg, symulacja
from .jedenastka import ocena
from .kluby import klub
from .wspolne import POSTY, data_meczu, dzis, l, log, lz, odmiana, uprosc, zapisz_json

PLIK = POSTY / "barca-real.json"
DRUZYNY = ("Barcelona", "Real Madryt")
SUMOWANE = ("minutes_played", "goals", "goal_assist", "expected_goals", "expected_assists", "key_pass", "total_shots", "won_contest", "duel_won", "duel_lost", "total_tackle", "interception",
            "ball_recovery", "progressive_ball_carries_count", "accurate_opposition_half_passes", "saves", "goals_prevented", "total_pass", "accurate_pass", "big_chance_created")


def zsumuj(mecze, statystyki, tid):
    """Sezonowe sumy każdego zawodnika drużyny."""
    z = {}
    for m in sorted(mecze, key=lambda m: m.data):
        s = m.sklady["home" if m.czy_dom(tid) else "away"]
        sklad = {p["id"]: p for p in s["xi"] + s["lawka"]}
        for r in statystyki.get(m.id) or []:
            if r.get("team_id") != tid or r["player_id"] not in sklad or not r.get("minutes_played"):
                continue
            p = sklad[r["player_id"]]
            x = z.setdefault(r["player_id"], {"id": r["player_id"], "mecze": 0, "oceny": [], "pozycje": defaultdict(int), **{k: 0 for k in SUMOWANE}})
            x["n"], x["nr"] = p["nazwisko"], p["nr"] or x.get("nr")
            x["pozycje"][p["poz"]] += r["minutes_played"]
            x["mecze"] += 1
            if ocena(r):
                x["oceny"].append((ocena(r), r["minutes_played"]))
            for k in SUMOWANE:
                x[k] += r.get(k) or 0
    for x in z.values():
        x["poz"] = max(x["pozycje"], key=x["pozycje"].get)
        w = sum(b for _, b in x["oceny"])
        x["ocena"] = round(sum(a * b for a, b in x["oceny"]) / w, 2) if w else 0
        del x["pozycje"], x["oceny"]
    return list(z.values())


def na90(x, k):
    return 90 * x[k] / x["minutes_played"] if x["minutes_played"] else 0


def kluczowi(zaw, n_meczow, ile=4):
    """Ważni dla drużyny: dużo minut i wysoka ocena, z premią za udział w golach."""
    grali = [x for x in zaw if x["minutes_played"] >= 0.4 * 90 * n_meczow]
    grali.sort(key=lambda x: -(x["ocena"] + 0.6 * (na90(x, "goals") + na90(x, "goal_assist")) + 0.3 * x["minutes_played"] / (90 * n_meczow)))
    w = []
    for x in grali[:ile]:
        f = []
        if x["goals"] + x["goal_assist"]:
            f.append(f"{odmiana(x['goals'], 'gol', 'gole', 'goli')} i {odmiana(x['goal_assist'], 'asysta', 'asysty', 'asyst')}")
        if x["poz"] == "G":
            f.append(f"bilans w bramce {lz(x['goals_prevented'], 1)} gola")
        elif x["poz"] == "D":
            f.append(f"{l(na90(x, 'total_tackle') + na90(x, 'interception'), 1)} odbioru i przechwytu na 90 minut")
        else:
            f.append(f"{l(na90(x, 'expected_goals') + na90(x, 'expected_assists'))} xG i xA na 90 minut")
        f.append(f"średnia ocena {l(x['ocena'])}")
        w.append({"n": x["n"], "nr": x["nr"], "poz": x["poz"], "min": x["minutes_played"], "fakty": f, "id": x["id"]})
    return w


WYMIARY = {"F": [("Gole", "goals", 2), ("xG", "expected_goals", 2), ("Asysty", "goal_assist", 2), ("xA", "expected_assists", 2), ("Kluczowe podania", "key_pass", 1), ("Udane dryblingi", "won_contest", 1), ("Wejścia z piłką do przodu", "progressive_ball_carries_count", 1)],
           "M": [("xA", "expected_assists", 2), ("Kluczowe podania", "key_pass", 1), ("Podania na połowie rywala", "accurate_opposition_half_passes", 0), ("Wejścia z piłką do przodu", "progressive_ball_carries_count", 1), ("Odzyskane piłki", "ball_recovery", 1), ("Wygrane pojedynki", "duel_won", 1)],
           "D": [("Odbiory", "total_tackle", 1), ("Przechwyty", "interception", 1), ("Odzyskane piłki", "ball_recovery", 1), ("Wygrane pojedynki", "duel_won", 1), ("Podania na połowie rywala", "accurate_opposition_half_passes", 0), ("Wejścia z piłką do przodu", "progressive_ball_carries_count", 1)],
           "G": [("Obrony", "saves", 1), ("Gole uratowane", "goals_prevented", 2), ("Celne podania", "accurate_pass", 0)]}
NAZWY_ROL = {"F": "Atak", "M": "Środek pola", "D": "Obrona", "G": "Bramka"}


def pojedynki(a, b, ust):
    """Najpierw pary z ustawień, potem najczęściej grający o najwyższej ocenie na każdej pozycji."""
    def znajdz(zaw, n):
        cel = uprosc(n).split()
        return next((x for x in zaw if set(cel) <= set(uprosc(x["n"]).split())), None) or next((x for x in zaw if uprosc(x["n"]).split()[-1:] == cel[-1:]), None)
    pary, uzyci = [], set()
    for x, y in ust.get("pojedynki", []):
        p, q = znajdz(a, x), znajdz(b, y)
        if p and q and min(p["minutes_played"], q["minutes_played"]) >= 270:
            pary.append((p["poz"] if p["poz"] == q["poz"] else "F", p, q))
            uzyci |= {p["id"], q["id"]}
    for rola in "FMDG":
        g = [max((x for x in z if x["poz"] == rola and x["id"] not in uzyci and x["minutes_played"] >= 450), key=lambda x: x["ocena"] + x["minutes_played"] / 3000, default=None) for z in (a, b)]
        if all(g) and sum(r == rola for r, _, _ in pary) < 1 + (rola == "F" and len(pary) == 1):
            pary.append((rola, *g))
    w = []
    for rola, p, q in pary[:5]:
        wiersze = [{"n": n, "a": round(na90(p, k), 2), "b": round(na90(q, k), 2), "m": m} for n, k, m in WYMIARY[rola]]
        lep = sum(x["a"] > x["b"] for x in wiersze), sum(x["b"] > x["a"] for x in wiersze)
        w.append({"rola": NAZWY_ROL[rola], "a": {"n": p["n"], "nr": p["nr"], "min": p["minutes_played"]}, "b": {"n": q["n"], "nr": q["nr"], "min": q["minutes_played"]}, "wiersze": wiersze, "wynik": lep})
    return w


def clasico(liga, lista, ligi):
    """Wszystkie ligowe El Clásico z archiwum i z bieżącego sezonu oraz najbliższy termin."""
    h = []
    for s in archiwum.dostepne(liga, list(range(archiwum.PIERWSZY, archiwum.OSTATNI + 1))):
        for m in archiwum.mecze(liga, s):
            if {m["dom"], m["gosc"]} == set(DRUZYNY):
                h.append({"data": m["data"], "dom": m["dom"], "gosc": m["gosc"], "gd": m["gd"], "gg": m["gg"], "xgd": m["xgd"], "xgg": m["xgg"], "zrodlo": "archiwum"})
    nast = None
    for k in lista:
        for m in lista[k]:
            if {klub(m["home_team"])["nazwa"], klub(m["away_team"])["nazwa"]} == set(DRUZYNY):
                d, g = klub(m["home_team"])["nazwa"], klub(m["away_team"])["nazwa"]
                if m["status"] == "finished" and m.get("home_score") is not None:
                    h.append({"data": m["event_date"][:10], "dom": d, "gosc": g, "gd": m["home_score"], "gg": m["away_score"], "xgd": None, "xgg": None, "zrodlo": "teraz", "id": m["id"], "liga": ligi[k]["nazwa"]})
                elif m["status"] not in ("cancelled", "unresolved") and data_meczu(m["event_date"]) >= dzis() and (not nast or m["event_date"] < nast["data_pelna"]):
                    nast = {"data": m["event_date"][:10], "data_pelna": m["event_date"], "dom": d, "gosc": g, "ids": (m["home_team_id"], m["away_team_id"]), "liga": ligi[k]["nazwa"]}
    h.sort(key=lambda m: m["data"])
    b = {"mecze": len(h), "wygrane": [0, 0], "remisy": 0, "gole": [0, 0]}
    for m in h:
        g = (m["gd"], m["gg"]) if m["dom"] == DRUZYNY[0] else (m["gg"], m["gd"])
        b["gole"][0] += g[0]
        b["gole"][1] += g[1]
        if g[0] == g[1]:
            b["remisy"] += 1
        else:
            b["wygrane"][0 if g[0] > g[1] else 1] += 1
    return {"mecze": h, "bilans": b, "nastepny": nast}


def wielkie(red, n, tid, mecze_ligowe, pow_liga):
    """Mecze z czołówką: rywale z pierwszej szóstki La Liga i z pierwszej dwunastki Power w Lidze Mistrzów.

    Power wielkich meczów używa tej samej skali co zwykły Power. xG każdego meczu poprawiamy o siłę rywala:
    1,5 xG przeciw najlepszej obronie znaczy więcej niż przeciw najsłabszej.
    """
    tab = red.tabele["LL"]
    czolo = {t["team_id"] for t in tab if t["position"] <= 6 and t["team_id"] != tid}
    wybrane = [(m, "LL") for m in mecze_ligowe if (m.gosc_id if m.czy_dom(tid) else m.dom_id) in czolo]
    if "LM" in red.ligi:
        mocni = {p["id"] for p in symulacja.power(red.tabele["LM"])[:12]} - {tid}
        lm = [m for m in red.lista["LM"] if m["status"] == "finished" and m.get("home_score") is not None and tid in (m["home_team_id"], m["away_team_id"])
              and ({m["home_team_id"], m["away_team_id"]} & mocni) and not str(m.get("stage") or "").startswith(("qualification", "playoff-round"))]
        wybrane += [(m, "LM") for m in red.pelne("LM", lm, "wielkie mecze")]
    if len(wybrane) < 3:
        return None
    skala = symulacja.skale(tab)
    sily = {k: symulacja.sila_druzyn(red.tabele[k])[0] for k in {k for _, k in wybrane}}
    lista, za, pr, pkt = [], [], [], 0
    for m, k in sorted(wybrane, key=lambda x: x[0].data, reverse=True):
        d = m.czy_dom(tid)
        ryw = m.gosc_id if d else m.dom_id
        atak_r, obrona_r = sily[k].get(ryw, (1, 1))
        za.append(m.xg(d) / max(0.4, obrona_r))
        pr.append(m.xg(not d) / max(0.4, atak_r))
        pkt += m.punkty(d)
        lista.append({"data": m.data[:10], "rywal": m.nazwa(not d), "liga": red.ligi[k]["nazwa"], "u_siebie": d, "gole": [m.gole_strony(d), m.gole_strony(not d)], "xg": [round(m.xg(d), 2), round(m.xg(not d), 2)], "pkt": m.punkty(d)})
    ile = len(lista)
    atak, obrona = symulacja.na_skali(sum(za) / ile, *skala["za"]), symulacja.na_skali(sum(pr) / ile, *skala["przeciw"], True)
    wynik = 0.4 * atak + 0.4 * obrona + 0.2 * 100 * pkt / (3 * ile)
    zwykly = 0.4 * pow_liga["atak"] + 0.4 * pow_liga["obrona"] + 0.2 * pow_liga["punkty"]
    # kto rośnie: ocena w wielkich meczach minus ocena w pozostałych
    st = red.statystyki([m for m, _ in wybrane] + mecze_ligowe)
    ids, oc = {m.id for m, _ in wybrane}, defaultdict(lambda: {"w": [], "z": [], "gole": 0, "asysty": 0})
    for m in {m.id: m for m in [m for m, _ in wybrane] + mecze_ligowe}.values():
        s = m.sklady["home" if m.czy_dom(tid) else "away"]
        nazwy = {p["id"]: (p["nazwisko"], p["nr"]) for p in s["xi"] + s["lawka"]}
        for r in st.get(m.id) or []:
            if r["player_id"] in nazwy and (r.get("minutes_played") or 0) >= 30 and ocena(r):
                x = oc[r["player_id"]]
                x["n"], x["nr"] = nazwy[r["player_id"]]
                x["w" if m.id in ids else "z"].append(ocena(r))
                if m.id in ids:
                    x["gole"] += r.get("goals") or 0
                    x["asysty"] += r.get("goal_assist") or 0
    prog = max(3, round(ile * 0.4))
    kto = [{"n": x["n"], "nr": x["nr"], "w": round(sum(x["w"]) / len(x["w"]), 2), "z": round(sum(x["z"]) / len(x["z"]), 2), "mecze": len(x["w"]), "gole": x["gole"], "asysty": x["asysty"]}
           for x in oc.values() if len(x["w"]) >= prog and len(x["z"]) >= 3]
    kto.sort(key=lambda x: x["z"] - x["w"])
    return {"mecze": lista, "power": round(wynik), "zwykly": round(zwykly), "atak": round(atak), "obrona": round(obrona), "punkty": round(100 * pkt / (3 * ile)), "bilans": [sum(x["pkt"] == p for x in lista) for p in (3, 1, 0)],
            "gole": [sum(x["gole"][i] for x in lista) for i in (0, 1)], "xg": [round(sum(x["xg"][i] for x in lista) / ile, 2) for i in (0, 1)], "rosna": [x for x in kto[:3] if x["w"] >= x["z"] + 0.1],
            "slabna": [x for x in reversed(kto[-2:]) if x["w"] < x["z"] - 0.1]}


def zbuduj(red):
    """red: Redakcja z wczytanymi ligami. Zapisuje posty/barca-real.json."""
    k = "LL"
    if k not in red.ligi:
        return log.warning("  ! La Liga niedostępna, zakładka zostaje bez zmian")
    tab, liga = red.tabele[k], red.ligi[k]
    wiersz = [next((t for t in tab if klub(t["team_name"])["nazwa"] == n), None) for n in DRUZYNY]
    if not all(wiersz):
        return log.warning("  ! Barcelony albo Realu nie ma w tabeli")
    ids = [t["team_id"] for t in wiersz]
    pow_ = symulacja.power(tab)
    sym = symulacja.sezon(tab, red.lista[k])
    d = {"data": dzis().isoformat(), "druzyny": [], "power": [{"n": p["n"], "p": p["power"]} for p in pow_[:8]]}
    zawodnicy = []
    for t, tid, n in zip(wiersz, ids, DRUZYNY):
        mecze = red._mecze_druzyny(k, tid)
        st = red.statystyki(mecze)
        z = zsumuj(mecze, st, tid)
        zawodnicy.append(z)
        p, s = next(x for x in pow_ if x["id"] == tid), sym[tid]
        x = {"n": n, "miejsce": t["position"], "pkt": t["pts"], "mecze": t["played"], "bramki": [t["gf"], t["ga"]], "xg": [t.get("xgf"), t.get("xga")], "forma": t.get("form") or "",
             "power": p, "sezon": {"miejsca": [[m, round(q, 4)] for m, q in s["miejsca"].items() if q >= 0.005], "pkt": round(s["pkt"], 1), "zakres": s["zakres"], "zostalo": s["zostalo"]},
             "kluczowi": kluczowi(z, len(mecze))}
        serie = [(m.xg(m.czy_dom(tid)) - m.xg(not m.czy_dom(tid))) for m in sorted(mecze, key=lambda m: m.data)]
        x["trend"] = [round(sum(serie[i - 4:i + 1]) / 5, 2) for i in range(4, len(serie))]
        x["filary"] = przebieg.sezon(mecze, tid)[:3] if len(mecze) >= 5 else []
        x["wielkie"] = wielkie(red, n, tid, mecze, p)
        # Liga Mistrzów: miejsce po fazie ligowej
        if "LM" in red.ligi:
            tl = next((q for q in red.tabele["LM"] if q["team_id"] == tid or klub(q["team_name"])["nazwa"] == n), None)
            if tl:
                if "_lm" not in red.__dict__:
                    red._lm = symulacja.sezon(red.tabele["LM"], red.lista["LM"], etap="league-phase")
                q = red._lm[tl["team_id"]]
                x["lm"] = {"miejsce": tl["position"], "pkt": tl["pts"], "mecze": tl["played"], "zostalo": q["zostalo"], "top8": round(sum(v for m, v in q["miejsca"].items() if m <= 8), 3),
                           "top24": round(sum(v for m, v in q["miejsca"].items() if m <= 24), 3), "naj": max(q["miejsca"], key=q["miejsca"].get)}
        # ostatni mecz w dowolnych rozgrywkach
        wsz = [(kk, m) for kk in red.lista for m in red.lista[kk] if m["status"] == "finished" and tid in (m["home_team_id"], m["away_team_id"]) and m.get("home_score") is not None]
        if wsz:
            kk, m = max(wsz, key=lambda q: q[1]["event_date"])
            o = red.pelne(kk, [m], "ostatni mecz")
            if o:
                o = o[0]
                x["ostatni"] = {"dom": o.dom, "gosc": o.gosc, "gole": [o.gole_dom, o.gole_gosc], "xg": [round(o.xg(True), 2), round(o.xg(False), 2)], "data": o.data[:10], "liga": red.ligi[kk]["nazwa"],
                                "przyczyny": [{"tytul": c["tytul"], "fakt": c["fakt"]} for c in przebieg.przyczyny(o, red.statystyki([o]).get(o.id), None, 2)],
                                "opis_goli": [przebieg.opis_gola(g) for g in o.gole], "strony": [g["dom"] for g in o.gole]}
        d["druzyny"].append(x)
    d["pojedynki"] = pojedynki(*zawodnicy, red.ust.get("barca_real", {}))
    d["clasico"] = clasico(liga["archiwum"], red.lista, red.ligi)
    nast = d["clasico"]["nastepny"]
    if nast:
        w, r, p = symulacja.pojedynek(tab, *nast.pop("ids"))
        nast["szanse"] = [round(w, 3), round(r, 3), round(p, 3)]
        nast.pop("data_pelna")
    zapisz_json(PLIK, d)
    log.info(f"  Power: Barcelona {d['druzyny'][0]['power']['power']}, Real Madryt {d['druzyny'][1]['power']['power']}")
