# Régimes d'enquête : reproduction et ex post

Chaque couple (pays, vague) relève d'un des deux régimes (décision Q338 b, 29/12/2026). Le régime est déclaré une
seule fois, dans le registre [`openfisca_ceq_afrique_ouest/registre_enquetes.csv`](https://github.com/openfisca/openfisca-ceq-afrique-ouest/blob/master/openfisca_ceq_afrique_ouest/registre_enquetes.csv)
(colonnes : pays, enquête, année, régime, cible, servie par un lab, gelée, builder, note) ; la garde de fusion, le
relevé ex post et les marqueurs des tests s'en déduisent.

| Couple | Régime | Cible | Servie par un lab |
|---|---|---|---|
| Sénégal, ESPS 2011 | reproduction | fichiers TaxIneq de l'étude de 2020 | oui |
| Mali, EMOP 2011 | reproduction | fichiers TaxIneq de l'étude de 2020 | oui |
| Côte d'Ivoire, ENV 2015 | reproduction | fichiers TaxIneq de l'étude de 2020 (mode conditionnel) | oui |
| Sénégal, EHCVM 2021 | reproduction | aucune : garde interne tenue à chaque PR | oui (lab protégé, provisoire) |
| Mali, EHCVM 2021 | ex post | aucune | non |
| Côte d'Ivoire, EHCVM 2021 | ex post | aucune | non |
| Sénégal, EHCVM 2018 | ex post | aucune (candidate : papier de recherche AFD n° 338) | non |
| Côte d'Ivoire, EHCVM 2018 | ex post, gelée | aucune | non |
| Mali, EHCVM 2018 | ex post, gelée, sans builder | aucune | non |

Les écarts mesurés aux oracles TaxIneq sont dans [Comparaison Stata / Python](comparaison-stata-python.md).

## Reproduction : la garde de fusion

Une PR est fusionnable quand la CI est verte (tests sans données) **et** que la reproduction est inchangée :

```bash
make reproduction                          # = pytest -rs -m reproduction openfisca_ceq_afrique_ouest/tests
make reproduction PREFIXE="ppg-long --"    # sur le poste partagé (calcul long)
```

Les tests des trois enquêtes de référence lisent leurs dossiers par variables d'environnement
(`OPENFISCA_SENEGAL_ESPS_2011`, `OPENFISCA_SENEGAL_TAXINEQ`, `OPENFISCA_SENEGAL_TAXINEQ_DO`, `OPENFISCA_MALI_EMOP_2011`,
`OPENFISCA_MALI_TAXINEQ`, `OPENFISCA_MALI_TAXINEQ_DO`, `OPENFISCA_COTE_D_IVOIRE_ENV_2015`,
`OPENFISCA_COTE_D_IVOIRE_TAXINEQ` ; voir les fiches [ESPS 2011](esps-2011-sen.md), [EMOP 2011](emop-2011-mli.md),
[ENV 2015](env-2015-civ.md)) ; les autres, par `raw_data.ini`. Une variable absente fait sauter ses tests : lire
les sauts (`-rs`) avant de conclure à une reproduction inchangée.

Sans les données, ces tests sont sautés (la CI ne les voit pas) : la garde se lance sur un poste qui a les
enquêtes, et sa sortie se colle dans la PR quand celle-ci touche la chaîne commune. Un écart doit être expliqué
avant la fusion.

## Ex post : le relevé périodique

Les vagues ex post (builder présent, vague non gelée) sont relevées après coup, une à la fois, sans bloquer aucune
fusion :

```bash
ppg-long -- python -m openfisca_ceq_afrique_ouest.releve_ex_post --production
python -m openfisca_ceq_afrique_ouest.releve_ex_post --liste           # vagues relevées
python -m openfisca_ceq_afrique_ouest.releve_ex_post --vague civ-ehcvm-2018   # une vague à la demande
```

Le relevé passe les tests à données de chaque vague (`pytest -m enquete_<pays>_<enquete>_<année>`) puis, avec
`--production`, produit ses fichiers TaxeIneq provisoires dans un dossier temporaire. Il écrit hors du dépôt
(`~/.cache/openfisca-ceq-afrique-ouest/releves-ex-post/<date>/releve.md` et un journal par étape). Un écart
inexpliqué ouvre une issue ; les gardes des vagues ex post se remettent à jour par une seule PR par relevé. Rythme
prévu : hebdomadaire, et avant toute mise en service d'une vague.

## Marqueurs pytest

`tests/conftest.py` rattache chaque test à données à l'enquête qu'il lit (`TESTS_A_DONNEES`, plus les tests
paramétrés par `country` des modules à données, qui lisent l'enquête de référence du pays) et lui pose :

- le marqueur du régime de l'enquête, `reproduction` ou `ex_post`, lu dans le registre ;
- un marqueur par couple, `enquete_<pays>_<enquete>_<année>` (par exemple `enquete_sen_ehcvm_2021`).

Un nouveau test à données s'ajoute à `TESTS_A_DONNEES` ; `test_registre_enquetes.py` (sans données, en CI) vérifie
que chaque rattachement désigne un test existant et une enquête du registre.

## Promotion d'une vague

Une vague ex post passe en reproduction quand **une cible existe** (méthode validée par les coauteurs, ou étude
publiée à reproduire) **et** qu'elle est **servie par un lab** (ou citée dans un livrable). La promotion est une PR
qui change sa ligne du registre (`regime`, `cible`, `servie_lab`) ; les tests suivent sans autre modification. Le
retour en ex post reste possible (cible retirée).
