"""Licznik limitów. Zapisuje każde zapytanie do Gemini i BSD i porównuje je z limitem tygodniowym."""
import datetime as dt

from .wspolne import POSTY, dzis, wczytaj_json, zapisz_json

PLIK = POSTY / "zuzycie.json"


def _wczytaj():
    return wczytaj_json(PLIK, {}) or {"gemini": [], "bsd": {}}


def gemini(model, status, tokeny_we=0, tokeny_wy=0, cel=""):
    d = _wczytaj()
    d["gemini"].append({"dzien": dzis().isoformat(), "model": model, "status": status, "we": tokeny_we or 0, "wy": tokeny_wy or 0, "cel": cel[:80]})
    granica = (dzis() - dt.timedelta(days=70)).isoformat()
    d["gemini"] = [x for x in d["gemini"] if x["dzien"] >= granica]
    zapisz_json(PLIK, d)


def bsd(zapytania):
    d = _wczytaj()
    k = dzis().isoformat()
    d["bsd"][k] = d["bsd"].get(k, 0) + zapytania
    d["bsd"] = dict(sorted(d["bsd"].items())[-70:])
    zapisz_json(PLIK, d)


def poniedzialek(d):
    return d - dt.timedelta(days=d.weekday())


def podsumowanie(ust):
    """Dane do strony i do wydruku w konsoli."""
    d, dzien, pon = _wczytaj(), dzis().isoformat(), poniedzialek(dzis()).isoformat()
    lim = ust.get("limity", {})
    g, b = d["gemini"], d["bsd"]
    lg, lb = lim.get("gemini_zapytan_dziennie", 20), lim.get("bsd_zapytan_dziennie", 7500)
    tyg = [x for x in g if x["dzien"] >= pon]
    tygodnie = []
    for i in range(7, -1, -1):
        p = poniedzialek(dzis()) - dt.timedelta(weeks=i)
        k = (p + dt.timedelta(days=7)).isoformat()
        x = [z for z in g if p.isoformat() <= z["dzien"] < k]
        tygodnie.append({"od": p.isoformat(), "zapytania": len(x), "tokeny": sum(z["we"] + z["wy"] for z in x), "bsd": sum(v for q, v in b.items() if p.isoformat() <= q < k)})
    return {"dzien": dzien, "od": pon, "gemini": {"dzis": sum(x["dzien"] == dzien for x in g), "tydzien": len(tyg), "limit_dzien": lg, "limit_tydzien": 7 * lg,
                                                 "tokeny_we": sum(x["we"] for x in tyg), "tokeny_wy": sum(x["wy"] for x in tyg), "bledy": sum(x["status"] != 200 for x in tyg),
                                                 "ostatnie": list(reversed(g[-12:]))},
            "bsd": {"dzis": b.get(dzien, 0), "tydzien": sum(v for q, v in b.items() if q >= pon), "limit_dzien": lb, "limit_tydzien": 7 * lb},
            "claude": {"procent": lim.get("claude_tydzien_procent"), "data": lim.get("claude_data") or ""}, "tygodnie": tygodnie}
