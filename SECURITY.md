# Security · Beveiliging

Bijgewerkt: 24-12-2026

## Reporting a problem

Found a security problem in one of these plugins? Please report it privately through the contact form at <https://koekoek.ai/#contact> (mention "security" and the plugin name). Do not open a public issue for security problems. We aim to reply within 2 working days.

Scope: the code in this repository. Nest Privacy runs fully on your own computer and sends nothing to Koekoek or anyone else.

## Een lek melden

Een beveiligingsprobleem gevonden in een van deze plugins? Meld het via het contactformulier op <https://koekoek.ai/#contact> (noem "beveiliging" en de naam van de plugin), niet in een openbaar issue. We reageren binnen 2 werkdagen.

## Regels

Elke regel noemt de test die hem afdwingt. Is die er niet, dan staat er GAT.

| Regel | Afgedwongen door |
|---|---|
| Een push met een persoonsgegeven of geheim stopt, zonder de waarde te tonen | `test_nest_privacy.py`: test_hook_houdt_push_met_bsn_of_geheim_tegen_zonder_waarde |
| Claude leest geen databestand met persoonsgegevens via de Read-tool | `test_nest_privacy.py`: test_lees_hook_houdt_databestand_met_persoonsgegevens_tegen |
| De vertaaltabel is versleuteld (Windows) of alleen leesbaar voor het eigen account, en verdwijnt na 30 dagen | `test_nest_privacy.py`: test_sleutel_en_tabel_niet_leesbaar_en_alleen_voor_jou en test_wissen_en_oude_tabellen_verdwijnen_vanzelf |
| Nest Privacy stuurt geen tekst naar een server | `test_nest_privacy.py`: test_server_blijft_lokaal (alleen de herkenner; de rest van de plugin: GAT) |
| Nest-pro stuurt alleen een geanonimiseerde diff naar de server | GAT: staat als stap in de skill, geen test |
| Niemand pusht met Nest-local rechtstreeks of met force naar de hoofdtak | `test_plugins.py`: test_niet_direct_naar_main en test_branch_pushen_mag_force_naar_main_nooit (overgeslagen als de bouwstenen er niet zijn, zoals in de CI van deze repo) |
| Een bouwsteen wordt nooit buiten het project neergezet | `test_plugins.py`: test_bouwsteen_doel_binnen_project_en_bron_binnen_nest |
| Geen persoonsgegevens in deze repo | `.github/workflows/ci.yml`, stap "Geen persoonsgegevens" |
| Geen geheimen in deze repo | `scripts/nest/schoon_check.py` via `.github/workflows/nest-algemeen.yml` |

## Versies die updates krijgen

Alleen de nieuwste versie.
