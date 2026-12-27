"""Pobieranie danych z BSD (sports.bzzoiro.com) z pamięcią podręczną na dysku.

Mecz zakończony pobieramy raz. Kolejne uruchomienia czytają go z dane/cache.
"""
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from .wspolne import DANE, data_meczu, dzis, log, uprosc, wczytaj_json, zapisz_json

ADRES = os.environ.get("BSD_ADRES", "https://sports.bzzoiro.com/api/v2").rstrip("/")
WATKI = 6
ODSTEP = 0.15            # sekundy między startami zapytań (limit BSD: 25/s)


# Źródło przysyła ponad 90 pól na zawodnika. Zapisujemy tylko te, których używa portal.
POLA_ZAWODNIKA = ("player_id", "team_id", "minutes_played", "rating", "bsd_rating", "goals", "goal_assist", "expected_goals", "expected_assists", "key_pass", "total_shots", "total_pass", "accurate_pass",
                  "won_contest", "duel_won", "duel_lost", "total_tackle", "interception", "ball_recovery", "total_clearance", "saves", "goals_prevented", "progressive_ball_carries_count",
                  "accurate_opposition_half_passes", "big_chance_created", "big_chance_missed", "error_lead_to_a_goal")


def _tylko_potrzebne(d):
    return {"player_stats": [{k: p[k] for k in POLA_ZAWODNIKA if p.get(k) not in (None, 0) or k in ("player_id", "team_id", "minutes_played")}
                             for p in d.get("player_stats") or [] if p.get("minutes_played")]}


class BladBSD(RuntimeError):
    pass


class BladKlucza(BladBSD):
    pass


class BSD:
    def __init__(self, klucz):
        self.sesja = requests.Session()
        self.sesja.headers.update({"Authorization": f"Token {klucz}", "Accept": "application/json",
                                   "User-Agent": "RightHandCoach/1.0 (projekt studencki)"})
        self._blokada = threading.Lock()
        self._ostatnie = 0.0
        self.zapytania = 0

    # --- warstwa sieciowa -------------------------------------------------
    def _czekaj(self):
        with self._blokada:
            pauza = self._ostatnie + ODSTEP - time.monotonic()
            if pauza > 0:
                time.sleep(pauza)
            self._ostatnie = time.monotonic()
            self.zapytania += 1

    def pobierz(self, sciezka, parametry=None, proby=4):
        url, blad = f"{ADRES}/{sciezka.lstrip('/')}", None
        for nr in range(proby):
            self._czekaj()
            try:
                o = self.sesja.get(url, params=parametry, timeout=90)   # „zimne” statystyki trwają nawet 45 s
            except requests.RequestException as e:
                blad = type(e).__name__
                time.sleep(2 ** nr)
                continue
            if o.status_code == 401:
                raise BladKlucza("BSD nie przyjęło klucza API. Sprawdź go na koncie w sports.bzzoiro.com "
                                 "(klucz działa dopiero po potwierdzeniu adresu e-mail).")
            if o.status_code == 429:
                if "taster_exhausted" in o.text:
                    raise BladBSD("Wyczerpany dzienny limit BSD. Uruchom program ponownie jutro.")
                time.sleep(2 ** (nr + 1))
                blad = "429"
                continue
            if o.status_code in (400, 402, 403, 404):
                raise BladBSD(f"{sciezka}: HTTP {o.status_code} {o.text[:200]}")
            if o.ok:
                try:
                    return o.json()
                except ValueError:
                    blad = "odpowiedź nie jest JSON-em"
            else:
                blad = f"HTTP {o.status_code}"
            time.sleep(2 ** nr)
        raise BladBSD(f"{sciezka}: nie udało się pobrać ({blad})")

    def z_cache(self, sciezka, parametry=None, godziny=None, zapisuj=lambda d: True, przytnij=None):
        """godziny=None oznacza dane ostateczne, których nie trzeba odświeżać."""
        nazwa = re.sub(r"[^a-z0-9]+", "_", f"{sciezka}_{sorted((parametry or {}).items())}".lower()).strip("_")
        plik = DANE / "cache" / "bsd" / f"{nazwa}.json"
        if plik.exists() and (godziny is None or time.time() - plik.stat().st_mtime < godziny * 3600):
            d = wczytaj_json(plik)
            if d is not None:
                return d
        d = self.pobierz(sciezka, parametry)
        if przytnij:
            d = przytnij(d)
        if zapisuj(d):
            zapisz_json(plik, d)
        return d

    def lista(self, sciezka, parametry=None, godziny=3):
        wyniki, p = [], {**(parametry or {}), "limit": 200, "offset": 0}
        while True:
            d = self.z_cache(sciezka, p, godziny)
            wyniki += d.get("results") or []
            if not d.get("next") or not d.get("results"):
                return wyniki
            p = {**p, "offset": p["offset"] + 200}

    # --- rozgrywki i mecze ------------------------------------------------
    def znajdz_rozgrywki(self, konfiguracja):
        """Dopasowuje ligi z ustawienia.toml do numerów BSD i sprawdza nazwę."""
        wszystkie = self.lista("leagues/", godziny=24)
        znalezione = {}
        for r in konfiguracja:
            nazwy = {uprosc(n) for n in r["bsd_nazwy"]}
            kraje = {uprosc(k) for k in r["bsd_kraj"]}
            kand = [x for x in wszystkie if uprosc(x.get("name")) in nazwy and not x.get("is_women")]
            wlasciwe = ([x for x in kand if x["id"] == r.get("bsd_id")]
                        or [x for x in kand if uprosc(x.get("country") or "") in kraje])
            if not wlasciwe:
                log.warning(f"  ! {r['nazwa']}: brak w BSD. Podobne: "
                            f"{[(x['id'], x.get('name'), x.get('country')) for x in kand][:5]}")
                continue
            x = wlasciwe[0]
            znalezione[r["klucz"]] = {**r, "bsd_id": x["id"], "sezon": x.get("current_season") or {}}
            log.info(f"  {r['nazwa']}: BSD nr {x['id']}, sezon {(x.get('current_season') or {}).get('name', '?')}")
        return znalezione

    def mecze(self, liga):
        p = {"league_id": liga["bsd_id"]}
        s = liga["sezon"]
        if s.get("id"):
            p["season_id"] = s["id"]
        else:
            rok = dzis().year if dzis().month >= 7 else dzis().year - 1
            p |= {"date_from": f"{rok}-07-01", "date_to": f"{rok + 1}-06-30"}
        lista = self.lista("events/", p)
        return [m for m in lista if m.get("event_date") and not m.get("replaced_by")]

    def tabela(self, liga):
        d = self.z_cache(f"leagues/{liga['bsd_id']}/standings/", godziny=3)
        wiersze = d.get("standings") or []
        if wiersze and isinstance(wiersze[0], dict) and "team_id" not in wiersze[0]:
            wiersze = [t for g in wiersze for t in (g.get("standings") or g.get("rows") or [])]
        return wiersze

    def szczegoly(self, mecz):
        """Statystyki, składy i zdarzenia jednego zakończonego meczu."""
        swiezy = (dzis() - data_meczu(mecz["event_date"])).days < 2
        g, i = (6 if swiezy else None), mecz["id"]
        return {"mecz": mecz,
                "stats": self.z_cache(f"events/{i}/stats/", godziny=g, zapisuj=lambda d: bool(d.get("shotmap"))),
                "sklady": self.z_cache(f"events/{i}/lineups/", godziny=g, zapisuj=lambda d: bool(d.get("lineups"))),
                "zdarzenia": self.z_cache(f"events/{i}/incidents/", godziny=g, zapisuj=lambda d: bool(d.get("incidents")))}

    def zawodnicy_meczu(self, mecz):
        swiezy = (dzis() - data_meczu(mecz["event_date"])).days < 2
        d = self.z_cache(f"events/{mecz['id']}/player-stats/", godziny=6 if swiezy else None, zapisuj=lambda d: bool(d.get("player_stats")), przytnij=_tylko_potrzebne)
        return d.get("player_stats") or []

    def podpis(self, mecz_id, zawodnik_id):
        """(nazwisko, numer, pozycja) ze składu meczu albo None."""
        d = self.z_cache(f"events/{mecz_id}/lineups/", zapisuj=lambda d: bool(d.get("lineups")))
        for s in (d.get("lineups") or {}).values():
            for p in (s.get("players") or []) + (s.get("substitutes") or []):
                if p.get("id") == zawodnik_id and p.get("name"):
                    return p["name"], p.get("jersey_number"), p.get("position") or ""

    def rownolegle(self, funkcja, elementy, opis):
        """Pobiera wiele meczów naraz. Błąd jednego nie zatrzymuje reszty."""
        elementy, wyniki, gotowe = list(elementy), [], 0
        if not elementy:
            return []

        def jeden(e):
            nonlocal gotowe
            try:
                w = funkcja(e)
            except BladKlucza:
                raise
            except BladBSD as b:
                log.warning(f"  ! {b}")
                w = None
            gotowe += 1
            if gotowe % max(10, len(elementy) // 10) == 0 or gotowe == len(elementy):
                log.info(f"  {opis}: {gotowe}/{len(elementy)}")
            return w

        with ThreadPoolExecutor(WATKI) as ex:
            wyniki = list(ex.map(jeden, elementy))
        return wyniki
