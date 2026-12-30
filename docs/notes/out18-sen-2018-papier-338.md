# OUT-18 suite : Sénégal 2018, transferts publics et simulation complète contre le papier AFD n° 338

Le 29/12/2026, par-dessus la branche `sn-ehcvm-2018` (PR #74). Chiffres **provisoires** (fichiers `--provisoire`,
sans calage, colonnes `A_DECIDER` manquantes, accises absentes). Papier : AFD, papier de recherche n° 338 (2025),
« Analyse de l'incidence de la fiscalité et des dépenses sociales sur la pauvreté et les inégalités au Sénégal »
(Gini par concept : graphique 18 ; effets marginaux : § 5.1 ; barème du PNBSF : scénario A).

## 1. Transferts publics ajoutés

Le papier compte quatre transferts directs ou assimilés (tableau 2) : PNBSF, bourse universitaire, cantines, CMU.
Cantines et CMU, comme les soins gratuits et la césarienne, sont des transferts en nature (revenu final) : hors
`rev_i_transferts_publics`. Les deux transferts monétaires ont une variable EHCVM 2018 :

| transfert | variable EHCVM 2018 | règle | bénéficiaires pondérés | montant (Md FCFA) | papier n° 338 |
|---|---|---|---|---|---|
| PNBSF | s15 code 16 « Transferts en cash du gouvernement / ONG » (1 211 ménages) | 25 000 FCFA × réceptions `s15q05`, plafond 4 | 243 506 ménages | 20,7 | 300 551 bénéficiaires × 100 000 = 30,1 ; ménages choisis par un modèle de probabilité calé sur les effectifs régionaux |
| bourse universitaire | `s02q28` (bourse ou allocation sur 12 mois), niveau `s02q14` supérieur ou post-secondaire | montant déclaré, au boursier | 56 284 personnes | 16,6 | attribution au hasard jusqu'aux effectifs administratifs |

Bourses déclarées à d'autres niveaux (64 élèves) : non comptées (journalisées). Barème :
`parametres/baremes_transferts_publics_sen_2018.csv`.

## 2. Simulation complète (législation 2018, `revenus_depuis_depense=True`)

Commande : `OPENFISCA_DATA_MANAGER_CONFIG_DIR=<copie des .ini avec consommation_2018 et revenus_harmonises_2018>
uv run --extra senegal python docs/notes/out18_simuler_sen_2018.py 2018 <TaxeIneq_inc_harm_SEN.dta>` (5 s, < 8 Go).

Gini par tête (pondération ménage × taille) :

| concept | papier 338 | simulation (disponible = consommation des produits, 7 152 Md) | variante disponible = `dtot` (8 428 Md) | écart variante − papier (pt) |
|---|---|---|---|---|
| marché + pensions | 39,2 | 41,7 | 39,8 | +0,6 |
| marché net (après impôts directs et cotisations) | 38,2 | 40,2 | 38,4 | +0,2 |
| disponible | 38,0 | 40,05 | 38,3 | +0,3 |
| consommable | 37,8 | 40,3 | 38,5 | +0,7 |
| final | 35,8 | 40,3 (santé, éducation en nature absentes) | 38,5 | +2,7 |

Effets marginaux des transferts sur le Gini du disponible (pdG, variante `dtot`) : PNBSF −0,138 (papier −0,27),
bourses +0,060 (papier +0,089), ensemble −0,078 (papier −0,19).

Agrégats (Md FCFA) : impôt sur le revenu 193,6 ; cotisations retraite 117,1, santé 27,0 ; pensions 136,0 ; TVA 667,7 ;
douane 106,2 ; accises 0.

Lecture :
- l'écart de 2 points entre les deux colonnes vient de l'agrégat de consommation : le scénario prend la somme des
  lignes produits (sans loyers imputés ni services des durables), le papier et la PR #74 l'agrégat `dtot` du
  producteur. La variante `dtot` décale chaque concept de (dtot − consommation des produits) ; pour le consommable,
  c'est une approximation (impôts indirects inchangés).
- variante `dtot` : marché + pensions et disponible à 0,3-0,6 pt du papier ; le sens disponible → consommable reste
  inversé (+0,2 ici, −0,2 dans le papier) : douane incluse ici et exclue du papier, accises et subventions (électricité,
  carburant, eau) absentes ici ;
- PNBSF deux fois moins redistributif : montant total plus faible (20,7 contre 30,1 Md) et ménages déclarants au lieu
  de ménages prédits.

## 3. Pêche 2018 (issue #71, portée après #72)

Le questionnaire 2018 pose la même question qu'en 2021 (vente « dans un mois » par saison, bilan U4 tbs-explorer) et
`s18_1_me` 2018 porte les mois de saison `s18q06_1__1..12` et `s18q06_2__1..12` : la correction de #72
(vente × nombre de mois « Oui » de la saison) s'applique telle quelle. **Fait** (chantier OUT-18, après fusion de
#72) : `SEN_2018_PECHE_VENTES` porte `mois="s18q06_1"`/`"s18q06_2"`, `SEN_2018.peche_table_mois="s18_1_me"`, et
`peche_regles_2021` annualise les ventes comme `revenus_2021.peche` (même journal `peche_ventes_sans_mois`).

Effet (pondéré par `pond_i`, Md FCFA, calcul léger comme #72, avant bornage du ménage) : pêche brute 145,7 → 801,3 ;
`rev_i_agricoles` (après bornage `[−2, 10] × dtot`, cultures + élevage + pêche) 93,5 → 209,3.

**Gini du disponible inchangé**, dans les deux colonnes du § 2/5.2 (lignes produits comme `dtot`) : sous
`revenus_depuis_depense=True` (règle OUT-06, `revenus_depuis_depense.py`), `disposable_income` (et les trois concepts
en amont, `market_income`/`market_income_plus_pensions`/`net_market_income`) sont reconstruits depuis la
consommation (`consumption` ou `dtot`), pas depuis `rev_i_agricoles` : le changement de la pêche ne touche, par
construction, ni le disponible ni son Gini (0,3834 en variante `dtot` avant et après, `docs/notes/out18_simuler_sen_2018.py`
rejoué sur le fichier `revenus_harmonises_2018` reconstruit). Il change seulement `rev_i_agricoles`, hors de la
chaîne CEQ du disponible dans ce régime.

## 4. Reports

- Consommation du scénario : `consumption` (lignes produits) ou `dtot` comme revenu disponible ? Le papier et l'ANSD
  prennent l'agrégat complet ; la règle OUT-06 (revenu disponible = consommation) ne dit pas lequel.
- Subventions (électricité, carburant, eau), accises, santé et éducation en nature : absents, d'où l'écart sur le
  consommable et le final.
- Calage des effectifs du PNBSF (300 551) : non fait (le papier cale par région).
- Pêche 2018 : fait (§ 3, OUT-18 après #72).

## 5. Suite 2 (30/12/2026) : non-régression, revenu final, calage du PNBSF

Branche `sn-2018-suite2`, empilée sur `sn-2018-suite` (PR #75). Rien n'est tranché pour Q347 : les deux définitions
du revenu disponible sont montrées côte à côte.

### 5.1 Non-régression

`pytest` (sans `-n`) sur `test_ehcvm_revenus_2018.py` (garde CIV 2018 : lignes, 39 totaux, NaN, empreinte),
`test_ehcvm_correspondance_civ.py`, `test_ehcvm_revenus_2018_sen.py`, `test_ehcvm_revenus_2021_sen.py`,
`test_ehcvm_revenus_2021.py`, `test_ehcvm_produits_sen.py`, `test_ehcvm_production.py`, `test_ehcvm_socle.py` :
**57 passés**, aucun sauté (40 s). La garde CIV 2018, non lancée pour #74, tient.

### 5.2 Revenu final : ce que le papier publie, ce qui est ajouté

| instrument (annexe 1 du papier) | méthode du papier (tableau 2) | paramètres publiés dans le papier | variable EHCVM 2018 | ici |
|---|---|---|---|---|
| éducation en nature (préscolaire à tertiaire) | coût moyen de la prestation (§ 5.3) | aucun coût unitaire | `s02q12`, `s02q14` (cycle), `s02q09` (public) | **variante** : coûts unitaires Sénégal du dépôt × élèves du public ; cycle tiré de `s02q14` |
| santé en nature | idem | aucun | `s03q05`/`s03q07`, `s03q19`/`s03q20`/`s03q23` (mêmes questions qu'en 2021) | **variante** : méthode Q221 a / Q249 a, coût unitaire 2018 = GHED 2018 / recours EHCVM 2018 |
| CMU, Plan Sésame, < 5 ans, césarienne | identification directe et imputation selon les règles du programme | effectifs 2019 seulement (CMU 23 123 ; CMU/EC 1 964 421), aucun montant | s15 code 13 « Soins gratuits pour les enfants », code 18 « femmes enceintes » ; CMU : non repérée | absent |
| cantines scolaires | attribution aléatoire jusqu'aux effectifs régionaux | ni effectifs régionaux ni montant | s15 code 7 « Don de nourriture pour les élèves » | absent |
| subventions électricité, eau | tarif du bloc moins coût de production, par kWh/m3 | ni seuils de blocs 2018, ni coût de production (annexe 3 : tarifs 2023 seulement) | dépenses d'électricité et d'eau (produits) | absent |
| subvention carburant | prix de marché moins prix subventionné, par unité | aucun prix ; total 2018 des trois subventions 24,4 Md (graphique 14) | dépenses de carburant (produits) | absent |

Seuls l'éducation et la santé ont, dans le dépôt, une méthode déjà décidée (coût unitaire) et une source chiffrée.
Elles sont calculées dans `docs/notes/out18_revenu_final_sen_2018.py`, hors builder et hors scénario : le cycle
d'enseignement (`cov_i_classe_frequente`) reste dans `production.A_DECIDER`, et le coût unitaire de santé du dépôt
n'a pas d'année (une seule ligne par pays, GHED 2021).

Chiffres (législation 2018, `revenus_depuis_depense=True`, fichier `--provisoire`) :
- santé : 21,97 M consultations publiques pondérées (× 12, Q249 a), coût 1 552 FCFA ; 0,423 M hospitalisations,
  coût 85 871 FCFA ; total 70,4 Md (= GHED 2018) ;
- éducation : 512,6 Md, au-dessus de la dépense exécutée 2018 du fichier de coûts (436,2 Md) : les élèves du public
  déclarés, pondérés, dépassent les effectifs administratifs du fichier (2,4 M) ; le coût du supérieur
  (1 956 kFCFA) inclut probablement les bourses, déjà comptées en transfert monétaire.

Gini par tête (%) :

| concept | papier 338 | disponible = lignes produits | disponible = `dtot` | écart `dtot` − papier |
|---|---|---|---|---|
| marché + pensions | 39,2 | 41,70 | 39,76 | +0,6 |
| marché net | 38,2 | 40,17 | 38,42 | +0,2 |
| disponible | 38,0 | 40,05 | 38,34 | +0,3 |
| consommable | 37,8 | 40,33 | 38,52 | +0,7 |
| final, éducation seule | | 39,18 | 37,61 | |
| final, santé seule | | 40,04 | 38,29 | |
| final (éducation + santé) | 35,8 | 38,92 | 37,40 | +1,6 |

Effets marginaux en nature (pdG, consommable − final) : santé 0,29 (produits) / 0,23 (`dtot`), papier 0,31 ;
éducation 1,15 / 0,91, papier 1,74 ; ensemble 1,40 / 1,12, papier 2,05.

Lecture : l'écart du final passe de +2,7 à +1,6 pt (variante `dtot`). Il reste : 0,7 pt hérité du consommable
(subventions et accises absentes, douane incluse), et un effet de l'éducation plus faible de 0,6 à 0,8 pt
(coûts unitaires et effectifs du dépôt, non ceux du papier ; CMU et gratuités absentes).

### 5.3 Calage régional du PNBSF

Non fait : la méthode du papier (probabilité d'être bénéficiaire, ménages de plus forte probabilité retenus jusqu'aux
effectifs régionaux) n'est pas reproductible depuis le papier, qui ne publie ni les effectifs par région (seul le
total, 300 551 bénéficiaires en 2019) ni les variables du modèle de probabilité. Un calage sur le seul total
national, ou un modèle de probabilité choisi ici, serait un choix de méthode sans équivalent publié : non fait.

### 5.4 Reports et lacunes

- Éducation dans le builder : attend la décision sur `cov_i_classe_frequente` (cycle depuis `s02q14` en 2018 ;
  le builder lit `s02q16`, l'année dans le cycle) ; alors seulement l'éducation en nature entre dans le scénario.
- Santé dans le builder 2018 : activer `etablissements_sante_publics` (libellé 2018 « Autre public (y compris
  maternité rurale) » en plus) et `sante=True` pour SEN 2018 ; préalable, un coût unitaire par année dans
  `unit_cost_of_health_public_service_by_country.csv` (aujourd'hui une ligne par pays, 2021, appliquée à tout
  millésime). Année GHED à retenir pour l'EHCVM 2018-19 : 2018 ici (législation 2018) ; 2019 donnerait
  43 426,9 M (ambulatoire) et 39 013,2 M (hospitalisation).
- Subventions, CMU, gratuités, cantines : aucun paramètre publié dans le papier ; à sourcer ailleurs (CRSE, SENELEC,
  SDE, prix administrés 2018, DGPSN) avant toute imputation.
- Coûts unitaires d'éducation : année et source du fichier du dépôt non datées ; le supérieur à vérifier (bourses).
- `s02q09` (gestionnaire de l'école) porte en 2018 sur l'année scolaire 2016/17, pas 2017/18 : l'indicatrice
  « public » de la variante (et du builder, `cov_i_type_ecole`) est décalée d'un an.

## 6. Revenu disponible = `dtot` (décision Q347 a, 30/12/2026)

Le scénario SEN 2018 (`revenus_depuis_depense=True`, données Sénégal EHCVM 2018) prend désormais comme revenu
disponible l'agrégat `dtot` d'`ehcvm_welfare`, tel quel : variable d'entrée `consommation_agregat_enquete` (colonne
`cov_m_conso` du fichier revenus, une valeur par ménage), table `AGREGAT_DISPONIBLE_PAR_ENQUETE` de
`revenus_depuis_depense.py`. Les autres vagues (SEN 2021, MLI, CIV, ESPS/EMOP/ENV) gardent la somme des postes.
Composition de `dtot` (Σ `depan` hors code 152, / `def_temp`, loyer imputé et valeur d'usage des durables compris) :
docstring de `consommation_agregat_enquete`. Les impôts indirects restent calculés sur les postes du fichier produits.

Avant / après (Gini par tête, %, législation 2018 ; « #127 » = numérotation des postes corrigée dans openfisca-ceq#127,
non fusionnée, chiffres indicatifs) :

| | papier 338 | avant (postes) | après (`dtot`) | après, avec #127 |
|---|---|---|---|---|
| revenu disponible total (Md) | | 7 152,2 | 8 427,7 | 8 427,7 |
| somme des postes (Md) | | 7 152,2 | 7 152,2 | 7 266,6 |
| TVA (Md) | | 667,7 | 667,7 | 578,4 |
| marché + pensions | 39,2 | 41,70 | 39,76 | 39,76 |
| disponible | 38,0 | 40,05 | 38,34 | 38,34 |
| consommable | 37,8 | 40,33 | 38,52 | 38,11 |
| final (éducation + santé, variante § 5.2) | 35,8 | 38,92 | 37,40 | 37,03 |

L'après reproduit au centième la variante `dtot` de la § 5.2 (même décalage, désormais dans le scénario). Avec #127,
le consommable passe sous le disponible, dans le sens du papier.

Fêtes (prod 122, repas de fêtes, code 152) et Cérémonies (prod 121) n'ont pas de statut TVA dans `Produits_SEN.xlsx`.
Le papier 338 dit seulement « imputation sur la base des taux légaux pour chaque produit, de la consommation déclarée »
(tableau de méthode, § 2) ; le CEQ Handbook ne traite pas ces dépenses. Reco (non appliquée) : les déclarer
`exonere` (hors champ), par cohérence avec `dtot` qui les exclut (rapport ANSD p. 19) et parce que ce sont surtout des
achats alimentaires ; sensibilité au taux normal à publier à côté.

## 7. Statut TVA de Fêtes et Cérémonies : exonération explicite + variante au taux normal (Q373 a, 30/12/2026)

Décision de l'auteur (Q373 a) : les deux postes sans statut (§ 6) sont classés **exonérés**, de façon explicite
et testée (statu quo rendu explicite ; avant, la ligne était silencieusement absente de la table des taux et
aucune variable de TVA n'existait pour ces postes, effet déjà nul mais non documenté). Statut posé dans
`openfisca_ceq_afrique_ouest.tva_statuts_manquants` (`SEN_STATUTS_TVA_MANQUANTS`, source et garde de
non-régression), appliqué par `add_coicop_item_to_tax_benefit_system` du même module (remplace l'import direct
d'openfisca-ceq dans `survey_scenario.py`). Statut de douane (non demandé par Q373 a) posé à `exonere` par
cohérence (poste domestique, non importé) : report, à vérifier si pertinent.

Variante de sensibilité au taux normal (18 %), calcul direct (dépense TTC pondérée de l'enquête × taux /
(1 + taux), formule d'openfisca-ceq, pas de douane) : `docs/notes/out18_variante_tva_fetes_ceremonies.py`.

| | Cérémonies (121) | Fêtes (122) | total |
|---|---|---|---|
| dépense TTC pondérée, SEN 2018 (Md FCFA) | 223,5 | 329,1 | 552,6 |
| dépense TTC pondérée, SEN 2021 (Md FCFA) | 194,1 | 498,4 | 692,5 |

| | TVA avec exonération (Q373 a) | TVA au taux normal (variante) | écart |
|---|---|---|---|
| SEN 2018 | 0,0 Md | 84,3 Md | +84,3 Md |
| SEN 2021 | 0,0 Md | 105,6 Md | +105,6 Md |

Lecture : l'écart (84 à 106 Md FCFA selon l'année) mesure la sensibilité du total TVA au statut de ces deux
postes seuls ; il ne change rien aux chiffres publiés en § 6 (déjà calculés avec l'exonération, implicite
avant Q373 a, maintenant explicite). Report : TVA totale du scénario SEN 2018 complet (§ 2, 667,7 Md) non
recalculée ici (fichiers `TaxeIneq_*_SEN_2018.dta` non reconstruits dans ce budget) ; l'écart ci-dessus,
calculé sur les mêmes données EHCVM, s'additionnerait directement si la variante au taux normal était retenue.
Tests : `openfisca_ceq_afrique_ouest/tests/test_tva_statuts_manquants.py`.

## 8. Correctif numérotation des postes `_item_k` (openfisca-ceq 3.2.1, ceq-ao#78/#127, 30/12/2026)

Le plancher `openfisca-ceq` passe à `>=3.2.1` (`pyproject.toml`) : `build_label_by_code_coicop` numérote
désormais chaque poste `<code>_item_<k>` une seule fois, sur toutes les lignes de la nomenclature, avant le
filtre et avec un tri stable, au lieu de trois numérotations séparées (données, variables, taux) sur des
sous-ensembles différents et un tri non stable — un produit pouvait recevoir le poste, donc le taux de TVA,
d'un autre (ceq-ao#78). Aucun nom de poste en dur à corriger dans ce dépôt : `tva_statuts_manquants.py`
(Cérémonies `12.7.1_item_1`, Fêtes `12.7.1_item_2`, Q373 a) utilisait déjà la numérotation issue du correctif ;
confirmé par la suite de tests ciblée (`test_tva_statuts_manquants`, `test_typical_households`,
`test_indirect_tax_variables_generator`, `test_revenus_depuis_depense`) verte avec le cœur 3.2.1.

Recalcul (même scénario, même données, cœur 3.2.1) :

| | SEN 2018 (variante `dtot`, Q347 a) | SEN 2021 |
|---|---|---|
| TVA totale (Md FCFA) | 578,4 (contre 667,7 avant le correctif, § 2) | 796,9 (contre 906,6 avant, ceq-ao#78) |
| droits de douane (Md FCFA) | 113,6 | 161,3 |
| Gini disponible | 0,3853 (contre 0,3834 avant, § 2) | — |
| Gini consommable | 0,3856 | — |
| Gini final (`final_income`, sans variante éducation/santé en nature) | 0,3856 | 0,3825 |

Le sens du correctif (TVA en baisse) est le même sur les deux vagues et cohérent avec ceq-ao#78 (SEN 2011,
MLI 2011, CIV 2014). Le Gini final de SEN 2018 ci-dessus n'est **pas** directement comparable à la colonne
« final (éducation + santé) » du § 5.2 (37,40, avant correctif) : cette dernière active la variante en nature
(script `docs/notes/out18_simuler_sen_2018.py` sans l'option), non rejouée ici par manque de temps — à refaire
pour une comparaison à méthode strictement égale (report). La variante Fêtes/Cérémonies au taux normal (§ 7)
est recalculée sur les mêmes données SEN 2018 et SEN 2021 à la section précédente (84,3 et 105,6 Md,
inchangée par ce correctif : elle ne dépend pas de la numérotation des autres postes).

Reports : comparaison SEN 2011/MLI 2011/CIV 2014 pas rejouée ici (déjà dans ceq-ao#78) ; Gini final SEN 2018
« après » à refaire avec la variante éducation + santé en nature pour comparer à 37,40 ; `rev_i_transferts_publics`
et `household_id` absents du scénario direct (non bloquant, hors métriques demandées).

## 9. Gini final 2018 sous les deux codages du niveau scolaire (mail aux coauteurs TaxIneQ, question 5, 31/12/2026)

Recalcul demandé avant le 02/01/2027 : Gini FINAL du Sénégal EHCVM 2018 (revenu final = consommable + éducation et
santé en nature), cœur **openfisca-ceq 3.2.1** (correctif de la numérotation des postes, master d'openfisca-ceq-
afrique-ouest après #82, confirmé par `importlib.metadata.version("openfisca-ceq") == "3.2.1"`), scénario `dtot`
(Q347 a), sous les **deux codages** du niveau scolaire pour l'éducation en nature (§ 5.2) : rejeu de
`docs/notes/out18_revenu_final_sen_2018.py` (qui donnait Gini final 37,40 avant le correctif) via un nouveau
script, `docs/notes/out18_revenu_final_sen_2018_deux_codages.py`, qui calcule les deux variantes dans la même
exécution (données, poids et santé en nature identiques). Rejoué deux fois (exécutions séparées) : chiffres
identiques au 4e chiffre.

- **s02q14** (`niveau suivi en 2017/18`) : lecture du script original, cycle lu dans le libellé (Maternelle,
  Primaire, Secondaire 1/2, Supérieur, Post-secondaire).
- **s02q16** (`année dans le cycle`) : rang dans la table de modalités du dépôt (`SEN_2018.codes["s02q16"]`),
  mappé au cycle comme les autres pays EHCVM-adjacents (`env_2015`/`emop_2011` : rang 1→Maternelle, 2→Primaire,
  3→Secondaire, ≥4→Supérieur) — c'est la lecture que le générique du dépôt utilise ailleurs pour
  `cov_i_classe_frequente`, flagée `A_DECIDER` pour l'EHCVM (§ 5.4, `production.py`).

**s02q16 n'est pas une mesure alternative plausible du niveau scolaire, vérifié sur la collection** : croisement
s02q14 × s02q16 sur `s02_me_sen2018.dta` — 16 465 réponses non manquantes à s02q14, 16 602 à s02q16, posée à TOUS
les cycles déclarés par s02q14 y compris Maternelle (432 personnes en « 1ère année ») et Supérieur (1 personne en
« 10ème année »). s02q16 est l'année DANS le cycle que donne s02q14, pas une mesure indépendante du cycle. Le
codage s02q16 ci-dessous reproduit mécaniquement ce que ferait le générique du dépôt s'il était appliqué tel quel
à l'EHCVM (confusion que `A_DECIDER` signale) : les 5 personnes de rang ≥ 4 (8e/9e/10e année, sur 16 602) sont
classées à tort « Supérieur » (coût unitaire le plus élevé, 1 956,3 kFCFA), et la plupart des cycles réels
(Maternelle, Secondaire 2, Supérieur réel) sont reclassés par leur rang plutôt que par leur nature — d'où un total
d'éducation en nature presque quadruplé (1 880,3 Md contre 512,6 Md) et un Gini final artificiellement abaissé.

| | papier 338 | codage s02q14 | codage s02q16 |
|---|---|---|---|
| éducation en nature (Md FCFA) | | 512,6 | 1 880,3 |
| santé en nature (Md FCFA, identique) | | 70,4 | 70,4 |
| Gini final (éducation + santé) | 35,8 | **37,03** | **34,71** |
| écart au papier (pt) | | +1,23 | −1,09 |

Pour rappel (même exécution, concepts en amont du final, identiques sous les deux codages) : Gini disponible
**38,34** (0,3834 ; 8 427,7 Md), Gini consommable **38,12** (0,3815 ; 7 716,9 Md), TVA 578,4 Md, douane 113,6 Md.

**Correction du § 8** : la ligne « Gini disponible 0,3853 (…), Gini consommable 0,3856 » du § 8 ne se reproduit
pas — deux exécutions indépendantes de ce recalcul (celle du script à deux codages et un contrôle direct,
`disposable_income`/`consumable_income` seuls, sans toucher à l'éducation ni à la santé) donnent, de façon stable,
Gini disponible 0,3834 et Gini consommable 0,3815 avec le cœur 3.2.1 — soit exactement la colonne « après, avec
#127 » du § 6 (38,34 / 38,11), pas les chiffres du § 8. Le TVA (578,4 Md) et les droits de douane (113,6 Md) du
§ 8, eux, se reproduisent à l'identique : seule la ligne des deux Gini semble erronée (vraisemblablement une
interversion ou une faute de frappe lors de la rédaction du § 8) ; à corriger si un autre recalcul confirme.

Lecture : le Gini final sous le codage s02q14 (37,03) est 0,37 pt plus bas que la valeur pré-correctif de la § 5.2
(37,40 avant correctif, report explicite de la § 8 maintenant soldé) — cohérent avec la baisse du consommable sur
le même intervalle (38,52 → 38,12, −0,40 pt). L'écart au papier (35,8) reste de +1,23 pt sous le codage s02q14
(le seul plausible, § 5.2) ; le codage s02q16, non plausible pour les raisons ci-dessus, est montré uniquement
comme mesure de sensibilité à la mauvaise lecture possible de la variable, pas comme candidat.

Reports : harmoniser `out18_revenu_final_sen_2018.py` et la variante à deux codages (aujourd'hui deux scripts
proches) si le codage s02q16 doit être creusé plus avant ; le report de la § 8 (comparer à méthode strictement
égale) est maintenant soldé par ce recalcul (colonne s02q14).

Machine : `ppg-long --check light` a refusé durablement (charge système ~16, sans rapport avec ce calcul) ; calcul
lancé directement sous `nice -n 19 ionice -c3` (calcul léger, quelques secondes, < 1 Go, conforme à la consigne
en cas de refus durable).

Assisted-by: claude-sonnet-5-5
