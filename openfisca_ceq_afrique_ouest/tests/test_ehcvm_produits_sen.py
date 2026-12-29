"""Preuve du lot 7 (plan ``docs/notes/plan-ehcvm-taxineq.md``, entr\u00e9e \u00ab S\u00e9n\u00e9gal 2021, produits \u00bb) : fichier
``TaxeIneq_prdt_SEN`` construit depuis EHCVM S\u00e9n\u00e9gal 2021 vers la nomenclature de l'oracle TaxeIneq (ESPS 2011,
168 ``prod_id``, fichier ``~/Dropbox/Projet_Micro_Sim/resultats/TaxeIneq_prdt_SEN.dta``, lecture seule, NON
accessible depuis les tests -- valeurs figures copi\u00e9es en dur, comme la garde CIV).

Contrairement \u00e0 la CIV (nomenclature ENV 2015, biens durables ``prod_id`` 75-119, plage continue), l'oracle SEN
a une nomenclature NON contigu\u00eb (108, 125, 1001-1056) : voir ``ConfigProduits.durables``/``SEN_DURABLES``
(:mod:`openfisca_ceq_afrique_ouest.data.ehcvm.produits`).
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection, verifier

REFERENCE = {
    # 24/12 : autoconsommation -> postes 201/202/203 (non marchands) et loyer imputé -> 143, comme l'oracle TaxIneq
    # SEN (avant : rattachée aux produits achetés ; 279988 lignes, empreinte 2857537722318732245).
    # 24/12/2026 (décision de l'utilisateur) : dons reçus (modep « Don ») EXCLUS comme au Mali (16 292 lignes,
    # 449,1 Md pondérés, motif sans_equivalent) ; avant : 283163 lignes, empreinte 220409798024454865,
    # depense 32373157798.040184, prod_id 29239333.
    # 29/12/2026 : 8 rattachements corrigés (café en poudre → 83, béquilles/prothèses → 37, gibier et viande de
    # mouton → 76, meubles de salon → 1055, foyers améliorés s12 → 1026, parking et péage → 115) ; dépense
    # inchangée, lignes fusionnées par ménage × poste ; avant : 277829 lignes, empreinte 7150887511040520165,
    # prod_id 28869875.
    # Puis décisions de l'auteur Q324 a (rattachements « à vérifier »), Q325 a (poste le plus précis là où les
    # taux de Produits_SEN.xlsx diffèrent, 10 cas), Q326 a (11 produits sans équivalent versés au poste voisin :
    # dépense +158 974 983,70 non pondérée) ; après les 8 corrections seules : 277527 lignes, empreinte
    # 7565430111019775620, depense 31062940958.129913, prod_id 28848032.
    "lignes": 278975, "hash": 4398124237659236124,
    "totaux": {"bien_durable": 6243.0, "depense": 31221915941.830894, "prod_id": 28788220.0},
}
COLONNES = ["hh_id", "prod_id", "depense", "bien_durable"]

# Nomenclature cible extraite de l'oracle (168 prod_id, ESPS 2011) : prod_id -> durable (0/1), copi\u00e9e en dur
# depuis ~/Dropbox/Projet_Micro_Sim/resultats/TaxeIneq_prdt_SEN.dta (lecture seule, non committ\u00e9e).
PROD_ID_CIBLE = (set(range(1, 6)) | {28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40} |
                 (set(range(46, 108)) - {96}) |
                 {108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 120, 121, 122, 123, 124, 125, 126, 127,
                  129, 130, 131, 133, 134, 136, 137, 140, 141, 143, 201, 202, 203, 1054, 1057} |
                 set(range(1001, 1054)) | {1055, 1056})


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_garde_produits_sen_2021():
    if repertoire_collection(pr.SEN_2021_PRODUITS.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2021 introuvable")
    prdt = pr.construire_produits(pr.SEN_2021_PRODUITS)
    assert len(prdt) == REFERENCE["lignes"]
    assert list(prdt.columns) == COLONNES
    for colonne, total in REFERENCE["totaux"].items():
        assert math.isclose(float(prdt[colonne].astype("float64").sum()), total, rel_tol=1e-12), colonne
    assert _empreinte(prdt) == REFERENCE["hash"]


def test_garde_produits_sen_2021_sensible_a_une_mutation():
    """Contrôle de sensibilité, comme la CIV : une correspondance mutée fait échouer la garde."""
    if repertoire_collection(pr.SEN_2021_PRODUITS.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2021 introuvable")

    originale = pr.correspondance
    mutee = originale(pr.SEN_2021_PRODUITS).copy()
    cible = mutee["prod_id"].notna().idxmax()
    mutee.loc[cible, "prod_id"] = float(mutee.loc[cible, "prod_id"]) + 1

    def correspondance_mutee(cfg):
        return mutee

    pr.correspondance = correspondance_mutee
    try:
        prdt = pr.construire_produits(pr.SEN_2021_PRODUITS)
        assert _empreinte(prdt) != REFERENCE["hash"]
    finally:
        pr.correspondance = originale


def test_produits_sen_2021_tous_les_prod_id_existent_dans_la_nomenclature_cible():
    """Tout ``prod_id`` produit par le builder doit exister dans la nomenclature de l'oracle (168 postes)."""
    if repertoire_collection(pr.SEN_2021_PRODUITS.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2021 introuvable")
    prdt = pr.construire_produits(pr.SEN_2021_PRODUITS)
    produits_ids = set(prdt["prod_id"].unique())
    hors_nomenclature = produits_ids - PROD_ID_CIBLE
    assert hors_nomenclature == set(), (
        f"prod_id produits hors de la nomenclature cible de l'oracle SEN : {sorted(hors_nomenclature)}"
    )


def test_produits_sen_2021_couverture_de_la_depense():
    """Couverture = part de la valeur pondérée de ``ehcvm_conso`` rattachée à un ``prod_id`` (hors VU, exclue par
    construction comme la CIV : les durables viennent de s12). Non pondéré par les poids de sondage pour les 45
    codes s12 (pas de poids dans s12_me, jointure sur ehcvm_welfare utilisée dans le builder lui-même)."""
    if repertoire_collection(pr.SEN_2021_PRODUITS.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2021 introuvable")
    retraits = pr.retraits_produits(pr.SEN_2021_PRODUITS, verifier(pr.SEN_2021_PRODUITS.enquete),
                                    pr._perimetre(pr.SEN_2021_PRODUITS, verifier(pr.SEN_2021_PRODUITS.enquete)))
    from openfisca_ceq_afrique_ouest.data.ehcvm.socle import table
    conso = table(verifier(pr.SEN_2021_PRODUITS.enquete), pr.SEN_2021_PRODUITS.t("ehcvm_conso"),
                 ["hhid", "depan", "hhweight"])
    total_conso_pondere = float((conso["depan"] * conso["hhweight"]).sum())
    sans_equivalent_pondere = float(
        retraits.loc[retraits["motif"].isin(["sans_equivalent", "don_exclu"]), "montant_pondere"].sum())
    couverture = 1 - sans_equivalent_pondere / total_conso_pondere
    # Figé au lot 7 : ~86,5 % de la valeur pondérée de ehcvm_conso rattachée (le solde, VU et quelques codpr
    # sans équivalent, hors fichier produits) ; limite : ne couvre pas la part s12 (pas de poids ménage dans
    # s12_me seul, jointure faite via ehcvm_welfare dans le builder).
    # 24/12 : 94,2 % depuis le rattachement du loyer imputé au poste 143 (86,5 % avant).
    # 24/12/2026 : 90,2 % depuis l'exclusion des dons (449,1 Md pondérés, comptés ici comme non rattachés).
    assert 0.89 < couverture < 0.91, couverture


def test_produits_sen_2021_dons_exclus():
    """24/12/2026 : dons reçus exclus du fichier produits SEN (comme ``MLI_2021_PRODUITS``), retrait journalisé
    sous ``don_exclu`` (motif distinct depuis le 25/12/2026, ``sans_equivalent`` avant) : 16 292 lignes, ~449,1 Md FCFA pondérés. Échoue si les lignes Don de la
    correspondance SEN sont de nouveau rattachées (avant : 238 lignes, 3,3 Md)."""
    if repertoire_collection(pr.SEN_2021_PRODUITS.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2021 introuvable")
    corr = pr.correspondance(pr.SEN_2021_PRODUITS)
    assert corr.loc[(corr["source"] == "ehcvm_conso") & (corr["modep"] == "Don"), "prod_id"].isna().all()
    dossier = verifier(pr.SEN_2021_PRODUITS.enquete)
    retraits = pr.retraits_produits(pr.SEN_2021_PRODUITS, dossier, pr._perimetre(pr.SEN_2021_PRODUITS, dossier))
    dons = retraits[retraits["motif"] == "don_exclu"]
    assert set(dons["modep"]) == {"Don"}
    assert not ((retraits["motif"] == "sans_equivalent") & (retraits["modep"] == "Don")).any()
    assert int(dons["lignes"].sum()) == 16292
    assert 449.0e9 < float(dons["montant_pondere"].sum()) < 449.1e9
