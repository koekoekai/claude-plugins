# Kern anonimiseren van 0.3.2 naar 0.3.6

Oud: `anonimiseren.py` 0.3.2 (commit 1ab942f). Nieuw: 0.3.6, ongewijzigd uit de bouwstenen (0.264.0).
Invoer: alle zinnen in `tests/namen/` plus de teksten en scripts van deze repo, samen 764 teksten. Alles is verzonnen of openbaar.
Gemeten op 24-12-2026 met alleen de regels (`NEST_PRIVACY_HERKENNER=regels`), zonder taalmodel.

| Maat | Oud | Nieuw |
|---|---|---|
| `gevoelig.json`: weg | 25 van 27 | 26 van 27 |
| `gevoelig.json`: onterecht weg | 1 van 26 | 1 van 26 |
| `grote_set.py 300`: weg | 80,7% van 482 | 80,7% van 482 |
| `grote_set.py 300`: controlewoorden geraakt | 24,0% van 446 | 24,0% van 446 |
| `grote_set.py 300 --blind`: weg | 92,2% van 348 | 92,2% van 348 |
| `grote_set.py 300 --blind`: controlewoorden geraakt | 13,3% van 555 | 13,3% van 555 |
| 'geboren' met 4.000 spaties erachter | 0,66 seconde | 0,01 seconde |

Per tekst vergeleken geeft de kern bij 3 van de 764 teksten een andere uitkomst:
- een geboortedatum tussen haakjes ("your date of birth (dd/mm/jjjj)") wordt nu wel gevonden;
- een datum met een tijd is geen telefoonnummer meer (twee keer, in een uitleg in de code).

Slechter geworden: 0.
Niet gemeten: met het taalmodel erbij. De workflow Modelmeting doet dat, maar die is sinds 17-12-2026 rood.

Oordeel: doorvoeren, want er gaat niets verloren, er wordt één gegeven meer gevonden en een lange lege ruimte maakt hem niet meer traag.
