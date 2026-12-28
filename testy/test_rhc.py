"""Szybkie testy najważniejszych reguł. Uruchomienie: python -m unittest discover testy"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rhc import anomalia, gemini, gracz_sezonu, jedenastka, mecz, przebieg, role, symulacja              # noqa: E402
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

    def test_punkty_gracza_sezonu(self):
        w = [{"player_id": 1, "minutes_played": 90, "rating": 8.0, "bsd_rating": 8.0}, {"player_id": 2, "minutes_played": 45, "rating": 7.0, "bsd_rating": 7.0}, {"player_id": 3, "minutes_played": 0, "rating": 9.0}]
        p = gracz_sezonu.punkty(w)
        self.assertAlmostEqual(p[1][0], 2.5)
        self.assertAlmostEqual(p[2][0], 0.5)
        self.assertNotIn(3, p)
        self.assertAlmostEqual(gracz_sezonu.punkty(w, 1.25)[1][0], 3.125)


if __name__ == "__main__":
    unittest.main()
