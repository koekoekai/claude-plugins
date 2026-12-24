#!/usr/bin/env python3
# bouwsteen: schoonhouden/werkmappen 2.1.0  (bron: github.com/koekoekai/bouwstenen, schoonhouden)
"""Ruim oude werkmappen (git worktrees) op, zodat de schijf niet volloopt.

Het kijkt naar alle worktrees van een repo (onder .claude/worktrees van de
Claude-app, maar ook losse, zoals ~/code/ks-*). De hoofdcheckout zelf blijft
altijd staan. Een worktree gaat alleen weg als alles klopt:
- de branch is gemerged in de hoofdtak (origin/main, of hoe hij heet), heeft 0 commits voorsprong, of alles wat
  hij veranderde staat precies zo in de hoofdtak (squash-merge);
- er zijn geen ongecommitte wijzigingen (ook geen nieuwe bestanden);
- er staan geen genegeerde bestanden in die je kwijt zou zijn (.env, sleutels, databases, data/,
  een eigen git-repo), geen gevulde submodule, en geen bestanden die git moet overslaan;
- hij is meer dan 2 uur niet aangeraakt;
- hij is niet vergrendeld (git worktree lock);
- er werkt geen proces in. Op Windows weigert het systeem dan het hernoemen; op Linux
  kijkt het script zelf in /proc. Is dat niet te lezen (geen root), dan blijft alles staan.

Een map die in gebruik is, slaat het script over zonder fout. Een worktree
gaat eerst in één stap naar .weg2-<naam> en wordt daarna gewist; wat niet
lukt, pakt de volgende ronde op. Daarna draait het `git worktree prune`. De uitkomst is één regel.

Gebruik:
    python werkmappen.py            # alleen laten zien wat weg kan
    python werkmappen.py --ja       # echt opruimen
    python werkmappen.py --uitleg   # per worktree de reden
    pythonw werkmappen.py --ja --log <bestand>   # Geplande taak, stil
    python werkmappen.py --repo . --repo ~/code/bouwstenen   # meer repo's
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

UREN_RUST = 2.0
# Genegeerde bestanden die niet opnieuw te maken zijn: staat er zo een, dan blijft de werkmap.
KOSTBAAR = re.compile(r"(?i)(?:^|/)(?:\.env(?!\.(?:voorbeeld|example|sample)$)[^/]*|[^/]+\.(?:db|sqlite3?|key|pem|pfx|p12|kdbx))$|(?:^|/)(?:data|geheimen|secrets|backups?)/")
# Alleen wat een pakketbeheerder of Python zelf maakt. In dist/ of build/ kan ook een echte database of sleutel staan.
HERMAAKBAAR = re.compile(r"(?:^|/)(?:node_modules|__pycache__|\.venv|venv|\.pytest_cache)/")
TEMP = Path(tempfile.gettempdir()).resolve()  # kladmappen van sessies: niet aanraken
PRULLENBAK = ".weg2-"  # voorvoegsel van mappen die nog gewist moeten worden
OUDE_REST = ".weg-"     # van vóór 2.1.0: toen zag git lange paden op Windows niet, dus daar kan nog werk in staan
ONLEESBAAR_IS_TWIJFEL = True  # een proces dat we niet mogen bekijken, kan in de map werken
# Bestanden in de git-map van een worktree die veranderen als een sessie werkt.
GIT_SPOREN = ("HEAD", "index", "ORIG_HEAD", "FETCH_HEAD", "MERGE_HEAD", "logs/HEAD")


def git(args: list[str], cwd: Path, tijd: int = 120) -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1", GIT_TERMINAL_PROMPT="0",
               GCM_INTERACTIVE="never", LC_ALL="C")
    try:
        return subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.longpaths=true", *args],
            cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=tijd, env=env, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        # Te traag (volle schijf, geen netwerk): telt als mislukt, nooit als klaar.
        return subprocess.CompletedProcess(args, 124, "", f"tijd op na {tijd} s")


def hoofdrepo(start: Path) -> Path:
    """De hoofdcheckout, ook als het script vanuit een worktree draait."""
    # Staat er een echte .git-map naast scripts/, dan is dit de hoofdcheckout.
    # Geen git nodig: dat kan op een volle, trage schijf minuten duren.
    for kandidaat in (start, *start.parents):
        if (kandidaat / ".git").is_dir():
            return kandidaat
        if (kandidaat / ".git").is_file():
            break
    r = git(["rev-parse", "--path-format=absolute", "--git-common-dir"], start, tijd=300)
    if r.returncode != 0:
        sys.exit(f"geen git-repo: {start} ({r.stderr.strip()[:200]})")
    return Path(r.stdout.strip()).parent


def volledig(r: subprocess.CompletedProcess) -> bool:
    """Las git echt alles? Een map die hij niet kan openen, noemt hij alleen in een waarschuwing, en dan lijkt de rest schoon."""
    return r.returncode == 0 and not re.search(r"could not open|unable to|permission denied|filename too long", r.stderr, re.I)


def hoofdtak(repo: Path) -> str | None:
    """De hoofdtak zoals GitHub hem kent, hoe hij ook heet. None: niet te bepalen, dan gaat er niets weg."""
    r = git(["symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"], repo)
    for tak in (r.stdout.strip(), "origin/main", "origin/master", "main", "master"):
        if tak and git(["rev-parse", "--verify", "-q", tak], repo).returncode == 0:
            return tak
    return None


def worktrees(repo: Path) -> list[dict]:
    r = git(["worktree", "list", "--porcelain"], repo)
    lijst, huidig = [], {}
    for regel in r.stdout.splitlines() + [""]:
        if not regel:
            if huidig:
                lijst.append(huidig)
            huidig = {}
            continue
        sleutel, _, waarde = regel.partition(" ")
        huidig[sleutel] = waarde or True
    return lijst


def laatst_aangeraakt(pad: Path) -> float:
    """Nieuwste wijzigtijd van de map zelf en van de git-sporen van de worktree."""
    tijden = []
    for p in (pad, pad / ".claude"):
        try:
            tijden.append(p.stat().st_mtime)
        except OSError:
            pass
    try:
        gitbestand = (pad / ".git").read_text(encoding="utf-8").strip()
        gitdir = Path(gitbestand.split("gitdir:", 1)[1].strip())
        # Niet de map zelf: die krijgt een nieuwe tijd van elke git-opdracht,
        # ook van dit script. Alleen de bestanden zeggen of iemand werkte.
        for naam in GIT_SPOREN:
            try:
                tijden.append((gitdir / naam).stat().st_mtime)
            except OSError:
                pass
    except (OSError, IndexError):
        pass
    return max(tijden) if tijden else time.time()


def mapnummers(pad: Path) -> set[tuple[int, int]]:
    """Apparaat en nummer van deze map en alle submappen: zo is hij ook te herkennen via een andere koppeling (bind mount)."""
    uit = set()
    for wortel, _, _ in os.walk(pad, onerror=lambda _e: None):
        try:
            st = os.stat(wortel)
            uit.add((st.st_dev, st.st_ino))
        except OSError:
            pass
    return uit


def argumenten(cmdline: str) -> list[str]:
    """De losse argumenten, en wat er achter het isgelijkteken staat (--config=/pad)."""
    delen = [a for a in cmdline.split("\0") if a and len(a) < 4096]
    return delen + [a.split("=", 1)[1] for a in delen if "=" in a and a.split("=", 1)[1]]


def startmap(p: Path) -> str:
    """De map waarin een shell dit proces startte (PWD). Van de omgeving gebruiken we verder niets."""
    try:
        m = re.search(rb"(?:^|\0)PWD=([^\0]+)", (p / "environ").read_bytes())
    except OSError:
        return ""
    return m[1].decode("utf-8", "surrogateescape") if m else ""


def in_gebruik(pad: Path, proc: Path | None = None) -> str | None:
    """De reden als er een proces in deze map werkt of het niet te bepalen is. None = vrij.

    Op Windows mislukt het hernoemen van een map in gebruik. Op Linux lukt dat gewoon, dus daar moet je het vragen:
    huidige map, programma, open en geladen bestanden, en de paden in de opdrachtregel. Niet te zien: een proces dat de
    map alleen via een andere koppeling kent en er nu niet in staat, een script dat met een relatief pad begon en daarna
    wegliep zonder dat PWD de startmap noemt, en processen buiten de eigen container.
    """
    if proc is None:
        if sys.platform == "win32":
            return None
        proc = Path("/proc")
    try:
        pids = sorted((p for p in proc.iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
    except OSError:
        pids = []
    if not pids or pids[0].name != "1":   # zonder proces 1 verbergt /proc de processen van anderen
        return "gebruik niet te bepalen"
    # Na het hernoemen noemt een opdrachtregel nog de oude naam; kijk dus naar allebei.
    namen = {str(pad), str(pad.with_name(pad.name.removeprefix(PRULLENBAK).removeprefix(OUDE_REST)))}
    namen |= {os.path.realpath(n) for n in namen}
    raakt = re.compile("(?:" + "|".join(re.escape(n) for n in sorted(namen, key=len, reverse=True)) + r")(?=$|[/\\\s:;,\"')])")
    nummers, onleesbaar = mapnummers(pad), 0
    for p in pids:
        bezig = f"proces {p.name} werkt erin"
        try:
            links = [p / "cwd", p / "root", p / "exe"]
            try:
                links += list((p / "fd").iterdir())
            except PermissionError:
                onleesbaar += 1
            hier = ""
            for link in links:
                try:
                    doel = os.readlink(link)
                except PermissionError:
                    onleesbaar += 1
                    continue
                except FileNotFoundError:
                    continue   # kernelproces zonder exe, of een bestand dat net dichtging
                if link.name == "cwd":
                    hier = doel
                if raakt.match(doel):
                    return bezig
                if link.name in ("cwd", "root"):
                    try:
                        st = os.stat(link)
                        if (st.st_dev, st.st_ino) in nummers:
                            return bezig
                    except OSError:
                        pass
            for bestand in ("cmdline", "maps"):
                try:
                    tekst = (p / bestand).read_bytes().decode("utf-8", "surrogateescape")
                except PermissionError:
                    onleesbaar += 1
                    continue
                if raakt.search(tekst.replace("\0", "\n")):
                    return bezig
                if bestand != "cmdline":
                    continue
                for a in argumenten(tekst):
                    if not hier and not os.path.isabs(a):
                        continue
                    vol = os.path.normpath(os.path.join(hier, a))
                    if raakt.match(vol) or raakt.match(os.path.realpath(vol)):      # realpath: gestart via een snelkoppeling
                        return bezig
                begin = startmap(p)
                for a in argumenten(tekst) if begin else []:
                    # Het proces kan zijn weggelopen uit de map. Het argument telt alleen als het daar echt bestaat.
                    vol = os.path.realpath(os.path.join(begin, a))
                    m = raakt.match(vol)
                    if m and vol[m.end():].strip("/\\") and (pad / vol[m.end():].strip("/\\")).exists():
                        return bezig
        except (FileNotFoundError, ProcessLookupError, NotADirectoryError):
            continue           # proces is net gestopt
    if onleesbaar and ONLEESBAAR_IS_TWIJFEL:
        return "gebruik niet te bepalen (draai als root)"
    return None


def lang(pad: Path) -> str:
    """Het pad zo dat Windows ook meer dan 260 tekens aankan. Zonder dit blijft een map met een diep bestand voor altijd staan."""
    vol = os.path.abspath(pad)
    if sys.platform != "win32" or vol.startswith("\\\\?\\"):
        return vol
    return "\\\\?\\UNC\\" + vol[2:] if vol.startswith("\\\\") else "\\\\?\\" + vol


def grootte(pad: Path) -> int:
    totaal = 0
    for wortel, mappen, bestanden in os.walk(lang(pad), onerror=lambda _e: None):
        for naam in bestanden:
            try:
                st = os.lstat(os.path.join(wortel, naam))
                if stat.S_ISREG(st.st_mode):
                    totaal += st.st_size
            except OSError:
                pass
    return totaal


def naar_prullenbak(pad: Path) -> Path | None:
    """Hernoem de worktree in één stap naar .weg2-<naam>.

    Lukt dat niet, dan is de map in gebruik (Windows, OneDrive) en blijft hij
    heel. Lukt het wel, dan is de worktree voor git al 'weg' en kan het wissen
    rustig en met herkansingen gebeuren. Nooit meer een half gewiste worktree
    met een geldige git-map (zoals git worktree remove op 11-12-2026 deed).
    """
    doel = pad.with_name(PRULLENBAK + pad.name)
    if doel.exists():
        return None
    try:
        os.rename(pad, doel)
    except OSError:
        return None
    # Begon er net op dit moment iets in de map? /proc wijst dan al naar de nieuwe naam. Zet hem terug.
    if in_gebruik(doel):
        os.rename(doel, pad)
        return None
    return doel


def heeft_lang_pad(pad: Path) -> bool:
    if sys.platform != "win32":
        return False
    extra = len(lang(pad)) - len(os.path.abspath(pad))
    return any(len(os.path.join(wortel, n)) - extra >= 260 for wortel, mappen, bestanden in os.walk(lang(pad)) for n in mappen + bestanden)


def wis(pad: Path, pogingen: int = 3) -> bool:
    """Wis een map uit de prullenbak; alleen-lezen bestanden (git) eerst schrijfbaar."""
    def zet_schrijfbaar(functie, naam, _fout):
        try:
            os.chmod(naam, stat.S_IWRITE)
            functie(naam)
        except OSError:
            pass

    for poging in range(pogingen):
        shutil.rmtree(lang(pad), onerror=zet_schrijfbaar)
        if not os.path.exists(lang(pad)):
            return True
        time.sleep(5 * (poging + 1))
    return False


def staat_al_in(basis: str, pad: Path) -> bool:
    """Squash-merge: elk bestand dat deze tak veranderde, is in de hoofdtak precies gelijk."""
    r = git(["diff", "--name-only", "-z", "--no-renames", f"{basis}...HEAD"], pad)
    namen = [n for n in r.stdout.split("\0") if n]
    if r.returncode != 0 or not namen or len(namen) > 500:
        return False
    return git(["diff", "--quiet", basis, "HEAD", "--", *namen], pad).returncode == 0


def kostbaar_in(pad: Path) -> list[str] | None:
    """Genegeerde bestanden die met de werkmap voorgoed weg zouden zijn. None: niet te bepalen."""
    r = git(["ls-files", "--others", "--ignored", "--exclude-standard", "-z"], pad)
    if not volledig(r):
        return None
    return [n for n in r.stdout.split("\0") if n and (n.endswith("/") or KOSTBAAR.search(n) and not HERMAAKBAAR.search(n))]   # een naam met / aan het eind is een eigen git-repo


def verzwegen_in(pad: Path) -> str | None:
    """Werk dat `git status` niet noemt: bestanden die hij moet overslaan, en wat er in een submodule staat."""
    r = git(["ls-files", "-v", "-z"], pad)
    if not volledig(r):
        return "git kan niet alles lezen"
    for regel in r.stdout.split("\0"):
        # kleine letter = assume-unchanged, S = skip-worktree; staat het niet op schijf, dan is er niets te verliezen
        if regel[:1] and (regel[0].islower() or regel[0] == "S") and os.path.lexists(lang(pad / regel[2:])):
            return f"git slaat wijzigingen over in: {regel[2:]}"
    if (pad / ".gitmodules").exists():
        r = git(["submodule", "status"], pad)
        if not volledig(r) or any(x and not x.startswith("-") for x in r.stdout.splitlines()):
            return "er staat een submodule in; kijk daar zelf"
    return None


def beoordeel(wt: dict, repo: Path, basis: str, nu: float) -> tuple[bool, str]:
    pad = Path(wt["worktree"])
    if "locked" in wt:
        return False, "vergrendeld"
    if not pad.exists():
        return False, "map bestaat niet meer (prune ruimt hem op)"
    rust = (nu - laatst_aangeraakt(pad)) / 3600
    if rust < UREN_RUST:
        return False, f"aangeraakt {rust:.1f} uur geleden"
    st = git(["status", "--porcelain", "--untracked-files=normal"], pad)
    if not volledig(st):
        return False, "git kan niet alles lezen"
    if st.stdout.strip():
        return False, "ongecommitte wijzigingen"
    voor = git(["rev-list", "--count", f"{basis}..HEAD"], pad)
    if voor.returncode != 0:
        return False, "voorsprong onbekend"
    aantal = int(voor.stdout.strip() or "0")
    if aantal > 0 and not staat_al_in(basis, pad):
        return False, f"{aantal} commits niet in {basis}"
    stil = verzwegen_in(pad)
    if stil:
        return False, stil
    weg = kostbaar_in(pad)
    if weg is None:
        return False, "genegeerde bestanden niet te lezen"
    if weg:
        return False, f"er staat nog iets in dat niet in git zit: {weg[0]}"
    bezig = in_gebruik(pad)
    if bezig:
        return False, bezig
    return True, f"klaar ({rust:.0f} uur rust)"


def ruim_repo(repo: Path, args, hier: Path, nu: float) -> dict:
    """Ruim alle worktrees van één repo op (niet de hoofdcheckout zelf)."""
    teller = {"weg": 0, "vrij": 0, "blijven": 0, "bezet": 0, "rest": 0}
    # Lukt ophalen niet (geen netwerk, wachtwoordvraag), dan rekenen we met de
    # laatst bekende origin/main. Dat is veilig: die loopt hooguit achter.
    if git(["config", "--get", "remote.origin.url"], repo).stdout.strip():
        git(["fetch", "--quiet", "origin"], repo, tijd=60)
    basis = hoofdtak(repo)

    mappen = {(repo / ".claude" / "worktrees").resolve()}
    for wt in worktrees(repo):
        if "bare" in wt or "worktree" not in wt:
            continue
        pad = Path(wt["worktree"]).resolve()
        if pad == repo.resolve():
            continue
        mappen.add(pad.parent)
        if pad == hier or pad in hier.parents:
            ok, reden = False, "deze sessie draait hier"
        elif TEMP in pad.parents:
            ok, reden = False, "kladmap van een sessie (in %TEMP%)"
        elif basis is None:
            ok, reden = False, "hoofdtak niet te bepalen"
        else:
            ok, reden = beoordeel(wt, repo, basis, nu)
        if not ok:
            teller["blijven"] += 1
            if args.uitleg:
                print(f"  blijft  {pad}: {reden}")
            continue
        bytes_ = grootte(pad)
        if args.proef:
            teller["weg"] += 1
            teller["vrij"] += bytes_
            if args.uitleg:
                print(f"  zou weg {pad}: {reden}, {bytes_ / 1e6:.0f} MB")
            continue
        if naar_prullenbak(pad) is None:
            teller["blijven"] += 1
            teller["bezet"] += 1
            if args.uitleg:
                print(f"  blijft  {pad}: in gebruik")
            continue
        teller["weg"] += 1
        teller["vrij"] += bytes_
        if args.uitleg:
            print(f"  weg     {pad}: {reden}, {bytes_ / 1e6:.0f} MB")

    if not args.proef:
        # Wis de prullenbak, ook wat een vorige ronde liet staan.
        for m in mappen:
            if not m.is_dir():
                continue
            for kind in m.iterdir():
                if not kind.is_dir() or not kind.name.startswith((PRULLENBAK, OUDE_REST)):
                    continue
                if kind.name.startswith(OUDE_REST) and heeft_lang_pad(kind):
                    teller["rest"] += 1
                    if args.uitleg:
                        print(f"  blijft  {kind}: rest van een oude versie met heel lange paden; kijk er zelf in en haal hem dan weg")
                elif in_gebruik(kind) or not wis(kind):
                    teller["rest"] += 1
        git(["worktree", "prune"], repo)
    return teller


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ja", action="store_true", help="echt opruimen; zonder deze vlag laat hij alleen zien wat weg kan")
    ap.add_argument("--proef", action="store_true", help="niets verwijderen, ook niet met --ja (dit is al de standaard)")
    ap.add_argument("--uitleg", action="store_true", help="per worktree de reden tonen")
    ap.add_argument("--log", type=Path, help="schrijf de uitkomst ook met datum in dit bestand")
    ap.add_argument("--repo", type=Path, action="append",
                    help="repo om op te ruimen; mag vaker. Standaard: de repo van dit script")
    args = ap.parse_args()
    args.proef = args.proef or not args.ja

    hier = Path.cwd().resolve()
    nu = time.time()
    totaal = {"weg": 0, "vrij": 0, "blijven": 0, "bezet": 0, "rest": 0}
    gezien = set()
    for start in args.repo or [Path(__file__).resolve().parent]:
        if not start.exists():
            if args.uitleg:
                print(f"  bestaat niet: {start}")
            continue
        repo = hoofdrepo(start.resolve())
        if repo in gezien:
            continue
        gezien.add(repo)
        if args.uitleg:
            print(f"{repo}")
        for k, v in ruim_repo(repo, args, hier, nu).items():
            totaal[k] += v

    woord = "zou weg" if args.proef else "weg"
    extra = f", {totaal['blijven']} blijven"
    if totaal["bezet"]:
        extra += f" ({totaal['bezet']} in gebruik)"
    if totaal["rest"]:
        extra += f", {totaal['rest']} nog te wissen (volgende ronde; --uitleg toont wat op jou wacht)"
    uitkomst = f"{totaal['weg']} {woord}, {totaal['vrij'] / 1e9:.1f} GB vrij{extra}"
    if args.proef and totaal["weg"]:
        uitkomst += ". Niets verwijderd; met --ja ruimt hij echt op"
    if sys.stdout:
        print(uitkomst)
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        with args.log.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')} {uitkomst}\n")
    return 0


def log_fout(tekst: str) -> None:
    """Zonder console (Geplande taak) is de log de enige plek voor een fout."""
    if "--log" in sys.argv:
        try:
            pad = Path(sys.argv[sys.argv.index("--log") + 1])
            with pad.open("a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M')} FOUT {tekst}\n")
        except (OSError, IndexError):
            pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if e.code not in (0, None):
            log_fout(str(e.code))
        raise
    except Exception as e:  # noqa: BLE001 - alles naar de log, dan opnieuw gooien
        log_fout(f"{type(e).__name__}: {e}")
        raise
