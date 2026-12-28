<!-- bouwsteen: documenten/sjablonen 1.0.0  (bron: github.com/koekoekai/bouwstenen, documenten) -->
# Architectuur · claude-plugins

Bijgewerkt: 24-12-2026

Dit is het enige architectuurdocument. Verandert je werk een onderdeel of datastroom, werk het dan in dezelfde PR bij.

## Wat het doet

Vier plugins voor Claude Code, plus de lijst (marketplace) waarmee je ze installeert. Nest Privacy en de gratis controle van Nest-pro zijn voor iedereen; Nest-local en Nest-anoniem zijn voor teams die met Koekoek werken. Zie de [README](README.md).

## Onderdelen

| Onderdeel | Taak | Code | Draait op |
|---|---|---|---|
| Marketplace | lijst van de vier plugins | `.claude-plugin/marketplace.json` | Claude Code van de gebruiker |
| Nest Privacy | controleren, anonimiseren, terugzetten, push en lezen tegenhouden | `plugins/nest-privacy/` | computer van de gebruiker |
| Nest-pro | gratis controle lokaal; review en scan via een Nest-server | `plugins/nest-pro/` | computer van de gebruiker, en de Nest-server |
| Nest-local | werkregels, bouwstenen, poorten vóór push en PR, review | `plugins/nest/` | computer van de gebruiker |
| Nest-anoniem | draait de anonimiseerder uit een andere repo | `plugins/nest-anoniem/` | computer van de gebruiker |
| Tests en meetsets | gedrag en herkenning meten, met verzonnen gegevens | `tests/` | CI op Linux, Windows en macOS |

## Zo loopt een verzoek

**Een push met Nest Privacy**
1. Claude wil `git push` draaien; `plugins/nest-privacy/hooks/hooks.json` start `plugins/nest-privacy/hooks/voor_push.py`.
2. Die kijkt alleen naar wat nieuw is ten opzichte van de upstream of de hoofdtak: geheimen (`plugins/nest-privacy/scripts/geheimen.py`) en persoonsgegevens (`plugins/nest-privacy/scripts/anonimiseren.py` en `plugins/nest-privacy/scripts/gevoelig.py`).
3. Staat er iets in, dan stopt de push. De melding noemt bestand, regel en soort, nooit de waarde.

**Anonimiseren en terugzetten**
1. `plugins/nest-privacy/scripts/pseudoniem.py` vindt de gegevens: vaste regels, namen (`plugins/nest-privacy/scripts/namen.py`) en, als het geïnstalleerd is, een lokaal taalmodel (`plugins/nest-privacy/scripts/taalmodel.py`).
2. Elke vondst wordt een code. De vertaaltabel gaat naar de kluis (`plugins/nest-privacy/scripts/kluis.py`) op dezelfde computer.
3. Terugzetten leest die tabel en maakt een nieuw bestand met de echte waarden.

**Een review met Nest-pro**
1. De skill `plugins/nest-pro/skills/review/SKILL.md` laat Claude de diff eerst lokaal anonimiseren.
2. Alleen die versie gaat naar de Nest-server; er komen bevindingen terug.

## Gegevens

| Gegeven | Waar | Hoe lang | Wie kan erbij |
|---|---|---|---|
| Sleutel voor de codes | `~/.koekoek/nest-privacy`, op Windows met DPAPI, elders rechten 600 | tot de gebruiker hem wist | alleen het eigen account |
| Vertaaltabellen | zelfde map, `tabellen/` | 30 dagen, daarna gewist bij het volgende gebruik | alleen het eigen account |
| Taalmodel | zelfde map, `model/` en `hf/` | tot `--verwijder` | de gebruiker |
| Kopie van bouwstenen of anonimiseren | `~/.koekoek/<repo>` | wordt hooguit eens per 12 uur bijgewerkt | de gebruiker |
| Geanonimiseerde diff bij review | `.nest-pro.diff` in het project, en de Nest-server | lokaal tot je hem weghaalt; wat de server bewaart is hier niet te zien, dat staat in de repo van de Nest-server | de gebruiker en zijn Nest-server |

## Eén bron per onderwerp

| Onderwerp | Bron | Wie neemt het over |
|---|---|---|
| Herkenning met regels | bouwsteen `anonimiseren/kern-python` | beide kopieën van `anonimiseren.py`, ongewijzigd |
| Versie van een plugin | `plugin.json` van die plugin | `CHANGELOG.md` |
| Zoeker voor de repo's van Koekoek | `plugins/nest/scripts/bron.py` | `plugins/nest-anoniem/scripts/bron.py`, gelijk gehouden door een test |
| Werkregels en bouwstenen | de repo bouwstenen | Nest-local haalt ze op bij gebruik |

## Van buiten

- **Nest-server:** krijgt de geanonimiseerde diff en scanneruitvoer. Zonder server of sleutel werkt alleen de gratis controle.
- **GitHub:** Nest-local en Nest-anoniem halen er een privérepo op. Lukt dat niet, dan gebruiken ze de kopie die er al is.
- **GitHub en Hugging Face, eenmalig:** het optionele taalmodel (`plugins/nest-privacy/scripts/model_installeren.py`). Lukt dat niet, dan blijven de vaste regels werken.

## Grenzen

- De leeshook houdt alleen de Read-tool tegen, niet elke shell-opdracht.
- Zonder taalmodel mist de herkenning een deel van de namen; de cijfers staan in `docs/vergelijkingen/`.
- De poorten van Nest-local zijn een hulp. De echte grens is de CI en een mens die goedkeurt.
- De installatie van het taalmodel mislukt in de workflow Modelmeting op 17-12 en 21-12-2026 ("Het model laadt niet"). De oorzaak is ONBEKEND, ook of gebruikers er last van hebben.
