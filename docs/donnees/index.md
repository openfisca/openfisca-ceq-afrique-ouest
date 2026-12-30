# Données

## Les enquêtes ne sont pas versionnées

Les enquêtes harmonisées CEQ-Afrique (fichiers Stata `.dta` de dépenses, revenus et
taxes indirectes) **ne sont pas incluses dans ce dépôt**. Elles sont chargées depuis
un emplacement local déclaré via `openfisca-survey-manager`.

Sans ces données, les tests d'intégration et les scénarios de simulation sont ignorés.

Chaque enquête relève d'un régime, reproduction (garde de fusion) ou ex post (relevé périodique) :
voir [Régimes d'enquête](regimes.md).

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

### Mali 2011 : 148 ménages sans chef, une personne de référence désignée

**148 ménages sur 6 938** (1 853 personnes, 2,3 % des poids) n'ont pas de personne de référence. La
lecture des données (`data/personne_de_reference.py`) en désigne une parmi les présents : le conjoint de
l'ancien chef le plus âgé (110 ménages), à défaut le membre le plus âgé (38) ; à égalité, le plus petit
identifiant. C'est une règle conventionnelle (décision du 13/12/2026). La construction retire en outre
23 personnes dont le lien de parenté manque (9 ménages, qui gardent leurs autres membres) : la somme des
poids vaut 16 037 438,6 contre 16 042 084 (−0,03 %).

- **Origine** : le fichier brut de l'INSTAT, EMOP 2011 passage 3 (`Base_Individu_Definitif_P3.dta`), ne
  garde que les membres présents (M12 = 4 : ni décédés, ni absents, ni partis depuis le passage
  précédent). Un chef décédé, absent ou parti est supprimé sans qu'une nouvelle personne de référence
  soit désignée ; la base harmonisée TaxeIneq reprend le fichier tel quel. Au passage 4, 100 des 145
  chefs retrouvés ont M12 ≠ 4 (décédés 40, partis 32, absents 28), contre 3 % des autres chefs. 45 sont
  notés présents au passage 4 : pour eux, la cause n'est pas expliquée.
- **Chefs répartis entre plusieurs logements** : l'enquête n'inscrit un chef qu'une fois, dans le
  logement où il a passé la dernière nuit. Ce cas peut expliquer une partie des absents, pas l'essentiel :
  la situation de famille des ex-chefs ne diffère pas de celle des autres chefs, et aucun ex-chef n'est
  retrouvé dans un autre ménage de sa grappe plus souvent que le hasard ne le donne. Sans identifiant de
  personne entre ménages, quelques scissions ne peuvent pas être exclues. Question posée à l'INSTAT.
- **Limites** : les revenus de l'ancien chef ne sont pas dans le fichier et ne sont pas imputés ; les
  revenus de ces ménages sont ceux des présents au passage 3. Les autres liens de parenté restent codés
  par rapport à l'ancien chef. Personnes désignées : 130 femmes et 18 hommes, âge médian 40 ans, dont
  5 mineurs (ménages de 1 à 5 personnes).
- **Trace** : `Mali.population_adjustments` et `Mali.population_exclusions`
  (`public_policy_lab_mali/app.py` du dépôt public-policy-labs/mali depuis le 16/12/2026), repris dans
  `Scenario.extra`. Les effectifs sont vérifiés par `test_mali_app_donnees.py` (même dépôt), la règle par
  `tests/test_personne_de_reference.py` (ici).
- **Option écartée** : reprendre le chef d'un autre passage réintroduirait des personnes décédées ou
  parties, avec les revenus d'un autre trimestre.
