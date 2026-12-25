# ENV 2015 Côte d'Ivoire : builder TaxIneq porté depuis openfisca-cote-d-ivoire

Code : `openfisca_ceq_afrique_ouest/data/env_2015/` (porté de la branche `data-enquete-2015`
d'openfisca-cote-d-ivoire, `openfisca_cote_d_ivoire/data/`). Commande :
`python -m openfisca_ceq_afrique_ouest.data.env_2015 produire --wb <WB> --afd <AFD> --sortie <dossier>`.

Mode conditionnel (25/12/2026), tant que `AFD/aliment_apureT.dta` manque : `--alimentation-du-run <TaxIneq>/data/micro/CIV/wip`
reprend du run les dépenses alimentaires déjà corrigées (`all_consowide_hhdata.dta`) et l'autoconsommation
(`rev_autocons_hh`, `rev_i_autocons` de `indinc2015.dta`) ; tout le reste est recalculé des fichiers bruts, y compris
les totaux de consommation. La fiche porte `"mode": "conditionnel"` et les empreintes des deux fichiers repris. Les
fichiers obtenus sont identiques aux fichiers livrés (valeurs, types de stockage), et les tables finales de
`build_ceq_data` aussi (voir [comparaison Stata / Python](comparaison-stata-python.md)). Les colonnes qui dépendent
de l'alimentation (statut `conditional` du lignage) ne contrôlent pas le code qui lit `aliment_apureT.dta`.

Depuis cette date, les revenus harmonisés sont écrits avec les étiquettes de valeur du fichier livré (`ceq.ETIQUETTES`,
dont `build_ceq_data` a besoin) et ses types de stockage entiers (`production.ENTIERS`). Le fichier livré étiquette
`cov_i_sexe` 1 « femme », 2 « homme », à l'inverse du do-file (`1d-gen-ceq-data.do`, l. 103) : l'étiquette du
fichier livré est reprise.

Tests : `tests/test_env_2015_{lignage,reproduction_taxineq,stata}.py`. Les tests sur données demandent
`OPENFISCA_COTE_D_IVOIRE_ENV_2015` (dossier contenant `WB/` et `AFD/`) et `OPENFISCA_COTE_D_IVOIRE_TAXINEQ`
(projet TaxIneq : `resultats/`, `data/micro/CIV/wip/`, `do/`) ; sinon ils sont sautés.

Changements au portage (aucune valeur produite ne change : empreintes des 14 tables des trois voies identiques avant
et après, voir le compte rendu du portage) :

- module `env_2015.py` renommé `enquete.py`, `lignage_env_2015.py` renommé `lignage.py` ;
- partie « colonnes » du lignage : `openfisca_data_manager.lineage` (`Column`, `Lineage`) au lieu de la copie du
  socle `_lignage.py` ; statuts en anglais (`verified`, `conditional`) ; `lignage.json` produit au format
  `openfisca-lineage` v2 (relisible par `read_lineage`) ;
- partie « graphe des variables » (décorateur `variable`, `VariableGraph` : calcul en ordre topologique, tranches,
  Mermaid, fiche) et contrôles `check_steps`, `to_markdown` : `openfisca_data_manager.lineage` depuis 7.6 (copies
  locales `data/_graphe.py` et `data/_controles_lignage.py` retirées ; `LIGNAGE.md` rendu avec `MARKDOWN_LABELS_FR`,
  identique) ;
- gestes Stata : `data/_stata.py`, commun aux trois enquêtes TaxIneq (ENV 2015, EMOP 2011, ESPS 2011) depuis le
  portage du 24/12 (empreintes des 14 tables identiques après la fusion) ;
- `cov_i_sexe -> homme` ajouté aux cibles déclarées (le test de conformité à `data_ceq_correspondence` était sauté
  dans le dépôt ivoirien, faute de ce paquet).

## Reports

- Alimentation (`aliment_apureT.dta`) toujours absente (demandée aux coauteurs, voir la roadmap) : colonnes qui en
  dépendent vérifiées conditionnellement, production en mode conditionnel. À réception : `produire` sans
  `--alimentation-du-run`, puis comparaison complète.
- Étiquette de `cov_i_sexe` inversée entre le do-file et le fichier livré : à signaler aux coauteurs (les codes sont
  ceux du fichier livré, vérifiés ; seule l'étiquette diffère).
- Les tests unitaires EHCVM 2018/2021 de la branche ivoirienne (invariants sur données : conservation, exclusivité,
  couverture) ne sont pas portés, sauf les gardes sans données des correspondances
  (`tests/test_ehcvm_correspondance_civ.py`).
