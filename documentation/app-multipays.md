# Adaptateur Sénégal pour l'app multi-pays (`openfisca-policy-app`)

`openfisca_ceq_afrique_ouest.app:COUNTRY` remplit le contrat `Country` d'[openfisca-policy-app](https://github.com/public-policy-labs/openfisca-policy-app) (0.4, extra `[shiny]`). Il est enregistré sous le nom `senegal` dans le groupe de points d'entrée `openfisca_policy_app.countries`.

Installation : `pip install -e ".[app,senegal]"` (`openfisca-senegal >= 0.18`, PyPI ; voir `validation-notebooks.md`).

```python
from openfisca_policy_app.engine import simulate
from openfisca_ceq_afrique_ouest.app import COUNTRY, VAT_RATE

result = simulate(COUNTRY, changes={VAT_RATE: 0.20})   # TVA à 20 % au lieu de 18 % dès 2011
result.aggregates_table("fr"); result.inequality_table("fr")
```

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

## Tests

- `tests/test_senegal_app.py` (sans données, tourne en CI) : registre, catalogue fr/en, variables déclarées, réforme de TVA sur les paramètres, clé de cache.
- `tests/test_senegal_app_donnees.py` (données locales, ignoré en CI), qui vérifie :
  - la population ;
  - les Gini compris entre 0 et 1 ;
  - la référence sans réforme ;
  - les effets de la TVA à 20 % : TVA en hausse de moins de 9,3 %, agrégats directs inchangés ;
  - l'égalité des agrégats avec le scénario natif d'openfisca-policy (ex-survey-manager) ;
  - l'export JSON.
