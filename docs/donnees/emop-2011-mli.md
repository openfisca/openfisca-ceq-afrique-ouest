# EMOP 2011 Mali : builder TaxIneq porté depuis openfisca-mali

Code : `openfisca_ceq_afrique_ouest/data/emop_2011/` (porté de la branche `data-enquete-2011` d'openfisca-mali,
`openfisca_mali/data/`). Commande :
`python -m openfisca_ceq_afrique_ouest.data.emop_2011 produire --enquete <dossier DONNEES de l'EMOP 2011> --sortie <dossier>`
(aussi `lignage`, `graphe`, `fiche`).

Tests : `tests/test_emop_2011_{lignage,reproduction_taxineq,stata}.py`. Les tests sur données demandent
`OPENFISCA_MALI_EMOP_2011` (dossier `DONNEES` de l'EMOP 2011) et `OPENFISCA_MALI_TAXINEQ` (dossier contenant
`TaxeIneq_prdt_MLI.dta` et `TaxeIneq_inc_harm_MLI.dta`, oracle lu seulement) ; le contrôle des traces des do-files
demande `OPENFISCA_MALI_TAXINEQ_DO` (dossier `do` du projet TaxIneq). Sans eux, ils sont sautés.

Changements au portage (aucune valeur produite ne change : empreintes identiques avant et après pour la consommation,
711 936 × 5, et les revenus, 78 140 × 28, en deux voies : tirages numpy par défaut, et tirages repris de l'oracle par
`tirages_de_l_oracle` du test) :

- modules `emop_2011.py` et `lignage_emop_2011.py` renommés `enquete.py` et `lignage.py` ;
- partie « colonnes » du lignage : `openfisca_data_manager.lineage` (`Column`, `Lineage`) au lieu de la copie du socle
  `_lignage.py` (identique à celle de la CIV) ; statuts en anglais (`verified`, `rounded`, `conditional`) ;
  `LIGNAGE.md` régénéré (seuls changent le vocabulaire des statuts, le chemin des modules et la cible ci-dessous) ;
- graphe des variables : `data/_graphe.py`, `verifier_etapes` et `markdown` : `data/_controles_lignage.py`, communs
  avec l'ENV 2015 ; gestes Stata : `data/_stata.py`, commun aux trois enquêtes ;
- `cov_i_sexe -> homme` ajouté aux cibles déclarées (le test de conformité à `data_ceq_correspondence` était sauté
  dans le dépôt malien, faute de ce paquet) ; le test de copie conforme de `_lignage.py` est retiré (plus de copie).

## Reports

- Porter dans openfisca-data-manager le graphe des variables, `verifier_etapes` et le rendu Markdown.
- Revenus d'activité imputés (`rnormal` de Stata) : égalité à l'oracle conditionnelle aux tirages repris du fichier
  livré, comme dans le dépôt d'origine.
