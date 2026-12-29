"""Buduje statyczną stronę z postów. Nowa wersja zastępuje starą dopiero po udanej kontroli."""
import datetime as dt
import json
import re
import shutil

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import fabula, historia, pixel, wielkosci, z_meczu, zuzycie
from .cwiczenia import CWICZENIA, SEKCJE
from .kluby import klub
from .redakcja import istniejace
from .symulacja import SKLADNIKI
from .wspolne import KATALOG, POSTY, STRONA, data_meczu, data_pl, l, log, lz, odmiana, uprosc, ustawienia, wczytaj_json

TYPY = {"anomalia": "Dziwny mecz", "druzyna": "Analiza drużyny", "zawodnik": "Wpływ zawodnika", "historia": "Ciekawostka"}


def _json(d):
    return Markup(json.dumps(d, ensure_ascii=False).replace("<", "\\u003c"))


def _slug(t):
    return "-".join(uprosc(t).split())


def buduj():
    ust, posty = ustawienia(), istniejace()
    ranking = wczytaj_json(POSTY / "ranking.json", {}) or {}
    xi = wczytaj_json(POSTY / "jedenastka.json", {}) or {}
    tygodnie, osobne = xi.get("tygodnie") or [], xi.get("osobne") or {}
    sezon, sila = wczytaj_json(POSTY / "gracz-sezonu.json"), wczytaj_json(POSTY / "power.json")
    br = wczytaj_json(POSTY / "barca-real.json")
    przyklady = wczytaj_json(POSTY / "przyklady.json", {}) or {}
    nowe = {c["klucz"]: wielkosci.dolacz(c["klucz"], c, z_meczu.wersje(c)) for c in z_meczu.wczytaj()}
    cwiczenia = nowe | {k: wielkosci.dolacz(k, c) for k, c in CWICZENIA.items()}
    sekcje = ({"mecze": ("Ze świeżych dziwnych meczów", "Z każdym nowym dziwnym meczem dochodzi jedno ćwiczenie. Program bierze prawdziwą akcję bramkową i pokazuje, jak jeszcze można było ją skończyć.")} if nowe else {}) | SEKCJE
    przyklady |= {k: [c["przyklad"]] for k, c in nowe.items()}
    env = Environment(loader=FileSystemLoader(KATALOG / "szablony"), autoescape=select_autoescape(), trim_blocks=True, lstrip_blocks=True)
    env.filters |= {"data_pl": data_pl, "l": l, "zl": lz, "json": _json, "slug": _slug, "svg": Markup, "dictbez": lambda d, *k: {a: b for a, b in d.items() if a not in k}}
    env.globals |= {"strona": ust["strona"], "typy": TYPY, "rodzaje": len(historia.RODZAJE), "watki": len(fabula.UKLAD), "cwiczenia": cwiczenia, "sekcje": sekcje, "przyklady": przyklady, "cyfry": lambda n: Markup(pixel.liczba(n)), "skladniki": SKLADNIKI, "odmiana": odmiana, "klub": klub, "wagi": ust["anomalia"], "ust": ust,
                    "odznaka": lambda n: Markup(pixel.odznaka(n)), "koszulka": lambda *a: Markup(pixel.koszulka(*a)), "napis": lambda t: Markup(pixel.napis(t)),
                    "tablica": lambda a, b: Markup(pixel.tablica(a, b)), "dlon": Markup(pixel.dlon()), "rok": dt.date.today().year}
    nowa = STRONA.with_name(STRONA.name + "_nowa")
    shutil.rmtree(nowa, ignore_errors=True)
    (nowa / "posty").mkdir(parents=True)
    shutil.copytree(KATALOG / "statyczne", nowa / "statyczne")
    (nowa / ".nojekyll").write_text("")

    def zapisz(szablon, plik, **k):
        baza = "../" if "/" in plik else ""
        (nowa / plik).write_text(env.get_template(szablon).render(baza=baza, plik=plik, **k), encoding="utf-8")

    najnowszy = {t: next((p for p in posty if p["typ"] == t), None) for t in TYPY}
    dziwne = sorted((p for p in posty if p["typ"] == "anomalia"), key=lambda p: (p["data"], p["mecz"]["score"]), reverse=True)
    drugi = dziwne[1] if len(dziwne) > 1 and dziwne[1]["data"] == dziwne[0]["data"] else None       # drugi dziwny mecz z tego samego wydania
    h = najnowszy["historia"]
    if h and (data_meczu(posty[0]["data"]) - data_meczu(h["data"])).days > 10:
        najnowszy["historia"] = None                  # stara ciekawostka schodzi z głównej do listy
    najnowszy |= {"anomalia": dziwne[0] if dziwne else None, "drugi": drugi}
    kolejki, calosc = _kolejki(ranking.get("mecze") or []), wczytaj_json(POSTY / "ranking-sezon.json", {}) or {}
    hero = next((k for k in kolejki if najnowszy["anomalia"] and any(w.get("post") == najnowszy["anomalia"]["id"] for w in k["mecze"])), kolejki[0] if kolejki else None)
    tagi = sorted({t for p in posty for t in p["tagi"]}, key=uprosc)
    zapisz("index.html", "index.html", posty=posty, naj=najnowszy, kolejka=hero, xi=osobne.get("krajowe") or (tygodnie[0] if tygodnie else None), xi_lm=osobne.get("LM"), sezon=sezon, br=br, nowe_cw=next(iter(nowe), None))
    zapisz("jedenastka.html", "jedenastka.html", tygodnie=tygodnie, osobne=osobne)
    zapisz("gracz_sezonu.html", "gracz-sezonu.html", d=sezon)
    zapisz("power.html", "power.html", d=sila)
    zapisz("o_stronie.html", "o-stronie.html")
    zapisz("barca_real.html", "barca-real.html", d=br)
    zapisz("zuzycie.html", "zuzycie.html", z=zuzycie.podsumowanie(ust))
    zapisz("wszystkie.html", "analizy.html", posty=posty, tagi=tagi)
    zapisz("dziwne.html", "dziwne-mecze.html", kolejki=kolejki, calosc=calosc, rekordy=[k["mecze"][0] for k in _kolejki(calosc.get("mecze") or [], 1, False)])
    zapisz("trening.html", "schematy.html", posty=posty)
    zapisz("metodologia.html", "metodologia.html")
    for i, p in enumerate(posty):
        zapisz("post.html", f"posty/{p['id']}.html", p=p, nastepny=posty[i + 1] if i + 1 < len(posty) else None)
    bledy = kontrola(nowa)
    if bledy:
        raise RuntimeError("Strona nie przeszła kontroli, stara wersja zostaje: " + "; ".join(bledy[:3]))
    stara = STRONA.with_name(STRONA.name + "_stara")
    shutil.rmtree(stara, ignore_errors=True)
    try:
        if STRONA.exists():
            STRONA.rename(stara)
        nowa.rename(STRONA)
    except OSError:                                   # np. plik otwarty w innym programie (Windows)
        shutil.copytree(nowa, STRONA, dirs_exist_ok=True)
        shutil.rmtree(nowa, ignore_errors=True)
    shutil.rmtree(stara, ignore_errors=True)
    log.info(f"  Strona gotowa: {odmiana(len(posty), "post", "posty", "postów")}")
    return STRONA / "index.html"


def _kolejki(mecze, minimum=3, ostatnie=True):
    """Mecze pogrupowane w kolejki, od najnowszej. „ostatnie”: tylko jedna, najświeższa kolejka z każdych rozgrywek."""
    g = {}
    for w in mecze:
        g.setdefault(w.get("runda_id") or w["liga"], []).append(w)
    k = [{"id": re.sub(r"[^A-Za-z0-9]+", "-", i).strip("-"), "liga": w[0]["liga"], "runda": w[0].get("runda") or "ostatnia kolejka", "od": min(x["data"] for x in w), "do": max(x["data"] for x in w), "mecze": sorted(w, key=lambda x: -x["wynik"])} for i, w in g.items() if len(w) >= minimum]
    k.sort(key=lambda x: (x["do"], len(x["mecze"])), reverse=True)
    if not ostatnie:
        return k
    ligi = set()
    return [x for x in k if not (x["liga"] in ligi or ligi.add(x["liga"]))]


def kontrola(folder):
    """Sprawdza wewnętrzne odnośniki i to, czy żadna strona nie jest pusta."""
    bledy = []
    for plik in folder.rglob("*.html"):
        t = plik.read_text(encoding="utf-8")
        if len(t) < 1500 or "Undefined" in t:
            bledy.append(f"{plik.name}: podejrzana treść")
        for cel in re.findall(r'(?:href|src)="([^"#:?]+)(?:[#?][^"]*)?"', t):
            if not (plik.parent / cel).exists():
                bledy.append(f"{plik.name}: brak {cel}")
    return bledy
