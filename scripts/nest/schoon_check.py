"""Blijft een repo schoon? Alles wat vanzelf draait of tijdelijk is, heeft een doel, een eigenaar, een lezer en een einddatum.

  python schoon_check.py <projectmap>

Register: schoonhouden.json in de projectmap. Leest alleen, en alleen bestanden die in git staan.
"""
# bouwsteen: schoonhouden/schoon-check 1.6.0  (bron: github.com/koekoekai/bouwstenen, schoonhouden)
from __future__ import annotations

import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

REGISTER = "schoonhouden.json"
VELDEN = ("wat", "doel", "eigenaar", "lezer", "einddatum")
MAX_VOORUIT = 370   # een einddatum is een moment om opnieuw te kijken, geen 'ooit'
# Bestanden die bijna altijd een geheim zijn, en tokens met een vaste vorm. De waarde zelf komt nooit in beeld.
GEHEIM_BESTAND = re.compile(r"(?i)(?:^|/)(?:\.env(?:\.(?!voorbeeld$|example$|sample$|template$|dist$)[\w.-]+)?|id_(?:rsa|dsa|ecdsa|ed25519)|[^/]+\.(?:pfx|p12|kdbx|jks|ppk))$")
# Per soort het vaste stuk tekst en het patroon. Eerst zoeken naar het vaste stuk: dat is tien keer zo snel als alles in één patroon.
GEHEIM = [(vast, re.compile(p, re.A)) for vast, p in (
    ("PRIVATE KEY-----", r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----[\s\\nr\"'+]*(?P<s>[A-Za-z0-9+/=]{40,})"),
    *((f"gh{c}_", rf"\b(?P<s>gh{c}_[A-Za-z0-9]{{36,}})\b") for c in "pousr"), ("github_pat_", r"\b(?P<s>github_pat_\w{50,})\b"), ("glpat-", r"\b(?P<s>glpat-[\w-]{20,})(?![\w-])"),
    ("npm_", r"\b(?P<s>npm_[A-Za-z0-9]{36})\b"), ("hf_", r"\b(?P<s>hf_[A-Za-z0-9]{34})\b"), ("AKIA", r"\b(?P<s>AKIA[0-9A-Z]{16})\b"),
    ("AIza", r"\b(?P<s>AIza[\w-]{35})(?![\w-])"), ("GOCSPX-", r"\b(?P<s>GOCSPX-[\w-]{28})(?![\w-])"), ("xox", r"\b(?P<s>xox[abprs]-[\w-]{20,})(?![\w-])"),
    ("sk-ant-", r"\b(?P<s>sk-ant-[\w-]{30,})(?![\w-])"), ("sk-proj-", r"\b(?P<s>sk-proj-[\w-]{30,})(?![\w-])"),
    ("hooks.slack.com/services/", r"hooks\.slack\.com/services/(?P<s>T\w{8,}/B\w{8,}/\w{20,})\b"),
    ("live_", r"\b(?P<s>(?:[sr]k_live_\w{20,}|live_[A-Za-z0-9]{30,}))\b"),
    ("://", r"\b(?:postgres(?:ql)?|mysql|mariadb|mssql|mongodb|rediss?|amqps?|https?|s?ftp|smtps?)(?:\+\w+)?://[^\s:/@'\"]{0,60}:(?P<w>[^\s:/@'\"{}<>*]{8,80})@(?P<h>[\w-]+(?:\.[\w-]+)+)"))]
VERZONNEN = re.compile(r"(?i:example|voorbeeld|xxxx)|0123456|1234567|abcdef|ABCDEF")
INVULPLEK = re.compile(r"(?i)^(?:pass(?:word|wd|wort)?|wachtwoord|geheim|secret)[\d!]*$|^\$\w+$|^%.*%$|^\[.*\]$")
# Alleen deze programmanamen komen op het scherm. De rest van een opdracht nooit: elk los woord kan een wachtwoord zijn.
PROGRAMMA = frozenset("""apt-get awk aws az backup borg cat certbot chown cp curl date dd docker docker-compose du echo find flock git gpg grep gunzip gzip
    journalctl kill logger logrotate mail mariadb mariadb-dump mongodump mv mysql mysqlcheck mysqldump nginx nice node npm nvme openssl pg_dump pg_dumpall php
    pip podman psql python python3 rclone redis-cli rm rsync run-parts scp sed sendmail sh sha256sum sleep sqlite3 ssh sshpass sudo systemctl systemd-run tar
    test timeout touch truncate unzip wget xz zfs zip zpool""".split())
CRONPLEK = re.compile(r"(?:^|/)cron(?:tab|\.d/|\.daily/|\.weekly/|\.hourly/)|\.cron$")
EIGEN_PC = re.compile(r"(?i)^(?:127\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)|(?:^|\.)(?:example|voorbeeld)\.|\.(?:example|test|invalid|local|localhost)$")
MAX_LEES = 2_000_000
# `rev-list --all` telt ook de HEAD van elke andere werkmap mee. Opruimcode denkt dan dat een commit al ergens anders bewaard is.
WISSEN = re.compile(r"""rmtree|\brm\s+-\w*r|worktree\W+(?:remove|prune)""")
ALLE_HEADS = re.compile(r"""rev-list\b.*(?<![\w-])--all(?![\w-])""")  # bewust alle werkmappen: dit is het zoekpatroon zelf
AFVAL = re.compile(r"(?i)(?:^|/)(?:thumbs\.db|\.ds_store|nohup\.out|core\.\d+)$|\.(?:bak|tmp|orig|rej|swp|log|pyc|sqlite3?|db)$|(?:^|/)(?:__pycache__|node_modules|\.venv|venv)/")


def bestanden(map_: Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(map_), "ls-files", "-z"], capture_output=True)
    if r.returncode:
        raise SystemExit(f"{map_}: git kan de bestanden niet noemen ({(r.stderr.decode('utf-8', 'replace').strip().splitlines() or ['geen uitleg'])[-1]})")
    return [b for b in r.stdout.decode("utf-8", "replace").split("\0") if b]


def lees(pad: Path) -> str:
    try:
        return pad.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def botsing_in(tekst: str) -> int | None:
    """Regelnummer van een botsing (merge conflict) die half is opgelost: het begin- en eindteken staan er nog."""
    begin = plek = None
    for teken in (r"^<{7} ", r"^={7}\r?$", r"^>{7} "):      # na elkaar zoeken: één patroon voor alle drie loopt vast op een raar bestand
        m = re.compile(teken, re.M).search(tekst, plek or 0)
        if not m:
            return None
        begin, plek = (m.start() if begin is None else begin), m.end()
    return tekst.count("\n", 0, begin) + 1


def inhoud_van(pad: Path) -> tuple[str, bool]:
    """(inhoud, is het een binair bestand). Ook binair wordt gelezen: een geheim in een bouwbestand is net zo goed gelekt."""
    try:
        data = pad.read_bytes()
    except OSError:
        return "", False
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):      # zo schrijft Windows PowerShell soms met >
        return data.decode("utf-16", "replace"), False
    binair = b"\0" in data[:8000]
    return data.decode("latin-1" if binair else "utf-8", "replace"), binair


def alle_heads_in(naam: str, tekst: str) -> int | None:
    """Regelnummer van rev-list over alle refs zonder --single-worktree, in een script dat ook wist. Toetsen tellen niet.

    Bewust alle werkmappen? Zet op die regel het commentaar 'bewust alle werkmappen'.
    """
    kaal = naam.rsplit("/", 1)[-1]
    if not kaal.endswith((".py", ".sh", ".js", ".mjs", ".ts", ".php")) or kaal.startswith("test_") or ".test." in kaal or not WISSEN.search(tekst):
        return None
    return next((i for i, r in enumerate(tekst.split("\n"), 1)
                 if ALLE_HEADS.search(r) and not r.lstrip().startswith(("#", "//")) and "--single-worktree" not in r and "bewust alle werkmappen" not in r), None)


def geheim_in(tekst: str) -> int | None:
    """Regelnummer van het eerste echte token of de eerste privésleutel. Een duidelijk verzonnen waarde telt niet."""
    eerste = None
    for vast, patroon in GEHEIM:
        if vast not in tekst:
            continue
        for m in patroon.finditer(tekst):
            waarde, host = m[1], m.groupdict().get("h")
            if host:      # een wachtwoord in een adres: letters en cijfers, en niet voor een testserver
                echt = len(set(waarde)) >= 6 and re.search(r"\d", waarde) and re.search(r"[A-Za-z]", waarde) and not EIGEN_PC.search(host) and not INVULPLEK.search(waarde)
            else:
                echt = len(set(waarde)) >= 12
            if echt and not VERZONNEN.search(waarde) and (eerste is None or m.start() < eerste):
                eerste = m.start()
    return None if eerste is None else tekst.count("\n", 0, eerste) + 1


def planningen(map_: Path, namen: list[str], oud: dict[str, str] | None = None) -> list[str]:
    """Wat vanzelf draait: GitHub-workflows met een schema, systemd-timers en cronregels. In `oud` komt per oude naam de nieuwe."""
    uit = []
    for n in namen:
        kaal = n.rsplit("/", 1)[-1]
        if n.startswith(".github/workflows/") and re.search(r"^\s*-\s*cron:", lees(map_ / n), re.M):
            uit.append(n)
        elif kaal.endswith(".timer"):
            uit.append(n)
        elif CRONPLEK.search(n):
            for r in lees(map_ / n).splitlines():
                if re.match(r"\s*(?:@\w+|[\d*][\d*/,-]*(?:\s+[\w*][\w*/,-]*){4})\s+\S", r):
                    uit.append(f"{n}: {script_van(r)}")
                    if oud is not None:
                        oud[oude_naam(r)] = script_van(r)
    return uit


def oude_naam(regel: str) -> str:
    """Zo heette een cronregel zonder script tot schoon-check 1.4.0. Alleen om een bestaand register te herkennen; nooit tonen."""
    m = re.findall(r"[\w./-]+\.(?:py|sh|js|mjs|ts|php|rb|pl)\b", regel)
    return m[0].rsplit("/", 1)[-1] if m else re.sub(r"^\s*(?:@\w+|\S+(?:\s+\S+){4})\s+", "", regel).strip()[:60]


def script_van(regel: str) -> str:
    """De naam van het script in een cronregel; zo blijft de regel dezelfde als alleen de tijd verandert.

    Staat er geen script in, dan alleen een bekend programma en vier tekens om regels uit elkaar te houden. Nooit de opdracht zelf:
    daar kan een wachtwoord in staan, en raden aan welke optie je dat ziet, gaat altijd een keer mis.
    """
    m = re.findall(r"[\w./-]+\.(?:py|sh|js|mjs|ts|php|rb|pl)\b", regel)
    if m:
        return m[0].rsplit("/", 1)[-1]
    opdracht = re.sub(r"^\s*(?:@\w+|\S+(?:\s+\S+){4})\s+", "", regel).strip()
    return f"{programma_in(opdracht)} (cronregel {kort_nummer(opdracht)})"


def huidige_naam(wat: str, oud: dict[str, str], plekken: list[str] = ()) -> str:
    """De naam van een registerregel zoals hij in een melding mag staan.

    Tot schoon-check 1.4.0 stond bij een cronregel zonder script de hele opdracht in het register. Bestaat die regel nog, dan
    telt hij gewoon mee onder de veilige naam. Bestaat hij niet meer, dan kan er nog steeds een wachtwoord in staan.
    """
    plek, scheiding, job = wat.partition(": ")
    if not scheiding or not (plek == "cron" or plek in plekken or CRONPLEK.search(plek)):
        return wat
    if job in oud:
        return f"{plek}: {oud[job]}"
    if re.fullmatch(r"[\w.-]+\.(?:py|sh|js|mjs|ts|php|rb|pl)|[\w.-]+ \(cronregel [0-9a-f]{4}\)", job):
        return wat
    return f"{plek}: {programma_in(job)} (oude registerregel {kort_nummer(job)})"


def programma_in(opdracht: str) -> str:
    return next((k for x in opdracht.split() if (k := x.rsplit("/", 1)[-1]) in PROGRAMMA), "opdracht")


def kort_nummer(opdracht: str) -> str:
    """Vier tekens om regels uit elkaar te houden; te kort om een wachtwoord mee te raden."""
    return hashlib.sha256(opdracht.encode()).hexdigest()[:4]


def per_job(wat: str, plekken: list[str]) -> tuple[str, str]:
    """('plek', 'job') als de planning op een van de gelijke plekken staat, anders ('', wat)."""
    plek, _, job = wat.partition(": ")
    return (plek, job) if job and plek in plekken else ("", wat)


def ontbrekende_plekken(wat: set[str], plekken: list[str]) -> list[str]:
    """Jobs die niet op elke plek staan die gelijk hoort te zijn, met de plek die mist."""
    waar: dict[str, set[str]] = {}
    for plek, job in (per_job(w, plekken) for w in wat):
        if plek:
            waar.setdefault(job, set()).add(plek)
    return [f"{job}: staat in {' en '.join(p for p in plekken if p in er)}, maar niet in {' en '.join(p for p in plekken if p not in er)}"
            for job, er in sorted(waar.items()) if len(er) < len(plekken)]


def datum(t: object) -> date | None:
    m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", str(t))
    try:
        return date(int(m[3]), int(m[2]), int(m[1])) if m else None
    except ValueError:
        return None


def controleer(map_: Path, vandaag: date) -> list[str]:
    namen, fouten = bestanden(map_), []
    try:
        reg = json.loads((map_ / REGISTER).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"{REGISTER} ontbreekt"]
    except json.JSONDecodeError as e:
        return [f"{REGISTER} is geen geldige JSON: regel {e.lineno}"]
    regels, plekken = reg.get("regels", []), reg.get("zelfde_planning", [])
    vrij = lambda n: any(fnmatch.fnmatch(n, p) for p in reg.get("mag_blijven", {}))  # noqa: E731
    oud: dict[str, str] = {}
    draait = list(dict.fromkeys(planningen(map_, [n for n in namen if not vrij(n)], oud)))   # een testopname van een crontab draait niet
    regels = [{**r, "wat": huidige_naam(r["wat"], oud, plekken)} if r.get("wat") else r for r in regels]
    for i, r in enumerate(regels, 1):
        wat = per_job(r.get("wat") or f"regel {i}", plekken)[1]   # een job op drie gelijke plekken is een punt, geen drie
        leeg = [v for v in VELDEN if not str(r.get(v) or "").strip()]
        if leeg:
            fouten.append(f"{wat}: {', '.join(leeg)} ontbreekt in {REGISTER}")
        elif re.match(r"(?i)\s*(geen|onbekend)\b", str(r["lezer"])):
            fouten.append(f"{wat}: geen bekende lezer; zoek hem op, en verwijder nooit alleen om dit punt")
        if r.get("einddatum"):
            dag = datum(r["einddatum"])
            if dag is None:
                fouten.append(f"{wat}: einddatum is geen dd-mm-jjjj")
            elif dag < vandaag:
                fouten.append(f"{wat}: einddatum {r['einddatum']} is voorbij; verlengen met reden, of weghalen")
            elif (dag - vandaag).days > MAX_VOORUIT:
                fouten.append(f"{wat}: einddatum ligt meer dan een jaar vooruit")
    fouten = list(dict.fromkeys(fouten))
    bekend = {r.get("wat") for r in regels}
    fouten += [f"draait vanzelf, maar staat niet in {REGISTER}: {p}" for p in draait if p not in bekend]
    fouten += ontbrekende_plekken({w for w in bekend if w} | set(draait), plekken)
    for wat in bekend:
        if wat and re.search(r"\.timer$|\.cron|crontab|^\.github/workflows/", wat) and wat not in draait:
            fouten.append(f"staat in {REGISTER}, maar draait niet meer: {wat}")
    mag = reg.get("mag_blijven", {})
    for patroon, reden in mag.items():
        if len(str(reden).strip()) < 10:
            fouten.append(f"mag_blijven '{patroon}' heeft geen echte reden")
    max_mb = reg.get("max_mb", 5)

    def kijk(n: str) -> tuple[str, float, int | None, int | None, int | None]:
        try:
            grootte = (map_ / n).stat().st_size
        except OSError:
            return n, 0, None, None, None
        tekst, binair = inhoud_van(map_ / n) if grootte <= MAX_LEES else ("", True)
        return n, grootte / 1e6, geheim_in(tekst), None if binair else botsing_in(tekst), None if binair else alle_heads_in(n, tekst)

    lezen = []
    for n in namen:
        if vrij(n):
            continue
        if GEHEIM_BESTAND.search(n):
            fouten.append(f"geheim bestand in git: {n} (haal het weg en vervang het geheim; uit de geschiedenis is het niet weg)")
        elif AFVAL.search(n):
            fouten.append(f"hoort niet in git: {n}")
        else:
            lezen.append(n)
    with ThreadPoolExecutor(16) as werkers:      # de tijd zit in het openen van bestanden, zeker met een virusscanner
        for n, mb, geheim, botsing, heads in werkers.map(kijk, lezen):
            if botsing:
                fouten.append(f"half opgeloste botsing: {n} regel {botsing}")
            if heads:
                fouten.append(f"opruimcode telt de HEAD van elke werkmap mee: {n} regel {heads} (zet --single-worktree bij 'rev-list --all')")
            if geheim:
                fouten.append(f"lijkt een echt geheim: {n} regel {geheim} (vervang het geheim bij de dienst; een testwaarde zet je met reden bij mag_blijven)")
            if mb > max_mb:
                fouten.append(f"groot bestand in git ({mb:.0f} MB, grens {max_mb}): {n}")
    return fouten


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    fouten = controleer(Path(argv[0]), date.today())
    for f in fouten:
        print("FOUT ", f)
    print("GOED: schoon" if not fouten else f"{len(fouten)} punt(en)")
    return int(bool(fouten))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
