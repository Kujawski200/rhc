"""Szybkie testy najważniejszych reguł. Uruchomienie: python -m unittest discover testy"""
import sys
import datetime as dt
import os
import unittest
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rhc import anomalia, cwiczenia, fabula, gemini, gracz_sezonu, historia, jedenastka, mecz, przebieg, redakcja, role, rundy, strona, symulacja, wielkosci, z_meczu  # noqa: E402
from rhc.cwiczenia import CWICZENIA, SEKCJE                              # noqa: E402
from rhc.kluby import ten_sam                                            # noqa: E402


def surowe(gole_dom=1, samobojczy=False):
    """Mały, zmyślony mecz w formacie BSD."""
    strzal = lambda d, m, t, xg, **k: {"home": d, "min": m, "type": t, "xg": xg, "sit": "regular", "pos": {"x": 11.5, "y": 40}, "player_id": 1, **k}
    s = [strzal(True, 10, "goal", 0.5, **({"gtype": "own"} if samobojczy else {})), strzal(True, 20, "miss", 0.1), strzal(False, 30, "save", 0.2),
         strzal(False, 40, "block", 0.05), strzal(False, 121, "goal", None, sit="shootout")]
    return {"mecz": {"id": 1, "event_date": "2026-12-20T15:00:00+00:00", "round_number": 17, "home_team": "Brighton & Hove Albion", "away_team": "Ipswich Town",
                     "home_team_id": 1, "away_team_id": 2, "home_score": gole_dom, "away_score": 0},
            "stats": {"shotmap": s}, "sklady": {}, "zdarzenia": {"incidents": [{"type": "goal", "minute": 10, "home_score": 1, "away_score": 0}]}}


class Testy(unittest.TestCase):
    def test_rozklad_sumuje_sie_do_jednosci(self):
        self.assertAlmostEqual(sum(anomalia.rozklad([0.1, 0.5, 0.76])), 1)

    def test_os_boiska_jest_odwrocona(self):
        m, _ = mecz.uporzadkuj(surowe(), "PL")
        self.assertEqual((m.strzaly[0].x, m.strzaly[0].y), (88.5, 60))

    def test_gol_samobojczy_nie_daje_xg(self):
        m, _ = mecz.uporzadkuj(surowe(samobojczy=True), "PL")
        self.assertAlmostEqual(m.xg(True), 0.1)

    def test_karne_po_dogrywce_nie_sa_strzalami(self):
        m, _ = mecz.uporzadkuj(surowe(), "PL")
        self.assertEqual(len(m.strzaly), 4)

    def test_mecz_z_blednym_wynikiem_odpada(self):
        m, powod = mecz.uporzadkuj(surowe(gole_dom=3), "PL")
        self.assertIsNone(m)
        self.assertIn("nie zgadzają się", powod)

    def test_gemini_nie_moze_zmienic_liczby_ani_dodac_nazwiska(self):
        stary = "Brighton ma 1,43 xG i 2 gole w tym meczu."
        self.assertTrue(gemini.dopuszczalne(stary, "W tym meczu Brighton ma 2 gole i 1,43 xG.", "fakt"))
        self.assertFalse(gemini.dopuszczalne(stary, "W tym meczu Brighton ma 3 gole i 1,43 xG.", "fakt"))
        self.assertFalse(gemini.dopuszczalne(stary, "Brighton ma 1,43 xG i 2 gole, a błyszczał Mitoma.", "fakt"))

    def test_hipoteza_musi_zostac_hipoteza(self):
        self.assertFalse(gemini.dopuszczalne("To mogło być zmęczenie drużyny.", "Zadecydowało zmęczenie drużyny.", "hipoteza"))

    def test_nazwy_klubow(self):
        for a, b in (("Man United", "Manchester Utd"), ("Inter Milan", "FC Internazionale Milano"), ("Atlético Madrid", "Ath Madrid"), ("Nott'm Forest", "Nottingham Forest")):
            self.assertTrue(ten_sam(a, b), f"{a} / {b}")
        self.assertFalse(ten_sam("Real Madrid", "Real Sociedad"))
        self.assertFalse(ten_sam("Inter", "AC Milan"))

    def test_kazde_cwiczenie_ma_sekcje_i_poprawne_fazy(self):
        for k, c in CWICZENIA.items():
            self.assertIn(c["sekcja"], SEKCJE, k)
            self.assertGreaterEqual(len(c["rozwiazania"]), 3, k)
            for r in c["rozwiazania"]:                       # każda droga kończy się piłką w bramce
                x, y = r["fazy"][-1]["pilka"]
                self.assertTrue((30.3 < x < 37.7 and y < 0) or any(abs(x - bx) < 2.2 and y > by for bx, by in c["bramki"]), f"{k}: {r['nazwa']}")
                self.assertIn(r["pkt"], [n for n, _ in c["gra"]["punkty"]], f"{k}: {r['nazwa']}")
            for f in c["fazy"] + [f for r in c["rozwiazania"] for f in r["fazy"]]:
                self.assertLessEqual(set(f["ruchy"]), set(c["gracze"]), k)
                self.assertTrue(isinstance(f["pilka"], list) or f["pilka"] in c["gracze"], k)
        self.assertLessEqual(set(przebieg.ZAMIENNE.values()), set(CWICZENIA))

    def test_rozklad_goli_sumuje_sie_do_wyniku(self):
        for samobojczy in (True, False):
            m, _ = mecz.uporzadkuj(surowe(samobojczy=samobojczy), "PL")
            self.assertAlmostEqual(sum(przebieg.bilans(m, True).values()), 1)
            self.assertAlmostEqual(sum(przebieg.bilans(m, False).values()), 0)

    def test_symulacja_daje_kazdemu_miejsce(self):
        t = [{"team_id": i, "team_name": str(i), "played": 4, "xg_games": 4, "xgf": 8 - i, "xga": 3 + i, "gf": 8 - i, "ga": 3 + i, "pts": 9 - 2 * i, "form": "WWD", "position": i + 1} for i in range(4)]
        m = [{"home_team_id": a, "away_team_id": b, "status": "notstarted"} for a in range(4) for b in range(4) if a != b]
        s = symulacja.sezon(t, m)
        for i in range(4):
            self.assertAlmostEqual(sum(s[i]["miejsca"].values()), 1)
        self.assertGreater(s[0]["pkt"], s[3]["pkt"])
        self.assertEqual(symulacja.power(t)[0]["id"], 0)
        self.assertAlmostEqual(sum(w for _, w, _ in symulacja.SKLADNIKI.values()), 1)
        self.assertTrue(all(0 <= x["power"] <= 100 for x in symulacja.power(t)))

    def test_rola_z_ustawienia_i_pozycji(self):
        for oczekiwana, arg in {"skrzydłowy w 4-3-3": ("LS", ("F", 78, "4-3-3", 10)), "pomocnik z boku w 4-2-3-1": ("LS", ("M", 77, "4-2-3-1", 9)), "ten sam, ale zagrał w środku": ("OP", ("M", 54, "4-2-3-1", 9)),
                                "środkowy zepchnięty na bok": ("PS", ("M", 22, "4-3-3", 5)), "wahadłowy": ("PW", ("M", 16, "3-4-2-1", 4)), "stoper z trójki": ("SO", ("D", 23, "3-5-2", 1)),
                                "prawy obrońca": ("PO", ("D", 15, "4-4-2", 1)), "rezerwowy z boku": ("LS", ("M", 80, "4-3-3", None))}.items():
            self.assertEqual(role.rola(*arg[1]), arg[0], oczekiwana)

    def test_jedenastka_nie_przesuwa_skrzydlowego_do_srodka(self):
        pula = [{"id": i, "rola": r, "ocena": 9 - i / 10, "y": 50} for i, r in enumerate(["LS", "LS", "LS", "SO", "SO", "SO", "SP", "SP", "OP", "OP", "LO", "PO", "PS", "N", "N", "DP"])]
        for nazwa, linie in jedenastka.FORMACJE.items():
            for wzor, linia in zip(linie, jedenastka._obsadz(linie, pula)):
                for miejsce, z in zip(wzor, linia):
                    self.assertIn(z["rola"], miejsce, nazwa)

    def test_trzy_wielkosci_cwiczen(self):
        for k, c in cwiczenia.CWICZENIA.items():
            w = wielkosci.dolacz(k, c)["wersje"]
            self.assertEqual(set(w), {"mala", "std", "duza"}, k)
            self.assertLessEqual(len(w["mala"]["gracze"]), 9, k)
            self.assertEqual(len(w["duza"]["gracze"]), 21, k)            # drugi bramkarz stoi poza kadrem
            for n, x in w.items():
                self.assertEqual(wielkosci.bledy(c, x), [], f"{k}: {n}")

    def test_cwiczenie_z_prawdziwej_akcji(self):
        akcja = [{"e": "pass", "x": 64.7, "y": 8.5, "kto": "Costa", "x2": 69.3, "y2": 1.5}, {"e": "pass", "x": 70.6, "y": 1.5, "kto": "Froholdt", "x2": 87.5, "y2": 7.8},
                 {"e": "pass", "x": 89.7, "y": 15.3, "kto": "Costa", "as": True, "x2": 88.6, "y2": 38.8}, {"e": "goal", "x": 95.1, "y": 42.7, "kto": "Sainz"}]
        m = SimpleNamespace(id=1, dom="Liverpool", gosc="Porto", wynik="1:2", data="2026-12-09", liga="LM", nazwa=lambda dom: "Liverpool" if dom else "Porto")
        gol = {"akcja": [{"as": False, **a} for a in akcja], "typ": "regular", "sytuacja": "gra otwarta", "minuta": 89, "dom": False, "zawodnik": "Sainz", "xg": 0.3, "asysta": "Costa", "stan": "1:2"}
        c = z_meczu.zbuduj(m, gol, {"nazwa": "Liga Mistrzów"})
        self.assertGreaterEqual(len(c["rozwiazania"]), 3)
        for n, w in z_meczu.wersje(c).items():
            self.assertEqual(wielkosci.bledy(c, w), [], n)

    def test_swieze_mecze_maja_pierwszenstwo(self):
        r = redakcja.Redakcja.__new__(redakcja.Redakcja)
        r.ust = {"tematy": {"swieze_dni": 4, "prog_swiezy": 15}}
        d = lambda n: SimpleNamespace(data=(redakcja.dzis() - dt.timedelta(days=n)).isoformat())
        kolejnosc = r.wedlug_swiezosci([{"mecz_id": 1, "wynik": 36}, {"mecz_id": 2, "wynik": 20}, {"mecz_id": 3, "wynik": 27}, {"mecz_id": 4, "wynik": 9}], {1: d(20), 2: d(1), 3: d(2), 4: d(1)})
        self.assertEqual([a["mecz_id"] for a in kolejnosc], [3, 2, 1, 4])

    def test_cichy_okres(self):
        os.environ["RHC_DZIS"] = "2027-03-29"
        try:
            m = lambda d, s="finished": {"event_date": d + "T20:00", "status": s}
            self.assertEqual(historia.rozegrane([m("2027-03-21"), m("2027-03-22"), m("2027-03-28"), m("2027-03-28", "postponed"), m("2027-04-02", "notstarted")], 7), 2)
        finally:
            del os.environ["RHC_DZIS"]

    def test_kolejne_posty_dostaja_inny_watek(self):
        kandydaci = [("precyzja", 3.0, None), ("sfg", 2.4, None), ("koncowka", 2.0, None)]
        historia_, wybrane = [], []
        for _ in range(3):
            wybrane.append(fabula.wybierz(kandydaci, historia_)[0])
            historia_.insert(0, wybrane[-1])
        self.assertEqual(wybrane, ["precyzja", "sfg", "koncowka"])
        # bardzo mocny wątek może się powtórzyć, bo ważniejsza jest prawda o meczu
        self.assertEqual(fabula.wybierz([("precyzja", 9.0, None), ("sfg", 1.0, None)], ["precyzja"])[0], "precyzja")

    def test_nazwy_kolejek(self):
        self.assertEqual(rundy.runda("PL", {"stage": "regular-season", "round_number": 18})["nazwa"], "18. kolejka")
        self.assertEqual(rundy.runda("LM", {"stage": "league-phase", "round_number": 6})["nazwa"], "6. kolejka fazy ligowej")
        self.assertNotEqual(rundy.runda("PL", {"stage": "regular-season", "round_number": 18})["id"], rundy.runda("LL", {"stage": "regular-season", "round_number": 18})["id"])

    def test_tabela_pokazuje_najnowsza_kolejke_kazdej_ligi(self):
        w = lambda liga, nr, d: {"liga": liga, "runda_id": f"{liga}:{nr}", "runda": f"{nr}. kolejka", "data": d, "wynik": nr}
        mecze = [w("PL", 17, "2026-12-26")] * 3 + [w("PL", 18, "2026-12-30")] * 3 + [w("LL", 17, "2026-12-20")] * 3
        self.assertEqual([(k["liga"], k["runda"]) for k in strona._kolejki(mecze)], [("PL", "18. kolejka"), ("LL", "17. kolejka")])
        self.assertEqual(len(strona._kolejki(mecze, 1, False)), 3)

    def test_punkty_gracza_sezonu(self):
        w = [{"player_id": 1, "minutes_played": 90, "rating": 8.0, "bsd_rating": 8.0}, {"player_id": 2, "minutes_played": 45, "rating": 7.0, "bsd_rating": 7.0}, {"player_id": 3, "minutes_played": 0, "rating": 9.0}]
        p = gracz_sezonu.punkty(w)
        self.assertAlmostEqual(p[1][0], 2.5)
        self.assertAlmostEqual(p[2][0], 0.5)
        self.assertNotIn(3, p)
        self.assertAlmostEqual(gracz_sezonu.punkty(w, 1.25)[1][0], 3.125)


if __name__ == "__main__":
    unittest.main()
