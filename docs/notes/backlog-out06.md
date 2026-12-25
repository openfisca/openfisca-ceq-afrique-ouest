# Backlog : OUT-06, reprise du TODO 2020 (issue #3)

État au 25/12/2026. Fait dans cette session : la partie de l'issue #3 qui ne demande aucune décision.

## Fait

- Point 9 : le bug NaN de `inflate_variables_sum_to_target` était déjà corrigé sur `master`. Liste des impôts
  indirects modifiée en place, et `fillna` non défini : corrigés dans openfisca-ceq 3.0.1 (openfisca/openfisca-ceq#121).
  Lien mort vers `documentation/backlog.md` : `docs/pipeline.md` réécrit (état vérifié le 25/12).
- Point 7 : test `test_simulation_croisee` (législation du Sénégal sur les données du Mali). Les postes perdus sont
  listés dans `scenario.postes_ignores`, avec un avertissement. Tableau des combinaisons dans `docs/pipeline.md`.
- Point 8 : `results.inequality.means_by_decile`, moyenne par habitant des revenus et de la consommation, par décile.
- Point 5 : `social_security_contributions` = agrégats du cœur (santé, retraite, autres) ; valeurs inchangées
  (SEN 88,33, MLI 19,27, CIV 275,67 Md FCFA).

## Décisions attendues

1. **Droits de douane, produits « biens spécifiques » avant 2015 (bloquant pour le Mali et la Côte d'Ivoire).**
   `indirect_taxes` échoue en 2011 (Mali) et en 2014 (Côte d'Ivoire) : la nomenclature TaxIneq place 3 produits
   (Mali) et 13 (Côte d'Ivoire) dans la bande à 35 % du TEC de la CEDEAO, que les modèles datent du 1er janvier 2015.
   Les labs sont aussi concernés (Mali 2.6.0, Côte d'Ivoire 1.8.0 ont déjà cette date) : `deploy` a été prévenu.
   - A. Avant 2015, appliquer à ces produits la bande `consommation_finale` (20 %), dernière bande du TEC de l'UEMOA.
     Avantage : fidèle au droit de l'année. Inconvénient : correspondance produit par produit à faire dans l'étude.
   - B. Appliquer 35 % malgré tout (en donnant au paramètre une valeur avant 2015). Avantage : rapide.
     Inconvénient : anachronique, et cela fausse le modèle.
   - C. Reclasser ces produits dans la nomenclature selon l'année de l'enquête. Avantage : explicite.
     Inconvénient : touche un fichier des coauteurs (Dropbox).
   - **Recommandation : A**, codée dans l'étude, la nomenclature restant intacte. Je changerais de recommandation si
     les coauteurs indiquent un autre classement pour l'UEMOA avant 2015.
2. **`nontaxable_income`** (sans effet sur les résultats aujourd'hui) : faut-il y ajouter l'autoconsommation, le loyer
   imputé et les dons (`gifts_sales_durables`) ? Recommandation : oui pour les trois, `other_income` à laisser
   tant que son contenu n'est pas documenté.
3. **Simulations croisées sans perte de consommation** : prendre les produits dans la nomenclature des données et
   leurs taux dans celle de la législation, ce qui suppose une correspondance des produits entre pays.
   Recommandation : ne pas le faire tant qu'aucune étude ne le demande.

## Reports (issue #3, points à décision ou à source)

- Points 1 à 4 et 6 : branche `ceq` du Sénégal, impôts directs du Mali et de la Côte d'Ivoire, accises et taxes
  spécifiques (fichier `taux_implicite.xlsx` à retrouver), dépenses publiques hors éducation. Ce sont des choix de
  modélisation ; ils restent ouverts dans l'issue #3.
- Point 8 : exports reproductibles (aujourd'hui seulement `notebooks/export.ipynb`).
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

Relecture (26/12) de la PR #42 de deploy (année d'enquête paramétrable dans les loaders) : code d'accord. Elle reste
bloquée par la CI, car le test importe `expenditures_loader`, qui lit `[ceq]`, à la collecte. Correctif proposé dans
la PR ; deploy le pousse depuis sa worktree. À faire ensuite : `build_ceq_survey_scenario` doit passer `survey_year`.
La partie « produire EHCVM au format TaxeIneq » (branche `ehcvm-production`) n'a pas encore de PR.

## Suivi du 26/12

- Comparaisons du Mali et de la Côte d'Ivoire rejouées après la PR #40 : inchangées (PR #43).
- Décision sur la douane avant 2015 : toujours attendue (point 1 ci-dessus).
