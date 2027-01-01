"""Hämtar FPL-poäng för Oscar, Rickard och Claude och skriver dem till en JSON-fil som appen läser.

Claudes lag finns inte i FPL. Det läses från fpl-claude.json, som fylls i efter varje deadline.
"""
import json, sys, time, urllib.request, pathlib

API = "https://fantasy.premierleague.com/api/"
REAL = [("oscar", 3801229), ("rickard", 3206074)]
ROOT = pathlib.Path(__file__).resolve().parent.parent


def get(path):
    for n in range(3):
        try:
            req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0 (tabelltipset)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            if n == 2:
                raise
            time.sleep(4)


class Round:
    """Spelarnas poäng och matcher i en omgång."""
    def __init__(self, gw, live, fixtures, boot):
        self.gw = gw
        self.stats = {e["id"]: e.get("stats", {}) for e in live["elements"]}
        self.fx = fixtures
        self.who = {e["id"]: e for e in boot["elements"]}
        self.clubs = {t["id"]: t["short_name"] for t in boot["teams"]}

    def of(self, i):
        return self.stats.get(i, {})

    def games(self, i):
        club = self.who.get(i, {}).get("team")
        return [f for f in self.fx if club in (f["team_h"], f["team_a"])], club

    def out(self, i):
        """Spelaren har inte spelat och byts därför ut automatiskt."""
        s = self.of(i)
        if s.get("minutes", 0):
            return False
        if "can_auto_sub_out" in s:
            return bool(s["can_auto_sub_out"])
        return all(f.get("finished_provisional") or f.get("finished") for f in self.games(i)[0])

    def player(self, i, t, mult, cap, vice, sub):
        games, club = self.games(i)
        todo = next((f for f in games if not f.get("started")), None)
        begun = any(f.get("started") for f in games)
        opp = None
        if todo:
            home = todo["team_h"] == club
            opp = self.clubs[todo["team_a" if home else "team_h"]] + (" (H)" if home else " (B)")
        return {"n": self.who.get(i, {}).get("web_name", "Spelare"), "c": self.clubs.get(club, ""), "t": t,
                "p": self.of(i).get("total_points", 0) * max(mult, 1) if begun else None,
                "o": opp, "k": cap, "v": vice, "s": sub}


def team(r, squad, cap, vice, chip, hits):
    """squad: 15 par (id, position) i lagets ordning, de fyra sista är avbytare. Poängen räknas enligt FPL:s regler."""
    ids, typ = [i for i, _ in squad], dict(squad)
    boost = chip == "bboost"
    eleven = ids if boost else ids[:11]
    bench = [] if boost else ids[11:]
    came = set()
    for o in [i for i in eleven if r.out(i)]:
        for b in bench:
            if b in eleven or not r.of(b).get("minutes", 0):
                continue
            new = [b if x == o else x for x in eleven]
            n = lambda k: sum(typ[x] == k for x in new)
            if n(1) == 1 and n(2) >= 3 and n(3) >= 2 and n(4) >= 1:
                eleven = new
                came.add(b)
                break
    times = 3 if chip == "3xc" else 2
    double = vice if r.out(cap) else cap
    show = lambda i, m: r.player(i, typ[i], m, i == cap, i == vice, i in came)
    main = eleven[:11] if not boost else ids[:11]
    xi = [show(i, times if i == double else 1) for i in main]
    rest = [show(i, 1) for i in ids if i not in main]
    week = sum(r.of(i).get("total_points", 0) * (times if i == double else 1) for i in eleven) - hits
    return {"week": week, "hits": hits, "chip": chip or "", "xi": sorted(xi, key=lambda p: p["t"]), "bench": rest}


def main(target):
    boot = get("bootstrap-static/")
    now = next((e for e in boot["events"] if e["is_current"]), None)
    if not now:
        print("Ingen omgång är igång")
        return
    gw = now["id"]
    load = lambda g: Round(g, get(f"event/{g}/live/"), get(f"fixtures/?event={g}"), boot)
    r, teams, start = load(gw), [], None
    for who, entry in REAL:
        name = get(f"entry/{entry}/")["name"]
        past = get(f"entry/{entry}/history/")["current"]
        before = next((h["total_points"] for h in reversed(past) if h["event"] < gw), 0)
        if who == "oscar":
            # Claude börjar omgång 19 med lika många poäng som Oscar
            start = next((h["total_points"] for h in past if h["event"] == 18), None)
        k = get(f"entry/{entry}/event/{gw}/picks/")
        picks = sorted(k["picks"], key=lambda p: p["position"])
        h = k["entry_history"]
        t = team(r, [(p["element"], p["element_type"]) for p in picks],
                 next(p["element"] for p in picks if p["is_captain"]),
                 next(p["element"] for p in picks if p["is_vice_captain"]),
                 k["active_chip"], h["event_transfers_cost"])
        official = h["points"] - h["event_transfers_cost"]
        if now["data_checked"]:
            if official != t["week"]:
                print(f"Skiljer för {who}: räknat {t['week']}, FPL {official}")
            t["week"] = official
        print(who, name, "vecka", t["week"], "FPL säger", official)
        teams.append({"id": who, "name": name, "season": before + t["week"], **t})
    c = json.loads((ROOT / "fpl-claude.json").read_text())
    mine = {"id": "claude", "name": "Claude Makélélé", "week": None, "season": start, "hits": 0, "chip": "", "xi": [], "bench": []}
    if len(c.get("squad", [])) == 15 and c["gw"] <= gw:
        t = team(r if c["gw"] == gw else load(c["gw"]), [(p["id"], p["t"]) for p in c["squad"]], c["cap"], c["vice"], c.get("chip"), c.get("hits", 0))
        mine["season"] = c["before"] + t["week"]
        if c["gw"] == gw:
            mine.update(t)
    print("claude vecka", mine["week"], "säsong", mine["season"])
    teams.append(mine)
    nxt = next((e for e in boot["events"] if e["is_next"]), None)
    pathlib.Path(target).write_text(json.dumps({"at": int(time.time() * 1000), "gw": gw, "done": now["data_checked"],
        "next": nxt and {"gw": nxt["id"], "at": nxt["deadline_time"]}, "teams": teams}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as e:  # FPL stänger API:t när en omgång räknas om. Då får appen behålla förra filen.
        print(f"::warning::FPL kunde inte läsas: {type(e).__name__}: {e}")
