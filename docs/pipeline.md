# Pipeline de simulation

Cette page décrit comment un scénario d'enquête CEQ est construit pour un pays
d'Afrique de l'Ouest, et l'état connu du pipeline.

## Vue d'ensemble

Le point d'entrée est la fonction
[`build_ceq_survey_scenario`][openfisca_ceq_afrique_ouest.survey_scenario.build_ceq_survey_scenario]
du module `openfisca_ceq_afrique_ouest.survey_scenario` :

```python
from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

scenario = build_ceq_survey_scenario("senegal", year=2011)
```

Elle enchaîne les étapes suivantes :

1. **Chargement paresseux du système socio-fiscal pays.**
   `country_tax_benefit_system_class(legislation_country)` importe à la demande le
   package pays (`openfisca-senegal`, `openfisca-mali` ou `openfisca-cote-d-ivoire`).
   Seul le pays demandé est importé : on peut travailler avec un seul package pays
   installé.

2. **Greffe du framework CEQ.** `ceq(CountryTaxBenefitSystem())` applique la réforme
   `ceq` du module `ceq_framework.py`. Cette réforme ajoute les variables
   d'enquête propres à l'étude (`cadre`, `labor_type`, `secteur_*`, `survey_income`,
   …) puis délègue au cœur via
   `openfisca_ceq.tools.tax_benefit_system_ceq_completion.add_ceq_framework`, qui
   injecte les concepts CEQ génériques (revenus de marché, transferts, etc.).

3. **Ajout des produits de consommation** (`add_coicop_item_to_tax_benefit_system`)
   et, optionnellement, d'une variable `consumable_income`
   (`adjust_indirect_taxation=True`).

4. **Chargement des données** d'enquête (`build_ceq_data`) : dépenses, revenus,
   cibles, via les chargeurs de `data/`.

5. **Construction du scénario** `CEQSurveyScenario` (sous-classe
   d'`AbstractSurveyScenario`). En variante seulement, on peut ajouter un calage
   vers les cibles de valeur ajoutée brute et de consommation (`inflate=True`).
   Le cas central des études d'incidence n'est pas calé (Q494 a). Les cibles sont
   celles de l'année des données. S'il n'en existe pas dans le classeur,
   `CibleAbsente` est levée, sauf si des cibles sourcées sont fournies par
   `cibles_calage`. Les coefficients appliqués sont dans
   `scenario.coefficients_calage` (tbs-explorer#31).

## API côté cœur : `ceq` / `add_ceq_framework`

- `ceq` (dans ce dépôt, `ceq_framework.py`) est une réforme OpenFisca qui
  **câble** les variables d'enquête concrètes de l'étude.
- `add_ceq_framework` (dans le cœur `openfisca-ceq`) est l'API **générique** qui
  greffe les concepts CEQ sur un système socio-fiscal pays.

!!! note "Garde-fou"
    `add_ceq_framework` refuse un système socio-fiscal contenant déjà les variables
    CEQ calculées : il s'applique au système d'un *package pays*
    (openfisca-senegal / -mali / -cote-d-ivoire), pas au paquet CEQ lui-même.

Validation connue : `ceq(SenegalTBS)` greffe 97 variables (19 → 116) ; `market_income`,
`education_net_transfers`, `health_net_transfers` et `in_kind_transfers` se calculent et sont conformes.

## État connu (vérifié le 25/12/2026)

Avec openfisca-ceq 3.0, openfisca-policy 7.2, openfisca-senegal 0.29.5, openfisca-mali 3.2.0 et
openfisca-cote-d-ivoire 2.3.4, sur les données TaxIneq locales :

- **Construction du scénario** : `build_ceq_survey_scenario` aboutit pour les trois pays
  (`tests/test_survey_scenario.py`). L'ancien blocage par la dérive d'API de survey-manager est levé
  (migration vers Data-Manager et Policy).
- **Sénégal 2011** : la chaîne calcule jusqu'aux impôts indirects.
- **Mali 2011 et Côte d'Ivoire 2014 : impôts indirects calculés grâce à un repli conventionnel** (depuis le
  26/12/2026). La nomenclature TaxIneq des produits (`Produits_MLI.xlsx` : 3 produits, `Produits_CIV.xlsx` : 13)
  classe des produits dans la cinquième bande du tarif extérieur commun de la CEDEAO (35 %), que les modèles datent,
  sources à l'appui, du 1er janvier 2015 (openfisca-mali depuis 2.2.0, openfisca-cote-d-ivoire depuis 1.4.0). Sans
  repli, `indirect_taxes` lève `ParameterNotFoundError: droits_douane[biens_specifiques]`. Décision de l'auteur
  (25/12, option A de `docs/notes/backlog-out06.md`) : avant 2015, ces produits paient la dernière bande du TEC de
  l'UEMOA, consommation finale (20 %). `build_ceq_survey_scenario` l'applique (`replis.BIENS_SPECIFIQUES_AVANT_2015`),
  la nomenclature des coauteurs restant intacte ; le repli est tracé dans `scenario.replis_appliques` et dans les
  métadonnées du paramètre (`repli_conventionnel`). Résultats (Md FCFA) : Mali 2011, TVA 211,9, douane 21,2 ;
  Côte d'Ivoire 2014, TVA 559,4, douane 168,5 (`test_douane_biens_specifiques_avant_2015`). Classement à confirmer
  par les coauteurs (Q11 de `docs/notes/questions-coauteurs-2027-01-11.md`).

## Conventions de modélisation

Hypothèses retenues faute de règle codée ou de donnée ; chacune renvoie à sa décision.

- **Éligibilité à la CGU au Sénégal : catégorie de l'enquête prise comme entrée** (décision Q217 a de
  l'auteur, 27/12/2026, issue #58, suite de #3 point 1). openfisca-senegal porte le barème de la CGU (taux unique
  LF 2020), mais aucune règle d'éligibilité (seuil de chiffre d'affaires) n'est codée. `categorie_cgu` est lue
  dans l'enquête (`cov_i_categorie_CGU`, correspondance dans `data_ceq_correspondence.py`) sans recalcul ; valeur
  manquante = -1, hors CGU. Limite connue : la colonne est vide dans EHCVM 2021 (LAB-24) : tous les
  indépendants y tombent hors CGU par défaut.
- **Revenu agricole : brut = net au Mali et en Côte d'Ivoire** (décision Q219 a de l'auteur, 27/12/2026,
  issue #60, suite de #3). Aucun impôt agricole n'est modélisé dans openfisca-mali ni openfisca-cote-d-ivoire ;
  `rev_i_agricoles` alimente `revenu_agricole` tel quel, sans inversion net → brut.
- **Santé : coût unitaire × recours aux soins de l'enquête, comme l'éducation** (décision Q221 de l'auteur,
  27/12/2026, issue #62, suite de #3). `health_out_patient` = somme sur le ménage de `sante_consultations_publiques`
  × coût unitaire ambulatoire ; `health_in_patient` = somme de `sante_hospitalisations_publiques` × coût unitaire
  hospitalier (`ceq_framework.add_health_unit_cost`). Coûts dans
  `assets/unit_cost_of_health_public_service_by_country.csv` : dépense publique intérieure 2021 en soins curatifs
  ambulatoires (HC.1.3) et hospitaliers (HC.1.1) de la base GHED de l'OMS (comptes de la santé des ministères),
  divisée par les recours pondérés de l'EHCVM 2021. Recours (`revenus_2021.recours_soins`, colonnes facultatives
  `cov_i_sante_*`, `construire(..., sante=True)`) : consultation publique des 30 derniers jours (`s03q05`, `s03q07`)
  × 12 (`CONSULTATIONS_PAR_AN_PAR_EPISODE_30_JOURS` ; décision Q249 a, 28/12 : pratique courante pour un rappel de
  30 jours) ;
  hospitalisations des 12 derniers mois (`s03q20`) si le lieu de la dernière (`s03q23`) est public. La production
  (`python -m openfisca_ceq_afrique_ouest.data.ehcvm produire`) écrit ces colonnes par défaut pour les EHCVM 2018
  et 2021 (`--sans-sante` pour les omettre ; la fiche les nomme dans `colonnes_sante`).
  **Année du coût (décision Q429 a, 31/12/2026)** : coût de l'année de l'enquête, dépense GHED N / recours de
  l'EHCVM N, une ligne par pays, catégorie et année (colonne `Year`). La formule prend la ligne de l'année
  simulée (l'année de l'enquête dans un calcul ex post) ; à défaut, la dernière année antérieure, avec un
  avertissement. Lignes présentes : 2021 pour les trois pays ; 2018 pour le Sénégal (34,1 et 36,3 Md FCFA, soit 1 552
  FCFA par consultation et 85 871 FCFA par hospitalisation) et la Côte d'Ivoire (126,5 et 29,1 Md FCFA ; 33,80 M
  consultations publiques et 1,018 M hospitalisations, soit 3 743 et 28 580 FCFA ; recours calculés par
  `docs/notes/q429_recours_civ_2018.py`) ; pas de builder Mali 2018 (Q341).
  **Enquêtes sans recours** : ni l'ESPS 2011, ni l'EMOP 2011, ni l'ENV 2015 harmonisées n'ont de variable de
  recours : la santé y vaut 0, quelle que soit l'année du coût.
- **Impôt synthétique** (impôt des petits contribuables ; issue #59, décisions Q218 a et Q254 b ;
  `impot_synthetique.py`) : pour les seuls non-salariés que l'enquête dit formels (`revenu_non_salarie`), classé
  en `other_taxes` (autres impôts directs, compris dans `direct_taxes`). Mali seulement (openfisca-mali >= 3.3.0) ;
  branchement conditionnel, rien ne change pour un pays sans la variable `impot_synthetique`. Assiette : colonne
  harmonisée facultative `cov_i_chiffre_affaires` (chiffre d'affaires annuel de l'enquête brute) si présente,
  sinon revenu formel / taux de marge (`TAUX_MARGE_BY_COUNTRY`, Mali 0,308 : médiane pondérée bénéfice / CA des
  478 entreprises formelles de l'EHCVM 2018 Mali, section 10). Chiffre d'affaires dans les enquêtes brutes :
  EMOP 2011 Mali aucun (effectif `w19`, activité `w15`, NIF `w18d` seulement) ; EHCVM 2018 et 2021 (Mali, Côte
  d'Ivoire), section 10 entreprises : ventes du dernier mois `s10q46` + `s10q48` + `s10q50` × mois d'activité
  `s10q59`, effectif `s10q61*`/`s10q62a_*`, branche `s10q17a` ; ENV 2015 Côte d'Ivoire : `actgenrevenu.f14` (CA du
  dernier mois) × `f5`, déjà calculé dans `env_2015.menages.independants` (`chiffre_affaire`), régime fiscal
  `f17`, employés `f13`.
  **Avertissements** : au Mali 2011 (EMOP, fichier TaxIneq), assiette reconstituée par le taux de marge ; tous
  les assujettis sont traités en commerçants (grille par CA ou tarif des revendeurs ; le tarif des artisans par
  nombre d'ouvriers n'est pas appliqué) ; impôt dû, pas impôt payé (ni sous-déclaration ni non-recouvrement).
  Recette simulée Mali 2011 : 3,87 Mds FCFA (233 assujettis dans l'échantillon, 80 316 pondérés ; 28/12/2026).
  **Côte d'Ivoire** (openfisca-cote-d-ivoire >= 2.5.0) : `impot_petits_contribuables` (impôt synthétique, CGI
  art. 77, jusqu'en 2020 ; TCE, TEE et IME depuis 2021), assiette `chiffre_affaires` (CA TTC annuel). Aucun taux de
  marge fixé (`TAUX_MARGE_BY_COUNTRY["cote_d_ivoire"] = None`, décision attendue) : sans `cov_i_chiffre_affaires`,
  l'impôt vaut 0 (avertissement au branchement). ENV 2015 (Q272 b) : `income_loader` joint à la lecture le CA
  d'`actgenrevenu` (formels seulement, `data.env_2015.chiffre_affaires.depuis_afd`) si `raw_data.ini` porte
  `[env_2015] afd = <dossier AFD>` ; sinon avertissement et impôt nul ; le fichier `TaxeIneq_inc_harm_CIV` n'est
  jamais réécrit. Branche commerce (Q271 a) : `cov_i_activite_commerciale` (0/1) -> `activite_commerciale` (taux
  « commerce » de 2021 : TCE 2 % contre 2,5 %, TEE 4 % contre 5 %) ; EHCVM : `s10q17a` modalité 6 (« Commerce de gros,
  détail et réparation de véhicules… »), la branche commerce devant faire au moins la moitié du CA formel de la
  personne ; ENV 2015 : `f3b_codentreprise` de 50000 à 52999 (divisions 50 à 52, vente et réparation de véhicules,
  commerce de gros et de détail), même périmètre que la modalité EHCVM ; hôtellerie-restauration hors commerce.
  `adherent_cga` reste à faux partout (non observé : borne haute). Sans effet avant 2021 (l'impôt synthétique ne
  distingue pas le commerce). Essai ENV 2015 (fichier TaxIneq + CA d'enquête, 29/12/2026) : législation 2014,
  18,8 Mds FCFA, 26 assujettis dans l'échantillon (16 465 pondérés) sur 330 formels (308 avec CA ; CA médian
  1,2 M, sous le seuil de 5 M) ; législation 2021 (mêmes données, CA non vieilli), 28,1 Mds, 306 assujettis ;
  avec la branche commerce (204 formels sur 308), 26,7 Mds (-5,2 %). Dans la chaîne (`build_ceq_survey_scenario`,
  CIV 2014, `[env_2015] afd` configuré, 29/12/2026) : `other_taxes` 18,76 Mds.
  EHCVM 2018 et 2021 (Côte d'Ivoire, Mali, Sénégal) : la production
  (`python -m openfisca_ceq_afrique_ouest.data.ehcvm produire`) écrit par défaut `cov_i_chiffre_affaires`
  (`revenus_2021.chiffre_affaires_independants` : ventes du dernier mois `s10q46` + `s10q48` + `s10q50` × mois
  d'activité `s10q59`, entreprises formelles seules, même règle que `rev_i_independants_taxe` ;
  `--sans-chiffre-affaires` l'omet). Essai CIV (CA d'enquête seul, sans simulation complète, 28/12/2026) : EHCVM 2018,
  821 formels dont 784 avec CA (médiane 1,37 M), législation 2018 : 75,9 Mds, 135 assujettis (87 519 pondérés) ;
  EHCVM 2021, 881 formels dont 847 avec CA (médiane 1,74 M), législation 2021 : 134,2 Mds, 846 assujettis
  (518 149 pondérés) ; avec la branche commerce (440 formels sur 847), 126,0 Mds (-6,1 % ; EHCVM 2018 sous
  législation 2021 : 119,8 -> 111,3 Mds, -7,1 %). Écart fort avec l'ENV 2015 (18,8 Mds) : impôt dû, non vieilli, valeurs extrêmes non
  examinées ; au Mali, cette colonne remplace le repli par le taux de marge quand elle est présente.

## Exports reproductibles

Le module `openfisca_ceq_afrique_ouest.results.exports` remplace `notebooks/export.ipynb` (issue #57) :

```bash
python -m openfisca_ceq_afrique_ouest.results.exports --pays mali --annee 2011 --sortie exports
python -m openfisca_ceq_afrique_ouest.results.exports --pays mali --annee 2011 --legislation senegal --stata
```

- `--pays` : pays des données ; `--legislation` : pays de la législation (défaut : `--pays`) ; `--annee` :
  année de la législation ; `--annee-enquete` : année de l'enquête (défaut : `data.year_by_country`) ;
  `--inflate`, `--revenus-depuis-depense` : options de `build_ceq_survey_scenario`.
- Sorties dans `<sortie>/<AAAA-MM-JJ>_<legislation>_<pays>_<annee>/` : bases `menages.csv` et `personnes.csv`
  (toutes les variables sauf `poste_*`, ou `--variables ...` ; `--stata` ajoute les `.dta`), `inegalites.csv`
  (Gini, parts des 40 % du bas et des 10 % du haut, par habitant), `moyennes_par_decile.csv`,
  `incidence_par_decile.csv` (impôts directs et indirects, transferts directs et en nature, rapportés au revenu de
  marché plus pensions, par décile de ce revenu par habitant), les graphes `moyennes_par_decile.png` et
  `incidence_par_decile.png` (extra `exports`, matplotlib ; `--sans-graphes` pour s'en passer) et
  `parametres.json` (arguments, date, version, replis appliqués, postes ignorés).
- Les données d'enquête restent locales (`raw_data.ini`) ; le test `tests/test_exports.py` tourne sur un
  scénario factice.

## Simulations croisées

`build_ceq_survey_scenario(legislation_country, data_country=...)` applique la législation d'un pays aux
données d'un autre. Les produits de consommation (variables `poste_*`) et leurs taux viennent de la
nomenclature du **pays de la législation** ; les dépenses des données sur des produits que cette nomenclature
ne connaît pas ne sont pas lues. La fonction les liste dans `scenario.postes_ignores` et l'annonce par un
avertissement.

| Législation | Données | Résultat |
|---|---|---|
| Sénégal | Mali 2011 | aboutit ; 24 postes maliens ignorés, consommation 1 688 Md FCFA au lieu de 2 626 (testé : `test_simulation_croisee`) |
| Sénégal | Côte d'Ivoire 2014 | échec : `abattement_proportionnel[abattement_forfaitaire]` vaut `null` depuis 2013 dans openfisca-senegal |
| Mali, Côte d'Ivoire | autre pays | non testé ; les douanes avant 2015 passent par le repli ci-dessus |

Une simulation croisée qui ne perd pas de consommation demanderait de prendre les produits dans la
nomenclature des données et leurs taux dans celle de la législation (correspondance des produits entre
pays) : non fait, et écarté par l'auteur tant qu'aucune étude ne le demande (25/12/2026).
