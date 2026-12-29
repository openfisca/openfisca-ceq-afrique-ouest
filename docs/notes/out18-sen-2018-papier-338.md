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

## 3. Pêche 2018 (issue #71)

Le questionnaire 2018 pose la même question qu'en 2021 (vente « dans un mois » par saison, bilan U4 tbs-explorer) et
`s18_1_me` 2018 porte les mois de saison `s18q06_1__1..12` et `s18q06_2__1..12` : la correction de #72
(vente × nombre de mois « Oui » de la saison) s'applique telle quelle. Non faite ici : #72 n'est pas fusionnée et
crée les champs `peche_table_mois` et `TablePeche.mois` ; la porter sur 2018 après sa fusion (une ligne de config :
`TablePeche("s18_3_me", ("s18q17",), mois="s18q06_1")`, `TablePeche("s18_4_me", ("s18q23",), mois="s18q06_2")`,
`peche_table_mois="s18_1_me"`, et lever la garde `millesime >= 2021` pour le Sénégal).

## 4. Reports

- Consommation du scénario : `consumption` (lignes produits) ou `dtot` comme revenu disponible ? Le papier et l'ANSD
  prennent l'agrégat complet ; la règle OUT-06 (revenu disponible = consommation) ne dit pas lequel.
- Subventions (électricité, carburant, eau), accises, santé et éducation en nature : absents, d'où l'écart sur le
  consommable et le final.
- Calage des effectifs du PNBSF (300 551) : non fait (le papier cale par région).
- Pêche 2018 : après fusion de #72.
