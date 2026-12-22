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
- graphe des variables (`VariableGraph`, `variable`) et contrôles `Lineage.check_steps`, `Lineage.to_markdown` :
  `openfisca_data_manager.lineage` depuis 7.6 (copies locales `data/_graphe.py`, `data/_controles_lignage.py`
  retirées) ; gestes Stata : `data/_stata.py`, commun aux trois enquêtes ;
- `cov_i_sexe -> homme` ajouté aux cibles déclarées (le test de conformité à `data_ceq_correspondence` était sauté
  dans le dépôt malien, faute de ce paquet) ; le test de copie conforme de `_lignage.py` est retiré (plus de copie).

## Reports

- Revenus d'activité imputés (`rnormal` de Stata) : égalité à l'oracle conditionnelle aux tirages repris du fichier
  livré, comme dans le dépôt d'origine.
- Reproductibilité bit à bit (25/12/2026) : les sorties dépendent de la version de numpy au bruit flottant près.
  Seuls le loyer imputé (produit 83, 4 627 ménages) et `cov_m_conso` (51 579 individus) diffèrent entre numpy 2.4.6
  (Python 3.11) et 2.5.5 (Python 3.14), d'au plus 1,8e-14 en relatif (4,4e-8 FCFA). Cause confirmée sur les mêmes
  entrées : `np.linalg.lstsq` (LAPACK de la bibliothèque BLAS embarquée par numpy) rend des coefficients qui
  diffèrent d'au plus 7e-14 en relatif ; `np.exp` est identique. Une empreinte bit à bit (`fiche.json`, sha256)
  n'est donc comparable qu'à environnement égal ; entre environnements, comparer les valeurs à tolérance.
