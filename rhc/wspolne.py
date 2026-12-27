"""Ścieżki, ustawienia, dziennik i drobne narzędzia używane wszędzie."""
import datetime as dt
import json
import logging
import os
import sys
import tomllib
import unicodedata
from pathlib import Path

KATALOG = Path(__file__).resolve().parents[1]
DANE = Path(os.environ.get("RHC_DANE", KATALOG / "dane"))
POSTY = Path(os.environ.get("RHC_POSTY", KATALOG / "posty"))
STRONA = Path(os.environ.get("RHC_STRONA", KATALOG / "strona"))

log = logging.getLogger("rhc")


def ustaw_dziennik():
    """Komunikaty trafiają na ekran i do dane/dziennik.txt (bez kluczy API)."""
    DANE.mkdir(parents=True, exist_ok=True)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    log.handlers.clear()
    log.setLevel(logging.INFO)
    ekran = logging.StreamHandler(sys.stdout)
    ekran.setFormatter(logging.Formatter("%(message)s"))
    plik = logging.FileHandler(DANE / "dziennik.txt", mode="w", encoding="utf-8")
    plik.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(ekran)
    log.addHandler(plik)


def ustawienia():
    with open(os.environ.get("RHC_USTAWIENIA", KATALOG / "ustawienia.toml"), "rb") as f:
        return tomllib.load(f)


def wczytaj_env():
    """Klucze z pliku .env (zostaje tylko na komputerze, nie trafia do GitHuba)."""
    plik = KATALOG / ".env"
    if plik.exists():
        for linia in plik.read_text(encoding="utf-8").splitlines():
            if "=" in linia and not linia.lstrip().startswith("#"):
                k, w = linia.split("=", 1)
                if w.strip():
                    os.environ.setdefault(k.strip(), w.strip().strip('"'))


def dzis():
    """Dzisiejsza data. RHC_DZIS pozwala odtworzyć dowolny dzień w testach."""
    d = os.environ.get("RHC_DZIS")
    return dt.date.fromisoformat(d) if d else dt.date.today()


def data_meczu(tekst):
    return dt.date.fromisoformat(str(tekst)[:10])


def uprosc(tekst):
    """'Atlético Madrid' -> 'atletico madrid' (do porównywania nazw)."""
    t = str(tekst).replace("ß", "ss").replace("ø", "o").replace("Ø", "o").replace("ł", "l").replace("đ", "d")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(z for z in t if not unicodedata.combining(z)).lower()
    return " ".join("".join(z if z.isalnum() else " " for z in t).split())


def zapisz_json(sciezka, dane):
    """Zapis atomowy: przerwany program nie zostawi połowy pliku."""
    sciezka = Path(sciezka)
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    tmp = sciezka.with_suffix(sciezka.suffix + ".tmp")
    tmp.write_text(json.dumps(dane, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(sciezka)


def wczytaj_json(sciezka, domyslnie=None):
    try:
        return json.loads(Path(sciezka).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return domyslnie


def l(x, miejsca=2):
    """Liczba po polsku: 1.5 -> '1,50'."""
    return f"{x:.{miejsca}f}".replace(".", ",").replace("-", "−")


def lz(x, miejsca=2):
    """Liczba ze znakiem: 0.4 -> '+0,40'."""
    return ("+" if x > 0 else "") + l(x, miejsca)


def odmiana(n, jeden, dwa, piec):
    """odmiana(3, 'mecz', 'mecze', 'meczów') -> '3 mecze'."""
    n = int(n)
    if n == 1:
        s = jeden
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        s = dwa
    else:
        s = piec
    return f"{n} {s}"


MIESIACE = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()


def data_pl(d):
    d = data_meczu(d)
    return f"{d.day} {MIESIACE[d.month - 1]} {d.year}"
