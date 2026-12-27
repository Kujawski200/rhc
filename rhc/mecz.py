"""Zamienia surowe odpowiedzi BSD na jeden sprawdzony, uporządkowany mecz.

Pułapki źródła, które tu prostujemy:
* pos.x = odległość od atakowanej bramki, więc oś odwracamy (100 = bramka),
* pos.y jest lustrzanym odbiciem, więc też odwracamy,
* gol samobójczy BSD przypisuje drużynie, która zyskała, i nadaje mu xG; my dajemy 0,
* rzuty karne po dogrywce (sit = shootout) nie są strzałami z gry.
"""
from pydantic import BaseModel, Field, ValidationError, field_validator

from .kluby import klub
from .wspolne import log

POLE_KARNE_X = 100 - 16.5 / 105 * 100
POLE_KARNE_Y = (50 - 20.16 / 68 * 100, 50 + 20.16 / 68 * 100)
SYTUACJE = {"regular": "gra otwarta", "assisted": "gra otwarta", "fast-break": "kontratak", "corner": "rzut rożny",
            "set-piece": "stały fragment", "throw-in-set-piece": "akcja po aucie", "free-kick": "rzut wolny",
            "penalty": "rzut karny"}


class Strzal(BaseModel):
    dom: bool
    minuta: int = Field(ge=0, le=130)
    doliczone: int = 0
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    xg: float = Field(ge=0, le=1)
    gol: bool
    samobojczy: bool
    celny: bool
    karny: bool
    sytuacja: str
    zawodnik: int | None = None
    nazwisko: str = ""
    szacowane: bool = False
    xgot: float = 0.0


class Mecz(BaseModel):
    id: int
    liga: str
    data: str
    kolejka: str
    dom: str
    gosc: str
    dom_id: int
    gosc_id: int
    gole_dom: int = Field(ge=0, le=20)
    gole_gosc: int = Field(ge=0, le=20)
    strzaly: list[Strzal]
    gole: list[dict]
    kartki: list[dict]
    zmiany: list[dict]
    sklady: dict
    nieobecni: dict
    pozycje: dict
    druzynowe: dict
    polowy: dict = {}
    momentum: list = []
    trenerzy: dict = {}

    @field_validator("strzaly")
    @classmethod
    def sa_strzaly(cls, s):
        if len(s) < 4:
            raise ValueError(f"tylko {len(s)} strzałów, mapa jest niepełna")
        return s

    # --- wygodne skróty ---------------------------------------------------
    def zgry(self, dom):
        """Strzały jednej drużyny bez goli samobójczych."""
        return [s for s in self.strzaly if s.dom == dom and not s.samobojczy]

    def xg(self, dom, bez_karnych=False):
        return sum(s.xg for s in self.zgry(dom) if not (bez_karnych and s.karny))

    def gole_strony(self, dom):
        return self.gole_dom if dom else self.gole_gosc

    def czy_dom(self, druzyna_id):
        return self.dom_id == druzyna_id

    def punkty(self, dom):
        r = self.gole_strony(dom) - self.gole_strony(not dom)
        return 3 if r > 0 else 1 if r == 0 else 0

    def nazwa(self, dom):
        return self.dom if dom else self.gosc

    def bramkarz(self, dom):
        return next((p["nazwisko"] for p in self.sklady["home" if dom else "away"]["xi"] if p["poz"] == "G"), "")

    def stat(self, dom, klucz, okres=None):
        """Statystyka drużynowa z całego meczu albo jednej połowy ('first_half', 'second_half')."""
        s = "home" if dom else "away"
        w = (self.polowy.get(okres) or {}).get(s, {}) if okres else self.druzynowe[s]
        return w.get(klucz)

    @property
    def wynik(self):
        return f"{self.gole_dom}:{self.gole_gosc}"

    @property
    def czerwone(self):
        return [k for k in self.kartki if k["czerwona"]]


def akcja_bramkowa(z):
    """Przebieg akcji przed golem w układzie: x 0–100 w stronę atakowanej bramki, y 0–100 od prawej."""
    kroki = [a for a in z.get("sequence") or [] if (a.get("pos") or {}).get("x") is not None]
    if not kroki or kroki[-1].get("event") != "goal":
        return []
    odwroc = kroki[-1]["pos"]["x"] > 50          # część akcji źródło podaje z drugiej strony boiska
    f = (lambda v: round(v, 1)) if odwroc else (lambda v: round(100 - v, 1))
    w = []
    for a in kroki:
        k = {"e": a["event"], "x": f(a["pos"]["x"]), "y": f(a["pos"]["y"]), "kto": a.get("player") or "", "as": bool(a.get("assist"))}
        if (a.get("end") or {}).get("x") is not None:
            k |= {"x2": f(a["end"]["x"]), "y2": f(a["end"]["y"])}
        w.append(k)
    return w


def _bez_none(d):
    return {k: v for k, v in d.items() if v is not None}


def uporzadkuj(surowe, liga):
    """Zwraca (Mecz, None) albo (None, powód odrzucenia)."""
    m, stats = surowe["mecz"], surowe["stats"] or {}
    sklady = (surowe["sklady"] or {}).get("lineups") or {}
    zdarz = (surowe["zdarzenia"] or {}).get("incidents") or []
    nazwiska, pelne = {}, {}
    for strona in ("home", "away"):
        t = sklady.get(strona) or {}
        pelne[strona] = {"formacja": t.get("formation") or "", "xi": [], "lawka": []}
        for klucz, cel in (("players", "xi"), ("substitutes", "lawka")):
            for p in t.get(klucz) or []:
                if p.get("id") is None:
                    continue
                nazwiska[p["id"]] = p.get("name") or ""
                pelne[strona][cel].append({"id": p["id"], "nazwisko": p.get("name") or "", "nr": p.get("jersey_number"),
                                           "poz": p.get("position") or ""})
    strzaly, bez_xg = [], 0
    for s in stats.get("shotmap") or []:
        if s.get("sit") == "shootout":
            continue
        pos, samob = s.get("pos") or {}, s.get("gtype") == "own"
        if s.get("xg") is None and not samob:
            bez_xg += 1
            continue
        if pos.get("x") is None or pos.get("y") is None:
            bez_xg += 1
            continue
        pid = s.get("player_id") or s.get("pid")
        strzaly.append({"dom": bool(s.get("home")), "minuta": s.get("min") or 0, "doliczone": s.get("added") or 0,
                        "x": min(100, max(0, 100 - pos["x"])), "y": min(100, max(0, 100 - pos["y"])),
                        "xg": 0 if samob else s["xg"], "gol": s.get("type") == "goal", "samobojczy": samob,
                        "celny": s.get("type") in ("goal", "save"), "karny": s.get("sit") == "penalty",
                        "sytuacja": SYTUACJE.get(s.get("sit"), "gra otwarta"), "zawodnik": pid,
                        "nazwisko": nazwiska.get(pid, ""), "szacowane": bool(s.get("xg_estimated")), "xgot": 0 if samob else s.get("xgot") or 0})
    strzaly.sort(key=lambda s: (s["minuta"], s["doliczone"]))

    gole, kartki, zmiany, stan = [], [], [], [0, 0]
    for z in sorted(zdarz, key=lambda z: (z.get("minute") or 0, z.get("added_time") or 0,
                                          (z.get("home_score") or 0) + (z.get("away_score") or 0))):
        typ, minuta = z.get("type"), z.get("minute") or 0
        if typ == "goal":
            nowy = [z.get("home_score"), z.get("away_score")]
            if None in nowy or sum(nowy) != sum(stan) + 1:
                continue        # np. gol anulowany po VAR
            gole.append({"minuta": minuta, "doliczone": z.get("added_time") or 0, "dom": nowy[0] > stan[0],
                         "stan": f"{nowy[0]}:{nowy[1]}", "zawodnik": nazwiska.get(z.get("player_id")) or z.get("player") or "",
                         "id": z.get("player_id"), "asysta": z.get("assist") or "", "typ": {"ownGoal": "own"}.get(z.get("goal_type"), z.get("goal_type") or ""),
                         "akcja": akcja_bramkowa(z)})
            stan = nowy
        elif typ == "card":
            rodzaj = str(z.get("card_type") or "").lower()
            kartki.append({"minuta": minuta, "dom": bool(z.get("is_home")), "czerwona": "red" in rodzaj,
                           "zawodnik": nazwiska.get(z.get("player_id")) or z.get("player") or "", "id": z.get("player_id")})
        elif typ == "substitution":
            zmiany.append({"minuta": minuta, "dom": bool(z.get("is_home")), "wszedl": z.get("player_in_id"),
                           "zszedl": z.get("player_out_id"), "wszedl_n": nazwiska.get(z.get("player_in_id")) or z.get("player_in") or "",
                           "zszedl_n": nazwiska.get(z.get("player_out_id")) or z.get("player_out") or ""})
    nieob = (surowe["sklady"] or {}).get("unavailable_players") or {}
    ap = stats.get("average_positions") or {}
    rn = m.get("round_number")
    dane = dict(id=m["id"], liga=liga, data=m["event_date"], kolejka=str(m.get("round_label") or (f"kolejka {rn}" if rn else m.get("round_name") or "")),
                dom=klub(m["home_team"])["nazwa"], gosc=klub(m["away_team"])["nazwa"],
                dom_id=m["home_team_id"], gosc_id=m["away_team_id"], gole_dom=m["home_score"], gole_gosc=m["away_score"],
                strzaly=strzaly, gole=gole, kartki=kartki, zmiany=zmiany, sklady=pelne,
                nieobecni={"home": [p for p in nieob.get("home") or []], "away": [p for p in nieob.get("away") or []]},
                pozycje={k: [{**p, "nazwisko": nazwiska.get(p.get("player_id"), "")} for p in ap.get(k) or []] for k in ("home", "away")},
                polowy={o: {k: _bez_none(((stats.get("stats") or {}).get(o) or {}).get(k) or {}) for k in ("home", "away")} for o in ("first_half", "second_half")},
                momentum=[[x.get("m") or 0, x.get("v") or 0] for x in stats.get("momentum") or []],
                trenerzy={"home": (m.get("home_coach") or {}).get("name") or "", "away": (m.get("away_coach") or {}).get("name") or ""},
                druzynowe={k: _bez_none((stats.get("stats") or {}).get(k) or {}) for k in ("home", "away")})
    try:
        mecz = Mecz(**dane)
    except ValidationError as e:
        return None, "; ".join(f"{'.'.join(map(str, b['loc'][:2]))}: {b['msg']}" for b in e.errors()[:2])
    # --- kontrola zdrowego rozsądku ----------------------------------------
    if bez_xg > max(2, 0.15 * (len(strzaly) + bez_xg)):
        return None, f"{bez_xg} strzałów bez xG lub współrzędnych"
    if stan != [mecz.gole_dom, mecz.gole_gosc]:
        g = [sum(s.gol for s in mecz.strzaly if s.dom), sum(s.gol for s in mecz.strzaly if not s.dom)]
        if g != [mecz.gole_dom, mecz.gole_gosc]:
            return None, f"gole w zdarzeniach {stan} i na mapie strzałów {g} nie zgadzają się z wynikiem {mecz.wynik}"
        mecz.gole, stan = [], [0, 0]
        for s in mecz.strzaly:
            if s.gol:
                stan[0 if s.dom else 1] += 1
                mecz.gole.append({"minuta": s.minuta, "doliczone": s.doliczone, "dom": s.dom, "stan": f"{stan[0]}:{stan[1]}",
                                  "zawodnik": s.nazwisko, "id": s.zawodnik, "asysta": "", "typ": "own" if s.samobojczy else "", "akcja": []})
    for g in mecz.gole:                          # rodzaj akcji bierzemy z mapy strzałów
        s = next((s for s in mecz.strzaly if s.gol and s.dom == g["dom"] and abs(s.minuta - g["minuta"]) <= 1 and (s.zawodnik == g["id"] or s.samobojczy)), None)
        g["sytuacja"], g["xg"] = (s.sytuacja, round(s.xg, 2)) if s else ("", None)
        if s and s.samobojczy:
            g["typ"] = "own"
    for dom in (True, False):
        if mecz.xg(dom) > 7:
            return None, f"xG {mecz.xg(dom):.1f} poza realnym zakresem"
    return mecz, None


def uporzadkuj_wiele(lista, liga):
    dobre = []
    for s in lista:
        if not s:
            continue
        m, powod = uporzadkuj(s, liga)
        if m:
            dobre.append(m)
        else:
            log.warning(f"  ! pominięty {s['mecz'].get('home_team')} – {s['mecz'].get('away_team')}: {powod}")
    return dobre
