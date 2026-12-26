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

## 4. Prochaine étape proposée

Trancher le point 3.1 (recommandation : a). Corriger ensuite les pensions (3.2), puis refaire le calcul avec le
classement par la consommation. Il faut de l'ordre d'une demi-journée, hors transferts et colonnes à décider, qui
dépendent des coauteurs (réunion TaxIneq du 07/01/2027).
