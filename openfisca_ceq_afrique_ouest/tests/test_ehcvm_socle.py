"""Socle générique EHCVM (A4, lot 1) : désignation des enquêtes, bornes, annualisation, et présence dans les six
collections (CIV, SEN, MLI × 2018, 2021) des tables lues par le builder ivoirien.

Les tests sur données lisent seulement la liste des fichiers et les schémas parquet (pas de chargement) ; ils sont
sautés si la collection est introuvable.
"""

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm.socle import (
    MILLESIMES,
    PAYS,
    EnqueteEhcvm,
    annualiser,
    borner_par_conso,
    marge_attribuee,
    repertoire_collection,
)

# Tables lues par le builder ivoirien (openfisca_cote_d_ivoire.data.ehcvm_2021 / ehcvm_2018), par millésime.
TABLES_BUILDER_CIV = {
    2021: ["ehcvm_conso", "ehcvm_individu", "ehcvm_welfare", "s01_me", "s02_me", "s04b_me", "s05_me", "s10b_me",
           "s11_me", "s12_me", "s13_2_me", "s15_me", "s16b_me", "s16d_me", "s17_me", "s18_2_me", "s18_3_me",
           "s18_4_me", "s18_5_me"],
    2018: ["ehcvm_conso", "ehcvm_individu", "ehcvm_welfare", "s01_me", "s02_me", "s04_me", "s05_me", "s10_2_me",
           "s11_me", "s12_me", "s13a_2_me", "s15_me", "s16b_me", "s16c_me", "s17_me", "s18_1_me", "s18_2_me",
           "s18_3_me", "s18_4_me"],
}
# Absences constatées le 23/12/2026 (pêche) : à traiter par une carte des tables de pêche par pays (lot 2).
ABSENTES = {
    ("sen", 2021): {"s18_4_me", "s18_5_me"},
    ("mli", 2021): {"s18_2_me", "s18_3_me", "s18_4_me", "s18_5_me"},
}

ENQUETES = [EnqueteEhcvm(p, m) for p in PAYS for m in MILLESIMES]


def test_designation_enquete():
    e = EnqueteEhcvm("civ", 2021)
    assert e.collection == "ehcvm_cote_d_ivoire"
    assert e.nom_enquete == "ehcvm_cote_d_ivoire_2021"
    assert e.variable_environnement == "OPENFISCA_COTE_D_IVOIRE_EHCVM_2021"  # celle du builder ivoirien
    assert e.nom_table("s15_me") == "s15_me_civ2021"
    assert EnqueteEhcvm("mli", 2018).nom_table("ehcvm_welfare") == "ehcvm_welfare_mli2018"
    with pytest.raises(ValueError):
        EnqueteEhcvm("ben", 2021)
    with pytest.raises(ValueError):
        EnqueteEhcvm("sen", 2019)


def test_annualiser():
    montant = pd.Series([10.0, 10.0, 10.0, np.nan, 10.0])
    unite = pd.Series(["semaine", "mois", "an", "mois", "inconnue"])
    assert annualiser(montant, unite).tolist() == [520.0, 120.0, 10.0, 0.0, 0.0]


def test_borner_par_conso():
    journal = {}
    borne = borner_par_conso([5.0, 50.0, -50.0, 1e9], [10.0, 1.0, 1.0, np.nan], "essai", journal=journal)
    assert borne.tolist() == [5.0, 10.0, -2.0, 1e9]
    assert journal["essai"] == {"plafonnees": 1, "planchees": 1, "retire": 40.0 - 48.0}
    sans_plancher = borner_par_conso([-50.0], [1.0], "essai", plancher=False, journal=journal)
    assert sans_plancher.tolist() == [-50.0] and journal["essai"]["planchees"] == 0


def test_marge_attribuee():
    """Ménage 1 : ventes 60 (individu 1) + 40 (individu 2), charges 50 -> marge 50 au prorata 30 / 20.
    Ménage 2 : charges 30 sans vente, 3 membres -> −10 par tête."""
    ids = ["hh"]
    demo = pd.DataFrame({"hh": [1, 1, 2, 2, 2], "numind": [1, 2, 1, 2, 3]})
    ventes = pd.Series([60.0, 40.0], index=pd.Index([1, 1], name="hh"))
    charges = pd.Series([50.0, 30.0], index=pd.Index([1, 2], name="hh"))
    montants, avec, sans = marge_attribuee(ids, [(ventes, [1, 2])], charges, demo)
    assert montants.tolist() == [30.0, 20.0, -10.0, -10.0, -10.0]
    assert (avec, sans) == (1, 1)


def test_marge_attribuee_residu():
    """25/12/2026 (Q6) : ménage 1, ventes 60 (individu 1) + 40 (propriétaire inconnu), charges 50 -> marge 50,
    individu 1 reçoit 30, résidu 20 ; ménage 2, ventes nettes −10 (individu 1), charges 5 -> marge −15, part
    nulle, résidu −15. ``perdu`` : résidus non versés ; ``tete`` : répartis par tête, somme = marges."""
    ids = ["hh"]
    demo = pd.DataFrame({"hh": [1, 1, 2, 2, 2], "numind": [1, 2, 1, 2, 3]})
    ventes = pd.Series([60.0, 40.0, -10.0], index=pd.Index([1, 1, 2], name="hh"))
    charges = pd.Series([50.0, 5.0], index=pd.Index([1, 2], name="hh"))
    journal = {}
    perdu, _, _ = marge_attribuee(ids, [(ventes, [1, None, 1])], charges, demo, journal=journal)
    assert perdu.tolist() == [30.0, 0.0, 0.0, 0.0, 0.0]
    assert journal["menages"] == 2 and journal["residu"] == 5.0
    tete, _, _ = marge_attribuee(ids, [(ventes, [1, None, 1])], charges, demo, residu="tete")
    assert tete.tolist() == [40.0, 10.0, -5.0, -5.0, -5.0]
    assert tete.sum() == 50.0 - 15.0
    with pytest.raises(ValueError):
        marge_attribuee(ids, [(ventes, [1, None, 1])], charges, demo, residu="chef")


@pytest.mark.parametrize("enquete", ENQUETES, ids=lambda e: f"{e.pays}{e.millesime}")
def test_tables_du_builder_dans_les_collections(enquete):
    dossier = repertoire_collection(enquete)
    if dossier is None:
        pytest.skip(f"{enquete.nom_enquete} introuvable")
    absentes = {r for r in TABLES_BUILDER_CIV[enquete.millesime]
                if not (dossier / f"{enquete.nom_table(r)}.parquet").is_file()}
    assert absentes == ABSENTES.get((enquete.pays, enquete.millesime), set())
    colonnes = set(pq.read_schema(dossier / f"{enquete.nom_table('ehcvm_welfare')}.parquet").names)
    assert {"hhid", "hhsize", "dtot"} <= colonnes
