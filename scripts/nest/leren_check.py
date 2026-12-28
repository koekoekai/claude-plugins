# bouwsteen: leren/leer-check 1.5.1  (bron: github.com/koekoekai/bouwstenen, leren)
"""De leerfundering: elke agent en elke oplossing met AI staat in leren.json, met waar de uitkomst vandaan komt, de meetset,
de lus, de modelkeuze, de lessen en vaardigheden, en de laatste meting. Geldt voor elk project dat een taalmodel aanroept, in elke taal.

  python scripts/nest/leren_check.py .            # klopt het register, en staat elke AI-aanroep erin?
  python scripts/nest/leren_check.py . --zoek     # alleen tonen waar AI wordt aangeroepen
  python scripts/nest/leren_check.py . --concept  # een eerste leren.json op het scherm: wat de code laat zien, de rest leeg

Zonder register en zonder AI-aanroep is er niets te doen. Vindt de controle wel een aanroep, dan moet die bij een oplossing horen.
Tot 'streng_vanaf' in leren.json is elk punt een waarschuwing, daarna een fout. Draait vanuit algemeen_check.py als onderdeel 'leren'.
"""
# Sinds 1.1.0 ook: waar de context vandaan komt (met een nulmeting), waar de agent zijn eigen ervaring vandaan haalt, en waar zijn
# vaardigheden staan (elk met bewijs, een test en een ja van een mens). Die drie hebben een eigen inlooptijd, tot FUNDERING_STRENG.
# Sinds 1.5.0 ook: de test die laat zien dat een goedgekeurde les echt in de prompt komt ('lessen_proef'), met dezelfde inlooptijd.
from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

INGEVOERD = date(2026, 12, 26)     # de dag dat leren een algemene regel werd
MAX_INLOOP = 60                    # zo lang waarschuwt de controle hooguit, ook zonder register
MAX_OUD = 90                       # dagen: daarna zegt een meting niets meer (zelfde grens als leren/modelkeuze)
MIN_REDEN = 15
FUNDERING = date(2026, 12, 26)     # de dag dat context, ervaring en vaardigheden erbij kwamen
FUNDERING_STRENG = FUNDERING + timedelta(days=MAX_INLOOP)      # tot dan zijn die punten een waarschuwing, in elk project
MET_CONTEXT = ("agent", "prompt", "workflowstap", "classificatie", "extractie", "samenvatting")     # krijgen tekst mee
MAX_BESTAND = 2_000_000
SOORTEN = ("agent", "prompt", "workflowstap", "herkenner", "voorspeller", "classificatie", "extractie", "samenvatting")
_NAAM = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
_BOUWSTEEN = re.compile(r"bouwsteen:\s*([a-z0-9-]+(?:/[a-z0-9-]+)+)")
# Wat een aanroep van een taalmodel verraadt. Een bestand dat het toch niet is, noem je in 'niet_ai' met een reden.
_AI = re.compile(
    r"api\.anthropic\.com|api\.openai\.com|generativelanguage\.googleapis\.com|api\.mistral\.ai|openai\.azure\.com|bedrock-runtime"
    r"|/chat/completions(?![-/\w])|[\"']anthropic-version[\"']|:11434\b"
    r"|^[ \t]*(?:import|from)[ \t]+(?:[\w.]+[ \t]*,[ \t]*)*"
    r"(?:anthropic|openai|ollama|mistralai|litellm|cohere|vertexai|langchain_anthropic|langchain_openai|google\.generativeai|google\.genai|claude_agent_sdk|claude_code_sdk"
    r"|transformers|sentence_transformers|onnxruntime|llama_cpp|torch|tensorflow|gpt4all|ctransformers|mlx_lm)\b"       # lokaal model (1.3.0)
    r"|^[ \t]*from[ \t]+google[ \t]+import[ \t]+genai\b"
    r"|[\"'](?:@huggingface/transformers|@xenova/transformers|onnxruntime-(?:web|node)|node-llama-cpp|@mlc-ai/web-llm)(?:/[\w./-]*)?[\"']"
    r"|\bInferenceSession\.create\(|\bnew[ \t]+InferenceSession\("
    r"|[\"']@anthropic-ai/[\w-]+[\"']|[\"']@ai-sdk/[\w-]+[\"']|(?:\bfrom|\brequire\(|\bimport\()\s*[\"']openai[\"']"
    r"|github\.com/anthropics/anthropic-sdk-go|github\.com/openai/openai-go|\bAzure\.AI\.OpenAI\b|\bcom\.anthropic\.\w"
    r"|\bmaak_agent\(|\bmaakAgent\(|\bclaudeCli\(", re.M)
_OLLAMA = re.compile(r"/api/(?:chat|generate)\b(?![-/\w])")     # telt alleen in een bestand dat ook 'ollama' noemt
_BROWSER = re.compile(r"\bdocument\.|\bwindow\.")
_DENKT = ("ai/gateway", "ai/claude-koppeling", "ai/eigen-account", "agent/kern", "agent/toollus", "agent/leren", "agent/fundament")   # kopieën die zelf een model aanroepen
_GEREEDSCHAP = _DENKT + ("leren/", "interne-agent/")            # alleen kopieën hiervan tellen niet zelf als aanroep
_TEKST = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".php", ".cs", ".go", ".rb", ".java", ".kt", ".swift", ".sh", ".ps1")
_SLA_OVER = re.compile(r"(^|/)(node_modules|vendor|\.venv|venv|\.git|scripts/nest|tests?|__tests__|fixtures)(/|$)"
                       r"|(^|/)test_[^/]*$|\.(test|spec)\.[a-z]+$|_test\.[a-z]+$")


def datum(t: object) -> date | None:
    try:
        return datetime.strptime(str(t), "%d-%m-%Y").date()
    except ValueError:
        return None


def bestanden(map_: Path) -> list[str]:
    try:
        r = subprocess.run(["git", "-C", str(map_), "ls-files", "-z"], capture_output=True)
        if r.returncode == 0:
            return sorted(n for n in r.stdout.decode("utf-8", "replace").split("\0") if n)
    except OSError:
        pass
    alle = (p.relative_to(map_).as_posix() for p in map_.rglob("*") if p.is_file())
    return sorted(n for n in alle if not re.search(r"(^|/)(\.git|node_modules|\.venv|venv)/", n))


def _lees(pad: Path) -> str:
    try:
        return pad.read_text(encoding="utf-8", errors="replace") if pad.stat().st_size <= MAX_BESTAND else ""
    except OSError:
        return ""


def _zonder_ext(pad: str) -> str:
    return re.sub(r"\.(?:[cm]?js|php|py|ts)$", "", pad)


def _roept_aan(tekst: str) -> bool:
    return bool(_AI.search(tekst) or ("ollama" in tekst.lower() and _OLLAMA.search(tekst)))


def zoek_ai(map_: Path, namen: list[str]) -> tuple[list[str], set[str]]:
    """(bestanden met een AI-aanroep, alle bouwstenen waarvan een kopie met markerregel in de code van het project staat).
    Een kopie van de gateway, de Claude-koppeling, de agentkern of een bouwsteen van leren is gereedschap: die telt niet zelf als
    aanroep. Wie zo'n kopie inlaadt, roept wel een taalmodel aan. Elk ander bestand telt gewoon mee, ook met een markerregel.
    Bekende grens: of een markerregel echt bij een kopie uit Nest hoort, ziet deze controle niet; dat doet bouwstenen_check.py."""
    ai, markers, stammen, kopieen, kandidaten = set(), set(), set(), set(), []
    for n in namen:
        if not n.endswith(_TEKST) or _SLA_OVER.search(n):
            continue
        tekst = _lees(map_ / n)
        kop = _BOUWSTEEN.findall("\n".join(tekst.splitlines()[:15]))
        markers.update(kop)
        if any(k.startswith(_GEREEDSCHAP) for k in kop):
            # Een schermonderdeel (het chipje van de koppeling) roept zelf niets aan: wie dat inlaadt, telt niet.
            if any(k.startswith(_DENKT) for k in kop) and (_roept_aan(tekst) or not _BROWSER.search(tekst)):
                stammen.add(re.escape(Path(n).name.split(".")[0]))
                kopieen.add(_zonder_ext(n))
            continue
        kandidaten.append(n)
        if _roept_aan(tekst):
            ai.add(n)
    if stammen:
        st = "|".join(sorted(stammen))
        alle = {_zonder_ext(n) for n in namen}
        laadt = re.compile(rf"^[ \t]*(?:import|from)[ \t]+(?P<kaal>(?:{st}))\b(?![ \t]*\.)"
                           rf"|^[ \t]*(?:import|from)[ \t]+\.*(?:[\w.]+\.)?(?:{st})\b"
                           rf"|^[ \t]*from[ \t]+[\w.]+[ \t]+import[ \t]+(?:\w+[ \t]*,[ \t]*)*(?:{st})\b"
                           rf"|(?:\bfrom|\bimport|\brequire(?:_once)?\s*\(?)\s*[\"'](?P<pad>(?:[./\w-]*/)?(?:{st})(?:\.[cm]?js|\.php)?)[\"']", re.M)

        def laadt_kopie(n: str) -> bool:
            # Sinds 1.1.1: een pad dat met ./ of ../ begint, wijst één bestand aan. Staat dat bestand in het project en is het geen
            # kopie (kern.mjs van iets anders), dan is het geen taalmodel. Bestaat het niet, of is het pad niet relatief, dan telt
            # het zoals voorheen: bij twijfel is het een aanroep.
            for m in laadt.finditer(_lees(map_ / n)):
                if m.group("kaal"):
                    # Sinds 1.2.0: `import gateway` in Python laadt eerst het bestand in de eigen map. Staat daar een eigen
                    # gateway.py dat geen kopie is, dan is dat geen taalmodel.
                    buur = posixpath.join(posixpath.dirname(n), m.group("kaal"))
                    if buur in alle and buur not in kopieen and n.endswith(".py"):
                        continue
                    return True
                pad = m.group("pad")
                if not pad or not pad.startswith(("./", "../")):
                    return True
                doel = _zonder_ext(posixpath.normpath(posixpath.join(posixpath.dirname(n), pad)))
                if doel in kopieen or doel not in alle:
                    return True
            return False

        ai.update(n for n in kandidaten if n not in ai and laadt_kopie(n))
    return sorted(ai), markers


def _regex(patroon: str) -> re.Pattern:
    """Een pad met * (binnen één map), ** (ook dieper) en ?. Hoofdletters tellen, en [ is een gewoon teken: overal hetzelfde."""
    uit, i = "", 0
    while i < len(patroon):
        if patroon.startswith("**", i):
            uit, i = uit + ".*", i + 2
        elif patroon[i] == "*":
            uit, i = uit + "[^/]*", i + 1
        elif patroon[i] == "?":
            uit, i = uit + "[^/]", i + 1
        else:
            uit, i = uit + re.escape(patroon[i]), i + 1
    return re.compile(uit)


def _te_breed(patroon: str) -> bool:
    """Een patroon dat met een sterretje begint, dekt het hele project: dan valt elk nieuw AI-bestand er stil onder."""
    return "*" in patroon.split("/")[0] or "?" in patroon.split("/")[0]


def _bestaat(pad: str, namen: list[str]) -> bool:
    """Een bestand of map die in git staat, binnen het project. Niet de hoofdmap zelf, niet erbuiten."""
    pad = pad.strip().removeprefix("./").rstrip("/")
    if not pad or pad == "." or pad.startswith("/") or ":" in pad or "\\" in pad or ".." in pad.split("/"):
        return False
    return any(n == pad or n.startswith(pad + "/") for n in namen)


def _reden(x: object) -> bool:
    return isinstance(x, str) and len(x.strip()) >= MIN_REDEN


def _past(naam: str, patronen) -> bool:
    return any(isinstance(p, str) and not _te_breed(p) and _regex(p).fullmatch(naam) for p in patronen or [])


def _keuze(o: dict, veld: str, markers: set[str], namen: list[str], waar: str, zonder: str, ook: str = "", begin: str = "leren/") -> list[str]:
    """Een veld dat een bouwsteen noemt (met een kopie in het project), 'eigen: <pad>' dat bestaat, of '<zonder>: <reden>'.
    ook: een extra begin dat mag, met daarachter een naam (bijvoorbeeld 'hub: <project>'). begin: waarmee de bouwsteen begint."""
    w = o.get(veld)
    if not isinstance(w, str) or not w.strip():
        return [f"{waar}: '{veld}' ontbreekt (een bouwsteen die begint met {begin}, 'eigen: <pad>' of '{zonder}: <reden>')"]
    w = w.strip()
    if w.startswith("eigen:"):
        pad = w[6:].strip()
        return [] if _bestaat(pad, namen) else [f"{waar}: '{veld}' wijst naar '{pad}', maar dat bestaat niet als bestand of map in git"]
    if w.startswith(zonder + ":"):
        return [] if _reden(w[len(zonder) + 1:]) else [f"{waar}: '{veld}' staat op '{zonder}' zonder echte reden"]
    if ook and w.startswith("buiten de repo:"):      # lessen staan vaak in draaiende data, niet in git
        return [] if _reden(w[15:]) else [f"{waar}: '{veld}' staat buiten de repo zonder te zeggen waar en waarom"]
    if ook and w.startswith(ook + ":"):
        return [] if w[len(ook) + 1:].strip() else [f"{waar}: '{veld}' noemt '{ook}' zonder naam"]
    if not w.startswith(begin):
        return [f"{waar}: '{veld}' is '{w}'; kies een bouwsteen die begint met {begin}, 'eigen: <pad>' of '{zonder}: <reden>'"]
    return [] if w in markers else [f"{waar}: '{veld}' noemt {w}, maar er staat geen kopie met markerregel in het project. "
                                     f"Staat hij nog niet in de catalogus van Nest, kies dan 'eigen: <pad>' of '{zonder}: <reden>'"]


def oplossing_fouten(o: object, i: int, namen: list[str], markers: set[str], vandaag: date) -> list[str]:
    if not isinstance(o, dict):
        return [f"oplossing {i + 1}: is geen object"]
    naam = o.get("naam")
    waar = f"oplossing '{naam}'" if isinstance(naam, str) and naam else f"oplossing {i + 1}"
    uit = []
    if not isinstance(naam, str) or not _NAAM.fullmatch(naam):
        uit.append(f"{waar}: 'naam' is een korte naam uit de code (kleine letters, cijfers, streepjes)")
    if o.get("soort") not in SOORTEN:
        uit.append(f"{waar}: 'soort' is een van {', '.join(SOORTEN)}")
    patronen = o.get("waar")
    if not isinstance(patronen, list) or not patronen:
        uit.append(f"{waar}: 'waar' ontbreekt: de paden van de code van deze oplossing")
    else:
        for p in patronen:
            if isinstance(p, str) and _te_breed(p):
                uit.append(f"{waar}: 'waar' noemt '{p}': dat dekt het hele project. Begin met een map of een bestandsnaam")
            elif not _past_een(p, namen):
                uit.append(f"{waar}: 'waar' noemt '{p}', maar dat past op geen enkel bestand (hoofdletters tellen)")
    if not isinstance(o.get("eigenaar"), str) or not o["eigenaar"].strip():
        uit.append(f"{waar}: 'eigenaar' ontbreekt: wie beslist over een verbetering")
    zonder_uitkomst = "geen_uitkomst" in o
    if zonder_uitkomst and not _reden(o["geen_uitkomst"]):
        uit.append(f"{waar}: 'geen_uitkomst' vraagt een echte reden")
    if not zonder_uitkomst and not (isinstance(o.get("uitkomst"), str) and len(o["uitkomst"].strip()) >= 20):
        uit.append(f"{waar}: 'uitkomst' ontbreekt: waar komt het echte antwoord vandaan (klik, ticket, koers, steekproef)? "
                   "Zonder uitkomst onthoudt een oplossing lessen, maar leert hij niets")
    m = o.get("meetset")
    if not isinstance(m, str) or not m.strip():
        uit.append(f"{waar}: 'meetset' ontbreekt: het pad van de vaste meetset, of 'buiten de repo: <waar en waarom>'")
    elif m.strip().startswith("buiten de repo:"):
        if not _reden(m.strip()[15:]):
            uit.append(f"{waar}: 'meetset' staat buiten de repo zonder te zeggen waar en waarom")
    elif not _bestaat(m, namen):
        uit.append(f"{waar}: 'meetset' wijst naar '{m.strip()}', maar dat bestaat niet als bestand of map in git")
    if not zonder_uitkomst:
        uit += _keuze(o, "lus", markers, namen, waar, "geen")
    uit += _keuze(o, "modelkeuze", markers, namen, waar, "vast")
    uit += _keuze(o, "lessen", markers, namen, waar, "geen", ook="hub")
    g = o.get("gemeten")
    d = datum(g)
    if g in (None, ""):
        uit.append(f"{waar}: nog nooit gemeten ('gemeten' is leeg): draai de meetset en zet de datum erin")
    elif not d or d > vandaag:
        uit.append(f"{waar}: 'gemeten' is geen datum (dd-mm-jjjj) of ligt in de toekomst")
    elif (vandaag - d).days > MAX_OUD:
        uit.append(f"{waar}: de laatste meting is van {d:%d-%m-%Y}, ouder dan {MAX_OUD} dagen: meet opnieuw")
    return uit


_KOP = re.compile(r"\A\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_VAARDIGHEID = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
_ZELF_CODE = re.compile(r"[a-z]+[0-9]{0,2}(-[a-z]+[0-9]{0,2}){0,4}")
_ZELF_VERSIE = re.compile(r"[a-z]{0,4}[0-9]{1,4}(\.[0-9]{1,4}){0,2}")


def vaardigheid_fouten(tekst: str, naam: str, namen: list[str], vandaag: date, zelf_mag: frozenset = frozenset()) -> list[str]:
    """Wat er aan de kop van één vaardigheid ontbreekt. Zelfde regels als leren/vaardigheden-python (kop_fouten); een test houdt ze gelijk.
    Een vaardigheid telt pas met een naam, wanneer je hem gebruikt, voor welke agents, bewijs, een test en een ja van een mens."""
    m = _KOP.match(tekst)
    kop = {}
    for regel in (m.group(1).splitlines() if m else []):
        sleutel, sep, waarde = regel.partition(":")
        if sep and sleutel.strip() and not regel[:1].isspace():
            kop[sleutel.strip().lower()] = waarde.strip().strip("\"'")
    uit = []
    if not _VAARDIGHEID.fullmatch(kop.get("name", "")) or kop.get("name") != naam:
        uit.append("'name' is de naam van de map of het bestand")
    if len(kop.get("description", "")) < 30:
        uit.append("'description' zegt wanneer de agent dit gebruikt")
    if not [a for a in kop.get("agents", "").split(",") if a.strip()]:
        uit.append("'agents' noemt de agents die dit krijgen, of 'alle'")
    for veld in ("bewijs", "test"):
        if not kop.get(veld):
            uit.append(f"'{veld}' ontbreekt")
        elif not _bestaat(kop[veld], namen):
            uit.append(f"'{veld}' wijst naar '{kop[veld]}', maar dat bestaat niet in git")
    goed = datum(kop.get("goedgekeurd", ""))
    if not goed or goed > vandaag or not kop.get("door"):
        uit.append("'goedgekeurd' en 'door' ontbreken: zonder ja van een mens is dit een voorstel")
    if kop.get("geldig_tot") and not datum(kop["geldig_tot"]):
        uit.append("'geldig_tot' is geen datum")
    # Sinds 1.3.0: een voorstel dat de agent zelf mag aanzetten (onderwerp in 'zelf_vaardigheden', met de versie van leren/kern)
    # hoeft geen ja en geen bewijsbestand: het bewijs komt uit de kern. De rest blijft verplicht.
    if kop.get("onderwerp") in zelf_mag and _ZELF_VERSIE.fullmatch(kop.get("versie", "")):
        uit = [f for f in uit if not f.startswith(("'goedgekeurd'", "'bewijs' ontbreekt"))]
    return uit


def _proef_fouten(o: dict, namen: list[str], waar: str, map_: Path) -> list[str]:
    """Heeft een oplossing lessen, dan noemt hij de test die bewijst dat ze aankomen: 'pad/test_x.py::naam van de test'. In een echt project
    werden goedgekeurde regels maandenlang opgeslagen en verstuurd, terwijl niets ze las; het register zag er goed uit. Deze controle ziet of
    de test bestaat, niet of hij slaagt: dat doen de tests van het project."""
    lessen, w = o.get("lessen"), o.get("lessen_proef")
    if o.get("soort") not in MET_CONTEXT or not isinstance(lessen, str) or not lessen.strip() or lessen.strip().startswith("geen:"):
        return []
    if not isinstance(w, str) or not w.strip():
        return [f"{waar}: 'lessen_proef' ontbreekt: de test die laat zien dat een goedgekeurde les in de prompt komt "
                "('tests/test_x.py::naam van de test'), of 'geen: <reden>'"]
    w = w.strip()
    if w.startswith("geen:"):
        return [] if _reden(w[5:]) else [f"{waar}: 'lessen_proef' staat op 'geen' zonder echte reden"]
    pad, _, naam = (d.strip() for d in w.partition("::"))
    pad = pad.removeprefix("./")
    if not naam or pad not in namen or not re.search(r"(^|[/_.-])(tests?|spec)([/_.-]|$)", pad, re.I):
        return [f"{waar}: 'lessen_proef' is '{w}'; noem een testbestand in git met de naam van de test: 'tests/test_x.py::naam van de test'"]
    if not re.search(r"(?<![\w-])" + re.escape(naam) + r"(?![\w-])", _lees(map_ / pad)):
        return [f"{waar}: 'lessen_proef' noemt de test '{naam}', maar die staat niet in {pad}"]
    return []


def fundering_fouten(o: object, i: int, namen: list[str], markers: set[str], vandaag: date, map_: Path) -> list[str]:
    """Context, ervaring en vaardigheden van één oplossing (sinds 1.1.0). Heeft een eigen inlooptijd, zie beoordeel()."""
    if not isinstance(o, dict):
        return []
    naam = o.get("naam")
    waar = f"oplossing '{naam}'" if isinstance(naam, str) and naam else f"oplossing {i + 1}"
    uit = []
    if o.get("soort") in MET_CONTEXT:
        uit += _keuze(o, "context", markers, namen, waar, "vast", begin="agent/context")
        c = o.get("context")
        if isinstance(c, str) and c.strip() and not c.strip().startswith("vast:"):
            d = datum(o.get("context_gemeten"))
            if not d or d > vandaag:
                uit.append(f"{waar}: 'context_gemeten' ontbreekt: de datum (dd-mm-jjjj) van de nulmeting van wat er meegaat. "
                           "Kies of snoei geen context zonder eerst te meten")
    uit += _proef_fouten(o, namen, waar, map_)
    if "geen_uitkomst" not in o:
        uit += _keuze(o, "ervaring", markers, namen, waar, "geen", begin="leren/ervaring")
    if o.get("soort") == "agent":
        v = o.get("vaardigheden")
        uit += _keuze(o, "vaardigheden", markers, namen, waar, "geen", ook="hub", begin="eigen:")
        zelf = o.get("zelf_vaardigheden", [])
        if not isinstance(zelf, list) or any(not isinstance(z, str) or not _ZELF_CODE.fullmatch(z) for z in zelf):
            uit.append(f"{waar}: 'zelf_vaardigheden' is een lijst van onderwerpen (codes van leren/kern) waarvoor deze agent zelf een "
                       "vaardigheid mag aanzetten")
            zelf = []
        elif zelf and not (isinstance(o.get("lus"), str) and o["lus"].strip().startswith("leren/kern")
                           and isinstance(v, str) and v.strip().startswith("eigen:")):
            uit.append(f"{waar}: 'zelf_vaardigheden' vraagt 'lus': leren/kern-python (daar komt het bewijs vandaan) en "
                       "'vaardigheden': 'eigen: <map>'")
            zelf = []
        if isinstance(v, str) and v.strip().startswith("eigen:") and _bestaat(v.strip()[6:], namen):
            basis = v.strip()[6:].strip().removeprefix("./").rstrip("/")
            patroon = re.compile(re.escape(basis) + r"/(?:([^/]+)/SKILL\.md|([^/]+)\.md)")
            for n in namen:
                m = patroon.fullmatch(n)
                if not m or (m.group(2) or "").lower() == "readme":
                    continue
                for f in vaardigheid_fouten(_lees(map_ / n), m.group(1) or m.group(2), namen, vandaag, frozenset(zelf)):
                    uit.append(f"{waar}: vaardigheid {n}: {f}")
    return uit


def _past_een(p: object, namen: list[str]) -> bool:
    return isinstance(p, str) and any(_regex(p).fullmatch(n) for n in namen)


def _eerste_dag(map_: Path) -> date | None:
    """De dag dat leren.json voor het eerst in git kwam; None als dat niet te zien is."""
    try:
        r = subprocess.run(["git", "-C", str(map_), "log", "--diff-filter=A", "--format=%cd", "--date=format:%d-%m-%Y", "--", "leren.json"],
                           capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    dagen = r.stdout.split() if r.returncode == 0 else []
    return datum(dagen[-1]) if dagen else None


def beoordeel(map_: Path, vandaag: date) -> tuple[list[str], list[str]]:
    """(fouten, meldingen). Een melding is een punt dat nog in een inlooptijd zit: die van het register, of die van context,
    ervaring en vaardigheden (tot FUNDERING_STRENG, ook in een project dat verder al streng is)."""
    oud, nieuw, streng = _controleer(map_, vandaag)
    nieuw_streng = streng and vandaag >= FUNDERING_STRENG
    return (oud if streng else []) + (nieuw if nieuw_streng else []), ([] if streng else oud) + ([] if nieuw_streng else nieuw)


def controleer(map_: Path, vandaag: date) -> tuple[list[str], bool]:
    """(punten, streng), zoals in 1.0.0. Zijn er fouten, dan die (streng True); anders de meldingen (streng False).
    Zo ziet een oudere algemeen_check.py een punt in de inlooptijd nooit als fout. Nieuwe code gebruikt beoordeel()."""
    fouten, meldingen = beoordeel(map_, vandaag)
    return (fouten, True) if fouten or not meldingen else (meldingen, False)


def _controleer(map_: Path, vandaag: date) -> tuple[list[str], list[str], bool]:
    """(punten van 1.0.0, punten over context, ervaring en vaardigheden, streng volgens het register)."""
    namen = bestanden(map_)
    ai, markers = zoek_ai(map_, namen)
    pad = map_ / "leren.json"
    grens = INGEVOERD + timedelta(days=MAX_INLOOP)
    if not pad.is_file():
        if not ai:
            return [], [], True
        meer = f" en {len(ai) - 3} andere" if len(ai) > 3 else ""
        return ([f"leren.json ontbreekt, maar dit project roept een taalmodel aan ({', '.join(ai[:3])}{meer}): "
                 "zet elke agent en oplossing met AI in leren.json (sjabloon: leren/sjablonen/leren.json)"], [], vandaag >= grens)
    try:
        reg = json.loads(pad.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return [f"leren.json is niet te lezen: {type(e).__name__}"], [], True
    if not isinstance(reg, dict):
        return ["leren.json is geen object"], [], True
    uit = []
    begin, streng_vanaf = datum(reg.get("ingevoerd")), datum(reg.get("streng_vanaf"))
    if not begin or not streng_vanaf:
        uit.append("leren.json: 'ingevoerd' en 'streng_vanaf' zijn verplicht (dd-mm-jjjj)")
    elif (streng_vanaf - begin).days > MAX_INLOOP:
        uit.append(f"leren.json: 'streng_vanaf' ligt meer dan {MAX_INLOOP} dagen na 'ingevoerd'")
    # 'ingevoerd' is de dag dat het register er kwam. Later zetten schuift de inlooptijd op: dat telt als fout, en meteen streng.
    eerst = _eerste_dag(map_)
    geschoven = bool(begin) and (begin > vandaag + timedelta(days=1) or bool(eerst and (begin - eerst).days > 1))
    if geschoven:
        uit.append("leren.json: 'ingevoerd' ligt in de toekomst of later dan de dag dat het register in git kwam"
                   + (f" ({eerst:%d-%m-%Y})" if eerst else "") + "; zo schuift de inlooptijd op")
    # Zonder geldige data is er geen inlooptijd: anders zou een kapot register de controle uitzetten.
    streng = geschoven or not begin or not streng_vanaf or vandaag >= streng_vanaf or (streng_vanaf - begin).days > MAX_INLOOP
    oplossingen = reg.get("oplossingen")
    if not isinstance(oplossingen, list):
        return uit + ["leren.json: 'oplossingen' ontbreekt (een lijst, mag leeg zijn als er geen AI is)"], [], True
    nieuw = []
    for i, o in enumerate(oplossingen):
        uit += oplossing_fouten(o, i, namen, markers, vandaag)
        nieuw += fundering_fouten(o, i, namen, markers, vandaag, map_)
    gezien = [o.get("naam") for o in oplossingen if isinstance(o, dict)]
    uit += [f"leren.json: de naam '{n}' staat er twee keer" for n in sorted({n for n in gezien if isinstance(n, str) and gezien.count(n) > 1})]
    niet_ai = reg.get("niet_ai", {})
    if not isinstance(niet_ai, dict):
        uit.append("leren.json: 'niet_ai' is een object: {\"pad\": \"reden\"}")
        niet_ai = {}
    for p, reden in niet_ai.items():
        if not _reden(reden):
            uit.append(f"leren.json: '{p}' staat bij 'niet_ai' zonder echte reden")
        elif not isinstance(p, str) or p not in namen:
            uit.append(f"leren.json: 'niet_ai' noemt '{p}', maar dat is geen bestand in git. Noem elk bestand apart, zonder sterretje")
    goede_uitzondering = {p for p, reden in niet_ai.items() if _reden(reden)}
    alle_waar = [p for o in oplossingen if isinstance(o, dict) and isinstance(o.get("waar"), list) for p in o["waar"]]
    los = [n for n in ai if not _past(n, alle_waar) and n not in goede_uitzondering]
    uit += [f"{n} roept een taalmodel aan, maar hoort bij geen oplossing in leren.json: voeg hem toe bij 'waar', of bij 'niet_ai' met een reden"
            for n in los[:20]]
    if len(los) > 20:
        uit.append(f"en nog {len(los) - 20} bestanden met een AI-aanroep zonder oplossing")
    return uit, nieuw, streng


def _naam_uit(pad: str) -> str:
    """Een korte naam uit een pad: src/agents/mail_triage.py wordt mail-triage."""
    delen = [d for d in _zonder_ext(pad).split("/") if d]
    kaal = delen[-1] if len(delen) == 1 or delen[-1].lower() not in ("index", "main", "app", "__init__", "server") else delen[-2]
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", kaal.split(".")[0]).lower()).strip("-")[:40].strip("-") or "oplossing"


def concept(map_: Path, vandaag: date) -> dict:
    """Een eerste leren.json (sinds 1.4.0). Elk bestand met een AI-aanroep wordt een oplossing, bestanden met dezelfde naam in een andere
    taal samen. Alleen wat de code bewijst is ingevuld: het pad, en een bouwsteen waarvan een kopie in het project staat. Al het andere
    blijft leeg, en is dus een punt in de controle: een concept mag nooit lijken op een ingevuld register."""
    ai, markers = zoek_ai(map_, bestanden(map_))
    groepen: dict[str, list[str]] = {}
    for n in ai:
        groepen.setdefault(_naam_uit(n), []).append(n)

    def bouwsteen(*begin: str) -> str:
        raak = [m for b in begin for m in sorted(markers) if m.startswith(b)]
        return raak[0] if raak else ""
    vast = {"lus": bouwsteen("leren/kern"), "modelkeuze": bouwsteen("leren/modelkeuze"), "lessen": bouwsteen("leren/kern"),
            "context": bouwsteen("agent/context"), "ervaring": bouwsteen("leren/ervaring")}
    return {"ingevoerd": f"{vandaag:%d-%m-%Y}", "streng_vanaf": f"{vandaag + timedelta(days=MAX_INLOOP):%d-%m-%Y}",
            "oplossingen": [{"naam": naam, "soort": "", "waar": paden, "eigenaar": "", "uitkomst": "", "meetset": "", **vast,
                             "lessen_proef": "", "vaardigheden": "", "gemeten": "", "context_gemeten": ""} for naam, paden in sorted(groepen.items())],
            "niet_ai": {}}


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("map", type=Path)
    p.add_argument("--zoek", action="store_true", help="toon alleen de bestanden met een AI-aanroep")
    p.add_argument("--concept", action="store_true", help="toon een eerste leren.json; er wordt niets geschreven")
    p.add_argument("--streng", action="store_true", help="elk punt is een fout, ook in de inlooptijd")
    a = p.parse_args(argv)
    if not a.map.is_dir():
        p.error("die map bestaat niet")
    if a.concept:
        print(json.dumps(concept(a.map, date.today()), ensure_ascii=False, indent=2))
        return 0
    if a.zoek:
        ai, markers = zoek_ai(a.map, bestanden(a.map))
        print("\n".join(ai) or "Geen AI-aanroep gevonden.")
        print("\nBouwstenen van leren in dit project:", ", ".join(sorted(m for m in markers if m.startswith("leren/"))) or "geen")
        return 0
    fouten, meldingen = beoordeel(a.map, date.today())
    if a.streng:
        fouten, meldingen = fouten + meldingen, []
    print(f"{'FOUT ' if fouten else 'LET OP' if meldingen else 'GOED '} leren" + (f": {len(fouten)} fout(en)" if fouten else "")
          + (f"{', ' if fouten else ': '}{len(meldingen)} punt(en) in de inlooptijd" if meldingen else ""))
    for f in fouten:
        print("        -", f)
    for f in meldingen:
        print("        - (inlooptijd)", f)
    return int(bool(fouten))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
