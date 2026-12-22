"""A4 lot 8a : Mali 2021, volet revenus (``TaxeIneq_inc_harm_MLI``), config :data:`revenus_2021.MLI_2021`.

Pas d'oracle MLI au niveau individuel. Preuve sur le modèle du Sénégal (collection ``ehcvm_mali`` 2021, parquets lus
par colonnes) :

1. test démographique PRÉALABLE : individus = ``ehcvm_individu`` (43 472), ménages = ``ehcvm_menage`` =
   ``ehcvm_welfare`` (6 143), clés uniques, ``hhid = grappe × 1000 + menage`` (facteur propre au Mali), ``pond_i`` =
   ``hhweight`` ;
2. ``cov_m_conso`` (= ``dtot``) pondéré = total pondéré d'``ehcvm_welfare`` ;
3. pêche OMISE (aucune table s18 dans la collection, journalisé) ; s15 sans barème (bénéficiaires journalisés) ;
4. ordres de grandeur agricoles AVANT bornage (motif du bornage MLI) ;
5. garde de non-régression (lignes, empreinte, totaux) figée le 24/12/2026.

Tous les tests sont SAUTÉS si la collection ``ehcvm_mali_2021`` est introuvable.
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import COLONNES_INC, repertoire_collection, table

pytestmark = pytest.mark.skipif(
    repertoire_collection(r.MLI_2021.enquete) is None, reason="collection EHCVM Mali 2021 introuvable"
)

# Garde MLI 2021 : valeurs figées le 24/12/2026 (A4 lot 8a), après bornage agricole. Un écart ici est soit un écart
# de portage du code, soit une évolution de la collection locale : JAMAIS ajusté sans regarder.
GARDE_MLI_2021 = {
    "inc_lignes": 43472,
    "inc_hash": 162997300043258162,
    "inc_nan": {
        "cov_i_cadre": 28867, "cov_i_categorie_CGU": 43472, "cov_i_chomage": 6306,
        "cov_i_classe_frequente": 34266, "cov_i_inactif": 6306, "cov_i_no_mere": 18749,
        "cov_i_no_pere": 21064, "cov_i_secteur_activite": 43472, "cov_i_secteur_calage": 43472,
        "cov_i_secteur_formel_informel": 28867, "cov_i_secteur_publique_prive": 28867,
        "cov_i_type_ecole": 35197,
        "rev_i_transferts_publics": 43472,  # AUCUN barème sourcé pour le Mali : colonne entière NaN.
    },
    "inc_totaux": {
        "pond_i": 18938994469.52912, "cov_m_taille": 211297272.9036436, "cov_m_region": 86895689.40051997,
        "cov_m_urbain_rural": 37984892.27678931, "cov_m_proprietaire": 18655547.446515314,
        "cov_m_conso": 67002786030457.2, "cov_m_conso_incl_equipement": 67002786030457.2,
        "cov_i_conso": 7837544538187.633, "cov_i_age": 495814154.79792076, "cov_i_sexe": 32198620.067333233,
        "cov_i_lien_cm": 75411592.04709366, "cov_i_statut_matrimonial": 34544283.30931657,
        "cov_i_chomage": 284923.3043793285, "cov_i_inactif": 13220994.697434217,
        "cov_i_no_mere": 63253250.76863535, "cov_i_no_pere": 28263492.294023745,
        "cov_i_classe_frequente": 11762355.822579838, "cov_i_type_ecole": 2287050.0006638705,
        "cov_i_cadre": 52291579.55220748, "cov_i_categorie_CGU": 0.0,
        "cov_i_secteur_formel_informel": 295540.9634523991, "cov_i_secteur_publique_prive": 202137.022347722,
        "cov_i_secteur_calage": 0.0, "cov_i_secteur_activite": 0.0,
        "rev_i_salaires_formels": 378385512750.4723, "rev_i_salaires_informels": 366175369324.6242,
        # Négatif (−7,5 Md) : 73 déficits planchés à −2 × dtot (journal ``independants_2021``) dominent les
        # entreprises « taxées » (NIF/RC/patente) ; signalé, non corrigé.
        "rev_i_independants_taxe": -7453843226.457611, "rev_i_independants_Ntaxe": 420562231048.60266,
        # Cultures 40,25 Md + élevage borné 89,77 Md + pêche 0 (omise). Avant bornage : 576,57 Md (voir
        # test_mli_2021_agricoles_ordres_de_grandeur).
        "rev_i_agricoles": 130023144013.24768,
        "rev_i_autres": 33105546604.406265, "rev_i_pensions": 126310325938.46051,
        "rev_i_locatifs": 38675068035.66446, "rev_i_autres_revenus_capital": 18962920056.952877,
        "rev_i_transferts_publics": 0.0, "rev_i_autres_transferts": 320110448352.5237,
        "rev_i_autoconsommation": 703196498283.9451, "rev_i_loyers_imputes": 527229041292.69507,
    },
}


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_mli_2021_demographique_prealable():
    """Porte d'entrée : effectifs = ``ehcvm_individu``/``ehcvm_menage``, clés uniques, hhid, ``pond_i``."""
    dossier = repertoire_collection(r.MLI_2021.enquete)
    demo = r.demographie(r.MLI_2021, dossier)

    ind = table(dossier, r.MLI_2021.t("ehcvm_individu"), ["hhid", "hhweight"])
    men = table(dossier, r.MLI_2021.t("ehcvm_menage"), ["hhid"])
    wel = table(dossier, r.MLI_2021.t("ehcvm_welfare"), ["hhid", "grappe", "menage", "hhweight"])

    assert len(demo) == len(ind) == 43472
    assert demo["hh_id"].nunique() == men["hhid"].nunique() == len(men) == len(wel) == 6143
    assert set(demo["hh_id"].astype("int64")) == set(men["hhid"]) == set(wel["hhid"])
    assert demo[["hh_id", "pers_id"]].drop_duplicates().shape[0] == len(demo)
    # hhid = grappe × 1000 + menage au Mali (× 100 en CIV/SEN) : nécessaire au logement (s11 n'a pas de hhid).
    assert ((wel["grappe"].astype("int64") * r.MLI_2021.facteur_hhid + wel["menage"].astype("int64"))
            == wel["hhid"]).all()
    chk = ind.merge(wel[["hhid", "hhweight"]].rename(columns={"hhweight": "w"}), on="hhid", how="left")
    assert (chk["hhweight"].astype("float64") - chk["w"].astype("float64")).abs().max() == 0.0
    # Population pondérée (somme de hhweight par individu) : rapportée, non comparée à une source externe.
    assert math.isclose(float(demo["pond_i"].astype("float64").sum()), 21404500.0, rel_tol=1e-9)


def test_mli_2021_dtot_egal_welfare():
    dossier = repertoire_collection(r.MLI_2021.enquete)
    demo = r.demographie(r.MLI_2021, dossier)
    cov_m_conso, _ = r.consommation(r.MLI_2021, dossier, demo)
    m = pd.DataFrame({"hh_id": demo["hh_id"], "c": cov_m_conso.to_numpy(), "p": demo["pond_i"]})
    m = m.drop_duplicates(subset=["hh_id"])
    wel = table(dossier, r.MLI_2021.t("ehcvm_welfare"), ["dtot", "hhweight"])
    assert math.isclose(float((m["c"] * m["p"]).sum()),
                        float((wel["dtot"].astype("float64") * wel["hhweight"].astype("float64")).sum()),
                        rel_tol=1e-12)


def test_mli_2021_peche_omise_et_journalisee():
    """Aucune table ``s18_*`` dans la collection Mali 2021 : volet pêche omis (0), absence journalisée."""
    dossier = repertoire_collection(r.MLI_2021.enquete)
    assert not list(dossier.glob("s18*")), "une table s18 est apparue : revoir MLI_2021.tables_absentes"
    demo = r.demographie(r.MLI_2021, dossier)
    r.JOURNAL_ABSENCES.pop(("mli", 2021), None)
    montants, _, _ = r.peche(r.MLI_2021, dossier, demo)
    assert (montants == 0.0).all()
    assert "peche" in r.JOURNAL_ABSENCES[("mli", 2021)]


def test_mli_2021_s15_beneficiaires_sans_bareme():
    """Aucun barème sourcé pour le Mali : bénéficiaires par programme journalisés, AUCUN montant imputé."""
    dossier = repertoire_collection(r.MLI_2021.enquete)
    demo = r.demographie(r.MLI_2021, dossier)
    r.JOURNAL_S15.pop(("mli", 2021), None)
    montants, _ = r.transferts_publics(r.MLI_2021, dossier, demo)
    assert pd.isna(montants).all()
    agg = r.JOURNAL_S15[("mli", 2021)]
    # 15 des 16 programmes ont un bénéficiaire ; le 8 (rencontres tripartites Mali-Burkina-Niger) n'en a aucun.
    assert set(agg["code"]) == set(r.MLI_2021.s15_libelles) - {8}
    assert int(agg["menages"].sum()) == 3323


def test_mli_2021_agricoles_ordres_de_grandeur():
    """Motif du bornage MLI (différent du SEN) : SANS bornage, l'élevage vaut +536,3 Md pondérés, dont l'essentiel
    pour un ménage (grappe 478, ménage 8 : ventes de lait 1 050 000 FCFA × s17q30 × 30, marge 377,7 M FCFA,
    217 × dtot). Avec bornage [−2, 10] × dtot : élevage 89,8 Md (2 plafonnés, 4 planchés), cultures 40,3 Md
    inchangées (aucun ménage hors bornes)."""
    dossier = repertoire_collection(r.MLI_2021.enquete)
    demo = r.demographie(r.MLI_2021, dossier)
    poids = demo["pond_i"].astype("float64")
    m_cultures, _, _ = r.cultures(r.MLI_2021, dossier, demo)
    m_elevage, _, _ = r.elevage(r.MLI_2021, dossier, demo)
    assert math.isclose(float((m_cultures * poids).sum()), 40252788323.75925, rel_tol=1e-9)
    assert math.isclose(float((m_elevage * poids).sum()), 536321420923.3503, rel_tol=1e-9)
    journal = {}
    m_borne, _, _ = r.elevage(r.MLI_2021, dossier, demo, r._borne_agricole(r.MLI_2021, dossier, "e", journal))
    assert math.isclose(float((m_borne * poids).sum()), 89770355689.48845, rel_tol=1e-9)
    assert (journal["e"]["plafonnees"], journal["e"]["planchees"]) == (2, 4)


def test_mli_2021_garde_totaux_et_empreinte():
    ref = GARDE_MLI_2021
    journal = {}
    inc = r.construire(r.MLI_2021, journal=journal)
    assert list(inc.columns) == COLONNES_INC
    assert len(inc) == ref["inc_lignes"]
    poids = inc["pond_i"].astype("float64")
    ecarts = {}
    for colonne, total in ref["inc_totaux"].items():
        obtenu = float((inc[colonne].astype("float64") * poids).sum())
        if not math.isclose(obtenu, total, rel_tol=1e-9, abs_tol=1e-3):
            ecarts[colonne] = (obtenu, total)
    assert ecarts == {}
    assert {c: int(n) for c, n in inc.isna().sum().items() if n} == ref["inc_nan"]
    assert _empreinte(inc) == ref["inc_hash"]
    # Pas de journal pêche : volet omis avant tout bornage.
    assert set(journal) == {"independants_2021", "transferts_prives_2021", "cultures_2021", "elevage_2021"}
