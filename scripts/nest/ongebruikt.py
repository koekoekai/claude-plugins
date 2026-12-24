"""Wat heeft geen waarde meer? Wijst bestanden aan die nergens genoemd worden en lang stil liggen. Verwijdert nooit iets.

  python ongebruikt.py <projectmap> [--dagen 90] [--json]

Een treffer is een vraag, geen bewijs: namen die een script zelf samenstelt, ziet deze zoeker niet.
Wat bewust blijft, zet je met een reden in schoonhouden.json onder "mag_blijven".
"""
# bouwsteen: schoonhouden/ongebruikt 1.0.0  (bron: github.com/koekoekai/bouwstenen, schoonhouden)
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
import time
from pathlib import Path

# Hebben uit zichzelf waarde, of worden gevonden door een programma en niet door een verwijzing.
VAST = re.compile(r"(?i)(?:^|/)(?:[^/]*licen[sc]e|README|CHANGELOG|SECURITY|ARCHITECTUUR|CLAUDE|AGENTS|VISIE|Dockerfile|Makefile|conftest\.py|__init__\.py|__main__\.py|index\.\w+|main\.\w+|package(?:-lock)?\.json|robots\.txt|favicon\.\w+)[^/]*$|^\.|/\.|(?:^|/)tests?/|[._-](?:test|spec)\.\w+$|(?:^|/)test_[^/]+$|^docs/|\.(?:service|timer)$")
WOORD = re.compile(r"[\w][\w.-]*[\w]|\w")
MAX_LEES = 2_000_000


def git(map_: Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(map_), *a], capture_output=True)
    if r.returncode:
        raise SystemExit(f"{map_}: git {a[0]} lukt niet")
    return r.stdout.decode("utf-8", "replace")


def laatst_gewijzigd(map_: Path) -> dict[str, int]:
    uit: dict[str, int] = {}
    tijd = 0
    for regel in git(map_, "-c", "core.quotepath=off", "log", "--no-renames", "--name-only", "--format=@%ct").splitlines():
        if re.fullmatch(r"@\d+", regel):
            tijd = int(regel[1:])
        elif regel:
            uit.setdefault(regel, tijd)
    return uit


def zoek(map_: Path, dagen: int, nu: float) -> list[dict]:
    namen = [n for n in git(map_, "ls-files", "-z").split("\0") if n]
    try:
        mag = json.loads((map_ / "schoonhouden.json").read_text(encoding="utf-8")).get("mag_blijven", {})
    except (OSError, json.JSONDecodeError):
        mag = {}
    genoemd: dict[str, set[str]] = {}
    for n in namen:
        pad = map_ / n
        try:
            if pad.stat().st_size > MAX_LEES:
                continue
            data = pad.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4000]:
            continue
        for w in set(WOORD.findall(data.decode("utf-8", "replace"))):
            genoemd.setdefault(w, set()).add(n)
    tijden, uit = laatst_gewijzigd(map_), []
    for n in namen:
        stil = int((nu - tijden.get(n, nu)) // 86400)
        if stil < dagen or VAST.search(n) or any(fnmatch.fnmatch(n, p) for p in mag):
            continue
        kaal = n.rsplit("/", 1)[-1]
        stam = kaal.rsplit(".", 1)[0]
        if any(genoemd.get(w, set()) - {n} for w in (kaal, stam)):
            continue
        uit.append({"bestand": n, "dagen_stil": stil, "kb": round((map_ / n).stat().st_size / 1000, 1) if (map_ / n).exists() else 0})
    return sorted(uit, key=lambda d: -d["kb"])


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("map", type=Path)
    p.add_argument("--dagen", type=int, default=90)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    uit = zoek(a.map, a.dagen, time.time())
    if a.json:
        print(json.dumps(uit, ensure_ascii=False, indent=1))
        return 0
    for d in uit:
        print(f"  {d['kb']:>9.1f} kB  {d['dagen_stil']:>4} dagen stil  {d['bestand']}")
    print(f"{len(uit)} kandidaten, {sum(d['kb'] for d in uit) / 1000:.1f} MB. Nergens genoemd en {a.dagen} dagen stil. Niets verwijderd.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
