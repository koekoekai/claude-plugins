"""Staat een GitHub-repo netjes? Leest alleen; takken verwijderen gebeurt pas met --takken --ja."""
# bouwsteen: github/repo-check 1.3.0  (bron: github.com/koekoekai/bouwstenen, github)
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_PR_DAGEN = 14
MAX_STIL_DAGEN = 30   # een tak met eigen werk en zonder PR krijgt dan een besluit
RUST_DAGEN = 2        # een verse tak zonder eigen commits kan van iemand zijn die net begint
TAKKEN = """query($o:String!,$n:String!,$h:String!,$endCursor:String){repository(owner:$o,name:$n){refs(refPrefix:"refs/heads/",first:100,after:$endCursor){
pageInfo{hasNextPage endCursor} nodes{name branchProtectionRule{id} compare(headRef:$h){behindBy} target{oid ... on Commit{committedDate}}}}}}"""
VASTE_DOCUMENTEN = ("README.md", "ARCHITECTUUR.md", "SECURITY.md", "CHANGELOG.md")
ROMMEL = re.compile(r"(?i)(?:^\.env(?!\.(?:voorbeeld|example|sample)$)|\.(?:zip|tgz|bak|tmp|log|db|sqlite3?|pem|key|exe|msi)$|(?:^|[-_ ])(?:kopie|copy|final|oud|old)\d*\.[a-z]+$|^test\d*\.[a-z]+$)")


def gh(*args: str) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError((r.stderr or "gh gaf een fout").strip().splitlines()[-1])
    return r.stdout


def haal_op(repo: str) -> dict:
    """Alles wat de controle nodig heeft, in één woordenboek (zo is beoordeel() zonder internet te testen)."""
    info = json.loads(gh("repo", "view", repo, "--json", "description,defaultBranchRef,visibility,deleteBranchOnMerge"))
    hoofd = info["defaultBranchRef"]["name"]
    eigenaar, naam = repo.split("/", 1)
    takken = [json.loads(r) for r in gh("api", "graphql", "--paginate", "-f", f"query={TAKKEN}", "-f", f"o={eigenaar}", "-f", f"n={naam}", "-f", f"h={hoofd}", "-q",
              ".data.repository.refs.nodes[]|{naam:.name,commit:.target.oid,vast:(.branchProtectionRule!=null),eigen:.compare.behindBy,datum:.target.committedDate}").splitlines()]
    velden = "number,title,headRefName,headRefOid,isCrossRepository"
    return {
        "omschrijving": info["description"] or "", "hoofdtak": hoofd, "openbaar": info["visibility"] == "PUBLIC", "ruimt_op": info["deleteBranchOnMerge"],
        "takken": takken,
        "open": json.loads(gh("pr", "list", "-R", repo, "--limit", "1000", "--json", velden + ",createdAt,baseRefName,mergeable")),
        "gemerged": json.loads(gh("pr", "list", "-R", repo, "--state", "merged", "--limit", "5000", "--json", velden)),
        "bestanden": [r for r in gh("api", f"repos/{repo}/contents?ref={hoofd}", "-q", ".[]|.name").splitlines()],
    }


def bezet(d: dict) -> set[str]:
    return {d["hoofdtak"]} | {p["headRefName"] for p in d["open"]} | {p["baseRefName"] for p in d["open"]}


def stil(t: dict, nu: datetime) -> int:
    return (nu - datetime.fromisoformat(t["datum"].replace("Z", "+00:00"))).days if t.get("datum") else 0


def zonder_werk(d: dict, nu: datetime) -> list[dict]:
    """Takken waarvan elke commit al in de hoofdtak zit, ook zonder eigen gemergede PR."""
    al = {t["naam"] for lijst in oude_takken(d) for t in lijst}
    return [t for t in d["takken"] if t.get("eigen") == 0 and t["naam"] not in bezet(d) | al and not t["vast"] and stil(t, nu) >= RUST_DAGEN]


def vergeten(d: dict, nu: datetime) -> list[dict]:
    """Takken met eigen werk, zonder PR, die te lang stil liggen. Die vragen een besluit en gaan nooit vanzelf weg."""
    met_pr = bezet(d) | {p["headRefName"] for p in d["gemerged"]}
    return [t for t in d["takken"] if t.get("eigen") and t["naam"] not in met_pr and stil(t, nu) > MAX_STIL_DAGEN]


def oude_takken(d: dict) -> tuple[list[dict], list[dict]]:
    """(mag weg, gemerged maar daarna nog gewijzigd)."""
    bezig = bezet(d)
    gemerged: dict[str, set[str]] = {}
    for p in d["gemerged"]:
        if not p.get("isCrossRepository"):
            gemerged.setdefault(p["headRefName"], set()).add(p["headRefOid"])
    kandidaat = [t for t in d["takken"] if t["naam"] in gemerged and t["naam"] not in bezig and not t["vast"]]
    return [t for t in kandidaat if t["commit"] in gemerged[t["naam"]]], [t for t in kandidaat if t["commit"] not in gemerged[t["naam"]]]


def verwijder(repo: str, takken: list[dict], per_keer: int = 50) -> tuple[int, list[str]]:
    """Verwijder takken: (aantal weg, takken waarvan het niet bevestigd is).

    In groepen, en alleen als een tak nog op de commit staat die wij zagen. Weigert GitHub een groep (nieuw werk op een tak, of
    een tak met een eigen regel), dan gaat er niets uit die groep weg en probeert hij die takken één voor één, met dezelfde eis.
    """
    eigenaar, naam = repo.split("/", 1)
    rid = json.loads(gh("api", "graphql", "-f", "query=query($o:String!,$n:String!){repository(owner:$o,name:$n){id}}", "-f", f"o={eigenaar}", "-f", f"n={naam}"))["data"]["repository"]["id"]

    def stuur(groep: list[dict]) -> bool:
        refs = ",".join(f'{{name:{json.dumps("refs/heads/" + t["naam"])},beforeOid:"{t["commit"]}",afterOid:"{"0" * 40}"}}' for t in groep)
        try:
            gh("api", "graphql", "-f", f"query=mutation($r:ID!){{updateRefs(input:{{repositoryId:$r,refUpdates:[{refs}]}}){{clientMutationId}}}}", "-f", f"r={rid}")
            return True
        except RuntimeError:
            return False

    weg, niet = 0, []
    for i in range(0, len(takken), per_keer):
        groep = takken[i:i + per_keer]
        if stuur(groep):
            weg += len(groep)
            continue
        for t in groep:
            if stuur([t]):
                weg += 1
            else:
                niet.append(t["naam"])
    return weg, niet


def beoordeel(d: dict, nu: datetime, mag_openbaar: bool = False) -> list[tuple[str, str]]:
    uit = []
    weg, verder = oude_takken(d)
    if len(d["omschrijving"]) < 15:
        uit.append(("FOUT", "geen duidelijke omschrijving van de repo"))
    if d["hoofdtak"] != "main":
        uit.append(("FOUT", f"hoofdtak heet {d['hoofdtak']}, niet main"))
    if d["openbaar"] and not mag_openbaar:
        uit.append(("LET OP", "de repo is openbaar; klopt dat? (--openbaar als het zo hoort)"))
    if not d["ruimt_op"]:
        uit.append(("FOUT", "takken worden na een merge niet automatisch verwijderd"))
    if weg:
        uit.append(("FOUT", f"{len(weg)} gemergede takken staan er nog ({len(d['takken'])} takken in totaal)"))
    if verder:
        uit.append(("LET OP", f"{len(verder)} takken zijn na hun merge nog gewijzigd: " + ", ".join(t["naam"] for t in verder[:5])))
    leeg, oud = zonder_werk(d, nu), vergeten(d, nu)
    if leeg:
        uit.append(("FOUT", f"{len(leeg)} takken zitten al helemaal in {d['hoofdtak']} en kunnen weg"))
    if oud:
        uit.append(("LET OP", f"{len(oud)} takken met eigen werk liggen meer dan {MAX_STIL_DAGEN} dagen stil zonder PR (PR openen of weggooien): " + ", ".join(t["naam"] for t in oud[:5])))
    for p in d["open"]:
        if p.get("mergeable") == "CONFLICTING":
            uit.append(("LET OP", f"PR {p['number']} botst met {p['baseRefName']}: bijwerken of sluiten, hoe langer hoe lastiger"))
        dagen = (nu - datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00"))).days
        if dagen > MAX_PR_DAGEN:
            uit.append(("LET OP", f"PR {p['number']} staat {dagen} dagen open: {p['title'][:70]}"))
    for doc in VASTE_DOCUMENTEN:
        if doc not in d["bestanden"]:
            uit.append(("FOUT", f"{doc} ontbreekt in de hoofdmap"))
    rommel = [b for b in d["bestanden"] if ROMMEL.search(b)]
    if rommel:
        uit.append(("FOUT", "hoort niet in de hoofdmap: " + ", ".join(rommel)))
    return uit


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", nargs="*", help="eigenaar/naam")
    p.add_argument("--alle", action="store_true", help="alle repo's uit projecten.json")
    p.add_argument("--openbaar", action="store_true", help="deze repo hoort openbaar te zijn")
    p.add_argument("--takken", action="store_true", help="toon de gemergede takken die weg kunnen")
    p.add_argument("--ja", action="store_true", help="verwijder die takken echt")
    a = p.parse_args(argv)
    if a.ja and (not a.takken or a.alle or len(a.repo) != 1):
        p.error("--ja werkt alleen met --takken en één repo tegelijk")
    repos = list(a.repo)
    if a.alle:
        register = json.loads((Path(__file__).resolve().parents[2] / "projecten.json").read_text(encoding="utf-8"))
        repos += [x["repo"] for x in register["projecten"] if x.get("repo") and not x.get("werk")]
    if not repos:
        p.error("noem een repo of gebruik --alle")
    fout = 0
    for repo in dict.fromkeys(repos):
        print(f"== {repo}")
        try:
            d = haal_op(repo)
        except RuntimeError as e:
            print("  FOUT    niet te lezen:", e); fout = 1; continue
        if a.takken:
            weg = oude_takken(d)[0] + zonder_werk(d, datetime.now(timezone.utc))
            for t in weg:
                print(f"  {t['commit']}  {t['naam']}")
            print(f"  {len(weg)} van {len(d['takken'])} takken kunnen weg" + ("" if a.ja else " (niets verwijderd)"))
            if a.ja:
                try:
                    aantal, niet = verwijder(repo, weg)
                except RuntimeError as e:
                    print("  FOUT    er is niets verwijderd:", e); fout = 1; continue
                print(f"  {aantal} takken verwijderd")
                if niet:
                    print(f"  FOUT    niet bevestigd: {', '.join(niet)} (kreeg er werk bij, heeft een eigen regel op GitHub, of de verbinding viel weg)"); fout = 1
            continue
        punten = beoordeel(d, datetime.now(timezone.utc), a.openbaar)
        for soort, tekst in punten:
            print(f"  {soort:<7} {tekst}")
        fout |= any(s == "FOUT" for s, _ in punten)
        if not punten:
            print("  GOED    alles op orde")
    return int(fout)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
