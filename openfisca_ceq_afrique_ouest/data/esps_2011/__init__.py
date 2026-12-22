"""Préparation des données d'enquête du Sénégal (ESPS 2011) en Python, à partir des fichiers bruts de l'ANSD.

Réplique des do-files Stata du projet TaxIneq (AFD, 2020). Voir :mod:`.production` pour la commande
(``python -m openfisca_ceq_afrique_ouest.data.esps_2011``).

Portée depuis la branche ``data-enquete-2011`` d'openfisca-senegal (``openfisca_senegal/data/``) : les modèles pays
ne chargent plus d'enquête. Modules : :mod:`.enquete` (fichiers et codes de l'ESPS, ex ``esps_2011.py``),
:mod:`.consommation`, :mod:`.revenus`, :mod:`.production` ; gestes Stata dans :mod:`.._stata` (commun aux enquêtes).
"""
