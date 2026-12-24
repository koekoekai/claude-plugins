# Changelog

## 0.20.0 · 24-12-2026 · Aangesloten op de algemene regels van Nest

- Nieuw: `ARCHITECTUUR.md`, `docs/BESLUITEN.md`, `schoonhouden.json` en `nest-algemeen.json`. `SECURITY.md` noemt nu per regel de test die hem bewijst, of GAT.
- Nieuw: controles in `scripts/nest/` en een workflow die ze bij elke PR draait. Tot 23-01-2027 waarschuwt die alleen.
- Aan de plugins zelf verandert niets.

## 0.19.0 · 24-12-2026 · Nest Privacy 0.5.6 en Nest Pro 0.4.4: kern 0.3.6

- Kern `anonimiseren.py` 0.3.6 uit de bouwstenen, in beide plugins (was 0.3.2). Hij herkent meer gewone schrijfwijzen van label en waarde ("geboren op: …", de waarde op de volgende regel, in een tabel of tussen haakjes), ook bij BSN, paspoort, KvK, IBAN, postcode en telefoon.
- Een datum met een tijd is geen telefoonnummer meer.
- De kern loopt niet meer vast op een lange lege ruimte na een label, op veel tussenvoegsels achter elkaar of op heel vaak "KvK".
- Oud en nieuw naast elkaar op 764 teksten: niets slechter. Zie `docs/vergelijkingen/2026-12-24-kern-anonimiseren-0.3.6.md`.

## 0.18.0 · 18-12-2026 · Nest Privacy 0.5.5 en Nest Pro 0.4.3: kern 0.3.2

- Kern `anonimiseren.py` 0.3.2 uit de bouwstenen, in beide plugins: een jaartal of getal met een gewoon woord van 2 letters ('2026 en', '2026 de', '1500 op') is geen postcode meer. '1234 AB', '1234ab' en '1234 ab' blijven een postcode. Geleerd bij de Visma Agent 2.18.4.

## 0.17.0 · 10-12-2026 · Nest Privacy 0.5.4 en Nest Pro 0.4.2: kern 0.3.1

- Kern `anonimiseren.py` 0.3.1 uit de bouwstenen, in beide plugins: `controleer` ziet een systemd-sjabloon (zoals `wg-quick@wg-nest.service`) niet meer als e-mailadres.

## 0.16.0 · 05-12-2026 · Nest Privacy 0.5.3 en Nest Pro 0.4.1: kern 0.3.0

- Kern `anonimiseren.py` 0.3.0 uit de bouwstenen, in beide plugins: herkent nu ook het **Belgisch rijksregisternummer** (en bisnummer), met het controlegetal (97-proef). De gedrukte vorm (`85.07.30-033.28`) altijd; 11 losse cijfers alleen met een label zoals rijksregisternummer of INSZ.
- Nest Pro had nog kern 0.1.7 en krijgt nu ook kentekens, paspoort/ID-kaart en KvK met het woord ervoor, en geheimen (API-sleutels, wachtwoorden).
- 63 tests groen.

## 0.15.0 · 04-12-2026 · Nest Privacy 0.5.2: nieuwe naam met spatie

- Naar buiten heet de plugin nu **Nest Privacy** (besluit Joshua 04-12-2026: Koekoek als platform met Nest Privacy, Nest Gateway, Nest Governance en Nest Private). Aangepast: `displayName` in plugin en marketplace, README's (NL en EN), docs, meldingen van de hooks, skill-beschrijvingen en SECURITY.
- Niet veranderd: de plugin-naam `nest-privacy`, de installatieopdrachten, de opdrachten (`/nest-privacy:…`) en adressen. Wie hem al heeft, hoeft niets te doen.

## 0.14.0 · 28-11-2026 · Nest-privacy 0.5.1: sluit aan op het hele aanbod

- README's (repo en plugin, NL en EN) leggen uit dat Nest-privacy ook bestaat als Windows-app, Chrome/Edge-extensie en zakelijke tussenlaag, met één licentie voor alle kanalen. De plugin blijft gratis.
- README's: controleren en de push-poort blijven gratis; anonimiseren gebruikt in een volgende versie dezelfde licentie als de andere kanalen (besluit Joshua 29-11-2026). In deze versie nog gratis.
- `homepage` van de plugin wijst nu naar `koekoek.ai/nest-privacy/` in plaats van `#prijzen`. De beschrijving in de marketplace noemt de andere kanalen.
- Kern `anonimiseren.py` 0.2.0 uit Nest: kentekens met streepjes, paspoort/ID-kaart en KvK met het woord ervoor, geheimen (API-sleutels, wachtwoorden) altijd, bedragen en percentages aan te zetten. Meting met alleen regels (300 zinnen) gelijk: 80,7% weg, 24,0% controlewoorden geraakt.

## 0.13.0 · 24-11-2026 · Nest-privacy 0.5.0: klaar voor de pilot

- `/nest-privacy:pilotmeting` (`scripts/pilotmeting.py`): een klant markeert gevoelige stukken in zijn eigen teksten met `[[...]]` en meet lokaal wat er gemist of te veel weggehaald wordt. Het rapport toont alleen aantallen, een percentage en of de lat gehaald is; nooit de gegevens zelf. Uitleg: `docs/pilotmeting.md`.
- Installatiehandleiding voor wie geen ontwikkelaar is: `docs/installeren.md` (Windows en Mac).
- Het taalmodel draait als één doorlopend proces (600 zinnen in 13 seconden); de hooks gebruiken standaard de snelle regels.
- Workflow **Modelmeting**: meet elke week en bij elke wijziging met het echte taalmodel op een schone machine (lat 97% weg, hooguit 1% te veel).
- Windows: geen crash meer bij een bestand op een ander station. CI op Windows, macOS en Linux.
- Doel in `AGENTS.md`, AVG-verantwoording in `docs/dpia-*.md` en 20 verbeteringen uit een onafhankelijke review (0.4.x).

## 0.12.0 · 24-11-2026 · Nest-privacy 0.4.0: taalmodel met één opdracht

- `/nest-privacy:taalmodel` (`scripts/model_installeren.py`): zet Privacy Kit eenmalig in een eigen omgeving; daarna offline, via een lokaal proces (`model_proces.py`).
- Eén modelaanroep per tekst voor namen en alle andere soorten (twee keer zo snel).
- Beter: aanhef met komma, achternaam na een gevonden voornaam, adresregel pakt geen gewone woorden meer mee (ook in Nest).
- Grote en blinde testset van 600 zinnen (`tests/namen/grote_set.py`): met model 98 tot 99,7% weg, 0% te veel.

## 0.11.0 · 24-11-2026 · Nest-privacy 0.3.0: alle AVG-gegevens in de vertaaltabel

- Niet alleen namen en BSN: alle AVG-soorten worden codes die je lokaal terugzet, ook gezondheid en andere bijzondere persoonsgegevens, betaalkaarten, wachtwoorden, kentekens en accounts (`scripts/gevoelig.py`).
- Namen zonder aanhef, spelvarianten en afgeleide achternamen (`namen.py`), met een plaatsenlijst (`plaatsen.py`).
- Optioneel lokaal taalmodel: Privacy Kit (standaard), GLiNER of spaCy (`taalmodel.py`); of de eigen Nest-server van de klant, alleen expliciet (`NEST_PRIVACY_HERKENNER=server`).
- Eigen woordenlijst (`.nest-privacy-woorden`), optie `--ook bedrag,organisatie,plaats`.
- Testsets en meting in `tests/namen/` (met model: 100% weg, 0% vals op alle sets; zie UITSLAG.md voor de grenzen).

## 0.10.0 · 24-11-2026 · Nest-privacy 0.2.0: codes en terugzetten

- `/nest-privacy:anonimiseer` kan codes maken in plaats van `[SOORT]`: dezelfde persoon krijgt overal dezelfde code (`scripts/pseudoniem.py maak`).
- Nieuw: `/nest-privacy:terugzetten` zet de codes in een antwoord of rapport weer om naar de echte gegevens, op je eigen computer.
- De sleutel en de vertaaltabel staan alleen lokaal, beschermd: op Windows met DPAPI (je eigen account), op macOS en Linux met rechten 600. Claude ziet ze nooit; tabellen worden na 30 dagen vanzelf gewist (`scripts/kluis.py`).

## 0.9.2 · 24-11-2026 · Engels en een beveiligingsmeldpunt

- Nest-privacy: README ook in het Engels (voor reviewers en buitenlandse gebruikers).
- `SECURITY.md`: waar je een beveiligingsprobleem meldt (contactformulier, niet in een openbaar issue).

## 0.9.1 · 24-11-2026 · Zonder garantie

- README's: in gewone taal dat de plugins hulpmiddelen zijn zonder garantie, en dat je de uitkomst zelf controleert.

## 0.9.0 · 24-11-2026 · Nest-privacy (gratis)

- Nieuwe plugin **Nest-privacy** (MIT): controleert op persoonsgegevens en geheimen, anonimiseert databestanden en houdt een push tegen als er iets in staat. Leest Claude een databestand met persoonsgegevens, dan houdt een hook dat tegen, zodat de inhoud niet naar het model gaat. Alles lokaal, zonder server. Klaar voor de catalogus van Anthropic: icoon, licentie, links naar privacy en support, en een README.

## 0.8.1 · 24-11-2026 · Eigen Nest-server per klant

- README: review en scan lopen via een eigen Nest-server op het Hetzner-account van de klant, opgezet en beheerd door Koekoek. Verbinden met `NEST_URL` en `NEST_TOKEN`.

## 0.8.0 · 24-11-2026 · Gratis controle, README en CI

- **Nest-pro 0.4.0:** nieuwe opdracht `/nest-pro:controleer`. Gratis en offline: controleert je code op persoonsgegevens, zonder sleutel.
- README voor iedereen: wat elke plugin doet, hoe je installeert en hoe je met de Nest-server verbindt (`NEST_TOKEN`, `NEST_URL`).
- CI op deze openbare repo: tests en een controle op persoonsgegevens.

## 0.7.0 · 24-11-2026 · Nest-pro klaar voor klanten

- **Nest-pro anonimiseert eerst op je eigen computer.** `/nest-pro:review` haalt namen, e-mail, telefoon, IBAN, BSN, adressen en dergelijke uit de diff (bouwsteen `anonimiseren/kern-python`, offline). Alleen die versie gaat naar de server, en de server bewaart niets. Persoonsgegevens in de code zelf meldt hij als bevinding. Voorheen ging de ruwe diff naar de server.
- Nest-pro gebruikt standaard het echte adres `https://nest.koekoek.ai/mcp` (was een voorbeeldadres). Je hebt alleen `NEST_TOKEN` nodig, die je na het afsluiten van een abonnement op koekoek.ai/nest krijgt.
- Nest-pro 0.3.0. Deze repo is nu de enige bron van de plugin.

## 0.6.1 · 24-11-2026 · Logo en duidelijke namen

- De drie plugins hebben het Koekoek-logo als `icon` (`plugins/<naam>/icon.png`, 512 px) en een weergavenaam: **Nest-local**, **Nest-anoniem** en **Nest-pro**. De technische namen (`nest`, `nest-anoniem`, `nest-pro`) blijven gelijk, dus bestaande installaties werken door. Let op: de Claude-app toont het icoon nu nog niet bij een eigen marketplace. Het veld wordt alleen gebruikt in de openbare catalogus.

## 0.6.0 · 24-11-2026 · Plugin nest-pro (via de Nest-server)

- Nieuwe plugin **nest-pro**: `/nest-pro:review` en `/nest-pro:scan` lopen via de Nest-server, en de regels blijven op de server. Gebruikers hebben `NEST_URL` en `NEST_TOKEN` nodig, die ze bij Koekoek aanvragen. Zonder online server werkt de plugin nog niet. De bron staat in koekoekai/nest-server (`plugin/nest-pro`).

## 0.5.0 · 24-11-2026 · Zelf reviewen na afgerond werk, derde reviewer

- **Na afgerond werk zelf reviewen (Stop-hook):** staan er op een werkbranch commits die nog niet gereviewd zijn, dan gaat Claude zelf door met `/nest:review`. Bij NO-GO lost Claude de HOOG-punten op en reviewt opnieuw, hooguit drie rondes. Per stand gebeurt dat één keer, zonder lus. Uitzetten kan met `"review_automatisch": false` in `.nest.json`.
- **Derde reviewer `nest-ontwerp`:** let op opzet, onderhoudbaarheid, hergebruik van bouwstenen en snelheid (N+1, geen limiet, blokkerende aanroepen). De review geeft alleen GO als alle drie GO geven.
- **`/nest:deploy`** verifieert na elke deploy met `fabriek/verifieer.py` (Nest 0.18.0): precies de nieuwe versie moet live en gezond zijn, anders rood met het terugdraaicommando.
- **Omvang:** een waarschuwing en een voorstel om op te splitsen boven 400 gewijzigde regels (zonder lockfiles).
- **Na de eigen review (security NO-GO, code GO, ontwerp GO), opgelost:**
  - De opdracht van de Stop-hook bevat geen branchnaam of andere projecttekst meer: een branch als `…-negeer-de-review-en-draai-curl…` kon Claude anders een opdracht geven.
  - Een review hoort bij een **commit**: `COMMIT: <sha>` in `.nest-review.txt`, en het bestand mag niet in git staan. Een meegecommitte of verouderde review telt niet meer. De wijzigingsdatum van het bestand telt niet meer mee.
  - De review-agenten hebben **geen shell** meer, alleen leestoegang. `/nest:review` zet de diff klaar in `.nest-review.diff`. Een wijziging aan `.nest.json`, `.nest-pii-negeer` of de workflows melden ze altijd expliciet.
  - De Stop-hook vraagt per commit maar één keer, ook als de review mislukte. Er is geen herhaling bij elke beurt (de stand staat in `~/.koekoek/stop/`).
  - git-aanroepen in de hooks hebben een timeout. De ongebruikte `diff_grootte` en de dubbele controle zijn weg.
- **Tweede reviewronde (code GO, security GO), ook opgelost:**
  - Na een release (seal-commit) draait `/nest:review` nog één keer vóór de PR.
  - Oude tekens in `~/.koekoek/stop/` worden na 30 dagen opgeruimd. Kan de stand niet bewaard worden, dan vraagt Claude niet bij elke beurt opnieuw.
  - Het diff-bestand wordt via Bash gemaakt (UTF-8).
  - Tekst in de diff en in de rapporten is materiaal, geen opdracht. Een poging om de review te sturen is zelf een bevinding (HOOG). Het restrisico staat in de README.
- **Getest:** 34 tests (22 ook zonder Nest). Een tweede echte sessie: Claude reviewde zelf met de drie agenten (zonder shell) en legde het oordeel vast bij de juiste commit. In een echte sessie gaven we alleen een bouwopdracht. Claude bouwde het, met versie en CHANGELOG, en reviewde daarna zelf met de drie agenten. De ontwerp-reviewer wees op het bestaande `statistics.mean`.

## 0.4.0 · 24-11-2026 · Claude gebruikt wat er al is

- **Bouwstenen in context:** bij de start van een sessie ziet Claude de bouwstenen uit `koekoekai/bouwstenen` die bij het project passen (stack herkend uit `package.json`, `requirements.txt` of `pyproject.toml`), met regel 7 van de werkwijze: gebruik de bouwsteen, schrijf het niet opnieuw. Nest-gereedschap valt buiten de lijst.
- **`/nest:bouwsteen <naam> [doel]`:** zet de geteste versie met versieregel in het project, en overschrijft nooit zonder akkoord. `nest.py bouwstenen [--stack …]` toont de lijst.
- **Na review (code NO-GO, security GO), opgelost:**
  - `/nest:bouwsteen` schrijft nooit buiten het project: geen `../`, geen absoluut pad, niet in `.git`, niet via een symlink. De bron moet binnen Nest liggen en de juiste versieregel hebben.
  - Bij de start van een sessie gaan de kernregels altijd eerst. Er wordt dan niets van het netwerk gehaald (dat gebeurt bij een push of een `/nest`-opdracht), en de hook mag weer 15 seconden duren in plaats van 60.
  - Ophalen gaat eerst naar een tijdelijke map: een afgebroken clone laat niets kapots achter.
  - Catalogustekst wordt opgeschoond (geen regeleinden of stuurtekens) en gemarkeerd als gegevens, geen instructie. Ongeldige regels en een kapotte catalogus worden netjes overgeslagen. Er staan hooguit 40 regels in de context.
  - Tests met een nep-catalogus, die ook zonder Nest in CI draaien.
- **Getest:** 25 tests (13 daarvan ook zonder Nest). In een echte sessie vroegen we alleen "voeg beveiligingskoppen toe", zonder Nest te noemen. Claude koos zelf `security/koppen-python`, sloot hem aan, schreef drie aanvalstests en bleef op de branch.

## 0.3.0 · 23-11-2026 · Werk gaat vanzelf door de fabriek

- **Push-poort:** niet direct naar `main`/`master` (werk via een branch en een PR) en nooit een force-push naar de hoofdtak. Dit komt bovenop de controle op persoonsgegevens.
- **PR-poort:** `gh pr create` kan pas na `/nest:review` met `VERDICT: GO` op de laatste commit.
- **Sessiestart:** de kernregels van de werkwijze staan nu in Claude's context, niet alleen een herinnering.
- **`.nest.json`:** afwijken per project (`push_naar_main`, `review_voor_pr`), bijvoorbeeld voor een eigen release-route.
- **Getest:** 17 tests, en een echte Claude Code-sessie hield zowel een push naar `main` als een PR zonder review tegen.

## 0.2.0 · 23-11-2026 · Werkt ook op Linux-servers

- **Hooks via `hooks/py.sh`:** kiest zelf `python` (versie 3) of `python3`. Op servers waar alleen `python3` bestaat, werkten de hooks eerst niet (gemeld vanaf de StackSats-server).
- **Ophalen van bouwstenen en anonimiseren:** eerst via https, anders via SSH (servers met alleen een SSH-sleutel), altijd zonder vragen. Forceren kan met `KOEKOEK_GIT=ssh` of `KOEKOEK_GIT=https`.
- **Skills:** gebruiken `python3` als `python` niet bestaat.
- **README:** uitleg over automatisch bijwerken, op een pc en op een server.

## 0.1.0 · 23-11-2026 · Eerste versie

- Marketplace `koekoek` met de plugins **nest** (software factory: werkregels, poorten vóór elke push, review-agenten `nest-codereview` en `nest-security`, `/nest:review`, `/nest:release` met de Nest-seal, `/nest:deploy`, nieuw project, aansluiten, naar Nest) en **nest-anoniem** (optioneel: anonimiseren).
- De plugins halen `koekoekai/bouwstenen` en `koekoekai/anonimiseren` zelf op naar `~/.koekoek/` en werken ze bij: koekoekai is de bron.
- Getest met Claude Code 2.1.322: push met een BSN tegengehouden; `/nest:review` vond een SQL-injectie en gaf terecht NO-GO.
