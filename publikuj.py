"""Wysyła portal na GitHuba. Podwójne kliknięcie w PUBLIKUJ.bat robi to samo."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

TU = Path(__file__).resolve().parent


def git(*a, cicho=False):
    r = subprocess.run(["git", *a], cwd=TU, text=True, encoding="utf-8", errors="replace", capture_output=cicho)
    return r.returncode, (r.stdout or "").strip() if cicho else ""


def stop(t):
    print("\n" + t)
    sys.exit(1)


def main():
    if not shutil.which("git"):
        stop("Nie znaleziono Gita. Zainstaluj go: winget install Git.Git, a potem otwórz okno na nowo.")
    if git("rev-parse", "--show-toplevel", cicho=True)[0] or not (TU / ".git").exists():
        git("init", "-b", "main", cicho=True)
    if not git("config", "user.email", cicho=True)[1]:
        git("config", "user.name", "Right Hand Coach")
        git("config", "user.email", "rhc@users.noreply.github.com")
    adres = git("remote", "get-url", "origin", cicho=True)[1]
    if not adres:
        adres = input("Wklej adres repozytorium, np. https://github.com/nazwa/rhc : ").strip().rstrip("/")
        if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", adres):
            stop("To nie wygląda na adres repozytorium GitHuba. Uruchom PUBLIKUJ.bat jeszcze raz.")
        git("remote", "add", "origin", adres)
    git("add", "-A")
    pliki = git("ls-files", cicho=True)[1].splitlines()
    if any(p == ".env" or p.startswith("dane/") for p in pliki):
        stop("Zatrzymane: w paczce są klucze albo surowe dane. Sprawdź plik .gitignore.")
    if git("diff", "--cached", "--quiet", cicho=True)[0]:
        git("commit", "-m", "Aktualizacja portalu", cicho=True)
    print("Łączę się z GitHubem. Przy pierwszym razie otworzy się okno logowania.")
    if git("ls-remote", "--exit-code", "--heads", "origin", "main", cicho=True)[0] == 0:
        if git("pull", "--rebase", "-X", "theirs", "--allow-unrelated-histories", "origin", "main")[0]:   # posty dopisane przez automat
            git("rebase", "--abort", cicho=True)
            stop("Nie udało się połączyć zmian z GitHuba. Nic nie zostało nadpisane. Pokaż ten ekran Claude.")
    if git("push", "-u", "origin", "main")[0]:
        stop("Wysyłanie się nie udało. Sprawdź adres repozytorium i logowanie.")
    wl, repo = adres.removesuffix(".git").split("/")[-2:]
    print(f"\nGotowe: {adres}\nStrona po włączeniu automatu: https://{wl.lower()}.github.io/{repo}/")


if __name__ == "__main__":
    main()
