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

import dataclasses
import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import (
    COLONNES_INC,
    repertoire_collection,
    table,
    verifier,
)

pytestmark = pytest.mark.skipif(
    repertoire_collection(r.MLI_2021.enquete) is None, reason="collection EHCVM Mali 2021 introuvable"
)

# Garde MLI 2021 : valeurs figées le 24/12/2026 (A4 lot 8a), après bornage agricole. Un écart ici est soit un écart
# de portage du code, soit une évolution de la collection locale : JAMAIS ajusté sans regarder.
GARDE_MLI_2021 = {
    "inc_lignes": 43472,
    # 24/12/2026 (décisions A-D de l'utilisateur, analyse MLI, voir MLI_2021 dans revenus_2021.py) : propriétaires
    # hors registre rattachés au chef, doublon s10q49 neutralisé, lait > 2000 l/animal/jour lu en annuel (seuil 50 → 2000 le
    # 24/12 : à 50, 13 lignes à prix journalier plausible étaient lues à tort en annuel), s17q40 ajouté.
    # Empreinte avant A-D : 162997300043258162.
    # 25/12/2026 (décision de l'utilisateur ; do-file 2011 2b-gen-inc-data.do l. 617-709) : dons en nature dans
    # rev_i_autres ; empreinte avant : 4250047314673476929.
    # #96 (Q484 a, 02/01/2027) : composantes de #96 lues ; empreinte avant 5794298906394822561.
    "inc_hash": 6199309367948081162,  # #91 (Q477 a), avant : 4544149753613000026 ;  # avant dons, seuil lait 2000 : 4250047314673476929 (au seuil 50 : 1210719885537128322)
    "inc_nan": {
        "cov_i_cadre": 28867, "cov_i_categorie_CGU": 43472, "cov_i_chomage": 6306,
        "cov_i_classe_frequente": 34266, "cov_i_inactif": 6306, "cov_i_no_mere": 18749,
        "cov_i_no_pere": 21064, "cov_i_secteur_activite": 43472, "cov_i_secteur_calage": 43472,
        "cov_i_secteur_formel_informel": 28867, "cov_i_secteur_publique_prive": 28867,
        "cov_i_type_ecole": 35197,
        "rev_i_transferts_publics": 43472,  # AUCUN barème sourcé pour le Mali : colonne entière NaN.
    },
    # #96 (Q484 a, 02/01/2027), valeurs avant : rev_i_salaires_formels 378385512750.4723 ; rev_i_salaires_informels
    # 366175369324.6242 ; rev_i_independants_taxe -31286910344.86856 ; rev_i_independants_Ntaxe 427855477091.7425 ;
    # rev_i_agricoles 77531767388.23744 ; rev_i_autres 551369533181.8827.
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
        "rev_i_salaires_formels": 379683742635.9407, "rev_i_salaires_informels": 398740491405.21344,
        # Avant le 24/12/2026 : −7,45 Md (taxé) / 420,56 Md (non taxé), dont 130 lignes à propriétaire hors registre
        # écartées en silence. 24/12/2026 : A (rattachement au chef) −7,45 → −75,93 / 403,39 ; B (doublon s10q49,
        # 114 lignes) → −30,97 / 451,62. Le taxé reste négatif : 63 déficits planchés à −2 × dtot (achats > CA
        # déclarés, V, non corrigé).
        # Issue #91 (Q477 a) : avant -30971799614.59813 et 451615328022.59216 (indépendants), 105973488096.59071
        # (agricoles).
        "rev_i_independants_taxe": -116362932831.42523, "rev_i_independants_Ntaxe": 349649691297.38245,
        # 24/12/2026 (A, C, D) : cultures 40,25 → 49,77 Md (A) + élevage borné 89,77 → 56,20 Md (seuil lait 2000) + pêche 0 (omise).
        # Avant bornage : 104,62 Md (voir test_mli_2021_agricoles_ordres_de_grandeur). Ancienne valeur :
        # 130023144013.24768.
        "rev_i_agricoles": 41975875472.89563,  # seuil lait 2000 (avant : 92707054415.34274 au seuil 50)
        "rev_i_autres": 609256216746.1328,  # 25/12/2026 : + dons (avant 33105546604.406265) "rev_i_pensions": 126310325938.46051,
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
    """Motif initial du bornage MLI : élevage +536,3 Md pondérés sans bornage, dont l'essentiel pour un ménage
    (grappe 478, ménage 8 : lait vendu 1 050 000 FCFA « par jour » × s17q30 × 30). 24/12/2026 : après les options
    A-D (lait > 2000 l/animal/jour lu en annuel notamment), l'élevage SANS bornage vaut 68,11 Md ; le bornage
    [−2, 10] × dtot (maintenu, décision ultérieure) le ramène à 56,20 Md (seuil lait 2000 ; 42,94 au seuil 50) ; cultures
    49,77 Md (A : ventes à propriétaire hors registre rattachées au chef), aucune ligne bornée."""
    dossier = repertoire_collection(r.MLI_2021.enquete)
    demo = r.demographie(r.MLI_2021, dossier)
    poids = demo["pond_i"].astype("float64")
    m_cultures, _, _ = r.cultures(r.MLI_2021, dossier, demo)
    m_elevage, _, _ = r.elevage(r.MLI_2021, dossier, demo)
    # #96 (Q484 a) : main-d'œuvre non familiale des parcelles en charges (35,65 Md) ; avant : 49769257040.88414.
    assert math.isclose(float((m_cultures * poids).sum()), 14213365125.542332, rel_tol=1e-9)
    # Issue #91 (parts du ménage, Q477 a) : 68,11 -> 36,55 Md sans bornage.
    assert math.isclose(float((m_elevage * poids).sum()), 36547599174.8365, rel_tol=1e-9)
    journal = {}
    m_borne, _, _ = r.elevage(r.MLI_2021, dossier, demo, r._borne_agricole(r.MLI_2021, dossier, "e", journal))
    assert math.isclose(float((m_borne * poids).sum()), 27762510347.353294, rel_tol=1e-9)  # #91 (avant : 56,20 Md)
    assert (journal["e"]["plafonnees"], journal["e"]["planchees"]) == (1, 4)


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


# --- Sensibilité des options du 24/12/2026 (chaque test échoue si l'option est désactivée dans MLI_2021) ---------

def _independants(config):
    dossier = repertoire_collection(config.enquete)
    demo = r.demographie(config, dossier)
    taxe, ntaxe, _, _ = r.independants(config, dossier, demo, {})
    poids = demo["pond_i"].astype("float64")
    return float((taxe * poids).sum()), float((ntaxe * poids).sum())


def _volet(config, nom):
    dossier = repertoire_collection(config.enquete)
    demo = r.demographie(config, dossier)
    montants, _, _ = getattr(r, nom)(config, dossier, demo)
    return float((montants * demo["pond_i"].astype("float64")).sum())


def test_mli_2021_option_proprietaire_hors_registre_sensible():
    """A : 130 lignes s10 (−54,5 Md pondérés après B) et 60 ventes de cultures à propriétaire absent du registre
    rattachées au chef, journalisées ; sans l'option, ces déficits taxés sont écartés en silence et le taxé
    remonte (valeur avec option figée à 1e-9)."""
    assert r.MLI_2021.proprietaire_hors_registre == "chef"
    r.JOURNAL_CORRECTIONS.pop(("mli", 2021), None)
    taxe, _ = _independants(r.MLI_2021)
    journal = r.JOURNAL_CORRECTIONS[("mli", 2021)]
    assert (journal["hors_registre_independants"]["lignes"], journal["hors_registre_independants"]["sans_chef"]) \
        == (130, 0)
    # #96 (Q484 a) : salaires versés déduits ; avant : -31286910344.86856 (#91 ; avant #91 : -30971799614.59813).
    assert math.isclose(taxe, -116362932831.42523, rel_tol=1e-9)
    sans, _ = _independants(dataclasses.replace(r.MLI_2021, proprietaire_hors_registre=None))
    assert sans - taxe > 40e9
    cultures = _volet(r.MLI_2021, "cultures")
    assert r.JOURNAL_CORRECTIONS[("mli", 2021)]["hors_registre_cultures"]["lignes"] == 60
    # #96 (Q484 a) : 8,90 Md (9 à 10 Md avant la main-d'œuvre des parcelles).
    assert 8.5e9 < cultures - _volet(dataclasses.replace(r.MLI_2021, proprietaire_hors_registre=None), "cultures") < 9.5e9


def test_mli_2021_option_doublon_s10q49_sensible():
    """B : s10q49 neutralisé (114 lignes, = s10q47 > 0 avec s10q48 = 0) ; le désactiver ramène le taxé à −75,93 Md."""
    assert r.MLI_2021.s10_doublon_matieres_neutralise
    r.JOURNAL_CORRECTIONS.pop(("mli", 2021), None)
    avec, _ = _independants(r.MLI_2021)
    assert r.JOURNAL_CORRECTIONS[("mli", 2021)]["doublon_s10q49"]["lignes"] == 114
    sans, _ = _independants(dataclasses.replace(r.MLI_2021, s10_doublon_matieres_neutralise=False))
    # #96 (Q484 a) : avant -76142758381.35712 (#91 ; avant #91 : -75926264018.0).
    assert math.isclose(sans, -160445327131.51447, rel_tol=1e-3)
    assert 44e9 < avec - sans < 46e9


def test_mli_2021_option_lait_annuel_sensible():
    """C : lait > 2000 l/animal/jour (s17q31a) lu en annuel : 2 lignes journalisées (478/8, 118/5 ; au seuil 50,
    13 lignes à prix journalier plausible étaient touchées à tort) ; désactivé, l'élevage brut remonte de 68,11 à
    ~539 Md."""
    assert r.MLI_2021.elevage_lait_seuil_annuel == 2000.0
    r.JOURNAL_CORRECTIONS.pop(("mli", 2021), None)
    avec = _volet(r.MLI_2021, "elevage")
    assert r.JOURNAL_CORRECTIONS[("mli", 2021)]["lait_annuel"]["lignes"] == 2
    sans = _volet(dataclasses.replace(r.MLI_2021, elevage_lait_seuil_annuel=None), "elevage")
    assert 465e9 < sans - avec < 476e9


def test_mli_2021_option_lait_transforme_sensible():
    """D : s17q40 (lait caillé/beurre) ajouté aux ventes ; désactivé, l'élevage brut perd ~0,19 Md."""
    assert r.MLI_2021.elevage_lait_transforme
    avec = _volet(r.MLI_2021, "elevage")
    sans = _volet(dataclasses.replace(r.MLI_2021, elevage_lait_transforme=False), "elevage")
    assert 0.15e9 < avec - sans < 0.25e9


def test_mli_2021_dons_en_nature_dans_rev_i_autres():
    """25/12/2026 (décision de l'utilisateur) : dons en nature reçus (``modep`` Don d'``ehcvm_conso``) versés dans
    ``rev_i_autres`` par tête, séparés des salaires ; ils sont exclus du fichier produits (``don_exclu``). Total
    ménage 518,26 Md pondérés, 518,26 Md après partage par ``hhsize`` sur les membres du registre (même règle que
    l'autoconsommation ; registre = hhsize partout au Mali). Échoue si l'option est désactivée dans MLI_2021."""
    cfg = r.MLI_2021
    assert cfg.dons_en_nature_dans_revenus
    dossier = verifier(cfg.enquete)
    demo = r.demographie(cfg, dossier)
    r.JOURNAL_CORRECTIONS.pop(("mli", 2021), None)
    dons = r.dons_en_nature(cfg, dossier, demo)
    assert r.JOURNAL_CORRECTIONS[("mli", 2021)]["dons_en_nature"]["lignes"] == 4725  # ménages ayant reçu un don
    assert math.isclose(float((dons * demo["pond_i"]).sum()), 518263986577.47644, rel_tol=1e-9)
    par_menage = r._agreger_conso_par_menage(cfg, dossier, cfg.modep_don)
    poids = table(dossier, cfg.t("ehcvm_welfare"), ["hhid", "hhweight"]).set_index("hhid")["hhweight"]
    assert math.isclose(float((par_menage * poids.reindex(par_menage.index)).sum()), 518263986577.47644, rel_tol=1e-9)
    sans = dataclasses.replace(cfg, dons_en_nature_dans_revenus=False)
    assert r.dons_en_nature(sans, dossier, demo).sum() == dons.sum()  # le calcul ne dépend pas de l'option
