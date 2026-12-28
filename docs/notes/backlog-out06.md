# Backlog : OUT-06, reprise du TODO 2020 (issue #3)

État au 26/12/2026. Fait dans cette session : la partie de l'issue #3 qui ne demande aucune décision.

## #59, impôt des petits contribuables CI (PR #69) : Q271 a et Q272 b appliquées le 29/12

Reports :
- La nomenclature de `f3b_codentreprise` (ENV 2015) est déduite des libellés : codes 50000 à 52999 pris comme branche
  commerce. Aucune documentation de l'enquête ne la confirme.
- Les réparations (50200, 50420, 52500) sont classées en commerce, comme dans la modalité 6 de `s10q17a` de l'EHCVM.
  Leur classement fiscal reste à vérifier.
- La clé `[env_2015] afd` n'est pas encore dans le `raw_data.ini` de la machine. Sans elle, l'impôt ENV 2015 vaut 0,
  avec un avertissement.
- Effet du taux commerce : -6,1 % sur l'EHCVM 2021, contre -10 % attendu. L'IME ne distingue pas le commerce.

## Fait

- Point 9 : le bug NaN de `inflate_variables_sum_to_target` était déjà corrigé sur `master`. Liste des impôts
  indirects modifiée en place, et `fillna` non défini : corrigés dans openfisca-ceq 3.0.1 (openfisca/openfisca-ceq#121).
  Lien mort vers `documentation/backlog.md` : `docs/pipeline.md` réécrit (état vérifié le 25/12).
- Point 7 : test `test_simulation_croisee` (législation du Sénégal sur les données du Mali). Les postes perdus sont
  listés dans `scenario.postes_ignores`, avec un avertissement. Tableau des combinaisons dans `docs/pipeline.md`.
- Point 8 : `results.inequality.means_by_decile`, moyenne par habitant des revenus et de la consommation, par décile.
- Point 5 : `social_security_contributions` = agrégats du cœur (santé, retraite, autres) ; valeurs inchangées
  (SEN 88,33, MLI 19,27, CIV 275,67 Md FCFA).

## Décisions de l'auteur (25/12, relayées par roadmap, wt_gr8nuyrkz9bv) : appliquées le 26/12

1. **Douane des « biens spécifiques » avant 2015 : option A.** Avant 2015, les produits que la nomenclature TaxIneq
   place dans la bande à 35 % du TEC de la CEDEAO (Mali : 3, Côte d'Ivoire : 13) paient la bande
   `consommation_finale` (20 %) du TEC de l'UEMOA. Codé dans l'étude comme repli conventionnel
   (`openfisca_ceq_afrique_ouest/replis.py`, appliqué par `build_ceq_survey_scenario`), nomenclature intacte.
   Mali 2011 : douane 21,2 Md FCFA ; Côte d'Ivoire 2014 : 168,5. Question du classement UEMOA posée aux coauteurs
   (Q11 de `questions-coauteurs-2027-01-11.md`). Les labs (Mali 2.6.0, Côte d'Ivoire 1.8.0) peuvent reprendre le
   même repli (`TaxeIneqCountry.conventional_fallbacks`) : à deploy de décider, pas de montée du cœur avant le 07/01
   sans le lui dire.
2. **`nontaxable_income`** : autoconsommation, loyer imputé et dons ajoutés ; `other_income` laissé dehors tant que
   son contenu n'est pas documenté. Sans effet sur les résultats.
3. **Simulations croisées sans perte de consommation** : non, tant qu'aucune étude ne le demande.

## Reports (issue #3, points à décision ou à source)

- Points 1 à 4 et 6 : branche `ceq` du Sénégal, impôts directs du Mali et de la Côte d'Ivoire, accises et taxes
  spécifiques (fichier `taux_implicite.xlsx` à retrouver), dépenses publiques hors éducation. Ce sont des choix de
  modélisation ; ils restent ouverts dans l'issue #3.
- Point 8 : exports reproductibles : commande `python -m openfisca_ceq_afrique_ouest.results.exports` (issue #57,
  voir `docs/pipeline.md`) ; `notebooks/export.ipynb` retiré. Reste : la lancer sur les enquêtes locales.
- Sénégal sur données de la Côte d'Ivoire 2014 : `abattement_proportionnel[abattement_forfaitaire]` vaut `null`
  depuis 2013 dans openfisca-senegal ; la législation de 2014 ne s'applique donc pas avec le code actuel.

## Hors OUT-06 : EHCVM au format TaxeIneq (LAB-24, session deploy)

Sonde de deploy (25/12) : le builder EHCVM produit des codes bruts que `build_ceq_data` ne lit pas. Partage convenu :
deploy fait la partie mécanique (recodages et étiquettes) en PR ici ; relecture par la session de ce dépôt. Choix de
méthode soumis à l'auteur :
- `cov_i_cadre` à partir de la csp EHCVM (10 modalités → cadre / non-cadre) ;
- `cov_i_categorie_CGU`, `cov_i_secteur_calage`, `cov_i_secteur_activite` (vides en 2021) ;
- `rev_i_transferts_publics` du Sénégal 2021 (vide ; `income_loader` refuse une colonne vide).
Échéance indicative : réunion TaxIneq du 07/01/2027.

PR #42 (année d'enquête paramétrable) : fusionnée le 25/12, CI verte ; `build_ceq_survey_scenario` accepte
`survey_year`.

PR #45 (`ehcvm-production`, produire EHCVM au format TaxeIneq) : relue le 26/12, d'accord sur le fond (recodages
conformes à l'ESPS). Bloquée par un conflit avec #42 dans `income_loader.py`, résolution indiquée dans la PR et
testée en local (144 réussis, 29 sautés ; test CIV 2021 sur données réelles réussi). À deploy de résoudre et de
fusionner. Reports issus de la PR :
- niveau d'enseignement : le builder lit `s02q16` (année dans le cycle), pas le cycle ;
- SEN 2021 : `ParameterNotFoundError abattement_proportionnel[abattement_forfaitaire]` au 2021-01-01
  (openfisca-senegal ; signalé à la session senegal le 26/12) ;
- MLI 2021 : revenu de marché (3 558,7 Md) inférieur à la consommation (4 415,9 Md), à regarder côté données ;
- fichiers provisoires : transferts publics SEN et MLI mis à zéro, à dire dans tout tableau qui en sortira.

## Suivi du 26/12

- Comparaisons du Mali et de la Côte d'Ivoire rejouées après la PR #40 : inchangées (PR #43).
- Décisions de l'auteur appliquées (douane avant 2015, `nontaxable_income`) ; PR #45 relue.
