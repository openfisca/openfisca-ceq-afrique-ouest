# Données

## Les enquêtes ne sont pas versionnées

Les enquêtes harmonisées CEQ-Afrique (fichiers Stata `.dta` de dépenses, revenus et
taxes indirectes) **ne sont pas incluses dans ce dépôt**. Elles sont chargées depuis
un emplacement local déclaré via `openfisca-survey-manager`.

Sans ces données, les tests d'intégration et les scénarios de simulation sont ignorés.

Pour le détail des variables et des tables attendues par pays, voir
[Description des tables d'entrée](description_donnees_input.md).

## Configuration `openfisca-survey-manager`

La configuration se fait dans le fichier `raw_data.ini` de `openfisca-survey-manager`
(typiquement `~/.config/openfisca-survey-manager/raw_data.ini`).

### Section `[ceq]`

Paramètres transverses à l'étude :

- `consumption_items_directory` : répertoire des nomenclatures de produits de
  consommation (COICOP harmonisées).
- `targets_file` : fichier des cibles macroéconomiques (revenus, taxes) utilisées
  pour la calibration.
- `country_codes` : correspondance pays → code ISO, p. ex.
  `senegal:SEN,mali:MLI,cote_d_ivoire:CIV`.

### Sections par pays

Une section par pays pointe vers les fichiers d'enquêtes `.dta` correspondants :

- `[senegal]`
- `[mali]`
- `[cote_d_ivoire]`

### Exemple indicatif

```ini
[ceq]
consumption_items_directory = /chemin/vers/nomenclatures
targets_file = /chemin/vers/cibles.xlsx
country_codes = senegal:SEN,mali:MLI,cote_d_ivoire:CIV

[senegal]
# chemins vers les fichiers .dta dépenses / revenus / taxes du Sénégal

[mali]
# chemins vers les fichiers .dta dépenses / revenus / taxes du Mali

[cote_d_ivoire]
# chemins vers les fichiers .dta dépenses / revenus / taxes de Côte d'Ivoire
```

!!! warning "Local uniquement"
    Ces chemins et ces données restent strictement locaux. Aucun fichier d'enquête
    n'est versionné dans ce dépôt.

## Limites connues des données

### Mali 2011 : 148 ménages sans chef retirés

La construction (`build_ceq_data`) retire **148 ménages sur 6 938** (1 853 personnes) qui n'ont pas de
personne de référence. Elle retire aussi 23 personnes dont le lien de parenté manque, dans 9 autres
ménages. Au total, 1 876 personnes sur 78 140 sont retirées. La somme des poids tombe à
15 663 141,5 contre 16 042 084 (−2,4 %).

- **Origine** : la ligne du chef (membre `01`) manque déjà dans le fichier brut de l'INSTAT, EMOP 2011
  passage 3 (`Base_Individu_Definitif_P3.dta`), que la base harmonisée TaxeIneq reprend telle quelle. Le
  chef figure aux passages 1 (146 ménages), 2 et 4 (145). La raison de son absence au passage 3 n'est pas
  établie.
- **Biais** : ces ménages ne sont pas tirés au hasard. Ils sont plus grands (12,5 personnes contre 11,2)
  et leur consommation médiane par tête est plus élevée (202 300 contre 157 785 FCFA, pondérée). Ils
  sont sous-représentés dans les deux premiers quintiles (khi-deux, p = 0,03, non pondéré). Le retrait
  biaise donc vers le bas le haut de la distribution, et un recalage des poids ne le corrigerait pas.
- **Trace** : `Mali.population_exclusions` (`openfisca_ceq_afrique_ouest/app.py`), reprise dans
  `Scenario.extra["population_exclusions"]`. Les effectifs sont vérifiés par
  `tests/test_mali_app_donnees.py`.
- **Correction envisagée** (PR distincte) : reprendre le chef d'un autre passage. Ce serait une
  imputation conventionnelle, puisque ses revenus seraient ceux d'un autre trimestre.
