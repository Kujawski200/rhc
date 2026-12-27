"""Uruchamia portal. Podwójne kliknięcie w START.bat robi to samo.

python uruchom.py             pobiera dane, pisze posty, buduje stronę i ją otwiera
python uruchom.py --strona    tylko buduje stronę z gotowych postów (bez klucza, np. dla prowadzącego)
python uruchom.py --auto      tryb dla GitHub Actions: bez pytań i bez otwierania przeglądarki
"""
import os
import subprocess
import sys
import venv
import webbrowser
from pathlib import Path

TU = Path(__file__).resolve().parent


def przygotuj_srodowisko():
    """Pierwsze uruchomienie: tworzy .venv i instaluje trzy biblioteki."""
    if os.environ.get("RHC_W_VENV") or os.environ.get("CI"):
        return
    py = TU / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    znak = TU / ".venv" / "gotowe.txt"
    chce = (TU / "wymagania.txt").read_text(encoding="utf-8")
    if not py.exists() or not znak.exists() or znak.read_text(encoding="utf-8") != chce:
        print("Pierwsze uruchomienie: przygotowuję biblioteki (około minuty)...", flush=True)
        venv.create(TU / ".venv", with_pip=True, clear=True)
        subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(TU / "wymagania.txt")])
        znak.write_text(chce, encoding="utf-8")
    sys.exit(subprocess.call([str(py), str(TU / "uruchom.py"), *sys.argv[1:]], env={**os.environ, "RHC_W_VENV": "1", "PYTHONUTF8": "1"}))


def zapytaj_o_klucze():
    """Klucze zapisują się tylko w pliku .env na tym komputerze."""
    zmiany = []
    if not os.environ.get("BSD_API_KEY"):
        print("\nKlucz BSD znajdziesz po zalogowaniu na sports.bzzoiro.com, na stronie konta.")
        k = input("Wklej klucz BSD i naciśnij Enter (sam Enter = zbuduj stronę bez nowych danych): ").strip()
        if k:
            os.environ["BSD_API_KEY"] = k
            zmiany.append(f"BSD_API_KEY={k}")
            if not os.environ.get("GEMINI_API_KEY"):
                print("\nKlucz Gemini jest opcjonalny. Darmowy utworzysz na aistudio.google.com.")
                g = input("Wklej klucz Gemini i naciśnij Enter (sam Enter = pomiń): ").strip()
                if g:
                    os.environ["GEMINI_API_KEY"] = g
                    zmiany.append(f"GEMINI_API_KEY={g}")
    if zmiany:
        plik = TU / ".env"
        stare = plik.read_text(encoding="utf-8").rstrip() + "\n" if plik.exists() else ""
        plik.write_text(stare + "\n".join(zmiany) + "\n", encoding="utf-8")


def usun_zly_klucz():
    """Odrzucony klucz usuwamy z .env, żeby następne uruchomienie zapytało o nowy."""
    plik = TU / ".env"
    if plik.exists():
        plik.write_text("".join(x for x in plik.read_text(encoding="utf-8").splitlines(True) if not x.startswith("BSD_API_KEY=")), encoding="utf-8")


def main():
    przygotuj_srodowisko()
    from rhc import wspolne
    from rhc.bsd import BladBSD, BladKlucza
    log = wspolne.log
    wspolne.ustaw_dziennik()
    wspolne.wczytaj_env()
    auto, tylko_strona, kod = "--auto" in sys.argv, "--strona" in sys.argv, 0
    log.info("RIGHT HAND COACH")
    try:
        if not auto and not tylko_strona:
            zapytaj_o_klucze()
        if not tylko_strona and os.environ.get("BSD_API_KEY"):
            from rhc.redakcja import Redakcja
            try:
                Redakcja(wspolne.ustawienia()).pracuj()
            except BladBSD as e:
                log.error(f"\n  BŁĄD: {e}")
                if isinstance(e, BladKlucza) and not auto:
                    usun_zly_klucz()
                    log.error("  Uruchom START.bat jeszcze raz i wklej poprawny klucz.")
                kod = 1
        elif auto and not tylko_strona:
            log.error("Brak BSD_API_KEY w sekretach repozytorium.")
            kod = 1
        log.info("\n[7/7] Budowa strony")
        from rhc.strona import buduj
        plik = buduj()
        if not auto:
            log.info(f"  Otwieram {plik}")
            webbrowser.open(plik.as_uri())
    except KeyboardInterrupt:
        kod = 1
    except Exception:
        log.exception("\nNieoczekiwany błąd. Szczegóły są w dane/dziennik.txt")
        kod = 1
    sys.exit(kod)


if __name__ == "__main__":
    main()
