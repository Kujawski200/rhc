# Right Hand Coach (RHC)

Portal, który sam pobiera dane z meczów, wybiera temat, pisze analizę i dobiera do niej ćwiczenie.
Rozgrywki: Premier League, La Liga, Serie A i Liga Mistrzów.

## Uruchomienie

**Windows:** podwójne kliknięcie w `START.bat`. Potrzebny jest tylko Python 3.11 lub nowszy.

Przy pierwszym uruchomieniu program zapyta o klucz BSD (darmowe konto na sports.bzzoiro.com) i opcjonalnie o klucz Gemini.
Klucze zapisuje w pliku `.env`, który nie trafia do repozytorium.

**Bez klucza, np. do oceny projektu:** `python uruchom.py --strona` buduje stronę z gotowych postów z folderu `posty/`.

## Jak to działa

1. **Proste dane:** terminarze i tabele wszystkich rozgrywek.
2. **Wybór:** Anomaly Score wskazuje najdziwniejszy mecz ostatniej kolejki.
3. **Szczegóły:** strzały, składy i kartki tylko dla wybranych meczów i drużyn.
4. **Porównanie:** sezon, liga i historia od 2017 roku.
5. **Przyczyny:** program sprawdza, co przesądziło o wyniku, i podaje siłę każdej przyczyny w bramkach.
6. **Post:** fakty, wykresy, akcje bramkowe, wnioski dla obu drużyn, ćwiczenie i wykonane zadanie z danych.
7. **Kontrola i publikacja:** nowa strona zastępuje starą tylko wtedy, gdy przejdzie testy.

## Co jest w folderach

| Miejsce | Zawartość |
|---|---|
| `ustawienia.toml` | ligi, tematy w kolejce, wagi, progi |
| `rhc/bsd.py`, `rhc/archiwum.py`, `rhc/drugie_zrodlo.py` | trzy źródła danych |
| `rhc/mecz.py` | porządkowanie i kontrola danych meczu |
| `rhc/anomalia.py`, `rhc/przebieg.py`, `rhc/zawodnik.py`, `rhc/symulacja.py` | obliczenia: dziwne mecze, przyczyny, wpływ zawodnika, prognoza i Power |
| `rhc/redakcja.py`, `rhc/posty.py` | wybór tematu i teksty |
| `rhc/fabula.py`, `rhc/rundy.py` | główny wątek meczu, układ i tytuł posta; nazwy kolejek |
| `rhc/jedenastka.py`, `rhc/role.py`, `rhc/gracz_sezonu.py`, `rhc/ranking_power.py` | drużyny tygodnia, role zawodników w meczu, wyścig o gracza sezonu, ranking Power |
| `rhc/historia.py` | ciekawostki z archiwum na ciche tygodnie |
| `rhc/z_meczu.py`, `rhc/wielkosci.py` | ćwiczenia z prawdziwych akcji, wersje dla małej grupy i 11 na 11 |
| `rhc/barca_real.py`, `rhc/przyklady.py` | Barca vs Real z wielkimi meczami, przykłady do schematów gry |
| `rhc/lab.py`, `rhc/zuzycie.py` | cechy i zapytania SQL, licznik limitów |
| `rhc/gemini.py` | poprawa stylu z kontrolą liczb i nazwisk |
| `rhc/cwiczenia.py`, `rhc/rozwiazania.py`, `rhc/pixel.py`, `rhc/strona.py` | ćwiczenia, ich rozwiązania i punktacja, rysunki, budowa strony |
| `posty/` | gotowe analizy, z nich powstaje strona |
| `dane/` | baza SQLite, pamięć podręczna i dziennik, tylko na Twoim komputerze |

## Publikacja w internecie

1. Załóż na GitHubie puste publiczne repozytorium i skopiuj jego adres.
2. Kliknij dwukrotnie `PUBLIKUJ.bat` i wklej adres. Kolejne uruchomienia wysyłają tylko zmiany.
3. W repozytorium: Settings, Secrets and variables, Actions. Dodaj `BSD_API_KEY` i `GEMINI_API_KEY`.
4. Settings, Pages, Source: wybierz GitHub Actions.
5. Dodaj plik automatu `.github/workflows/publikuj.yml` i uruchom go w zakładce Actions.

Potem portal działa sam w każdy poniedziałek i czwartek rano.

## Nowa liga

Skopiuj blok `[[rozgrywki]]` w `ustawienia.toml` i wpisz nazwę ligi oraz kraj.

## Źródła

Bzzoiro Sports Data, Football-Data.co.uk, Understat przez archiwum xGTables. Kroje pisma: Schibsted Grotesk i Martian Mono (licencja OFL).
Opis metod i ograniczeń jest na stronie, w Metodologii (odnośnik w stopce i na stronie O stronie).
