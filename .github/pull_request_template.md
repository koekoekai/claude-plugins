<!-- bouwsteen: fabriek/pr-sjabloon 0.1.0 — kopieer naar .github/pull_request_template.md -->
## Wat en waarom

## Checks
- [ ] Versie omhoog en een regel bovenaan CHANGELOG.md
- [ ] Tests groen; bij een nieuwe route ook een aanvalstest
- [ ] Geen geheimen of echte persoonsgegevens (ook niet in tests of logs)
- [ ] Terugdraaien: `git revert` volstaat / anders: …

## Oud en nieuw
- [ ] Raakt dit de kern? Dan staat er een vergelijking in `docs/vergelijkingen/`: wat wordt beter, wat wordt slechter.
- [ ] Raakt dit de kern niet: dit kopje overslaan.

## Opgeruimd
- [ ] Documenten kloppen nog (`ARCHITECTUUR.md`, `SECURITY.md`), en `CHANGELOG.md` heeft een regel.
- [ ] Alles wat nieuw vanzelf draait of tijdelijk is, staat in `schoonhouden.json` met een einddatum.
- [ ] Wat door deze wijziging overbodig werd, is in dezelfde PR verwijderd.
