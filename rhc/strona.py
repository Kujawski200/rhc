"""Buduje statyczną stronę z postów. Nowa wersja zastępuje starą dopiero po udanej kontroli."""
import datetime as dt
import json
import re
import shutil

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import pixel, zuzycie
from .cwiczenia import CWICZENIA, SEKCJE
from .kluby import klub
from .redakcja import istniejace
from .symulacja import SKLADNIKI
from .wspolne import KATALOG, POSTY, STRONA, data_pl, l, log, lz, odmiana, uprosc, ustawienia, wczytaj_json

TYPY = {"anomalia": "Dziwny mecz", "druzyna": "Analiza drużyny", "zawodnik": "Wpływ zawodnika"}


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
    env = Environment(loader=FileSystemLoader(KATALOG / "szablony"), autoescape=select_autoescape(), trim_blocks=True, lstrip_blocks=True)
    env.filters |= {"data_pl": data_pl, "l": l, "zl": lz, "json": _json, "slug": _slug, "svg": Markup}
    env.globals |= {"strona": ust["strona"], "typy": TYPY, "cwiczenia": CWICZENIA, "sekcje": SEKCJE, "przyklady": przyklady, "cyfry": lambda n: Markup(pixel.liczba(n)), "skladniki": SKLADNIKI, "odmiana": odmiana, "klub": klub, "wagi": ust["anomalia"], "ust": ust,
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
    tagi = sorted({t for p in posty for t in p["tagi"]}, key=uprosc)
    zapisz("index.html", "index.html", posty=posty, naj=najnowszy, ranking=ranking, xi=osobne.get("krajowe") or (tygodnie[0] if tygodnie else None), xi_lm=osobne.get("LM"), sezon=sezon, br=br)
    zapisz("jedenastka.html", "jedenastka.html", tygodnie=tygodnie, osobne=osobne)
    zapisz("gracz_sezonu.html", "gracz-sezonu.html", d=sezon)
    zapisz("power.html", "power.html", d=sila)
    zapisz("o_stronie.html", "o-stronie.html")
    zapisz("barca_real.html", "barca-real.html", d=br)
    zapisz("zuzycie.html", "zuzycie.html", z=zuzycie.podsumowanie(ust))
    zapisz("wszystkie.html", "analizy.html", posty=posty, tagi=tagi)
    zapisz("dziwne.html", "dziwne-mecze.html", ranking=ranking)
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
