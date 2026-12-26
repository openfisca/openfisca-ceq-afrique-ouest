# Cas d'usage OUT-06 : incidence CEQ de la fiscalité au Sénégal, EHCVM 2021 (local, provisoire)

Le 26/12/2026, la session core-uemoa a fait ce travail à la demande de roadmap. Il est local : rien n'est publié ni
mis dans un lab. Les chiffres ci-dessous sont **provisoires** et ne doivent être cités nulle part tant que les
manques du § 3 restent ouverts.

## 1. Plan court

| Étape | État | Durée |
|---|---|---|
| Microdonnées EHCVM 2021 SEN (Banque mondiale 6278) dans `~/data/senegal/ehcvm/2021`, collection en parquet déclarée dans `raw_data.ini` (`[ehcvm_senegal]`) | prêt | — |
| Législation : openfisca-senegal 0.29.17 ; l'erreur `abattement_forfaitaire` au 2021-01-01 est corrigée depuis la 0.29.16 (inversion net → brut, CGI 2012) | prêt | — |
| Production TaxeIneq (`python -m openfisca_ceq_afrique_ouest.data.ehcvm produire --pays sen --millesime 2021 --provisoire`) | marche, 7 s, < 0,5 Go | 1 min |
| Scénario `build_ceq_survey_scenario("senegal", year=2021, survey_year=2021)` et tableaux `results.inequality` | marche, quelques minutes, sous 8 Go | 5 min |
| Décisions de méthode (§ 3) et transferts publics | **manquant** | à décider |
| Calage sur les recettes (`inflate`) et cibles 2021 | non fait | ½ j une fois les cibles 2021 dans le classeur |

Reproduction sans toucher à la configuration de l'utilisateur : copier `~/.config/openfisca-data-manager/*.ini` dans un
dossier temporaire, ajouter dans `[senegal]` les clés `consommation_2021` et `revenus_harmonises_2021` (fichiers produits),
puis lancer avec `OPENFISCA_DATA_MANAGER_CONFIG_DIR=<dossier>`. Plafond : `systemd-run --user --scope -q -p MemoryMax=8G
-p MemorySwapMax=0`.

## 2. Premier calcul (législation 2021 sur l'EHCVM 2021, sans calage, fichiers provisoires)

Effectifs : 7 120 ménages, 63 530 individus, 17,81 M d'habitants pondérés. Agrégats en Md FCFA :

| Revenu de marché | Cotis. retraite | Cotis. santé | Autres cotis. | Impôts directs (IR) | Consommation | TVA | Droits de douane | Transferts directs | Pensions |
|---|---|---|---|---|---|---|---|---|---|
| 7 538 | 98 | 22 | 14 | 187 | 9 369 | 860 | 133 | 0 (mis à zéro) | 0 |

Taux sur la consommation, par décile de revenu de marché + pensions par habitant : la TVA est presque constante
(8,8 % à 9,4 %), les droits de douane sont légèrement dégressifs (1,6 % à 1,1 %), et l'IR est concentré dans le dernier
décile (7,7 %, contre ≤ 0,4 % ailleurs). Gini par habitant : 0,648 (revenu de marché), 0,639 (revenu disponible),
0,705 (revenu consommable).

## 3. Ce qui manque et ce qui rend ces chiffres inutilisables en l'état

1. **Revenu inférieur à la consommation** : 75,6 % des ménages (pondérés) consomment plus que leur revenu de marché
   déclaré ; 216 ménages ont un revenu de marché négatif, ce qui donne une incidence négative au décile 1. Le revenu
   consommable étant calculé à partir du revenu disponible, le Gini « monte » avec la fiscalité indirecte : c'est un
   artefact. **Choix de méthode à soumettre à l'auteur** :
   - (a) classer et rapporter à la consommation par habitant (ou par équivalent adulte, `ehcvm_welfare`), le revenu
     disponible étant pris égal à la consommation, comme le font les études CEQ sur les pays où le revenu est mal
     déclaré. Avantage : cohérent avec la mesure officielle de la pauvreté de l'ANSD. Inconvénient : l'IR, assis sur
     le revenu, est rapporté à un autre agrégat ;
   - (b) garder le revenu et le caler sur les comptes nationaux. Inconvénient : il faut un calage par source de revenu,
     qui n'est pas écrit ;
   - recommandation : (a), avec (b) en contrôle ; changerait si les coauteurs TaxIneq exigent l'approche par le revenu.
2. **Pensions nulles** alors que les cotisations retraite valent 98 Md : la pension EHCVM n'arrive pas dans `pensions`
   (correspondance `revenus_2021`, à vérifier).
3. **Transferts publics** mis à zéro : 16 programmes de la section 15 sans barème sourcé (dont les bourses familiales).
4. **Colonnes à décider** (`A_DECIDER` : cadre, niveau, CGU, secteurs) écrites manquantes. Elles touchent l'IR
   (statut de cadre) et les cotisations.
5. **Accises et taxes spécifiques** absentes (seules la TVA et la douane sont dans `indirect_tax_by_country`) ; le
   fichier `taux_implicite.xlsx` reste à retrouver (issue #3, point 4).
6. **Cibles 2021** des recettes à vérifier dans `recettes_fiscales_3P_ASR.xlsx` avant tout calage.
7. Petit défaut : `results.inequality.incidence_table` ne transmet pas `digits` ni `period` dans son appel récursif
   (sur plusieurs impôts, l'arrondi reste à 2 décimales).

## 4. Suite du 26/12 : décision appliquée, pensions corrigées

- **Point 3.1 tranché : (a).** Roadmap applique une règle de l'auteur du 25/12, posée pour le Maroc : dans les pays à
  fort informel, on construit les revenus à partir de la dépense. Revenu disponible = consommation ; revenus de marché
  reconstruits en ajoutant les impôts directs et les cotisations et en retranchant les transferts. Option
  `build_ceq_survey_scenario(..., revenus_depuis_depense=True)`, module `revenus_depuis_depense.py`, test sur un
  ménage synthétique. La question « TaxIneq exige-t-il le revenu ? » est à l'ordre du jour de la réunion du 07/01.
  Le calage sur les comptes nationaux (b) reste un contrôle, non fait.
- **Point 3.2 corrigé dans le modèle** : openfisca-senegal 0.29.18 (#152, publiée) inverse la pension nette en
  pension brute à partir de 2013 (CGI 2012, art. 164.1 et 173) ; jusque-là la formule rendait 0. Plancher relevé à
  0.29.18 dans `pyproject.toml`.
- **Point 3.7 corrigé** : `incidence_table` transmet `digits` et `period` (test sur un scénario factice).

Nouveau calcul (mêmes fichiers provisoires, législation 2021, revenus à partir de la dépense, sans calage) ;
agrégats en Md FCFA :

| Revenu de marché | Marché + pensions | Pensions | Cotis. retraite | Impôts directs | Revenu disponible = conso | TVA | Douane | Revenu consommable |
|---|---|---|---|---|---|---|---|---|
| 9 496 | 9 598 | 201 | 98 | 193 | 9 369 | 860 | 133 | 8 377 |

Aucun revenu de marché négatif. Gini par habitant : 0,397 (marché), 0,385 (disponible), 0,387 (consommable).
Incidence, en part du revenu de marché + pensions, du décile 1 au décile 10 :
- impôts indirects : de 11,2 % à 9,8 %, légèrement régressifs ;
- TVA : de 9,2 % à 8,7 % ;
- douane : de 2,1 % à 1,0 % ;
- impôts directs : 5,9 % au décile 10, moins de 0,5 % ailleurs.

**Chiffres toujours non citables** : il manque les transferts publics (3.3), les colonnes à décider (3.4), les accises
(3.5) et le calage sur les cibles 2021 (3.6).

## 5. Recoupement avec le papier AFD n° 338 (DGPPE et Banque mondiale, EHCVM 2018-19)

Source : Agence française de développement, papier de recherche n° 338 (28/01/2025), « Analyse de l'incidence de la
fiscalité et des dépenses sociales sur la pauvreté et les inégalités au Sénégal », 58 p.,
https://www.afd.fr/sites/default/files/2025-01-04-16-20/PR338%20CEQ%20S%C3%A9n%C3%A9gal%2019%20d%C3%A9cembre%202024_VF_Aires%20prot%C3%A9g%C3%A9es%20communautaires.pdf
(lu le 26/12/2026 ; pages du PDF, page imprimée = page PDF − 3). Aucun rapport Banque mondiale ou DGPPE apparenté trouvé.

Même méthode qu'OUT-06 : revenu disponible = consommation EHCVM (p. 16), revenu de marché reconstruit (disponible +
impôts directs − transferts, p. 17), déciles de « revenu de marché + pensions » (graphiques p. 22-32).

| Point | OUT-06 (EHCVM 2021, loi 2021) | Papier 338 (EHCVM 2018-19, 7 176 ménages) |
|---|---|---|
| Gini marché + pensions / disponible / consommable | 0,397 / 0,385 / 0,387 | 39,2 / 38,0 / 37,8 (p. 30) |
| Sens du passage disponible → consommable | Gini en hausse (+0,002) | Gini en baisse (−0,2 point) |
| Gini du revenu final | — | 35,8 (santé et éducation en nature : −2,05 points, p. 29) |
| Droits de douane | inclus (133 Md, dégressifs) | exclus (annexe 1, p. 45) |
| Accises | absentes | incluses (alcool, tabac, pétrole, boissons, etc. ; Kakwani −2,55) |
| TVA | légèrement dégressive (9,2 % → 8,7 %) | légèrement progressive (Kakwani +7,9 ; effet direct 10,9, indirect 4,4 ; p. 47) |
| Transferts publics | aucun | PNBSF (300 551 bénéficiaires, 100 000 FCFA/an ; Kakwani 80), bourses, CMU, cantines |
| Pensions | revenu de marché (inversion après 2013) | revenu de marché ; non contributives exclues (p. 45) |
| Calage | aucun | couverture des recettes : TVA 44 %, accises 50 %, impôts directs 52 %, cotisations 81 % (p. 32) |
| Informalité (lieu d'achat) | — | non traitée (taux légaux × consommation déclarée, p. 18) |

Lecture :
- les Gini des deux études sont du même ordre ; l'écart de sens entre disponible et consommable s'explique par
  construction (droits de douane dégressifs inclus ici, exclus là ; accises absentes ici) ;
- la couverture de 44 % de la TVA dans le papier est la cible de contrôle la plus directe : la TVA simulée d'OUT-06
  (860 Md) est à rapporter aux recettes de TVA 2021 de la même façon (3.6) ;
- le papier ne donne ni les taux de TVA par décile en chiffres (graphiques seulement, p. 22-23, 32), ni la loi
  appliquée de façon explicite, ni les recettes administratives en montants.

Reports : relever les taux par décile sur les graphiques ; pages 33-41 (scénarios de réforme) et 46-52 (annexes 3-7)
non lues.

## 6. Reports

- 3.3 transferts publics et 3.5 accises (`taux_implicite.xlsx`) : en report (roadmap, 26/12) ;
- 3.4 colonnes `A_DECIDER` et la question du revenu : réunion TaxIneq du 07/01/2027 ;
- 3.6 cibles 2021 et calage (b) en contrôle ;
- classement : les déciles portent sur le revenu de marché + pensions reconstruit, soit la consommation plus les
  impôts directs et les cotisations. Le classement par `ehcvm_welfare` (par équivalent adulte, déflaté spatialement,
  mesure de l'ANSD) n'est pas branché : à faire si les coauteurs le demandent ;
- tests sur données (production SEN 2021 et scénario) : non exécutés en CI, faute de microdonnées.
