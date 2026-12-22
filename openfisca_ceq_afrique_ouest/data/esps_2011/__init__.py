"""Préparation des données d'enquête du Sénégal (ESPS 2011) en Python, à partir des fichiers bruts de l'ANSD.

Réplique des do-files Stata du projet TaxIneq (AFD, 2020). Voir :mod:`.production` pour la commande
(``python -m openfisca_ceq_afrique_ouest.data.esps_2011``).

Portée depuis la branche ``data-enquete-2011`` d'openfisca-senegal (``openfisca_senegal/data/``) : les modèles pays
ne chargent plus d'enquête. Modules : :mod:`.enquete` (fichiers et codes de l'ESPS, ex ``esps_2011.py``),
:mod:`.consommation`, :mod:`.revenus` (fonctions-variables, graphe dérivé du code), :mod:`.production`,
:mod:`.lignage` (ex ``lignage_esps_2011.py`` de la branche ``lignage-pilote``, sur openfisca_data_manager.lineage au
lieu de la copie ``_lignage.py`` du socle) ; commun aux enquêtes : :mod:`.._stata` (gestes Stata). Graphe des
variables et contrôles du lignage : :mod:`openfisca_data_manager.lineage` (``VariableGraph``, ``variable``,
``Lineage.check_steps``, ``Lineage.to_markdown``, depuis 7.6).
"""
