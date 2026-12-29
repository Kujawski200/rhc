"""Redakcja: wybiera tematy, uruchamia analizy i zapisuje posty. Tu jest główny przebieg programu."""
import datetime as dt
import os
from collections import Counter

from pydantic import ValidationError

from . import anomalia, archiwum, barca_real, baza, drugie_zrodlo, gemini, gracz_sezonu, historia, jedenastka, lab, posty, przebieg, przyklady, ranking_power, symulacja, z_meczu, zawodnik, zuzycie
from .bsd import BSD, BladBSD, BladKlucza
from .kluby import klub
from .mecz import uporzadkuj_wiele
from .rundy import runda
from .wspolne import DANE, POSTY, data_meczu, dzis, l, log, odmiana, uprosc, wczytaj_json, zapisz_json


def istniejace():
    """Posty w bieżącym formacie. Starsze program pisze od nowa."""
    w = [wczytaj_json(p) for p in POSTY.glob("20*.json")]
    return sorted((p for p in w if p and p.get("id") and p.get("wersja") == posty.WERSJA), key=lambda p: (p["data"], p["id"]), reverse=True)


def pora_na(typ, stare, przerwa):
    daty = [data_meczu(p["data"]) for p in stare if p["typ"] == typ]
    return not daty or (dzis() - max(daty)).days >= przerwa


def ostatnia_kolejka(mecze):
    """Najnowsza kolejka, w której skończyło się co najmniej 80% meczów, plus świeże mecze z ostatnich 4 dni."""
    grupy = {}
    for m in mecze:
        if m["status"] in ("cancelled", "postponed", "unresolved"):
            continue
        grupy.setdefault((m.get("stage"), m.get("round_number"), m.get("round_name")), []).append(m)
    pelne = []
    for g in grupy.values():
        kon = [m for m in g if m["status"] == "finished"]
        if kon and len(kon) >= 0.8 * len(g):
            pelne.append((sorted(m["event_date"] for m in kon)[len(kon) // 2], kon))
    wybrane = {m["id"]: m for m in (max(pelne, key=lambda x: x[0])[1] if pelne else [])}
    granica = (dzis() - dt.timedelta(days=4)).isoformat()
    wybrane |= {m["id"]: m for m in mecze if m["status"] == "finished" and m["event_date"][:10] >= granica}
    return [m for m in wybrane.values() if m.get("home_score") is not None and m.get("away_score") is not None]


class Redakcja:
    def __init__(self, ust):
        self.ust, self.api, self.b = ust, BSD(os.environ["BSD_API_KEY"]), baza.otworz()
        self.stare, self.nowe, self.kolejka, self.bledy = istniejace(), [], [], 0
        self.ligi, self.lista, self.tabele, self.diag, self.poznane = {}, {}, {}, {}, {}

    # --- dane --------------------------------------------------------------
    def wczytaj_ligi(self):
        log.info("\n[1/7] Rozgrywki i terminarze")
        for k, liga in self.api.znajdz_rozgrywki(self.ust["rozgrywki"]).items():
            try:
                mecze, tabela = self.api.mecze(liga), self.api.tabela(liga)
            except BladBSD as e:
                log.warning(f"  ! {liga['nazwa']}: {e}. Pomijam te rozgrywki.")
                continue
            self.ligi[k], self.lista[k], self.tabele[k] = liga, mecze, tabela
            log.info(f"  {liga['nazwa']}: {sum(m['status'] == 'finished' for m in mecze)} zakończonych meczów, {len(tabela)} drużyn w tabeli")
        if not self.ligi:
            raise BladBSD("Żadne rozgrywki nie są dostępne. Strona zostaje bez zmian.")

    def _diagnostyka(self, k, surowe):
        """Zapisuje, jakie wartości przysyła źródło (bez danych meczowych). Pomaga znaleźć zmianę formatu."""
        d = {"strzaly_sit": Counter(), "strzaly_typ": Counter(), "strzaly_gtype": Counter(), "zdarzenia": Counter(), "kartki": Counter(), "pola_strzalu": Counter(), "bez_mapy": 0}
        for s in filter(None, surowe):
            mapa = (s["stats"] or {}).get("shotmap") or []
            d["bez_mapy"] += not mapa
            for x in mapa:
                d["strzaly_sit"][str(x.get("sit"))] += 1
                d["strzaly_typ"][str(x.get("type"))] += 1
                d["strzaly_gtype"][str(x.get("gtype"))] += 1
                d["pola_strzalu"].update(x.keys())
            for z in (s["zdarzenia"] or {}).get("incidents") or []:
                d["zdarzenia"][str(z.get("type"))] += 1
                if z.get("type") == "card":
                    d["kartki"][str(z.get("card_type"))] += 1
        self.diag[k] = {"mecze": len(surowe), **d}
        zapisz_json(DANE / "diagnostyka.json", self.diag)

    def pelne(self, k, mecze, opis):
        liga = self.ligi[k]
        surowe = self.api.rownolegle(self.api.szczegoly, mecze, opis)
        self._diagnostyka(k, surowe)
        dobre = drugie_zrodlo.porownaj(uporzadkuj_wiele(surowe, k), liga)
        baza.zapisz_mecze(self.b, liga, dobre)
        lab.zapisz_cechy(self.b, dobre)
        self.poznane |= {m.id: m for m in dobre}
        return dobre

    def statystyki(self, mecze):
        """{id meczu: wiersze zawodników}"""
        surowe = {m["id"]: m for k in self.lista for m in self.lista[k]}
        w = self.api.rownolegle(lambda m: (m.id, self.api.zawodnicy_meczu(surowe[m.id])), mecze, "statystyki zawodników")
        return dict(x for x in w if x)

    # --- posty -------------------------------------------------------------
    def dodaj(self, post):
        if not post:
            return False
        try:
            post = {"redakcja": "program", **posty.Post(**post).model_dump(exclude_none=True)}
        except ValidationError as e:
            log.warning(f"  ! post „{post['tytul']}” nie przeszedł kontroli: {e.errors()[0]['msg']}")
            return False
        post = gemini.wygladz(post, self.ust["gemini"])
        for stary in POSTY.glob("20*.json"):          # ten sam temat w starym formacie
            d = wczytaj_json(stary, {}) or {}
            if d.get("klucz") == post["klucz"] and d.get("wersja") != posty.WERSJA:
                stary.unlink()
        zapisz_json(POSTY / f"{post['id']}.json", post)
        baza.zapisz_post(self.b, post)
        self.nowe.append(post)
        log.info(f"  + {post['tytul']}")
        return True

    def anomalie(self):
        log.info("\n[2/7] Dziwne mecze ostatniej kolejki")
        wagi, oceny, mecze = self.ust["anomalia"], [], {}
        for k in self.ligi:
            kand = ostatnia_kolejka(self.lista[k])
            dobre = self.pelne(k, kand, self.ligi[k]["nazwa"])
            if kand and len(dobre) < self.ust["kontrola"]["min_kompletnosc"] * len(kand):
                log.warning(f"  ! {self.ligi[k]['nazwa']}: tylko {len(dobre)} z {len(kand)} meczów ma pełne dane. Liga czeka na następne uruchomienie.")
                continue
            for m in dobre:
                mecze[m.id] = m
                oceny.append(anomalia.ocen(m, self.tabele[k], wagi))
        if not oceny:
            log.warning("  ! Brak meczów z pełnymi danymi")
            return
        oceny.sort(key=lambda a: -a["wynik"])
        baza.zapisz_anomalie(self.b, oceny)
        self.kolejka = list(mecze.values())
        temat, tlo = self.ust["tematy"], przebieg.tlo(self.kolejka)
        rundy = {m["id"]: runda(k, m) for k in self.lista for m in self.lista[k]}
        w_rundzie = lambda a: [x for x in oceny if rundy[x["mecz_id"]]["id"] == rundy[a["mecz_id"]]["id"]]
        dziwne = sorted((p for p in self.stare if p["typ"] == "anomalia"), key=lambda p: p["data"], reverse=True)

        def pisz(a, ostatnie):
            m = mecze[a["mecz_id"]]
            return posty.post_anomalia(m, a, w_rundzie(a), wagi, self.ligi[m.liga], self.statystyki([m]).get(m.id), tlo, self.b, rundy[m.id]["nazwa"], ostatnie, oceny)
        # posty w dawnym, jednakowym układzie dostają własną opowieść (ten sam adres i data)
        ocena = {f"mecz:{a['mecz_id']}": a for a in oceny}
        for p in [p for p in reversed(dziwne) if not p.get("watek") and p["klucz"] in ocena]:
            nowy = pisz(ocena[p["klucz"]], [q["watek"] for q in dziwne if q.get("watek")])
            if self.dodaj({**nowy, "id": p["id"], "data": p["data"]}):
                z_meczu.usun(p["klucz"])
                p.clear()
                p.update(self.nowe.pop())
        uzyte = {p["klucz"] for p in self.stare}
        opisane = {rundy[i]["id"] for p in dziwne if (i := int(p["klucz"].split(":")[1])) in rundy}
        if pora_na("anomalia", self.stare, temat["przerwa_anomalia_dni"]):
            ile = 0
            for a in self.wedlug_swiezosci(oceny, mecze):
                r, wyjatek = rundy[a["mecz_id"]]["id"], a["wynik"] >= temat.get("prog_wyjatkowy", 35)
                if f"mecz:{a['mecz_id']}" in uzyte or (r in opisane and not wyjatek):
                    continue                            # jedna kolejka to jeden post, chyba że mecz był wyjątkowo dziwny
                if ile and not (wyjatek and self.swiezy(a, mecze[a["mecz_id"]])):
                    continue
                if self.dodaj(pisz(a, [p["watek"] for p in [*reversed(self.nowe), *dziwne] if p.get("watek")])):
                    opisane.add(r)
                    ile += 1
                if ile >= temat.get("ile_dziwnych", 2):
                    break
        self.nowe_cwiczenia([mecze[a["mecz_id"]] for a in oceny])
        wpisy = {p["klucz"]: p["id"] for p in self.stare + self.nowe}

        def wiersz(a):
            m = mecze[a["mecz_id"]]
            return {"id": m.id, "liga": self.ligi[m.liga]["nazwa"], "runda_id": rundy[m.id]["id"], "runda": rundy[m.id]["nazwa"], "data": m.data[:10], "dom": m.dom, "gosc": m.gosc, "gole": [m.gole_dom, m.gole_gosc],
                    "xg": [round(m.xg(d), 2) for d in (True, False)], "wynik": a["wynik"], "post": wpisy.get(f"mecz:{m.id}"),
                    "powod": posty.SKLADNIKI[max(wagi, key=lambda k: wagi[k] * a["skladniki"][k])] if a["wynik"] >= 5 else "Zgodny z oczekiwaniami"}
        wiersze = [wiersz(a) for a in oceny]
        zapisz_json(POSTY / "ranking.json", {"data": dzis().isoformat(), "mecze": wiersze})
        # tabela od startu strony: dokładamy każdą nową kolejkę, stare zostają
        s = wczytaj_json(POSTY / "ranking-sezon.json", {}) or {"od": min([p["data"] for p in self.stare], default=dzis().isoformat()), "mecze": []}
        razem = {w["id"]: w for w in s["mecze"]} | {w["id"]: w for w in wiersze}
        zapisz_json(POSTY / "ranking-sezon.json", {"od": s["od"], "data": dzis().isoformat(), "mecze": sorted(razem.values(), key=lambda w: -w["wynik"])})

    def swiezy(self, a, m):
        t = self.ust["tematy"]
        return data_meczu(m.data) >= dzis() - dt.timedelta(days=t.get("swieze_dni", 4)) and a["wynik"] >= t.get("prog_swiezy", 15)

    def wedlug_swiezosci(self, oceny, mecze):
        """Świeże mecze mają pierwszeństwo, jeśli są wystarczająco dziwne. Starsze wchodzą dopiero po nich."""
        return sorted(oceny, key=lambda a: (not self.swiezy(a, mecze[a["mecz_id"]]), -a["wynik"]))

    def nowe_cwiczenia(self, kolejnosc):
        """Każdy post o dziwnym meczu dostaje jedno nowe ćwiczenie z prawdziwej akcji."""
        id_w_kolejce = {m.id: m for m in kolejnosc}
        for p in [*reversed(self.stare), *self.nowe]:               # najnowszy post kończy na górze listy
            if p["typ"] == "anomalia" and (m := id_w_kolejce.get(int(p["klucz"].split(":")[1]))):
                z_meczu.dopisz(p["klucz"], [m, *(x for x in kolejnosc if x is not m)], self.ligi)

    def _wiersz(self, nazwa):
        for k in self.ligi:
            if not self.ligi[k].get("puchar"):
                for t in self.tabele[k]:
                    if klub(t["team_name"])["nazwa"] == klub(nazwa)["nazwa"]:
                        return k, t
        return None, None

    def _mecze_druzyny(self, k, tid):
        lista = [m for m in self.lista[k] if m["status"] == "finished" and tid in (m["home_team_id"], m["away_team_id"]) and m.get("home_score") is not None]
        return self.pelne(k, lista, "mecze drużyny")

    def wybierz_druzyny(self):
        """Kolejka z ustawień, a potem drużyny, których wyniki najbardziej odbiegają od gry i od zeszłego sezonu."""
        uzyte = {p["klucz"] for p in self.stare}
        for n in self.ust["tematy"]["druzyny"]:
            n = klub(n)["nazwa"]
            if f"druzyna:{n}" not in uzyte and self._wiersz(n)[1]:
                yield n
        ostatnio = {d for p in self.stare if p["typ"] == "druzyna" and (dzis() - data_meczu(p["data"])).days < 60 for d in p["druzyny"]}
        kand = []
        for k, liga in self.ligi.items():
            if liga.get("puchar"):
                continue
            try:
                rok = {t["klub"]: t["miejsce"] for t in archiwum.tabela(liga["archiwum"], archiwum.OSTATNI)}
            except archiwum.BladArchiwum:
                rok = {}
            for t in self.tabele[k]:
                n = klub(t["team_name"])["nazwa"]
                if n in ostatnio or not t.get("played"):
                    continue
                gra = ((t.get("gd") or 0) - (t.get("xgd") or t.get("gd") or 0)) / t["played"]
                skok = (rok.get(n, 18) - t["position"]) / 20 if rok else 0
                kand.append((abs(gra) + 1.2 * abs(skok), n))
        yield from (n for _, n in sorted(kand, reverse=True))

    def druzyna(self):
        log.info("\n[3/7] Analiza drużyny")
        if not pora_na("druzyna", self.stare, self.ust["tematy"]["przerwa_druzyna_dni"]):
            log.info("  W tym tygodniu już jest.")
            return
        for proba, n in enumerate(self.wybierz_druzyny()):
            if proba >= 3:
                break
            k, t = self._wiersz(n)
            log.info(f"  Temat: {n}")
            mecze = self._mecze_druzyny(k, t["team_id"])
            if len(mecze) < 5:
                log.warning(f"  ! {n}: za mało meczów z pełnymi danymi ({len(mecze)}), sprawdzam następną drużynę")
                continue
            hist = []
            for s in archiwum.dostepne(self.ligi[k]["archiwum"], list(range(archiwum.PIERWSZY, archiwum.OSTATNI + 1))):
                w = next((x for x in archiwum.tabela(self.ligi[k]["archiwum"], s) if x["klub"] == n), None)
                if w:
                    hist.append({**w, "sezon": s})
            if self.dodaj(posty.post_druzyna(n, mecze, self.tabele[k], self.ligi[k], hist, symulacja.sezon(self.tabele[k], self.lista[k]).get(t["team_id"]), self.b)):
                return

    def wybierz_zawodnikow(self):
        uzyte = {uprosc(p["klucz"]) for p in self.stare}
        for wpis in self.ust["tematy"]["zawodnicy"]:
            n, _, d = (x.strip() for x in wpis.partition("|"))
            if uprosc(f"zawodnik:{n}") not in uzyte:
                yield n, klub(d)["nazwa"]
        for k, liga in self.ligi.items():
            if liga.get("puchar"):
                continue
            sezony = [archiwum.OSTATNI - 2, archiwum.OSTATNI - 1, archiwum.OSTATNI]
            try:
                kand = zawodnik.kandydaci(liga["archiwum"], sezony, {klub(t["team_name"])["nazwa"] for t in self.tabele[k]})
            except archiwum.BladArchiwum:
                continue
            for n, d in kand[:5]:
                if uprosc(f"zawodnik:{n}") not in uzyte:
                    yield n, d

    def gracz(self):
        log.info("\n[4/7] Wpływ zawodnika")
        if not pora_na("zawodnik", self.stare, self.ust["tematy"]["przerwa_zawodnik_dni"]):
            log.info("  W tym tygodniu już jest.")
            return
        for proba, (n, d) in enumerate(self.wybierz_zawodnikow()):
            if proba >= 4:
                break
            k, t = self._wiersz(d)
            if not t:
                continue
            log.info(f"  Temat: {n} ({d})")
            liga = self.ligi[k]
            sez = None
            osoba, teraz = {"nazwisko": n, "nr": None, "druzyna_id": t["team_id"]}, None
            mecze = self._mecze_druzyny(k, t["team_id"])
            pid = None
            for m in sorted(mecze, key=lambda m: m.data):
                s = m.sklady["home" if m.czy_dom(t["team_id"]) else "away"]
                for p in s["xi"] + s["lawka"]:
                    if self._ta_osoba(p["nazwisko"], n):
                        pid, osoba["nr"], osoba["id"] = p["id"], p["nr"] or osoba["nr"], p["id"]
            if pid:
                teraz = zawodnik.biezacy(mecze, pid, t["team_id"])
                if teraz:
                    st = self.statystyki(mecze)
                    teraz["udzial"] = self._udzial(mecze, st, pid, t["team_id"])
                    sez = next((x for x in barca_real.zsumuj(mecze, st, t["team_id"]) if x["id"] == pid), None)
            hist = perc = zmiana = None
            mh = []
            sezony = archiwum.dostepne(liga["archiwum"], list(range(archiwum.PIERWSZY, archiwum.OSTATNI + 1)))
            if sezony:
                try:
                    mh = zawodnik.historia(liga["archiwum"], n, d, sezony)
                    hist, zmiana = zawodnik.porownaj_historie(mh), zawodnik.przed_i_po(mh)
                    perc = zawodnik.percentyle(liga["archiwum"], n, sezony)
                except archiwum.BladArchiwum as e:
                    log.warning(f"  ! {e}")
            if not hist and not (teraz and teraz["bez"]):
                log.info("  Za mało danych, sprawdzam następnego kandydata.")
                continue
            if self.dodaj(posty.post_zawodnik(osoba, d, liga, teraz, hist, perc or [], mh if any(m["min"] for m in mh) else [], zmiana, self.ust["kontrola"], sez, self.b)):
                return

    @staticmethod
    def _ta_osoba(a, b):
        a, b = uprosc(a).split(), uprosc(b).split()
        return bool(a and b) and (a == b or (a[-1] == b[-1] and a[0][0] == b[0][0]) or set(b) <= set(a))

    @staticmethod
    def _udzial(mecze, st, pid, tid):
        gole = asysty = wklad = druz = 0
        for m in mecze:
            lista = st.get(m.id) or []
            dom = m.czy_dom(tid)
            r = next((p for p in lista if p.get("player_id") == pid), None)
            czas = zawodnik.na_boisku(m, pid, dom)
            if not r or not czas:
                continue
            gole += r.get("goals") or 0
            asysty += r.get("goal_assist") or 0
            wklad += (r.get("expected_goals") or 0) + (r.get("expected_assists") or 0)
            druz += sum(s.xg for s in m.zgry(dom) if czas[0] <= s.minuta <= czas[1])
        return {"gole": gole, "asysty": asysty, "czesc": min(1, wklad / druz)} if druz else None

    def ciekawostka(self):
        """Dodatek z archiwum, tylko gdy w piłce klubowej mało się dzieje (np. przerwa na kadrę albo lato)."""
        t = self.ust["tematy"]
        if len(self.ligi) < len(self.ust["rozgrywki"]) or not pora_na("historia", self.stare, t.get("przerwa_historia_dni", 14)):
            return                                      # bez kompletu terminarzy nie wiemy, czy jest cicho
        ile = historia.rozegrane([m for k in self.lista for m in self.lista[k]], t.get("cisza_dni", 7))
        if ile >= t.get("cisza_mecze", 10):
            return
        log.info(f"\n  Ciekawostka z archiwum (w ostatnich dniach tylko {odmiana(ile, 'mecz', 'mecze', 'meczów')})")
        b = historia.baza({liga["archiwum"]: liga["nazwa"] for liga in self.ligi.values() if liga.get("archiwum")})
        for t in historia.tematy(b, self.stare):
            if self.dodaj(historia.post(t, b)):
                break
        b.close()

    def xi(self):
        log.info("\n[5/7] Drużyna tygodnia")
        st = self.statystyki(self.kolejka)
        okno = jedenastka.wybierz_okno(self.kolejka)
        j = jedenastka.uloz(okno, st, self.ligi) if okno else None
        if not j:
            return log.warning("  ! Za mało ocen zawodników, zostaje poprzednia jedenastka")
        osobne = {}
        krajowe = [m for m in self.kolejka if not self.ligi[m.liga].get("puchar")]
        for klucz, nazwa, mecze in [("krajowe", "Ligi krajowe", krajowe), *((k, liga["nazwa"], [m for m in self.kolejka if m.liga == k]) for k, liga in self.ligi.items())]:
            x = jedenastka.uloz(mecze, st, self.ligi) if mecze else None
            if x:
                osobne[klucz] = {"nazwa": nazwa, **x}
        jedenastka.zapisz(j, osobne)
        log.info(f"  Ustawienie {j['formacja']}, najlepszy: {j['gwiazda']['n']}. Osobne jedenastki: {len(osobne)}")

    def wyscig(self):
        log.info("\n  Gracz sezonu (pierwszy raz trwa kilka minut, potem tylko nowe mecze)")
        d = gracz_sezonu.zbuduj(self)
        if d and d["tabele"]["razem"]["gracze"]:
            log.info(f"  Prowadzi: {d['tabele']['razem']['gracze'][0]['n']} ({d['mecze']} meczów)")

    def sila(self):
        d = ranking_power.zbuduj(self.tabele, self.ligi)
        log.info("\n  Power: " + ", ".join(f"{x['nazwa']}: {x['druzyny'][0]['n']} {x['druzyny'][0]['power']}" for x in d["ligi"].values()))

    def clasico(self):
        log.info("\n[6/7] Barca vs Real")
        barca_real.zbuduj(self)

    def przyklady(self):
        if self.poznane:
            w = przyklady.zbierz(list(self.poznane.values()), self.ligi)
            log.info(f"\n  Ćwiczenia z przykładem z meczu: {sum(bool(v) for v in w.values())} z {len(w)}")

    def pracuj(self):
        self.wczytaj_ligi()
        for krok in (self.anomalie, self.druzyna, self.gracz, self.ciekawostka, self.xi, self.wyscig, self.sila, self.clasico, self.przyklady):
            try:
                krok()
            except BladKlucza:
                raise
            except (BladBSD, archiwum.BladArchiwum) as e:
                log.warning(f"  ! {e}")
            except Exception:                       # błąd jednego działu nie zatrzymuje reszty portalu
                log.exception(f"  ! Dział „{krok.__name__}” pominięty z powodu błędu")
                self.bledy += 1
        self.b.close()
        zuzycie.bsd(self.api.zapytania)
        z = zuzycie.podsumowanie(self.ust)
        log.info(f"\n  Nowe posty: {len(self.nowe)}. Zapytania do BSD: {self.api.zapytania}.")
        log.info(f"  Gemini w tym tygodniu: {z['gemini']['tydzien']} z {z['gemini']['limit_tydzien']} zapytań ({l(100 * z['gemini']['tydzien'] / z['gemini']['limit_tydzien'], 0)}%), dziś {z['gemini']['dzis']}.")
        return self.nowe
