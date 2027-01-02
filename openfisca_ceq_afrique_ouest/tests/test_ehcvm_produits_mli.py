"""Preuve du lot 8b (plan ``docs/notes/plan-ehcvm-taxineq.md``, entrée « Mali 2021, lot 8 ») : fichier
``TaxeIneq_prdt_MLI`` construit depuis l'EHCVM Mali 2021 vers la nomenclature de l'oracle TaxeIneq MLI (ELIM/EMOP
2011, 103 ``prod_id`` : 2-82, 83 loyer imputé, 101-120, 200 autoconsommation ; fichier
``~/Dropbox/Projet_Micro_Sim/resultats/TaxeIneq_prdt_MLI.dta``, lecture seule, NON lu par les tests : valeurs
copiées en dur).

Choix propres au Mali (tirés du do-file ``2a-gen-cons-data.do`` de l'oracle, voir ``MLI_2021_PRODUITS``) :
autoconsommation -> 200 ; loyer imputé -> 83 ; dons reçus EXCLUS ; aliments hors des 20 postes 101-120 sans
équivalent (l'oracle n'a que 20 produits alimentaires).
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import (
    repertoire_collection,
    table,
    verifier,
)

pytestmark = pytest.mark.skipif(
    repertoire_collection(pr.MLI_2021_PRODUITS.enquete) is None, reason="collection EHCVM Mali 2021 introuvable"
)

REFERENCE = {  # figé le 24/12/2026 (lot 8b) ; mis à jour le 02/01/2027 (Q498 a, rattachement #105 actif)
    # Avant Q498 a : lignes 138421, hash 3015179955421268968, depense 12972030646.772758, prod_id 8734606.0.
    "lignes": 154753, "hash": 3466534635348323285,
    "totaux": {"bien_durable": 2332.0, "depense": 15564330559.44834, "prod_id": 10227412.0},
}
COLONNES = ["hh_id", "prod_id", "depense", "bien_durable"]
PROD_ID_CIBLE = set(range(2, 84)) | set(range(101, 121)) | {200}
"""Les 103 ``prod_id`` de l'oracle MLI (vérifié : 6 912 ménages × 103 postes = 711 936 lignes)."""


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_garde_produits_mli_2021():
    prdt = pr.construire_produits(pr.MLI_2021_PRODUITS)
    assert len(prdt) == REFERENCE["lignes"]
    assert list(prdt.columns) == COLONNES
    for colonne, total in REFERENCE["totaux"].items():
        assert math.isclose(float(prdt[colonne].astype("float64").sum()), total, rel_tol=1e-12), colonne
    assert _empreinte(prdt) == REFERENCE["hash"]
    assert prdt["hh_id"].nunique() == 6143  # tous les ménages du périmètre ont au moins un poste


def test_garde_produits_mli_2021_sensible_a_une_mutation():
    originale = pr.correspondance
    mutee = originale(pr.MLI_2021_PRODUITS).copy()
    cible = mutee["prod_id"].notna().idxmax()
    mutee.loc[cible, "prod_id"] = float(mutee.loc[cible, "prod_id"]) + 1
    pr.correspondance = lambda cfg: mutee
    try:
        assert _empreinte(pr.construire_produits(pr.MLI_2021_PRODUITS)) != REFERENCE["hash"]
    finally:
        pr.correspondance = originale


def test_produits_mli_2021_tous_les_prod_id_dans_la_nomenclature_cible():
    prdt = pr.construire_produits(pr.MLI_2021_PRODUITS)
    assert set(prdt["prod_id"].unique()) - PROD_ID_CIBLE == set()
    corr = pr.correspondance(pr.MLI_2021_PRODUITS)
    assert set(corr["prod_id"].dropna().astype(int)) <= PROD_ID_CIBLE
    assert set(corr["methode"]) <= {"exact", "proche", "agrege", "incertain", "sans_equivalent", "rattache"}
    assert corr.loc[corr["methode"] == "sans_equivalent", "prod_id"].isna().all()
    # Postes non marchands : toute l'autoconsommation -> 200, tout le loyer imputé -> 83, aucun don rattaché.
    conso = corr[corr["source"] == "ehcvm_conso"]
    assert (conso.loc[conso["modep"] == "Autoconso", "prod_id"] == 200).all()
    assert (conso.loc[conso["modep"] == "Loyer imputee", "prod_id"] == 83).all()
    assert conso.loc[conso["modep"] == "Don", "prod_id"].isna().all()


def test_produits_mli_2021_couverture_de_la_depense():
    """Couverture = 1 − (valeur pondérée ``sans_equivalent`` / valeur pondérée totale d'``ehcvm_conso``) ≈ 83,5 %
    depuis Q498 a (70,5 % avant : aliments hors des 20 postes et restauration désormais rattachés, #105).
    LIMITES : le dénominateur inclut les exclusions délibérées (dons 6,3 %, valeurs d'usage 5,3 %) ; hors elles,
    les achats sans équivalent pèsent 4,8 % (alimentation de cérémonie, investissement logement, mouture ; 17,9 %
    avant Q498 a) ; la part s12 n'est pas dans ce calcul."""
    dossier = verifier(pr.MLI_2021_PRODUITS.enquete)
    retraits = pr.retraits_produits(pr.MLI_2021_PRODUITS, dossier, pr._perimetre(pr.MLI_2021_PRODUITS, dossier))
    conso = table(dossier, pr.MLI_2021_PRODUITS.t("ehcvm_conso"), ["depan", "hhweight"])
    total = float((conso["depan"] * conso["hhweight"]).sum())
    # 25/12/2026 : dons journalisés sous ``don_exclu`` (motif distinct), comptés ici comme non rattachés.
    sans = retraits[retraits["motif"].isin(["sans_equivalent", "don_exclu"])]
    dons = retraits[retraits["motif"] == "don_exclu"]
    assert set(dons["modep"]) == {"Don"} and not (sans["modep"].eq("Don") & sans["motif"].eq("sans_equivalent")).any()
    couverture = 1 - float(sans["montant_pondere"].sum()) / total
    assert 0.83 < couverture < 0.84, couverture  # 0,70-0,71 avant Q498 a
    achats = float(sans.loc[sans["modep"] == "Achat", "montant_pondere"].sum()) / total
    assert 0.04 < achats < 0.05, achats  # 0,17-0,19 avant Q498 a (reste : cérémonies, logement, mouture)
