# Adaptateurs TaxeIneq pour l'app multi-pays (`openfisca-policy-app`)

`openfisca_ceq_afrique_ouest.app` porte le cœur commun des adaptateurs TaxeIneq : la classe `TaxeIneqCountry`, qui remplit le contrat `Country` d'[openfisca-policy-app](https://github.com/public-policy-labs/openfisca-policy-app) (0.4, extra `[shiny]`), les conventions de réplication (`ParameterConvention`, `ScaleTypeConvention`), les reclassements (`ClassificationOverride`) et les ajustements de population. Installation : `pip install -e ".[app]"`.

Depuis le 16/12/2026, les classes pays et leurs points d'entrée (groupe `openfisca_policy_app.countries`) vivent dans un dépôt par pays :

| Pays | Dépôt | Module | Point d'entrée |
|---|---|---|---|
| Sénégal | [public-policy-labs/senegal](https://github.com/public-policy-labs/senegal) | `public_policy_lab_senegal.app:COUNTRY` | `senegal` |
| Mali | [public-policy-labs/mali](https://github.com/public-policy-labs/mali) | `public_policy_lab_mali.app:COUNTRY` | `mali` |
| Côte d'Ivoire | [public-policy-labs/cote-divoire](https://github.com/public-policy-labs/cote-divoire) | `public_policy_lab_cote_divoire.app:COUNTRY` | `cote-divoire` |

La Côte d'Ivoire (16/12/2026) simule l'enquête TaxeIneq 2014 (`survey_year = 2014`). Ce dépôt ne déclare plus de point d'entrée : un pays n'est enregistré qu'une fois.

```python
from openfisca_policy_app.engine import simulate
from public_policy_lab_senegal.app import COUNTRY

result = simulate(COUNTRY, changes={COUNTRY.vat_rate: 0.20})   # TVA à 20 % au lieu de 18 % dès 2011
result.aggregates_table("fr"); result.inequality_table("fr")
```

`COUNTRY.vat_rate` vaut `prelevements_obligatoires.impots_indirects.tva.taux_normal`.

Interface web générique (policy-app 0.4) : `POLICY_APP_COUNTRY=senegal python -m openfisca_policy_app.shiny --port 8766`
(`mali` pour le Mali). L'adaptateur fournit trois crochets facultatifs du contrat :
- `variants` : les deux rails, `reference` et `taxeineq` ;
- `parameter_sections` : les taux de TVA et les paramètres éditables, regroupés par section ;
- `warnings` : les replis conventionnels et les limites du rail choisi.

Les valeurs éditables affichées sont celles du rail par défaut.

## Base et limites (v0, mise au point)

- **Base de données** : base harmonisée TaxeIneq du Sénégal, 2011 (5 953 ménages, 55 016 personnes). Elle est lue hors dépôt par `raw_data.ini`. L'empreinte des données (`data_fingerprint`) est le SHA-256 des deux `.dta` et de `Produits_SEN.xlsx`.
- **Calage** : aucun (`inflate=False`). Les montants sont ceux de l'enquête, en FCFA 2011.
- **Pauvreté** : il n'y a pas de seuil, donc le taux de pauvreté vaut `nan`.
- **Comportements** : les dépenses sont TTC et fixes ; une réforme de TVA ne change ni les prix ni les quantités.
- **Accises non calculées** : `excise_taxes` n'a pas de formule dans openfisca-ceq, et le générateur des taxes par produit ne traite que la TVA et les droits de douane. La colonne `taxes_specifiques` de la nomenclature n'est lue nulle part. Les impôts indirects sont donc la TVA plus la douane. Contrôle du 13/12/2026 sur le Sénégal 2011 : `excise_taxes` vaut 0 pour les 5 953 ménages, et les impôts indirects pondérés (414 988 M FCFA, rail TaxeIneq, avant calage) sont exactement la somme de la TVA (342 187 M) et de la douane (72 801 M). Les taux d'accises de la branche `ceq` d'openfisca-senegal sont en outre faux pour 2011 (loi 2009-19) ; ils seront à reprendre le jour où les accises seront calculées.
- **Deux rails** (champ `variant` des options du moteur) :
  - `reference` (par défaut), **rail légal** : les paramètres d'openfisca-senegal tels quels (>= 0.17 : plafond de la cotisation maladie de 60 000 FCFA par mois en 2011) et la nomenclature TaxeIneq, corrigée par les reclassements `ClassificationOverride` de l'adaptateur. Sénégal : « Repas hors domicile » (11.1.1.1.1) à la TVA de 18 %. En 2011, le taux de 10 % ne vise que la restauration des établissements d'hébergement touristique agréés ; les feuilles plus anciennes du classeur disent aussi 18 %.
  - `taxeineq`, **rail de réplication** : la nomenclature telle quelle (feuille `Prdts+taxe_SEN`, repas hors domicile à 10 %) et les valeurs de la branche `ceq` d'openfisca-senegal, remises par les conventions `ParameterConvention` (Sénégal : plafond maladie de 250 000 FCFA en 2011) et `ScaleTypeConvention` (Sénégal : barèmes forfaitaires de la CGU d'avant 2013 lus en montants cumulés, comme la branche `ceq` ; le droit, à partir d'openfisca-senegal 0.18, dit montant de la seule tranche atteinte, ancien CGI art. 77 ter ; écart sur le rail légal : 310 personnes, CGU pondérée 34,6 → 12,0 Md FCFA). Contrôle du 14/12/2026 : avec openfisca-senegal 0.17 et la convention maladie, les 591 variables calculées en 2011 (68 par personne, 523 par ménage) sont identiques, à tolérance nulle, au calcul natif sous 0.16 (port fidèle de `ceq`) ; avec openfisca-senegal 0.18 (`ab9d604`, avant publication, même code que la 0.18.0 publiée) et les deux conventions, elles sont identiques à celles sous 0.17, plus la nouvelle variable `eligible_reduction_artisan` ; périmètre : scénario par défaut, sans calage.
  - Les reclassements appliqués sont listés dans `Scenario.extra["classification_overrides"]` et entrent dans la clé de cache. Si la nomenclature ne contient plus le classement attendu, la construction s'arrête.
- **Population** : la référence est la somme des poids individuels, 13 631 967.
  - Le test qui la vérifie protège la construction contre la perte ou la duplication de personnes. Ce n'est pas un contrôle externe : la projection ANSD 2011 donne 12 855 153.
- **Statistiques** : les Gini sont calculés par `openfisca_ceq.tools.statistics`, pondérés par personne, sur le revenu par tête.
  - Ce sont des constats sans oracle : avant calage, sur la base de mise au point, 0,558 pour le revenu de marché et 0,543 pour le revenu disponible.
- **Contrat de données** (openfisca-policy-app >= 0.12, lu par tbs-explorer seulement ; rien avant 0.12) : `lineage` décrit les colonnes des enquêtes harmonisées vers les variables (`data_ceq_correspondence`, colonnes absentes par pays signalées) ; `targets` rend les recettes simulées de la feuille `tableau_16` (lignes « YES ») et la consommation finale des ménages de la feuille `calage` (`openfisca_ceq_afrique_ouest.contrat_donnees`). Les montants de `tableau_16` sont en milliards malgré l'en-tête « Millions FCFA », et portent sur 2012 pour le Sénégal et 2015 pour la Côte d'Ivoire (enquêtes 2011 et 2014). Mesure du 18/12/2026 (rail légal, sans calage) : TVA −34 % (Sénégal), −25 % (Mali), −24 % (Côte d'Ivoire) ; douane −63 %, −81 %, −66 % ; accises nulles (non calculées) ; consommation des ménages −48 %, −39 %, 0 %.

## Tests

Les tests de chaque pays (sans données en CI ; sur données en local, ignorés en CI) sont dans son dépôt : `public_policy_lab_senegal/tests/test_senegal_app.py` et `test_senegal_app_donnees.py`, `public_policy_lab_mali/tests/test_mali_app.py` et `test_mali_app_donnees.py`. Le test sur données du Sénégal vérifie notamment la population, les Gini entre 0 et 1, les effets d'une TVA à 20 % (TVA en hausse de moins de 9,3 %, agrégats directs inchangés), l'égalité des agrégats avec le scénario natif d'openfisca-survey-manager et l'export JSON.
