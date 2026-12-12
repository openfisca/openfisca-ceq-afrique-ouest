# Adaptateur Sénégal pour l'app multi-pays (`openfisca-policy-app`)

`openfisca_ceq_afrique_ouest.app:COUNTRY` remplit le contrat `Country` d'[openfisca-policy-app](https://github.com/benjello/openfisca-policy-app) (v0.1.1). Il est enregistré sous le nom `senegal` dans le groupe de points d'entrée `openfisca_policy_app.countries`.

Installation : `pip install -e ".[app]"`, plus `openfisca-senegal` de la branche `ceq` en `--no-deps` (voir `validation-notebooks.md`).

```python
from openfisca_policy_app.engine import simulate
from openfisca_ceq_afrique_ouest.app import COUNTRY, VAT_RATE

result = simulate(COUNTRY, changes={VAT_RATE: 0.20})   # TVA à 20 % au lieu de 18 % dès 2011
result.aggregates_table("fr"); result.inequality_table("fr")
```

## Base et limites (v0, mise au point)

- **Base de données** : base harmonisée TaxeIneq du Sénégal, 2011 (5 953 ménages, 55 016 personnes). Elle est lue hors dépôt par `raw_data.ini`. L'empreinte des données (`data_fingerprint`) est le SHA-256 des deux `.dta` et de `Produits_SEN.xlsx`.
- **Calage** : aucun (`inflate=False`). Les montants sont ceux de l'enquête, en FCFA 2011.
- **Pauvreté** : il n'y a pas de seuil, donc le taux de pauvreté vaut `nan`.
- **Comportements** : les dépenses sont TTC et fixes ; une réforme de TVA ne change ni les prix ni les quantités.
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
  - l'égalité des agrégats avec le scénario natif d'openfisca-survey-manager ;
  - l'export JSON.
