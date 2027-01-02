"""Preuve du lot 2 (A4) : la construction CIV 2021 par le module générique :mod:`...data.ehcvm.revenus_2021`
reproduit EXACTEMENT la garde de non-régression du lot 0.

Valeurs attendues copiées en dur depuis ``openfisca_cote_d_ivoire/tests/data/test_ehcvm_garde.py`` (dépôt
openfisca-cote-d-ivoire, worktree ``wt-civ-ehcvm-2018``, commit 0bcd775, PR #104), clé ``REFERENCE["2021"]``,
volet ``inc`` : lignes, empreinte ``hash_pandas_object``, totaux pondérés par colonne (tolérance relative 1e-12),
NaN. Le paquet ivoirien n'est pas importé (dépendance optionnelle, absente de l'environnement de ce dépôt).
Un écart ici est un écart de portage : ne JAMAIS ajuster ces valeurs pour faire passer le test.

Exceptions voulues et documentées : issue #91 (parts du revenu qui reviennent au ménage, ``ConfigPays.parts_du_menage``,
Q477 a du 01/01/2027), qui change ``rev_i_agricoles``, les indépendants et l'empreinte ; et issue #71 (ventes de pêche mensuelles annualisées par les mois de saison,
``ConfigPays.peche_table_mois``), qui change ``rev_i_agricoles`` et l'empreinte ; la référence du dépôt ivoirien
porte encore la règle antérieure (ventes d'un mois, charges sur 12 mois).
"""

import dataclasses
import math

import numpy as np
import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import COLONNES_INC

GARDE_CIV_2021 = {
    # Issue #71 (pêche annualisée) : empreinte avant 3329505910881841597.
    # Issue #91 (parts du ménage, Q477 a) : empreinte avant 3180381624189328539.
    # #96 (Q484 a, 02/01/2027) (frais administratifs, nourriture, emploi secondaire) : empreinte avant 5933178242531660987.
    # Q503 a (02/01/2027, non-résidents retirés, 567 lignes) : empreinte avant 5962984094687624753.
    'inc_hash': 2024814587880423152,
    'inc_lignes': 63924,
    'inc_nan': {'cov_i_cadre': 37740,
                'cov_i_categorie_CGU': 63924,
                'cov_i_chomage': 9452,
                'cov_i_classe_frequente': 47078,
                'cov_i_inactif': 9452,
                'cov_i_no_mere': 33718,
                'cov_i_no_pere': 37738,
                'cov_i_secteur_activite': 63924,
                'cov_i_secteur_calage': 63924,
                'cov_i_secteur_formel_informel': 37740,
                'cov_i_secteur_publique_prive': 37740,
                'cov_i_type_ecole': 48578},
    # #96 (Q484 a, 02/01/2027), valeurs avant : rev_i_autres 48105175411.65161 ; rev_i_independants_Ntaxe
    # 1765743345701.5713 ; rev_i_independants_taxe 428778053336.33923 ; rev_i_salaires_formels 2351685471555.2188 ;
    # rev_i_salaires_informels 1731034906072.854.
    'inc_totaux': {'cov_i_age': 711167801.3724747,
                   'cov_i_cadre': 89869177.0015564,
                   'cov_i_categorie_CGU': 0.0,
                   'cov_i_chomage': 412400.5667915344,
                   'cov_i_classe_frequente': 24710208.27104187,
                   'cov_i_conso': 16464390256740.252,
                   'cov_i_inactif': 15951259.160133362,
                   'cov_i_lien_cm': 95338248.70596313,
                   'cov_i_no_mere': 35637548.76910782,
                   'cov_i_no_pere': 12357155.89345932,
                   'cov_i_secteur_activite': 0.0,
                   'cov_i_secteur_calage': 0.0,
                   'cov_i_secteur_formel_informel': 918671.3644065857,
                   'cov_i_secteur_publique_prive': 400988.3485145569,
                   'cov_i_sexe': 45119041.65528488,
                   'cov_i_statut_matrimonial': 47774274.11127472,
                   'cov_i_type_ecole': 5372532.958274841,
                   'cov_m_conso': 88894290331802.22,
                   'cov_m_conso_incl_equipement': 88894290331802.22,
                   'cov_m_proprietaire': 15927989.334365845,
                   'cov_m_region': 365241867.71072006,
                   'cov_m_taille': 184772946.15929794,
                   'cov_m_urbain_rural': 43909269.61177826,
                   'pond_i': 30530120581.940056,
                   # Issue #71 : pêche brute +10,01 -> +43,81 Md ; avant 1352636962340.1238.
                   # Issue #91 (parts du ménage, Q477 a) : 1 386,44 -> 1 377,40 Md ; avant 1386436767177.7778.
                   'rev_i_agricoles': 1377400195915.6682,
                   'rev_i_autoconsommation': 899275826194.4524,
                   'rev_i_autres': 191953682660.95795,
                   'rev_i_autres_revenus_capital': 55444388384.87244,
                   'rev_i_autres_transferts': 483649912075.17017,
                   # Issue #91 : 1 828,84 -> 1 765,74 et 455,51 -> 428,78 Md ; avant 1828837394575.251 et
                   # 455513073905.44794.
                   'rev_i_independants_Ntaxe': 1751815387063.4688,
                   'rev_i_independants_taxe': 422228365060.23376,
                   'rev_i_locatifs': 156174791082.56683,
                   'rev_i_loyers_imputes': 985647308423.975,
                   'rev_i_pensions': 253225201523.6406,
                   'rev_i_salaires_formels': 2365717110164.2876,
                   'rev_i_salaires_informels': 1767514364417.897,
                   'rev_i_transferts_publics': 7674967566.642761},
}


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_coder_table_explicite():
    s = pd.Series(pd.Categorical(["Non", "Oui", None], categories=["Non", "Oui"]))
    # L'ordre de la table du pays fait foi, pas celui des catégories du parquet.
    assert r.coder(s, ("Oui", "Non")).tolist()[:2] == [2.0, 1.0]
    assert np.isnan(r.coder(s, ("Oui", "Non")).iloc[2])
    with pytest.raises(r.ModaliteInconnue):
        r.coder(s, ("Oui",), "s15q02")


def test_peche_ventes_absentes_journalisee():
    config = r.ConfigPays(enquete=r.EnqueteEhcvm("sen", 2021), codes={},
                          peche_ventes=r.CIV_2021.peche_ventes, peche_charges=r.CIV_2021.peche_charges,
                          tables_absentes=frozenset({"s18_4_me", "s18_5_me"}))
    demo = pd.DataFrame({"grappe": [1], "menage": [1], "vague": [1], "numind": [1]})
    montants, _, _ = r.peche(config, dossier=None, demo=demo)  # aucune lecture : volet omis avant
    assert montants.tolist() == [0.0]
    assert "peche" in r.JOURNAL_ABSENCES[("sen", 2021)]


def test_peche_ventes_mensuelles_annualisees(tmp_path):
    """Issue #71 : vente mensuelle de saison × nombre de mois « Oui » de la saison (18.06), charges sur 12 mois
    inchangées ; ménage vendeur sans mois renseigné : vente nulle, journalisée (aucun mois inventé). Données
    synthétiques (deux ménages d'un membre)."""
    config = r.CIV_2021
    ids = {"grappe": [1, 2], "menage": [1, 1], "vague": [1, 1]}

    def ecrire(racine, **colonnes):
        pd.DataFrame({**ids, **colonnes}).to_parquet(tmp_path / f"{config.t(racine)}.parquet")

    def mois(oui):
        return {k: [("Oui" if k <= oui else "Non"), None] for k in range(1, 13)}

    ecrire("s18_1_me", **{f"s18q06_1__{k}": v for k, v in mois(3).items()},
           **{f"s18q06_2__{k}": v for k, v in mois(2).items()})
    ecrire("s18_2_me", s18q08=[20.0, 0.0])
    ecrire("s18_3_me", s18q10=[100.0, 0.0], s18q11=[0.0, 0.0], s18q12=[0.0, 0.0], s18q13=[0.0, 0.0])
    ecrire("s18_4_me", s18q19=[100.0, 40.0], s18q19a__0=[1.0, 1.0])
    ecrire("s18_5_me", s18q25=[50.0, 0.0], s18q25a__0=[1.0, 1.0])
    ecrire("ehcvm_welfare", hhweight=[2.0, 3.0])
    demo = pd.DataFrame({**ids, "numind": [1, 1], "pond_i": [2.0, 3.0]})

    montants, _, _ = r.peche(config, tmp_path, demo)
    # ménage 1 : 3 × 100 + 2 × 50 − (20 + 100) = 280 ; ménage 2 : aucun mois renseigné -> vente 0
    assert np.asarray(montants).tolist() == [280.0, 0.0]
    assert r.JOURNAL_CORRECTIONS[("civ", 2021)]["peche_ventes_sans_mois"] == {
        "lignes": 1, "montant": 40.0, "montant_pondere": 120.0}

    # Règle antérieure (peche_table_mois=None) : 100 + 50 − 120 = 30 ; 40 pour le ménage 2.
    avant, _, _ = r.peche(dataclasses.replace(config, peche_table_mois=None), tmp_path, demo)
    assert np.asarray(avant).tolist() == [30.0, 40.0]


def test_garde_civ_2021_par_le_generique():
    if r.repertoire_collection(r.CIV_2021.enquete) is None:
        pytest.skip("collection EHCVM Côte d'Ivoire 2021 introuvable")
    ref = GARDE_CIV_2021
    journal = {}
    inc = r.construire(r.CIV_2021, journal=journal)
    assert list(inc.columns) == COLONNES_INC
    assert len(inc) == ref["inc_lignes"]
    poids = inc["pond_i"].astype("float64")
    ecarts = {}
    for colonne, total in ref["inc_totaux"].items():
        obtenu = float((inc[colonne].astype("float64") * poids).sum())
        if not math.isclose(obtenu, total, rel_tol=1e-12, abs_tol=1e-6):
            ecarts[colonne] = (obtenu, total)
    assert ecarts == {}
    assert {c: int(n) for c, n in inc.isna().sum().items() if n} == ref["inc_nan"]
    assert _empreinte(inc) == ref["inc_hash"]
    assert set(journal) == {"independants_2021", "transferts_prives_2021"}


def test_parts_du_menage_lecture_des_modalites():
    """Issue #91 : ``s17q20`` lu par le nombre en tête (libellés 2018 et 2021), ``s10q22`` au centre de tranche
    (« &amp; » de la collection accepté) ; part manquante : 100 %."""
    s17q20 = pd.Series(["100%", "75% (3/4)", "66% (2/3)", "33% (1/3)", "0%", "25%", None], dtype="category")
    assert r.part_en_pourcentage(s17q20).tolist() == [1.0, 0.75, 0.66, 0.33, 0.0, 0.25, 1.0]
    s10q22 = pd.Series(["Moins de 25%", "Entre 25 &amp; 50%", "Entre 50 & 75%", "Plus de 75%", None],
                       dtype="category")
    assert r.part_par_tranche(s10q22).tolist() == [0.125, 0.375, 0.625, 0.875, 1.0]
    with pytest.raises(ValueError):
        r.part_par_tranche(pd.Series(["Environ 40%"]))


def test_parts_du_menage_par_pays():
    """Issue #91 : appliquées partout (SEN le 31/12/2026 ; CIV et MLI le 01/01/2027, Q477 a)."""
    assert r.SEN_2021.parts_du_menage and r.CIV_2021.parts_du_menage and r.MLI_2021.parts_du_menage
