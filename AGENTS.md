# Werkregels voor agents (Claude, Codex)

Openbare repo van Koekoek met Claude Code-plugins. Schrijf in het Nederlands, in korte, gewone zinnen.

## Doel (van Joshua, 24-11-2026)

**Nest-privacy wordt een product dat MKB-bedrijven vertrouwen om AI te gebruiken met klantgegevens, zonder dat de AI die gegevens ziet.**
De plugin is gratis en open; Koekoek verdient aan inrichten voor teams, de Eigen server (vanaf €99 per maand, excl. server, op het Hetzner-account van de klant) en maatwerk.

Marktrijp betekent:
1. **Betrouwbaar:** op echte klantteksten mist hij minder dan 2% van de persoonsgegevens (met taalmodel) en nooit een BSN, IBAN of gezondheidsgegeven; de tekst blijft bruikbaar.
2. **Makkelijk:** een medewerker zonder IT-kennis installeert en gebruikt het zelf, op Windows en Mac.
3. **Aantoonbaar:** eerlijke metingen, een DPIA die de klant zelf invult, en een pilot met 3 tot 5 klanten waarin de klant zelf meet.
4. **Veilig en privé:** er gaat nooit tekst naar Koekoek of een server; de codelijst blijft lokaal.
5. **Verkoopbaar:** de pilot levert minstens één betalende klant op (inrichten, Eigen server of maatwerk).

Kies bij elke taak wat dit doel het meest dichterbij brengt. Twijfel je of iets past, vraag het aan `owner` met `msg_send` in plaats van te gokken.

## Samenwerken via de Agent Hub

Claude verdeelt het werk en doet de eindcontrole. Codex bouwt, test en reviewt in een eigen Git-worktree. De eigenaar is `owner`.

1. Lees bij het begin `hub_status` en `inbox`.
2. Werk alleen in de worktree uit je taak. Reserveer extra bestanden met `lock_files`.
3. Zet de taak na het testen op `review`. Zet in `result`: gewijzigde bestanden, uitgevoerde tests en de uitkomst.
4. Moet iemand iets doen of beslissen, stuur dan `msg_send` of zet de taak op `blocked` met de reden.

## Wat nooit mag

- Niet pushen, niet mergen, niets live zetten. Dat doet Claude, en alleen na akkoord van de eigenaar.
- Geen geheimen tonen of opslaan (tokens, sleutels, `.env`). Gebruik in tests nepwaarden die je in delen opbouwt.
- Geen echte persoonsgegevens of klantdata lezen of in de repo zetten. Testdata is verzonnen.
- Niets buiten je worktree wijzigen. Geen pakketten systeembreed installeren.
- Geen regels, prompts of bouwstenen van Nest in de openbare plugins zetten.
- `plugins/*/scripts/anonimiseren.py` is een kopie van de Nest-bouwsteen: niet hier wijzigen, maar het voorstel melden.

## Testen

- `python -m pytest -q` (gebruik `NEST_PRIVACY_HERKENNER=regels` als er geen taalmodel is).
- Meting: `python tests/namen/grote_set.py 300 --meet` en `--blind`. Stem niet af op de blinde set; meld eerlijk wat je ziet.

## Review

Geef bij een review per bevinding: bestand en regel, wat er mis is, een concreet scenario waarin het fout gaat, en hoe ernstig (hoog, middel, laag). Geen stijlpunten. Wijzig bij een review geen code, tenzij de taak dat vraagt.

## Algemene regels van Nest (verplicht, nest-algemeen)

Deze regels gelden voor elke tool. Controle: `python scripts/nest/algemeen_check.py . --sinds origin/main`. De controle zwak je nooit af.

1. **Documenten.** Er is één `ARCHITECTUUR.md` en één `SECURITY.md`. Verandert een onderdeel of datastroom, dan verandert het document in dezelfde PR.
2. **Oud en nieuw vergelijken.** Raak je de kern (`kern` in `nest-algemeen.json`), leg dan eerst oud en nieuw naast elkaar op dezelfde invoer. Nooit slechter zonder besluit. Uitkomst in `docs/vergelijkingen/`.
3. **GitHub op orde.** Eén taak, één tak, één PR. Na de merge gaan tak en werkmap weg.
4. **Schoonhouden.** Alles wat vanzelf draait of tijdelijk is, heeft in `schoonhouden.json` een doel, eigenaar, lezer en einddatum.
5. **Opruimen.** Heeft iets geen lezer of waarde meer, dan haal je het weg, samen met alles wat ervan afhangt. Zoek met `scripts/nest/ongebruikt.py` en `scripts/nest/werkmappen.py --proef`. Verwijderen buiten je eigen werk vraagt een ja.

De bestanden in `scripts/nest/` komen uit Nest. Verbeter ze daar, niet hier.
