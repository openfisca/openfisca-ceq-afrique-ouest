"""Préparation des données d'enquête de la Côte d'Ivoire (ENV 2015) en Python, à partir des fichiers bruts.

Réplique des do-files Stata du projet TaxIneq (AFD, 2020), ``01-prepare-data-civ``. Voir :mod:`.production` pour la
commande (``python -m openfisca_ceq_afrique_ouest.data.env_2015``).

Portée depuis la branche ``data-enquete-2015`` d'openfisca-cote-d-ivoire (``openfisca_cote_d_ivoire/data/``) : les
modèles pays ne chargent plus d'enquête. Modules : :mod:`.enquete` (fichiers de l'ENV, ex ``env_2015.py``),
:mod:`.menages` (1a), :mod:`.revenus` (1b), :mod:`.consommation` (1c), :mod:`.ceq` (1d), :mod:`.lignage` (ex
``lignage_env_2015.py``) ; commun aux enquêtes : :mod:`.._stata` (gestes Stata). Graphe des variables et contrôles
du lignage : :mod:`openfisca_data_manager.lineage` (``VariableGraph``, ``variable``, ``Lineage.check_steps``,
``Lineage.to_markdown``, depuis 7.6).
"""
