"""#105 : option ``fichier_rattachement`` du fichier produits (Mali 2021, active depuis Q498 a du 02/01/2027).

Le fichier ``rattachement_ehcvm2021_mli.csv`` (écrit par ``docs/notes/i105_rattachement.py``) donne un poste de
l'oracle aux aliments achetés hors des 20 postes et à la restauration. Les deux premiers tests ne lisent pas la
collection ; le dernier mesure l'effet sur la dépense (collection EHCVM Mali 2021 requise).
"""

import dataclasses

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection

FICHIER = "rattachement_ehcvm2021_mli.csv"
MOTIFS = ("Aliment hors des 20 produits", "Repas/boisson hors domicile")
ACTIVE = pr.MLI_2021_PRODUITS
BASE = dataclasses.replace(pr.MLI_2021_PRODUITS, fichier_rattachement=None)


def test_rattachement_couvre_exactement_les_deux_motifs():
    base = pr.correspondance(BASE)
    active = pr.correspondance(ACTIVE)
    visees = base["prod_id"].isna() & base["justification"].str.startswith(MOTIFS)
    assert visees.sum() == 114
    assert active.loc[visees, "prod_id"].notna().all()
    # Rien d'autre ne change : dons, valeur d'usage, hors consommation restent sans poste.
    pd.testing.assert_series_equal(active.loc[~visees, "prod_id"], base.loc[~visees, "prod_id"])
    assert ACTIVE.fichier_rattachement == FICHIER
    assert (active.loc[visees, "methode"] == "rattache").all()


def test_rattachement_vers_des_postes_non_durables_de_l_oracle():
    postes = set(pr.correspondance(ACTIVE)["prod_id"].dropna().astype(int))
    rattache = pd.read_csv(pr.DOSSIER_PARAMETRES / FICHIER)
    assert set(rattache["prod_id"]) <= postes
    assert not set(rattache["prod_id"]) & set(pr.MLI_DURABLES)
    assert set(rattache.loc[rattache["codpr"].str.contains("hors m", case=False), "prod_id"]) == {36}


@pytest.mark.skipif(repertoire_collection(pr.MLI_2021_PRODUITS.enquete) is None,
                    reason="collection EHCVM Mali 2021 introuvable")
def test_rattachement_ajoute_1074_md_de_depense():
    dossier = pr.verifier(pr.MLI_2021_PRODUITS.enquete)
    menages = pr._perimetre(pr.MLI_2021_PRODUITS, dossier)
    poids = pr.table(dossier, pr.MLI_2021_PRODUITS.t("ehcvm_welfare"), ["hhid", "hhweight"])
    poids["hh_id"] = poids["hhid"].astype("int64").astype(str)

    def total(config):
        p = pr.produits(config, dossier, menages).merge(poids[["hh_id", "hhweight"]], on="hh_id", validate="m:1")
        return (p["depense"] * p["hhweight"]).sum() / 1e9

    assert total(BASE) == pytest.approx(5709.12, abs=0.01)
    assert total(ACTIVE) == pytest.approx(6783.76, abs=0.01)
