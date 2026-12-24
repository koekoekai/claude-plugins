# bouwsteen: testen/vergelijk 1.1.0  (bron: github.com/koekoekai/bouwstenen, testen)
"""Vergelijk oud en nieuw per invoer, niet alleen op score: wat werd beter, wat werd slechter?

Invoer is JSONL, één regel per tekst:
  goud:   {"id": "t1", "tekst": "...", "goud": [[begin, eind, "NAAM"], ...]}
  uitslag: {"id": "t1", "stukken": [[begin, eind, "NAAM"], ...]}
Posities tellen zoals in JavaScript (UTF-16), tenzij je --codepunten geeft.

  python vergelijk.py goud.jsonl oud.jsonl nieuw.jsonl [--mag-slechter 0] [--mag-onnodig N] [--mag-randfout N] [--toon 20]
Een randfout: een treffer plakt een gewoon woord mee ("Klant Bakker Groep") of maakt van twee gegevens één.
Einde met code 1 als er meer gegevens slechter werden dan mag, of meer onnodig of randfout dan je toestaat. Een tekst zonder uitslag is een fout, nooit stilzwijgend goed.
"""
from __future__ import annotations

import argparse
import json
import sys


def lees(pad: str, veld: str) -> dict[str, dict]:
    uit = {}
    with open(pad, encoding="utf-8") as f:
        for regel in filter(str.strip, f):
            d = json.loads(regel)
            if d["id"] in uit:
                raise ValueError(f"{pad}: id {d['id']} staat er twee keer")
            d[veld]   # ontbreekt het veld, dan liever meteen een fout
            uit[d["id"]] = d
    return uit


class Tekst:
    """Knipt op UTF-16-posities, zodat een emoji de telling niet verschuift."""

    def __init__(self, tekst: str, codepunten: bool = False):
        self.breed = 1 if codepunten else 2
        self.data = tekst if codepunten else tekst.encode("utf-16-le")

    def knip(self, b: int, e: int) -> str:
        if self.breed == 1:
            return self.data[b:e]
        return self.data[b * 2:e * 2].decode("utf-16-le", "replace")


def open_deel(tekst: Tekst, b: int, e: int, stukken: list) -> bool:
    """Is er van dit gegeven nog een letter of cijfer te lezen?"""
    pos = b
    for x, y, *_ in sorted(stukken):
        if y <= pos or x >= e:
            continue
        if x > pos and any(c.isalnum() for c in tekst.knip(pos, x)):
            return True
        pos = max(pos, y)
    return pos < e and any(c.isalnum() for c in tekst.knip(pos, e))


def randfouten(tekst: Tekst, goud: list, stukken: list) -> set[tuple[int, int]]:
    """Treffers die een echt gegeven raken, maar ook een gewoon woord eromheen of een tweede gegeven meenemen."""
    uit = set()
    for b, e, *_ in stukken:
        raakt = sorted((x, y) for x, y, _s in goud if b < y and e > x)
        los = [(x, y) for i, (x, y) in enumerate(raakt) if not any(x < q and y > p for p, q in raakt[:i])]
        if raakt and (len(los) > 1 or open_deel(tekst, b, e, raakt)):
            uit.add((b, e))
    return uit


def vergelijk(goud: dict, oud: dict, nieuw: dict, codepunten: bool = False) -> dict[str, list]:
    uit: dict[str, list] = {"beter": [], "slechter": [], "nieuw_onnodig": [], "minder_onnodig": [], "nieuw_randfout": [], "minder_randfout": []}
    for naam, uitslag in (("oud", oud), ("nieuw", nieuw)):
        mist = [i for i in goud if i not in uitslag]
        if mist:
            raise ValueError(f"{naam}: geen uitslag voor {len(mist)} tekst(en), zoals {mist[0]}")
    for i, d in goud.items():
        t, o, n = Tekst(d["tekst"], codepunten), oud[i]["stukken"], nieuw[i]["stukken"]
        for b, e, soort in d["goud"]:
            was, is_ = open_deel(t, b, e, o), open_deel(t, b, e, n)
            if was != is_:
                uit["slechter" if is_ else "beter"].append((i, soort, t.knip(b, e)))
        def los(stukken):
            return {(b, e) for b, e, *_ in stukken if not any(b < y and e > x for x, y, _s in d["goud"])}
        a, z = los(o), los(n)
        uit["nieuw_onnodig"] += [(i, "-", t.knip(b, e)) for b, e in sorted(z) if not any(b < y and e > x for x, y in a)]
        uit["minder_onnodig"] += [(i, "-", t.knip(b, e)) for b, e in sorted(a) if not any(b < y and e > x for x, y in z)]
        ro, rn = randfouten(t, d["goud"], o), randfouten(t, d["goud"], n)
        uit["nieuw_randfout"] += [(i, "-", t.knip(b, e)) for b, e in sorted(rn - ro)]
        uit["minder_randfout"] += [(i, "-", t.knip(b, e)) for b, e in sorted(ro - rn)]
    return uit


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("goud"); p.add_argument("oud"); p.add_argument("nieuw")
    p.add_argument("--mag-slechter", type=int, default=0)
    p.add_argument("--mag-onnodig", type=int, help="hooguit zoveel nieuwe onnodige treffers; zonder deze grens alleen tonen")
    p.add_argument("--mag-randfout", type=int, help="hooguit zoveel nieuwe randfouten; zonder deze grens alleen tonen")
    p.add_argument("--toon", type=int, default=20)
    p.add_argument("--codepunten", action="store_true")
    a = p.parse_args(argv)
    uit = vergelijk(lees(a.goud, "goud"), lees(a.oud, "stukken"), lees(a.nieuw, "stukken"), a.codepunten)
    for kop, naam in (("slechter", "SLECHTER (nu gemist)"), ("nieuw_onnodig", "NIEUW ONNODIG"), ("nieuw_randfout", "NIEUWE RANDFOUT (plakt iets mee)"), ("beter", "beter (nu gevonden)"), ("minder_onnodig", "niet meer onnodig"), ("minder_randfout", "geen randfout meer")):
        print(f"{naam}: {len(uit[kop])}")
        for i, soort, tekst in uit[kop][:a.toon]:
            print("  ", i, soort, repr(tekst))
    grenzen = (("slechter", a.mag_slechter), ("nieuw_onnodig", a.mag_onnodig), ("nieuw_randfout", a.mag_randfout))
    return int(any(g is not None and len(uit[k]) > g for k, g in grenzen))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
