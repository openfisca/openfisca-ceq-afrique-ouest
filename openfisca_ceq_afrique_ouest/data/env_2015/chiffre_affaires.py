"""Chiffre d'affaires annuel des non-salariés formels de l'ENV 2015 (assiette de l'impôt synthétique, issue #59).

Décision Q254 b : l'assiette est le chiffre d'affaires de l'enquête brute là où il existe. L'ENV 2015 le porte dans
``actgenrevenu`` (AFD) : ``f14`` (chiffre d'affaires du dernier mois) x ``f5`` (mois d'activité), sommé sur les
activités de la personne, déjà calculé par :func:`.menages.independants` (colonne ``chiffre_affaire``), mais non repris
dans le fichier harmonisé livré (``TaxeIneq_inc_harm_CIV``).

:func:`ajouter_chiffre_affaires` ajoute la colonne facultative ``cov_i_chiffre_affaires`` à des revenus harmonisés
(ceux du fichier livré ou ceux du constructeur), par ``pers_id`` : le chiffre d'affaires des seuls non-salariés
formels (``rev_i_independants_taxe`` > 0), 0 ailleurs. Le fichier harmonisé n'est pas réécrit : la jonction se fait à
la lecture (essai, ou futur branchement dans ``income_loader`` quand le chemin AFD y sera configuré).
"""

from pathlib import Path

from openfisca_ceq_afrique_ouest.data.env_2015.menages import independants

COLONNE = "cov_i_chiffre_affaires"


def pers_id(hhid, pid):
    """Identifiant ``pers_id`` des revenus harmonisés (:func:`.ceq.pers_id`) à partir de ``hhid`` et ``pid``."""
    return hhid.astype("int64").astype(str) + pid.astype("int64").astype(str).str.zfill(2)


def chiffre_affaires_par_personne(activites):
    """``chiffre_affaire`` annuel indexé par ``pers_id`` (sortie de :func:`.menages.independants`)."""
    ca = activites.assign(pers_id=pers_id(activites["hhid"], activites["pid"]))
    return ca.set_index("pers_id")["chiffre_affaire"].astype("float64").fillna(0.0)


def ajouter_chiffre_affaires(revenus, chiffre_affaires):
    """Copie de ``revenus`` (revenus harmonisés, colonne ``pers_id``) avec ``cov_i_chiffre_affaires`` : le chiffre
    d'affaires (série indexée par ``pers_id``) des non-salariés formels, 0 ailleurs."""
    sortie = revenus.copy()
    ca = sortie["pers_id"].astype(str).map(chiffre_affaires).fillna(0.0)
    formel = sortie["rev_i_independants_taxe"].fillna(0) > 0
    sortie[COLONNE] = ca.where(formel, 0.0).clip(lower=0.0).astype("float64")
    return sortie


def depuis_afd(revenus, afd):
    """:func:`ajouter_chiffre_affaires` avec le chiffre d'affaires lu dans ``actgenrevenu.dta`` du dossier ``afd``."""
    return ajouter_chiffre_affaires(revenus, chiffre_affaires_par_personne(independants(Path(afd))))


def couverture(revenus):
    """Formels (``rev_i_independants_taxe`` > 0) avec et sans chiffre d'affaires positif (lignes, non pondéré)."""
    formel = revenus["rev_i_independants_taxe"].fillna(0) > 0
    avec = formel & (revenus[COLONNE] > 0)
    return {"formels": int(formel.sum()), "avec_chiffre_affaires": int(avec.sum()),
            "sans_chiffre_affaires": int((formel & ~avec).sum())}

