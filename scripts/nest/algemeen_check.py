"""De algemene, verplichte controle van Nest: geldt voor elke tool, ongeacht taal of soort.

  python scripts/nest/algemeen_check.py .                          # documenten, schoonhouden, afspraken, leren
  python scripts/nest/algemeen_check.py . --sinds origin/main      # ook: is een wijziging aan de kern vergeleken?
  python scripts/nest/algemeen_check.py . --github eigenaar/repo   # ook: takken, PR's, omschrijving (gh nodig)

Instellingen: nest-algemeen.json in de projectmap. Tot 'streng_vanaf' waarschuwt hij, daarna is elk punt een fout (code 1).
"""
# bouwsteen: algemeen/controle 1.4.2  (bron: github.com/koekoekai/bouwstenen, algemeen)
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
NEST = {"docs_check": "documenten/python", "schoon_check": "schoonhouden/python", "repo_check": "github/python", "leren_check": "leren/python"}
LEREN_VANAF = date(2027, 2, 24)   # zonder leren_check.py in het project: tot dan een melding, daarna een fout
ONDERDELEN = ("documenten", "schoonhouden", "vergelijken", "afspraken", "leren", "github")
MAG_WEG = ("werkmappen.py", "ongebruikt.py", "vergelijk.py")   # gereedschap; de controles zelf horen overal te staan
MAX_INLOOP = 60   # dagen waarschuwen na invoering; daarna telt het


def laad(naam: str):
    """Uit dezelfde map (in een project) of uit de bouwstenen-repo zelf."""
    for pad in (HIER / f"{naam}.py", HIER.parents[1] / NEST[naam] / f"{naam}.py"):
        if pad.is_file():
            spec = importlib.util.spec_from_file_location(naam, pad)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise SystemExit(f"{naam}.py ontbreekt naast algemeen_check.py: sluit het project opnieuw aan")


def datum(t: object) -> date | None:
    try:
        return datetime.strptime(str(t), "%d-%m-%Y").date()
    except ValueError:
        return None


def git(map_: Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(map_), *a], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def weggelaten(map_: Path) -> dict:
    """Gereedschap dat dit project bewust niet heeft: {"werkmappen.py": "reden"}."""
    try:
        z = json.loads((map_ / "nest-algemeen.json").read_text(encoding="utf-8")).get("zonder", {})
    except (OSError, ValueError, AttributeError):
        return {}
    return z if isinstance(z, dict) else {}


def kopieen(map_: Path) -> list[str]:
    """Zijn de controles in scripts/nest/ nog precies zoals ze uit Nest kwamen?"""
    doel = map_ / "scripts/nest"
    if not doel.is_dir():
        return []
    opnieuw = "draai sluit_aan.py uit de nieuwste bouwstenen opnieuw"
    try:
        bron = json.loads((doel / "bron.json").read_text(encoding="utf-8"))["sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        return [f"scripts/nest/bron.json ontbreekt of is kapot: {opnieuw}"]
    uit = []
    zonder = weggelaten(map_)
    for naam, reden in zonder.items():
        if naam not in MAG_WEG:
            uit.append(f"nest-algemeen.json: {naam} mag niet weg; 'zonder' is alleen voor {', '.join(MAG_WEG)}")
        elif len(str(reden).strip()) < 15:
            uit.append(f"nest-algemeen.json: {naam} is weggelaten zonder echte reden")
    for naam, som in bron.items():
        if naam in zonder and naam in MAG_WEG and not (doel / naam).is_file():
            continue
        pad = doel / naam
        if not pad.is_file():
            uit.append(f"scripts/nest/{naam} ontbreekt: {opnieuw}")
        elif hashlib.sha256(pad.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != som:
            uit.append(f"scripts/nest/{naam} is hier aangepast; verbeter hem in de bouwstenen, en {opnieuw}")
    return uit


def geschoven(map_: Path, inst: dict) -> str:
    """De reden als 'ingevoerd' later staat dan de echte invoering, anders leeg. Dan is er geen inlooptijd meer: wie beide datums
    steeds verzet, zou anders nooit een fout krijgen."""
    begin = datum(inst.get("ingevoerd"))
    if not begin:
        return ""
    if begin > date.today() + timedelta(days=1):      # een dag speling: de CI rekent in UTC en loopt 's nachts een dag achter
        return "'ingevoerd' ligt in de toekomst"
    eerst = git(map_, "log", "--diff-filter=A", "--format=%cd", "--date=format:%d-%m-%Y", "--", "nest-algemeen.json").split()
    if eerst and datum(eerst[-1]) and (begin - datum(eerst[-1])).days > 1:
        return f"'ingevoerd' is later gezet dan de echte invoering ({eerst[-1]})"
    return ""


def ondiep(map_: Path, inst: dict, vandaag: date) -> list[str]:
    """In een ondiepe kloon lijkt elk bestand op de laatste commit ingevoerd. Een verzette datum is dan niet te zien: zeg dat hardop."""
    vanaf = datum(inst.get("streng_vanaf"))
    if not vanaf or vandaag >= vanaf or git(map_, "rev-parse", "--is-shallow-repository").strip() != "true":
        return []
    return ["aansluiting: niet nagekeken of de inlooptijd is opgeschoven, want dit is een ondiepe kloon zonder geschiedenis. "
            "Zet 'fetch-depth: 0' bij actions/checkout"]


def instellingen(map_: Path) -> tuple[dict, list[str]]:
    try:
        inst = json.loads((map_ / "nest-algemeen.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, ["nest-algemeen.json ontbreekt: dit project is nog niet aangesloten"]
    except json.JSONDecodeError as e:
        return {}, [f"nest-algemeen.json is geen geldige JSON: regel {e.lineno}"]
    fouten = []
    begin, streng = datum(inst.get("ingevoerd")), datum(inst.get("streng_vanaf"))
    if not begin or not streng:
        fouten.append("nest-algemeen.json: 'ingevoerd' en 'streng_vanaf' zijn verplicht (dd-mm-jjjj)")
    elif (streng - begin).days > MAX_INLOOP:
        fouten.append(f"nest-algemeen.json: 'streng_vanaf' ligt meer dan {MAX_INLOOP} dagen na 'ingevoerd'")
    if reden := geschoven(map_, inst):
        fouten.append(f"nest-algemeen.json: {reden}; zo schuift de inlooptijd op; elk punt telt nu als fout")
    if not inst.get("kern"):
        fouten.append("nest-algemeen.json: 'kern' is leeg; noem de paden waar een wijziging eerst vergeleken moet worden")
    namen = [n for n in git(map_, "ls-files", "-z").split("\0") if n]
    fouten += [f"nest-algemeen.json: kern '{p}' past op geen enkel bestand; verhuisd of hernoemd? Dan wordt daar niets meer vergeleken"
               for p in inst.get("kern", []) if namen and not any(fnmatch.fnmatch(n, p) for n in namen)]
    for naam, reden in inst.get("uit", {}).items():
        if naam not in ONDERDELEN:
            fouten.append(f"nest-algemeen.json: onbekend onderdeel '{naam}' bij 'uit'")
        elif len(str(reden).strip()) < 15:
            fouten.append(f"nest-algemeen.json: '{naam}' staat uit zonder echte reden")
    return inst, fouten


def vergelijking_fouten(pad: Path) -> list[str]:
    tekst = pad.read_text(encoding="utf-8", errors="replace")
    tekst = re.sub(r"<!--.*?-->", "", tekst, flags=re.S) if "-->" in tekst else tekst
    uit = []
    rijen = re.findall(r"^\|([^|\n]+)\|([^|\n]+)\|([^|\n]+)\|", tekst, re.M)
    if sum(1 for a, o, n in rijen if re.search(r"\d", o) and re.search(r"\d", n)) < 2:
        uit.append("minstens twee maten met een getal voor oud en nieuw (wat je wint én wat je kunt verliezen)")
    m = re.search(r"^Slechter geworden:[ ]*(\d+)(.*)$", tekst, re.M)
    if not m:
        uit.append("een regel 'Slechter geworden: <aantal>'")
    elif int(m[1]) and len(m[2].strip(" .,:")) < 15:
        uit.append("bij 'Slechter geworden' de reden waarom dat mag")
    if not re.search(r"^Oordeel:[ ]*doorvoeren\b", tekst, re.M | re.I):
        uit.append("een regel 'Oordeel: doorvoeren, want ...'")
    return uit


def vergelijken(map_: Path, inst: dict, sinds: str) -> list[str]:
    r = subprocess.run(["git", "-C", str(map_), "diff", "--name-only", "-z", "--no-renames", f"{sinds}...HEAD"], capture_output=True)
    if r.returncode:
        return [f"kan niet vergelijken met {sinds}: draai eerst 'git fetch origin', en kijk of de naam van de hoofdtak klopt"]
    namen = [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n]
    geraakt = [n for n in namen if any(fnmatch.fnmatch(n, p) for p in inst.get("kern", []))]
    if not geraakt:
        return []
    # Alleen een nieuw stuk telt: een oude vergelijking aanraken of hernoemen zegt niets over deze wijziging.
    nieuw = git(map_, "diff", "--name-only", "-z", "--find-renames", "--diff-filter=A", f"{sinds}...HEAD").split("\0")
    stukken = [n for n in nieuw if re.fullmatch(r"docs/vergelijkingen/(?!README)[^/]+\.md", n) and (map_ / n).is_file()]
    if not stukken:
        return [f"de kern is gewijzigd ({geraakt[0]}{' e.a.' if len(geraakt) > 1 else ''}), maar er is geen vergelijking bij: zet een nieuwe vergelijking in docs/vergelijkingen/"]
    return [f"{n}: het ontbreekt aan {wat}" for n in stukken for wat in vergelijking_fouten(map_ / n)]


def afspraken(map_: Path) -> list[str]:
    uit = []
    lees = lambda p: p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""  # noqa: E731
    if "nest-algemeen" not in lees(map_ / "CLAUDE.md") + lees(map_ / "AGENTS.md"):
        uit.append("CLAUDE.md of AGENTS.md noemt de algemene regels niet (nest-algemeen)")
    sjablonen = [p for p in (map_ / ".github/pull_request_template.md", map_ / ".github/PULL_REQUEST_TEMPLATE.md") if p.is_file()]
    if not sjablonen or "Oud en nieuw" not in lees(sjablonen[0]):
        uit.append(".github/pull_request_template.md mist het kopje 'Oud en nieuw'")
    return uit


def controleer(map_: Path, vandaag: date, sinds: str | None = None, github: str | None = None,
               streng: bool = False) -> tuple[dict, dict[str, list[str]], list[str]]:
    """(instellingen, punten per onderdeel, meldingen die geen fout zijn maar wel gezien moeten worden)."""
    inst, fouten = instellingen(map_)
    meldingen: list[str] = ondiep(map_, inst, vandaag)
    uit = {"aansluiting": fouten + kopieen(map_)}
    vrij = {n for n, reden in inst.get("uit", {}).items() if len(str(reden).strip()) >= 15}
    if "documenten" not in vrij:
        uit["documenten"] = laad("docs_check").controleer(map_, vandaag, bool(inst.get("server")))
    if "schoonhouden" not in vrij:
        uit["schoonhouden"] = laad("schoon_check").controleer(map_, vandaag)
    if "afspraken" not in vrij:
        uit["afspraken"] = afspraken(map_)
    if "leren" not in vrij:      # heeft een eigen inlooptijd: een bestaand project krijgt eerst een waarschuwing
        try:
            lc = laad("leren_check")
            if hasattr(lc, "beoordeel"):     # sinds leer-check 1.1.0: fouten en punten in een inlooptijd apart
                hard, zacht = lc.beoordeel(map_, vandaag)
            else:
                punten, nu = lc.controleer(map_, vandaag)
                hard, zacht = (punten, []) if nu else ([], punten)
        except SystemExit as e:   # een project dat alleen dit bestand bijwerkte: zeg het, en laat de rest van de controle draaien
            hard, zacht = ([str(e)], []) if vandaag >= LEREN_VANAF else ([], [str(e)])
        if streng:
            hard, zacht = hard + zacht, []
        uit["leren"] = hard
        meldingen += [f"leren (inlooptijd): {t}" for t in zacht]
    if sinds and "vergelijken" not in vrij:
        uit["vergelijken"] = vergelijken(map_, inst, sinds)
    if github and "github" not in vrij:
        rc = laad("repo_check")
        try:
            oordeel = rc.beoordeel(rc.haal_op(github), datetime.now(timezone.utc), bool(inst.get("openbaar")))
            uit["github"] = [t for s, t in oordeel if s == "FOUT"]
            meldingen += [f"github: {t}" for s, t in oordeel if s != "FOUT"]
        except RuntimeError as e:
            uit["github"] = [f"niet te lezen: {e}"]
    return inst, uit, meldingen


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("map", type=Path)
    p.add_argument("--sinds", help="controleer of wijzigingen aan de kern sinds deze ref vergeleken zijn")
    p.add_argument("--github", metavar="EIGENAAR/REPO")
    p.add_argument("--streng", action="store_true", help="elk punt is een fout, ook vóór de ingangsdatum")
    a = p.parse_args(argv)
    if not a.map.is_dir():
        p.error("die map bestaat niet")
    vandaag = date.today()
    inst, uit, meldingen = controleer(a.map, vandaag, a.sinds, a.github, a.streng)
    vanaf = datum(inst.get("streng_vanaf"))
    # Zonder geldige datum is er geen inlooptijd: anders zou een kapot bestand de controle uitzetten.
    streng = (a.streng or not vanaf or vandaag >= vanaf or (vanaf - (datum(inst.get("ingevoerd")) or date.min)).days > MAX_INLOOP
              or bool(geschoven(a.map, inst)))
    totaal = fout = 0
    wacht = sum(m.startswith("leren (inlooptijd)") for m in meldingen)
    for onderdeel, fouten in uit.items():
        hard = streng or onderdeel == "leren"       # leren heeft een eigen inlooptijd: wat hier staat, is daar al voorbij
        fout += bool(fouten) and hard
        if onderdeel == "leren" and not fouten and wacht:
            print(f"LET OP leren: {wacht} punt(en) in de inlooptijd, zie MELDING")
            continue
        print(f"{'GOED ' if not fouten else 'FOUT ' if hard else 'LET OP'} {onderdeel}" + (f": {len(fouten)} punt(en)" if fouten else ""))
        for f in fouten:
            print("        -", f)
        totaal += len(fouten)
    for m in meldingen:
        print("MELDING", m)
    for naam, reden in inst.get("uit", {}).items():
        print(f"UIT    {naam}: {reden}")
    for naam, reden in weggelaten(a.map).items():
        print(f"ZONDER {naam}: {reden}")
    if totaal and not streng:
        print(f"\n{totaal} punt(en). Vanaf {vanaf:%d-%m-%Y} is dit een fout.")
    return int(bool(fout))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
