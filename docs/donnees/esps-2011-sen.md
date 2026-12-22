# ESPS 2011 Sénégal : builder TaxIneq porté depuis openfisca-senegal

Code : `openfisca_ceq_afrique_ouest/data/esps_2011/` (porté de la branche `data-enquete-2011` d'openfisca-senegal,
`openfisca_senegal/data/`). Commande :
`python -m openfisca_ceq_afrique_ouest.data.esps_2011 produire --enquete <dossier DONNEES de l'ESPS 2011> --sortie <dossier>`.

Tests : `tests/test_esps_2011_{reproduction_taxineq,stata}.py`. Les tests sur données demandent
`OPENFISCA_SENEGAL_ESPS_2011` (dossier `DONNEES` de l'ESPS 2011) et `OPENFISCA_SENEGAL_TAXINEQ` (dossier contenant
`TaxeIneq_prdt_SEN.dta` et `TaxeIneq_inc_harm_SEN.dta`, oracle lu seulement) ; sinon ils sont sautés.

Changements au portage (aucune valeur produite ne change : empreintes de la consommation, 281 395 × 5, et des revenus,
55 016 × 36, identiques avant et après ; hachage pandas + colonnes + types + octets des flottants) :

- module `esps_2011.py` renommé `enquete.py` ;
- gestes Stata dans `data/_stata.py`, commun aux trois enquêtes TaxIneq ;
- paramètres (`parametres/produits_esps_2011.csv`) en package-data ;
- fiche de production : version d'openfisca-ceq-afrique-ouest au lieu de celle d'openfisca-senegal.

## Reports

- Lignage : porté depuis la branche `lignage-pilote` d'openfisca-senegal (`data/esps_2011/lignage.py`,
  `LIGNAGE.md`, `tests/test_esps_2011_lignage.py`), sur `openfisca_data_manager.lineage` (colonnes, graphe des
  variables `VariableGraph`, contrôles `check_steps` et `to_markdown`, depuis 7.6).
