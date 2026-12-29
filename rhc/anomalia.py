"""Anomaly Score: jak bardzo mecz odbiegł od tego, czego można się było spodziewać (0–100)."""
import math

SREDNIA = 1.4            # typowe xG drużyny na mecz, używane, gdy brakuje danych
PRZEWAGA_DOMU = 1.10


def rozklad(xgi):
    """Rozkład liczby goli z listy strzałów (każdy strzał to rzut monetą o szansie xG)."""
    p = [1.0]
    for x in xgi:
        n = [0.0] * (len(p) + 1)
        for i, v in enumerate(p):
            n[i] += v * (1 - x)
            n[i + 1] += v * x
        p = n
    return p


def z_rozkladow(a, b):
    """Prawdopodobieństwa różnic bramek: {różnica: szansa}."""
    r = {}
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i - j] = r.get(i - j, 0) + x * y
    return r


def szanse(roznice):
    return (sum(p for d, p in roznice.items() if d > 0), roznice.get(0, 0), sum(p for d, p in roznice.items() if d < 0))


def ze_strzalow(mecz):
    r = z_rozkladow(rozklad([s.xg for s in mecz.zgry(True)]), rozklad([s.xg for s in mecz.zgry(False)]))
    return r, szanse(r)


def xpts(mecz, dom):
    _, (w, x, p) = ze_strzalow(mecz)
    return 3 * (w if dom else p) + x


def _poisson(lam, n=10):
    return [math.exp(-lam) * lam ** k / math.factorial(k) for k in range(n)]


def sily(tabela):
    """Siła ataku i obrony z tabeli ligowej: xG na mecz, ściągnięte do średniej przy małej próbce."""
    s = {}
    for t in tabela:
        n = t.get("xg_games") or 0
        za, przeciw = t.get("xgf"), t.get("xga")
        if not n or za is None or przeciw is None:
            n, za, przeciw = t.get("played") or 0, t.get("gf") or 0, t.get("ga") or 0
        s[t["team_id"]] = (n, za, przeciw)
    mecze = sum(v[0] for v in s.values())
    srednia = sum(v[1] for v in s.values()) / mecze if mecze else SREDNIA
    return s, srednia or SREDNIA


def przed_meczem(mecz, tabela):
    """Szanse 1X2 z siły drużyn. Odejmujemy sam mecz, żeby nie podglądać wyniku."""
    s, sr = sily(tabela)

    def ocena(i, dom):
        n, za, przeciw = s.get(i, (0, 0, 0))
        if n > 1:
            n, za, przeciw = n - 1, max(0, za - mecz.xg(dom)), max(0, przeciw - mecz.xg(not dom))
        k = 5                                       # pięć „średnich” meczów na start
        return (za + k * sr) / (n + k) / sr, (przeciw + k * sr) / (n + k) / sr

    ad, od = ocena(mecz.dom_id, True)
    ag, og = ocena(mecz.gosc_id, False)
    ld, lg = sr * ad * og * PRZEWAGA_DOMU, sr * ag * od / PRZEWAGA_DOMU
    return szanse(z_rozkladow(_poisson(ld), _poisson(lg)))


def _stan(mecz, minuta):
    d = sum(1 for g in mecz.gole if g["dom"] and g["minuta"] <= minuta)
    g = sum(1 for g in mecz.gole if not g["dom"] and g["minuta"] <= minuta)
    return d, g


def _obetnij(x):
    return max(0.0, min(1.0, x))


def ocen(mecz, tabela, wagi):
    roznica = mecz.gole_dom - mecz.gole_gosc
    r, sz = ze_strzalow(mecz)
    ogon = min(1.0, 2 * min(sum(p for d, p in r.items() if d <= roznica), sum(p for d, p in r.items() if d >= roznica)))
    ktory = 0 if roznica > 0 else 1 if roznica == 0 else 2
    przed = przed_meczem(mecz, tabela)
    xd, xg = mecz.xg(True), mecz.xg(False)
    udzial = xd / (xd + xg) if xd + xg else 0.5
    lepszy_dom = udzial >= 0.5
    zdobyte = mecz.punkty(lepszy_dom)
    s = {"nieprawdopodobny_wynik": _obetnij(-math.log10(max(ogon, 1e-6)) / 2),
         "zaskoczenie": _obetnij((-math.log2(max(przed[ktory], 1e-6)) - 1) / 3),
         "przewaga_bez_wygranej": 0 if zdobyte == 3 else _obetnij((max(udzial, 1 - udzial) - 0.5) / 0.3) * (1 if zdobyte == 0 else 0.6)}
    # końcówka: kto stracił punkty po 70. minucie
    d70, g70 = _stan(mecz, 70)
    p70 = (3, 0) if d70 > g70 else (1, 1) if d70 == g70 else (0, 3)
    strata = max((p70[0] - mecz.punkty(True), True), (p70[1] - mecz.punkty(False), False))
    s["koncowka"] = {3: 1.0, 2: 0.7, 1: 0.4}.get(strata[0], 0)
    kon = {"stan70": f"{d70}:{g70}", "dom": strata[1], "strata": strata[0]}
    # czerwona kartka: jak potoczył się mecz po pierwszej
    s["czerwona_kartka"], kartka = 0, None
    if mecz.czerwone:
        k = mecz.czerwone[0]
        sd, sg = _stan(mecz, k["minuta"])
        po = (roznica - (sd - sg)) * (1 if k["dom"] else -1)          # bilans osłabionej drużyny po kartce
        s["czerwona_kartka"] = 1.0 if po > 0 else 0.7 if po == 0 and k["minuta"] <= 65 else 0.6 if po <= -2 else 0.2
        kartka = {**k, "bilans_po": po, "stan": f"{sd}:{sg}"}
    return {"mecz_id": mecz.id, "wynik": round(100 * sum(wagi[k] * v for k, v in s.items()), 1),
            "skladniki": {k: round(v, 3) for k, v in s.items()}, "ogon": ogon, "szansa_przed": przed[ktory], "szanse_przed": list(przed), "szanse_strzaly": sz,
            "udzial": max(udzial, 1 - udzial), "lepszy_dom": lepszy_dom, "koncowka": kon, "kartka": kartka}
