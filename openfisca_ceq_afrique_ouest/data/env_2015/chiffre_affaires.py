"""Chiffre d'affaires annuel des non-salariés formels de l'ENV 2015 (assiette de l'impôt synthétique, issue #59).

Décision Q254 b : l'assiette est le chiffre d'affaires de l'enquête brute là où il existe. L'ENV 2015 le porte dans
``actgenrevenu`` (AFD) : ``f14`` (chiffre d'affaires du dernier mois) x ``f5`` (mois d'activité), sommé sur les
activités de la personne, déjà calculé par :func:`.menages.independants` (colonne ``chiffre_affaire``), mais non repris
dans le fichier harmonisé livré (``TaxeIneq_inc_harm_CIV``).

:func:`ajouter_chiffre_affaires` ajoute la colonne facultative ``cov_i_chiffre_affaires`` à des revenus harmonisés
(ceux du fichier livré ou ceux du constructeur), par ``pers_id`` : le chiffre d'affaires des seuls non-salariés
formels (``rev_i_independants_taxe`` > 0), 0 ailleurs. Le fichier harmonisé n'est pas réécrit : la jonction se fait à
la lecture : ``income_loader`` l'appelle quand ``raw_data.ini`` porte ``[env_2015] afd = <dossier AFD>`` (Q272 b).

Branche commerce (Q271 a) : ``cov_i_activite_commerciale`` vaut 1 pour les non-salariés formels dont l'activité
(``f3b_codentreprise``, code métier ou activité d'``actgenrevenu``) relève des divisions 50 à 52 de la nomenclature
d'activités utilisée par l'enquête (codes 50000 à 52999 : vente et réparation de véhicules, commerce de gros, commerce
de détail et réparation d'articles domestiques ; nomenclature de type CITI rév. 3 / NAEMA, section G), équivalent de
la modalité 6 de ``s10q17a`` de l'EHCVM (« Commerce de gros, détail et réparation de vehicules… »). L'hôtellerie et
la restauration (division 55) restent en « autres activités » ; les téléboutiques (64221) aussi.
"""

from pathlib import Path

from openfisca_ceq_afrique_ouest.data.env_2015.menages import independants

COLONNE = "cov_i_chiffre_affaires"
COLONNE_ACTIVITE_COMMERCIALE = "cov_i_activite_commerciale"

#: Codes ``f3b_codentreprise`` de la branche commerce (divisions 50 à 52), bornes incluse et exclue.
CODES_COMMERCE = (50000, 53000)


def est_commerce(code):
    """``f3b_codentreprise`` dans la branche commerce (:data:`CODES_COMMERCE`)."""
    code = code.astype("float64")
    return (code >= CODES_COMMERCE[0]) & (code < CODES_COMMERCE[1])


def pers_id(hhid, pid):
    """Identifiant ``pers_id`` des revenus harmonisés (:func:`.ceq.pers_id`) à partir de ``hhid`` et ``pid``."""
    return hhid.astype("int64").astype(str) + pid.astype("int64").astype(str).str.zfill(2)


def chiffre_affaires_par_personne(activites):
    """``chiffre_affaire`` annuel indexé par ``pers_id`` (sortie de :func:`.menages.independants`)."""
    ca = activites.assign(pers_id=pers_id(activites["hhid"], activites["pid"]))
    return ca.set_index("pers_id")["chiffre_affaire"].astype("float64").fillna(0.0)


def commerce_par_personne(activites):
    """Activité de commerce (bool, :func:`est_commerce`) indexée par ``pers_id`` (une activité de commerce suffit)."""
    commerce = activites.assign(pers_id=pers_id(activites["hhid"], activites["pid"]),
                                commerce=est_commerce(activites["f3b_codentreprise"]))
    return commerce.groupby("pers_id")["commerce"].any()


def ajouter_chiffre_affaires(revenus, chiffre_affaires, commerce=None):
    """Copie de ``revenus`` (revenus harmonisés, colonne ``pers_id``) avec ``cov_i_chiffre_affaires`` : le chiffre
    d'affaires (série indexée par ``pers_id``) des non-salariés formels, 0 ailleurs ; si ``commerce`` (série
    booléenne indexée par ``pers_id``) est donné, ``cov_i_activite_commerciale`` (0/1) des mêmes formels."""
    sortie = revenus.copy()
    cles = sortie["pers_id"].astype(str)
    ca = cles.map(chiffre_affaires).fillna(0.0)
    formel = sortie["rev_i_independants_taxe"].fillna(0) > 0
    sortie[COLONNE] = ca.where(formel, 0.0).clip(lower=0.0).astype("float64")
    if commerce is not None:
        est = cles.map(commerce).astype("boolean").fillna(False).astype(bool)
        sortie[COLONNE_ACTIVITE_COMMERCIALE] = (est & formel).astype("float64")
    return sortie


def depuis_afd(revenus, afd):
    """:func:`ajouter_chiffre_affaires` avec le chiffre d'affaires et la branche commerce lus dans
    ``actgenrevenu.dta`` du dossier ``afd``."""
    activites = independants(Path(afd))
    return ajouter_chiffre_affaires(revenus, chiffre_affaires_par_personne(activites), commerce_par_personne(activites))


def couverture(revenus):
    """Formels (``rev_i_independants_taxe`` > 0) avec et sans chiffre d'affaires positif (lignes, non pondéré)."""
    formel = revenus["rev_i_independants_taxe"].fillna(0) > 0
    avec = formel & (revenus[COLONNE] > 0)
    return {"formels": int(formel.sum()), "avec_chiffre_affaires": int(avec.sum()),
            "sans_chiffre_affaires": int((formel & ~avec).sum())}

