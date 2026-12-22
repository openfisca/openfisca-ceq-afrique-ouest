"""A4 lot 5 : Sénégal 2021, volet revenus (``TaxeIneq_inc_harm_SEN``), config :data:`revenus_2021.SEN_2021`.

Pas d'oracle SEN (contrairement à la Côte d'Ivoire). Preuve en quatre temps (lecture de la collection
``ehcvm_senegal`` 2021, parquets lus par colonnes) :

1. test démographique PRÉALABLE (ménages/individus = collection, clés uniques, ``pond_i`` = ``hhweight``) ;
2. ``cov_m_conso`` (= ``dtot``) pondéré = total pondéré du fichier ``ehcvm_welfare`` ;
3. tableau des totaux pondérés par colonne + NaN, journalisé (:data:`revenus_2021.JOURNAL_ABSENCES`,
   :data:`revenus_2021.JOURNAL_S15`, journal des plafonds passé en argument) ;
4. garde de non-régression (lignes, empreinte, totaux) : valeurs figées le 23/12/2026, mutation-testées
   indirectement par le test CIV existant (même code, pas de copie).

Tous les tests sont SAUTÉS si la collection ``ehcvm_senegal_2021`` est introuvable.
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import COLONNES_INC, repertoire_collection, table

pytestmark = pytest.mark.skipif(
    repertoire_collection(r.SEN_2021.enquete) is None, reason="collection EHCVM Sénégal 2021 introuvable"
)

# Garde SEN 2021 : valeurs figées le 23/12/2026 (A4 lot 5), vérifiées une fois contre la collection. Un écart ici
# est soit un écart de portage du code, soit une évolution de la collection locale : JAMAIS ajusté sans regarder.
GARDE_SEN_2021 = {
    "inc_lignes": 63530,
    "inc_hash": 3657895350480010592,
    "inc_nan": {
        "cov_i_cadre": 41376, "cov_i_categorie_CGU": 63530, "cov_i_chomage": 7795,
        "cov_i_classe_frequente": 47255, "cov_i_inactif": 7795, "cov_i_no_mere": 28239,
        "cov_i_no_pere": 39429, "cov_i_secteur_activite": 63530, "cov_i_secteur_calage": 63530,
        "cov_i_secteur_formel_informel": 41479, "cov_i_secteur_publique_prive": 41479,
        "cov_i_statut_matrimonial": 16, "cov_i_type_ecole": 49005,
        "rev_i_transferts_publics": 63530,  # AUCUN barème sourcé pour le Sénégal (A4 lot 5) : colonne entière NaN.
    },
    "inc_totaux": {
        "cov_i_age": 436588524.042619, "cov_i_cadre": 47298440.30589907, "cov_i_categorie_CGU": 0.0,
        "cov_i_chomage": 187124.98175732399, "cov_i_classe_frequente": 12374786.200762797,
        "cov_i_conso": 10082667993023.863, "cov_i_inactif": 10777230.245752,
        "cov_i_lien_cm": 79246018.1398232, "cov_i_no_mere": 59039015.182494156,
        "cov_i_no_pere": 22354456.537116878, "cov_i_secteur_activite": 0.0, "cov_i_secteur_calage": 0.0,
        "cov_i_secteur_formel_informel": 344406.0655906247, "cov_i_secteur_publique_prive": 237852.77131624048,
        "cov_i_sexe": 27430564.394342154, "cov_i_statut_matrimonial": 29423254.566783115,
        "cov_i_type_ecole": 3074096.204008545,
        "cov_m_conso": 95486815924763.94, "cov_m_conso_incl_equipement": 95486815924763.94,
        "cov_m_proprietaire": 15323259.811063953, "cov_m_region": 100440624.89151356,
        "cov_m_taille": 204772426.61330712, "cov_m_urbain_rural": 27165737.3985101,
        "pond_i": 8560951207.699165,
        # ANOMALIE SIGNALÉE, NON CORRIGÉE : total négatif massif (voir test_sen_2021_agricoles_anomalie_signalee) —
        # élevage (s17) charges sans plafond pour quelques ménages à poids élevé, comme en CIV (aucun bornage
        # n'est appliqué aux volets agricoles dans le générique, hérité du builder ivoirien).
        "rev_i_agricoles": -81480424870.62161,
        "rev_i_autoconsommation": 224576927413.84314, "rev_i_autres": 61411835712.15364,
        "rev_i_autres_revenus_capital": 6274043072.405502, "rev_i_autres_transferts": 987011946226.2512,
        "rev_i_independants_Ntaxe": 1618063883434.1003, "rev_i_independants_taxe": 698870598384.3735,
        "rev_i_locatifs": 147477418781.551, "rev_i_loyers_imputes": 870854495070.0435,
        "rev_i_pensions": 191841895103.08612, "rev_i_salaires_formels": 881234531412.0923,
        "rev_i_salaires_informels": 1208011018987.7698, "rev_i_transferts_publics": 0.0,
    },
}


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_sen_2021_demographique_prealable():
    """Porte d'entrée : effectifs et clés de ``demographie`` = collection, ``pond_i`` = ``hhweight``."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)

    ind = table(dossier, r.SEN_2021.t("ehcvm_individu"), ["hhid", "grappe", "menage", "vague", "numind", "hhweight"])
    wel = table(dossier, r.SEN_2021.t("ehcvm_welfare"), ["hhid", "hhweight"])

    assert len(demo) == len(ind), "effectif individus : demographie() doit couvrir toute la collection"
    assert demo["hh_id"].astype("int64").nunique() == wel["hhid"].nunique() == len(wel)
    # clé unique (hh_id, pers_id)
    assert demo[["hh_id", "pers_id"]].drop_duplicates().shape[0] == len(demo)
    # pond_i == hhweight ménage (ehcvm_welfare), vérifié ligne à ligne
    chk = ind.merge(wel.rename(columns={"hhweight": "hhweight_welfare"}), on="hhid", how="left")
    assert (chk["hhweight"].astype("float64") - chk["hhweight_welfare"].astype("float64")).abs().max() == 0.0
    # Pas de population totale publiée trouvée dans les métadonnées de la collection (config.ini / JSON) pour
    # comparaison : la somme des poids (pond_i, 1 ligne/individu) est seulement rapportée, pas comparée à une
    # référence externe.
    assert float(demo["pond_i"].astype("float64").sum()) > 0


def test_sen_2021_dtot_egal_welfare():
    """``cov_m_conso`` (= ``dtot``) pondéré, dédoublonné par ménage, égal au total pondéré d'``ehcvm_welfare``."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    cov_m_conso, _ = r.consommation(r.SEN_2021, dossier, demo)
    m = pd.DataFrame({"hh_id": demo["hh_id"], "cov_m_conso": cov_m_conso.to_numpy(), "pond_i": demo["pond_i"]})
    m = m.drop_duplicates(subset=["hh_id"])
    total_inc = float((m["cov_m_conso"] * m["pond_i"]).sum())

    wel = table(dossier, r.SEN_2021.t("ehcvm_welfare"), ["dtot", "hhweight"])
    total_welfare = float((wel["dtot"].astype("float64") * wel["hhweight"].astype("float64")).sum())
    assert math.isclose(total_inc, total_welfare, rel_tol=1e-12)


def test_sen_2021_peche_omise_journalisee():
    """``s18_4_me``/``s18_5_me`` absentes de la collection SEN : volet pêche omis à 0, journalisé (choix
    provisoire, question ouverte aux coauteurs — voir le constat sur s18_2_me/s18_3_me dans revenus_2021.py)."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    r.JOURNAL_ABSENCES.pop(("sen", 2021), None)
    montants, n_avec, n_sans = r.peche(r.SEN_2021, dossier, demo)
    assert (montants == 0.0).all()
    assert n_avec == 0 and n_sans == 0
    assert "peche" in r.JOURNAL_ABSENCES[("sen", 2021)]


def test_sen_2021_s15_beneficiaires_sans_bareme():
    """Aucun barème sourcé pour le Sénégal : bénéficiaires déclarés par programme (:data:`r.JOURNAL_S15`), AUCUN
    montant imputé (``rev_i_transferts_publics`` entièrement NaN)."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    r.JOURNAL_S15.pop(("sen", 2021), None)
    montants, lignes = r.transferts_publics(r.SEN_2021, dossier, demo)
    assert pd.isna(montants).all()
    agg = r.JOURNAL_S15[("sen", 2021)]
    # 16 des 17 programmes ont au moins un bénéficiaire déclaré (le 17e, VIH, code 10, n'en a aucun : absent de
    # l'agrégat, pas une erreur).
    assert set(agg["code"]) == set(r.SEN_2021.s15_libelles) - {10}
    assert (agg["menages"] > 0).all()
    assert (agg["menages_pond"] > 0).all()


def test_sen_2021_garde_totaux_et_empreinte():
    """Garde de non-régression SEN 2021 (lignes, 39 totaux pondérés à 1e-9, NaN, empreinte exacte)."""
    ref = GARDE_SEN_2021
    journal = {}
    inc = r.construire(r.SEN_2021, journal=journal)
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
    assert set(journal) == {"independants_2021", "transferts_prives_2021"}


def test_sen_2021_agricoles_anomalie_signalee():
    """ANOMALIE SIGNALÉE, NON CORRIGÉE : ``rev_i_agricoles`` total pondéré négatif (−81,5 Md FCFA), porté par
    l'élevage (s17, −154,5 Md), compensé partiellement par les cultures (s16, +73,0 Md) ; la pêche est à 0 (volet
    omis). Cause localisée (quelques ménages à charges d'élevage élevées et poids de sondage élevé, ex. grappe 84
    ménage 9 : 47,19 M FCFA de charges déclarées, poids 641,6 -> 30,3 Md pondérés à eux seuls) MAIS NON TESTÉE par
    changement unique de code : aucun plafond n'est appliqué aux volets agricoles dans le générique (hérité du
    builder CIV, qui n'observe pas ce problème avec ses propres données). Pas de correction ad hoc ici : signalé
    pour les coauteurs (faut-il étendre le plafond [−2, 10] × dtot, actuellement réservé aux indépendants et
    transferts privés, aux volets agricoles ?)."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    m_cultures, _, _ = r.cultures(r.SEN_2021, dossier, demo)
    m_elevage, _, _ = r.elevage(r.SEN_2021, dossier, demo)
    poids = demo["pond_i"].astype("float64")
    total_cultures = float((m_cultures * poids).sum())
    total_elevage = float((m_elevage * poids).sum())
    assert total_cultures > 0
    assert total_elevage < 0  # ANOMALIE CONFIRMÉE : figé pour suivre toute évolution, pas pour la valider
    assert math.isclose(total_cultures + total_elevage, GARDE_SEN_2021["inc_totaux"]["rev_i_agricoles"],
                        rel_tol=1e-9)
