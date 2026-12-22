"""Preuve du lot 3 (plan ``docs/notes/plan-ehcvm-taxineq.md``, entrée « A4 lot 3 ») : le fichier produits
``TaxeIneq_prdt_CIV`` construit par le module GÉNÉRIQUE (:mod:`openfisca_ceq_afrique_ouest.data.ehcvm.produits`)
reproduit EXACTEMENT la garde de non-régression ivoirienne pour 2018 ET 2021
(``openfisca_cote_d_ivoire/tests/data/test_ehcvm_garde.py``, commit 0bcd775, PR #104) : lignes, colonnes, totaux
non pondérés, empreinte ``hash_pandas_object`` exacte. Valeurs copiées EN DUR depuis ce fichier (pas importées :
``openfisca_cote_d_ivoire`` n'est pas une dépendance de ce dépôt).

Un contrôle de sensibilité (mutation de la correspondance) fait échouer le test de garde.
"""

import math

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection

REFERENCE = {
    "2021": {
        "config": pr.CIV_2021_PRODUITS, "lignes": 541993, "hash": 434583759454299613,
        "totaux": {"bien_durable": 4723.0, "depense": 29226515018.940475, "prod_id": 79154196.0},
    },
    "2018": {
        "config": pr.CIV_2018_PRODUITS, "lignes": 519337, "hash": 6817413683941668206,
        "totaux": {"bien_durable": 4853.0, "depense": 25620360579.813515, "prod_id": 77340893.0},
    },
}
COLONNES = ["hh_id", "prod_id", "depense", "bien_durable"]


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


@pytest.mark.parametrize("millesime", ["2021", "2018"])
def test_garde_produits(millesime):
    ref = REFERENCE[millesime]
    config = ref["config"]
    if repertoire_collection(config.enquete) is None:
        pytest.skip(f"collection EHCVM Côte d'Ivoire {millesime} introuvable")
    prdt = pr.construire_produits(config)
    assert len(prdt) == ref["lignes"]
    assert list(prdt.columns) == COLONNES
    for colonne, total in ref["totaux"].items():
        assert math.isclose(float(prdt[colonne].astype("float64").sum()), total, rel_tol=1e-12), colonne
    assert _empreinte(prdt) == ref["hash"]


@pytest.mark.parametrize("millesime", ["2021", "2018"])
def test_garde_produits_sensible_a_une_mutation(millesime):
    """Contrôle de sensibilité : une correspondance mutée (un ``prod_id`` décalé) fait échouer le test de garde."""
    ref = REFERENCE[millesime]
    config = ref["config"]
    if repertoire_collection(config.enquete) is None:
        pytest.skip(f"collection EHCVM Côte d'Ivoire {millesime} introuvable")

    originale = pr.correspondance
    mutee = originale(config).copy()
    cible = mutee["prod_id"].notna().idxmax()
    mutee.loc[cible, "prod_id"] = float(mutee.loc[cible, "prod_id"]) + 1

    def correspondance_mutee(cfg):
        return mutee

    pr.correspondance = correspondance_mutee
    try:
        prdt = pr.construire_produits(config)
        assert _empreinte(prdt) != ref["hash"]
    finally:
        pr.correspondance = originale


def test_produits_2018_et_2021_meme_module_generique():
    """Preuve de réutilisation : une seule fonction ``produits``/``correspondance``/``construire_produits``
    paramétrée par :class:`~.produits.ConfigProduits`, pas un module par millésime."""
    assert pr.CIV_2018_PRODUITS.enquete.millesime == 2018
    assert pr.CIV_2021_PRODUITS.enquete.millesime == 2021
    assert pr.CIV_2018_PRODUITS.s12_possede == "Oui"
    assert pr.CIV_2021_PRODUITS.s12_possede == "oui"
