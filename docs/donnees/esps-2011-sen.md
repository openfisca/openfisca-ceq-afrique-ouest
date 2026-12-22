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

- Lignage : aucun sur la branche portée. La branche `lignage-pilote` d'openfisca-senegal (8 commits au-delà de
  `data-enquete-2011`, non poussée) réécrit consommation et revenus en fonctions-variables (+1 022 lignes dans
  `revenus.py`), ajoute `lignage_esps_2011.py`, une copie `_lignage.py` du socle et `test_lignage.py` : portage non
  trivial, non fait (à faire sur `data/_graphe.py` + openfisca_data_manager.lineage, comme l'EMOP 2011).
