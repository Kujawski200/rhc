"""Do której kolejki należy mecz i jak ją nazwać po polsku."""
ETAPY = {"knockout-round-playoffs": "baraże o 1/8 finału", "knockout-playoffs": "baraże o 1/8 finału", "round-of-16": "1/8 finału", "quarterfinals": "ćwierćfinały", "quarter-finals": "ćwierćfinały",
         "semifinals": "półfinały", "semi-finals": "półfinały", "final": "finał", "playoff-round": "ostatnia runda eliminacji"}


def runda(klucz, m):
    """{"id": "PL:regular-season:18", "nazwa": "18. kolejka"} dla surowego meczu z terminarza."""
    etap, nr = str(m.get("stage") or ""), m.get("round_number")
    if etap in ETAPY:
        nazwa = ETAPY[etap]
    elif etap.startswith("qualification"):
        nazwa = f"{nr}. runda eliminacji" if nr else "eliminacje"
    elif etap == "league-phase":
        nazwa = f"{nr}. kolejka fazy ligowej"
    else:
        nazwa = f"{nr}. kolejka" if nr else str(m.get("round_name") or m.get("stage_name") or "ostatnia kolejka")
    return {"id": f"{klucz}:{etap}:{nr or ''}", "nazwa": nazwa}
