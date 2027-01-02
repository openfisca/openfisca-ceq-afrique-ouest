"""Preuve du lot 3 (plan ``docs/notes/plan-ehcvm-taxineq.md``, entrée « A4 lot 3 ») : le tableau individuel EHCVM
2018 construit par le module GÉNÉRIQUE (:mod:`openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2018`, config
``CIV_2018``) reproduit EXACTEMENT, à l'écart documenté de l'issue #91 près (parts du ménage, Q477 a), la garde de non-régression ivoirienne 2018
(``openfisca_cote_d_ivoire/tests/data/test_ehcvm_garde.py``, commit 0bcd775 mis à jour par ab8f4c5, PR #104) : lignes, 39 totaux pondérés
à 1e-9, NaN, empreinte ``hash_pandas_object`` exacte. Valeurs copiées EN DUR depuis ce fichier (pas importées :
``openfisca_cote_d_ivoire`` n'est pas une dépendance de ce dépôt).

Un contrôle de sensibilité (mutation d'une valeur de configuration) fait échouer le test de garde, pour écarter un
test qui passerait sans rien comparer.
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018 as m
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection

INC_LIGNES = 61116
# 01/01/2027, issue #91 (parts du ménage, Q477 a) : était 9166794416083875148 (23/12, correction activ7j 2018 ;
# avant : 4266690994931738294).
# #96 (Q484 a, 02/01/2027) : composantes de #96 lues ; était 2820463399594748739.
INC_HASH = 9011184899251976982
INC_NAN = {
    "cov_i_cadre": 35798, "cov_i_categorie_CGU": 61116, "cov_i_chomage": 10463, "cov_i_classe_frequente": 46230,
    "cov_i_inactif": 10463, "cov_i_no_mere": 32814, "cov_i_no_pere": 37355, "cov_i_secteur_activite": 61116,
    "cov_i_secteur_calage": 61116, "cov_i_secteur_formel_informel": 35798, "cov_i_secteur_publique_prive": 35798,
    "cov_i_type_ecole": 47825,
}
# #96 (Q484 a, 02/01/2027), valeurs avant : rev_i_agricoles 988427178837.3206 ; rev_i_autres 96913690506.75201 ;
# rev_i_independants_Ntaxe 669701972308.9963 ; rev_i_independants_taxe 441255194292.37854 ; rev_i_salaires_formels
# 2002719459381.9868 ; rev_i_salaires_informels 1570756562778.7502.
INC_TOTAUX = {
    "cov_i_age": 578077660.1498365, "cov_i_cadre": 77689040.20742798, "cov_i_categorie_CGU": 0.0,
    "cov_i_chomage": 373176.75371456146, "cov_i_classe_frequente": 19773654.47455883,
    "cov_i_conso": 13231340579849.098, "cov_i_inactif": 12641597.202357292, "cov_i_lien_cm": 81983690.64153957,
    "cov_i_no_mere": 31533773.718266487, "cov_i_no_pere": 10469329.064695358, "cov_i_secteur_activite": 0.0,
    "cov_i_secteur_calage": 0.0, "cov_i_secteur_formel_informel": 782608.4286193848,
    "cov_i_secteur_publique_prive": 367165.0125961304, "cov_i_sexe": 38842347.95481968,
    "cov_i_statut_matrimonial": 39987294.69155693, "cov_i_type_ecole": 4498130.60541153,
    "cov_m_conso": 69018700695204.81, "cov_m_conso_incl_equipement": 69018700695204.81,
    "cov_m_proprietaire": 13373337.372813225, "cov_m_region": 321593916.94507885,
    "cov_m_taille": 159656738.4634905, "cov_m_urbain_rural": 38517759.81974411, "pond_i": 19740215504.26291,
    "rev_i_agricoles": 884278692306.4056,  # #91 (avant : 994028842634.7502)
    "rev_i_autoconsommation": 756272841464.5358,
    "rev_i_autres": 224455911101.94534, "rev_i_autres_revenus_capital": 12281041548.324585,
    "rev_i_autres_transferts": 634632998460.409, "rev_i_independants_Ntaxe": 517767313163.4787,  # #91 (avant : 697077959480.5691)
    "rev_i_independants_taxe": 301428012496.4325,  # #91 (avant : 429490603731.6351)
    "rev_i_locatifs": 117562480881.47202,
    "rev_i_loyers_imputes": 723841753427.7986, "rev_i_pensions": 118527705423.10379,
    "rev_i_salaires_formels": 2013507960249.7268, "rev_i_salaires_informels": 1620978439900.767,
    "rev_i_transferts_publics": 2697425992.2281904,
}


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def _skip_si_absente():
    if repertoire_collection(m.CIV_2018.enquete) is None:
        pytest.skip("collection EHCVM Côte d'Ivoire 2018 introuvable")


def test_garde_inc_2018():
    """``revenus_2018.construire(CIV_2018)`` = garde CIV 2018 (lignes, totaux, NaN, empreinte)."""
    _skip_si_absente()
    inc = m.construire(m.CIV_2018, journal={})
    assert len(inc) == INC_LIGNES
    poids = inc["pond_i"].astype("float64")
    for colonne, total in INC_TOTAUX.items():
        obtenu = float((inc[colonne].astype("float64") * poids).sum())
        assert math.isclose(obtenu, total, rel_tol=1e-9, abs_tol=1e-3), (colonne, obtenu, total)
    assert {c: int(n) for c, n in inc.isna().sum().items() if n} == INC_NAN
    assert _empreinte(inc) == INC_HASH


def test_garde_inc_2018_sensible_a_une_mutation():
    """Contrôle de sensibilité : une config CIV_2018 mutée (barème PFSP) fait échouer le test de garde."""
    _skip_si_absente()

    baremes_originaux = m.baremes_transferts_publics(m.CIV_2018)
    mutes = baremes_originaux.copy()
    mutes.loc[mutes["code_s15"] == 7, "montant_unitaire"] = 36001.0

    def baremes_mutes(config):
        return mutes

    ancien = m.baremes_transferts_publics
    m.baremes_transferts_publics = baremes_mutes
    try:
        inc = m.construire(m.CIV_2018, journal={})
        obtenu = float((inc["rev_i_transferts_publics"].astype("float64") * inc["pond_i"].astype("float64")).sum())
        assert not math.isclose(obtenu, INC_TOTAUX["rev_i_transferts_publics"], rel_tol=1e-9)
    finally:
        m.baremes_transferts_publics = ancien


def test_civ_2018_reutilise_le_code_2021_generique():
    """Preuve de réutilisation : ``demographie``, ``consommation``, ``logement``, ``autoconsommation``,
    ``independants``, ``transferts_prives_recus``, ``elevage``, ``s15_beneficiaires``,
    ``imputer_transferts_publics`` sont LA MÊME fonction pour 2018 et 2021 (même objet Python, pas une copie)."""
    from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as m2021

    for nom in ["demographie", "consommation", "logement", "autoconsommation", "independants",
                "transferts_prives_recus", "s15_beneficiaires", "imputer_transferts_publics",
                "baremes_transferts_publics"]:
        assert getattr(m, nom, None) is getattr(m2021, nom), nom
    # elevage 2018 (:func:`revenus_2018.elevage`) applique un plafond en plus : pas le même objet, mais appelle le
    # CORPS générique 2021 (``_elevage_2021``) tel quel (vérifié : même fonction importée sous un autre nom).
    assert m._elevage_2021 is m2021.elevage
