"""Zijn de vaste documenten er, zijn ze ingevuld en vers, en bestaat wat ze noemen nog? Leest alleen."""
# bouwsteen: documenten/docs-check 1.4.0  (bron: github.com/koekoekai/bouwstenen, documenten)
from __future__ import annotations

import argparse
import fnmatch
import os
import posixpath
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote

MAX_DAGEN = 90
KOPPEN = {"ARCHITECTUUR.md": ("Onderdelen", "Gegevens"), "SECURITY.md": ("Een lek melden", "Regels"), "docs/BEHEER.md": ("Neerzetten", "Terugdraaien", "Back-up en herstel")}
VERPLICHT = ("README.md", "ARCHITECTUUR.md", "SECURITY.md", "CHANGELOG.md", "docs/BESLUITEN.md")
GEDATEERD = ("ARCHITECTUUR.md", "SECURITY.md", "docs/BEHEER.md")
TESTNAAM = re.compile(r"(?:test_[\w-]+\.py|[\w.-]+(?:\.test|\.spec|_test)\.\w+)")
PAD = re.compile(r"[\w.@*-]+(?:/[\w.@*-]+)*/?")
BEWIJS = re.compile(r"`[^`]+`|\]\(|\bGAT\b|\bn\.v\.t\.")
TWEEDE = re.compile(r"(?i)^(?:architectuur|architecture)[\w .-]*\.md$")


def lees(pad: Path) -> str:
    return pad.read_text(encoding="utf-8", errors="replace")


def bestaat(map_: Path, pad: Path) -> bool:
    """Bestaat dit pad letterlijk zo? Windows en Mac nemen hoofdletters niet zo nauw, en Windows laat een punt aan het eind weg.
    De Linux-server doet dat niet. Daarom per deel kijken of de map die naam echt heeft."""
    try:
        rel = posixpath.normpath(pad.relative_to(map_).as_posix())
    except ValueError:
        return pad.exists()
    if rel.startswith(".."):
        return pad.exists()      # buiten de projectmap
    if rel == ".":
        return True
    hier = map_
    for deel in rel.split("/"):
        try:
            if deel not in os.listdir(hier):
                return False
        except OSError:
            return False
        hier = hier / deel
    return True


def dode_links(map_: Path, pad: Path) -> list[str]:
    tekst = re.sub(r"```.*?```|`[^`\n]*`", "", lees(pad), flags=re.S)
    uit = []
    for doel in re.findall(r"\]\(<?([^)>\s]{1,1000})>?(?:\s+\"[^\"]*\")?\)", tekst):
        if re.match(r"(?i)[a-z][a-z0-9+.-]*:|#|//", doel):
            continue
        bestand = unquote(doel.split("#")[0].split("?")[0])
        if bestand and ("\\" in bestand or not bestaat(map_, (map_ if bestand.startswith("/") else pad.parent) / bestand.lstrip("/"))):
            uit.append(doel)
    return uit


def bestanden(map_: Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(map_), "ls-files", "-z"], capture_output=True)
    if r.returncode == 0 and r.stdout:
        return [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n]
    return [p.relative_to(map_).as_posix() for p in map_.rglob("*") if p.is_file() and ".git" not in p.parts]


def ooit_boven(map_: Path, mappen: set[str]) -> set[str]:
    """Uit welke van deze mappen bovenaan is ooit iets weggehaald? Zonder deze lijst zweeg de controle juist als een hele map verdween.
    In een ondiepe kloon (fetch-depth: 1) is de geschiedenis er niet; dan blijft alleen over wat er nu staat."""
    if not mappen:
        return set()
    r = subprocess.run(["git", "-C", str(map_), "log", "--diff-filter=D", "--no-renames", "--name-only", "--relative", "--format=", "-z",
                        "--", *(f":(literal){m}/" for m in sorted(mappen))], capture_output=True)
    return {n.strip("\n").split("/")[0] for n in r.stdout.decode("utf-8", "replace").split("\0") if "/" in n} if r.returncode == 0 else set()


def verdwenen(tekst: str, namen: list[str], map_: Path) -> list[str]:
    """Paden en tests tussen `...` die er niet meer zijn. Paden buiten deze repo (/etc/x, ~/x, andere-repo:pad) slaat hij over."""
    boven = {n.split("/")[0] for n in namen if "/" in n}
    uit = []
    kaal = re.sub(r"```.*?```", "", tekst, flags=re.S)
    kaal = re.sub(r"(?i)\bbouwste(?:en|nen) `[^`\n]+`", "", kaal)   # 'de bouwsteen `x/y`' is een naam uit de catalogus, geen pad
    stukken = list(dict.fromkeys(re.findall(r"`([^`\n]+)`", kaal)))
    genoemd = {d.split("/")[0] for d in (s.removeprefix("./").split("#")[0] for s in stukken) if "/" in d and PAD.fullmatch(d)}
    boven |= ooit_boven(map_, {g for g in genoemd - boven if "*" not in g and g.strip(".")})
    for stuk in stukken:
        doel = stuk.removeprefix("./").split("#")[0]
        if not PAD.fullmatch(doel) or not ("/" in doel and doel.split("/")[0] in boven or TESTNAAM.fullmatch(doel)):
            continue
        kaal = doel.rstrip("/")
        if "*" not in kaal and bestaat(map_, map_ / kaal):
            continue
        if not any(fnmatch.fnmatchcase(f"/{n}", patroon) for n in namen for patroon in (f"*/{kaal}", f"*/{kaal}/*")):
            uit.append(stuk)
    return uit


def regels_zonder_bewijs(tekst: str) -> list[str]:
    """Regels onder '## Regels' die geen test of check noemen en ook geen GAT heten.

    Staan de regels in een lijst in plaats van een tabel, dan telt elk punt van de lijst.
    Is er een kolom voor het bewijs (Test, Check, Bewijs, Afgedwongen door), dan telt alleen die. Anders telt elke kolom na de regel.
    """
    m = re.search(r"^##+ Regels\s*$(.*?)(?=^## |\Z)", tekst, re.M | re.S)
    uit, rijen = [], [[c.strip() for c in re.split(r"(?<!\\)\|", r)] for r in re.findall(r"^\|(.+)\|\s*$", m[1], re.M)] if m else []
    naam, bewijs = 0, []
    if m and not rijen:      # zonder tabel las hij niets, en was elke lijst met regels goed
        punten = [" ".join(p.split()) for p in re.findall(r"^(?:[-*+]|\d+[.)])[ \t]+(.+(?:\n[ \t]+\S.*)*)", m[1], re.M)]
        if not punten:
            return ["er staat geen tabel of lijst onder 'Regels'"]
        return [p[:80] for p in punten if "[INVULLEN" not in p and not BEWIJS.search(p)]
    for nr, cellen in enumerate(rijen):
        if set("".join(cellen)) <= set("-: "):
            continue
        if nr + 1 < len(rijen) and "-" in "".join(rijen[nr + 1]) and set("".join(rijen[nr + 1])) <= set("-: "):      # een koprij
            naam = next((i for i, c in enumerate(cellen) if c.lower() == "regel"), 0)
            bewijs = [i for i, c in enumerate(cellen) if i != naam and re.search(r"(?i)\b(?:tests?|checks?|bewijs|controle|afgedwongen)\b", c)]
            continue
        if len(cellen) <= naam + 1 or any("[INVULLEN" in c for c in cellen):
            continue
        tellen = " ".join(cellen[i] for i in (bewijs or range(naam + 1, len(cellen))) if i < len(cellen))
        if not BEWIJS.search(tellen):
            uit.append(cellen[naam][:80])
    return uit


def controleer(map_: Path, vandaag: date, server: bool = False) -> list[str]:
    fouten, namen = [], bestanden(map_)
    verplicht = VERPLICHT + (("docs/BEHEER.md",) if server else ())
    fouten += [f"{d} ontbreekt" for d in verplicht if not (map_ / d).is_file()]
    if not any((map_ / d).is_file() for d in ("CLAUDE.md", "AGENTS.md")):
        fouten.append("CLAUDE.md of AGENTS.md ontbreekt")
    hoofd = map_ / "ARCHITECTUUR.md"
    for zoekmap in (map_, map_ / "docs"):
        for p in sorted(zoekmap.glob("*.md")) if zoekmap.is_dir() else []:
            if TWEEDE.match(p.name) and p != hoofd:
                fouten.append(f"tweede architectuurdocument: {p.relative_to(map_).as_posix()} (voeg samen in ARCHITECTUUR.md)")
    for naam in dict.fromkeys(verplicht + ("docs/BEHEER.md", "CLAUDE.md", "AGENTS.md")):
        pad = map_ / naam
        if not pad.is_file():
            continue
        tekst = lees(pad)
        fouten += [f"{naam}: kop '{k}' ontbreekt" for k in KOPPEN.get(naam, ()) if not re.search(rf"^##+ {re.escape(k)}\s*$", tekst, re.M)]
        open_ = len(re.findall(r"\[INVULLEN|\{\{[A-Z_]+\}\}", re.sub(r"`[^`\n]*`", "", tekst)))
        if open_:
            fouten.append(f"{naam}: {open_} invulplek(ken) nog open")
        fouten += [f"{naam}: dode link {d}" for d in dode_links(map_, pad)]
        if naam in GEDATEERD:
            fouten += [f"{naam}: noemt iets dat niet bestaat: {d}" for d in verdwenen(tekst, namen, map_)]
            m = re.search(r"^Bijgewerkt: (\d{1,2})-(\d{1,2})-(\d{4})", tekst, re.M)
            try:
                dag = date(int(m[3]), int(m[2]), int(m[1])) if m else None
            except ValueError:
                dag = None
            if dag is None:
                fouten.append(f"{naam}: regel 'Bijgewerkt: dd-mm-jjjj' ontbreekt of klopt niet")
            elif dag > vandaag:
                fouten.append(f"{naam}: datum ligt in de toekomst")
            elif (vandaag - dag).days > MAX_DAGEN:
                fouten.append(f"{naam}: {(vandaag - dag).days} dagen niet nagekeken")
        if naam == "SECURITY.md":
            fouten += [f"{naam}: regel zonder test, check of GAT: {r}" for r in regels_zonder_bewijs(tekst)]
    return fouten


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("map", type=Path)
    p.add_argument("--server", action="store_true", help="draait op een server: docs/BEHEER.md is ook verplicht")
    a = p.parse_args(argv)
    if not a.map.is_dir():
        p.error("die map bestaat niet")
    fouten = controleer(a.map, date.today(), a.server)
    for f in fouten:
        print("FOUT ", f)
    print("GOED: documenten op orde" if not fouten else f"{len(fouten)} punt(en)")
    return int(bool(fouten))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
