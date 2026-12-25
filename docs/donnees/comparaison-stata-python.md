# Comparaison des fichiers CEQ finaux : Stata contre Python

Outil : `openfisca_ceq_afrique_ouest/tools/comparer_donnees_finales.py`. Il lance `build_ceq_data` sur deux jeux de
fichiers `TaxeIneq_prdt_<ISO>.dta` et `TaxeIneq_inc_harm_<ISO>.dta`, la référence (livrée par les do-files Stata
TaxIneq) et le candidat (produit par les builders Python de `data/`), puis compare les tables finales `person` et
`household`. Les lignes sont appariées sur `pers_id` ou `hh_id`, jamais sur leur rang. **Aucune tolérance** : tout
écart est rapporté, avec son maximum absolu et relatif.

```
python -m openfisca_ceq_afrique_ouest.tools.comparer_donnees_finales \
    --pays mali --reference <dossier des .dta Stata> --candidat <dossier des .dta Python>
```

Le code de sortie vaut 0 si les deux tables sont identiques, 1 sinon.

## Résultats au 25/12/2026

Référence : `Projet_Micro_Sim/resultats` (Dropbox). Candidats produits dans un dossier temporaire par les commandes
`produire` des builders.

| Pays | Candidat | `household` | `person` |
|------|----------|-------------|----------|
| Sénégal 2011 (ESPS) | `esps_2011 produire` | 170 / 170 (depuis la somme par ménage en double précision, voir plus bas) | 26 / 26 |
| Mali 2011 (EMOP) | `emop_2011 produire --tirages-de <TaxeIneq_inc_harm_MLI.dta>` | 105 / 106 ; `poste_4_1_1_item_1` (loyer imputé) : 5 427 ménages, écart max 2,0e-7 FCFA (relatif 8,7e-14) | 23 / 23 |
| Mali 2011 (EMOP) | `emop_2011 produire` (tirages de numpy) | idem | 17 / 23 : les 6 revenus d'activité imputés diffèrent (tirages aléatoires) |
| Côte d'Ivoire 2014 (ENV 2015) | `env_2015 produire --alimentation-du-run <wip>` (mode conditionnel) | 487 / 487 | 26 / 26 |

Lecture des écarts restants :

- **Mali, loyer imputé** : l'écart vient du fichier de consommation produit (produit 83), pas de `build_ceq_data` :
  moindres carrés de l'imputation du loyer en double précision (voir [EMOP 2011](emop-2011-mli.md), reproductibilité
  bit à bit).
- **Mali, revenus imputés** : le do-file tire ces revenus avec `rnormal` de Stata, que numpy ne reproduit pas.
  `--tirages-de` reprend les tirages du fichier livré (`data.emop_2011.revenus.tirages_repris`) : l'égalité de ces
  colonnes est alors conditionnelle à ces tirages.
- **Côte d'Ivoire** : le fichier de l'alimentation (`AFD/aliment_apureT.dta`) manque (demandé aux coauteurs).
  Sans lui, `produire` s'arrête ; `--alimentation-du-run` reprend du run (`data/micro/CIV/wip`) les dépenses
  alimentaires et l'autoconsommation, tout le reste étant recalculé (voir [ENV 2015](env-2015-civ.md)). L'égalité des
  colonnes qui dépendent de l'alimentation est donc conditionnelle à ces valeurs ; le code qui lit l'alimentation
  n'est pas contrôlé. Pour cette comparaison, l'écriture des revenus harmonisés a été complétée : étiquettes de valeur
  (sans elles, `build_ceq_data` échoue sur `cov_i_lien_cm`) et types de stockage entiers du fichier livré.

## Écart corrigé grâce à l'outil

Ménage malien `098105` : deux lignes « Chef du menage » dans les données. `build_ceq_data` gardait comme chef la
première ligne rencontrée, si bien que le rôle dépendait de l'ordre des lignes du fichier, que le tri de Stata ne fixe
pas (les deux fichiers contiennent les mêmes valeurs dans un ordre différent). Depuis OUT-05, le chef retenu est le
plus petit identifiant de personne (`09810501`, aussi le plus âgé), règle d'égalité de
`data.personne_de_reference` ; l'autre devient conjoint.

## Écart corrigé : somme par ménage en simple précision (Sénégal)

`direct_transfers` différait sur 2 ménages (`70014` : 0,03125 FCFA ; `81405` : 0,0005 FCFA). Les revenus individuels
(`rev_i_transferts_publics`) sont pourtant identiques dans les deux fichiers ; seul l'ordre des lignes diffère
(Stata ne fixe pas l'ordre des membres dans un ménage ; le fichier Python est trié par `pers_id`), sur 5 578
ménages. `build_income_dataframes` sommait les revenus par ménage en simple précision (type des `.dta`), et une
somme en simple précision dépend de l'ordre de ses termes au dernier bit. Depuis le 25/12/2026, la somme se fait en
double précision (`data.income_loader.sommer_par_groupe`), comme `collapse` et `egen total` dans Stata. Le Sénégal est
identique (170 / 170, sortie 0). Le Mali et la Côte d'Ivoire, rejoués le 26/12/2026 après ce correctif,
sont inchangés : Mali 105 / 106 (seul écart, le loyer imputé) et 23 / 23 avec `--tirages-de` ; Côte d'Ivoire
487 / 487 et 26 / 26 en mode conditionnel.

