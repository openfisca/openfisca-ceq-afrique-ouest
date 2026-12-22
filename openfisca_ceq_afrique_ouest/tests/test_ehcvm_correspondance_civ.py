"""Gardes sans données sur les correspondances EHCVM -> nomenclature ENV 2015 de la Côte d'Ivoire (2018 et 2021).

Portées de la branche ``data-enquete-2015`` d'openfisca-cote-d-ivoire (``tests/data/test_ehcvm_2021.py`` :
``test_correspondance_prod_id_et_blocs_alimentaires`` ; ``tests/data/test_ehcvm_2018.py`` :
``test_correspondance_prod_id_et_blocs_alimentaires_2018``). Les gardes par empreinte du fichier produits
(:mod:`.test_ehcvm_produits`) figent la sortie mais ne disent pas POURQUOI un rattachement est faux ; celles-ci
vérifient le paramètre lui-même (tout ``prod_id`` existe dans la nomenclature, bon bloc achat/don/autoconsommation,
même numéro ``M`` pour un aliment dans les trois blocs, rattachements sensibles trouvés à la relecture), et tournent
en CI (aucune donnée d'enquête lue).
"""

from importlib.resources import files

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr

PRODUITS_ENV = pd.read_csv(files("openfisca_ceq_afrique_ouest.data.env_2015") / "parametres" / "produits_env_2015.csv")
BLOCS = {"Achat": "exp_food_M", "Don": "exp_food_gift_M", "Autoconso": "exp_autoconso_M"}


def _blocs_alimentaires(corr):
    variable = PRODUITS_ENV.set_index("prod_id")["variable"]
    avec = corr.dropna(subset=["prod_id"])
    assert avec["prod_id"].isin(variable.index).all()
    var = avec["prod_id"].astype(int).map(variable)
    aliment = var.str.match(r"exp_(food|food_gift|autoconso)_M\d+$")
    for modep, prefixe in BLOCS.items():
        sel = aliment & (avec["modep"] == modep)
        assert var[sel].str.startswith(prefixe).all(), modep
    numero = var[aliment].str.extract(r"M(\d+)$")[0]
    par_codpr = numero.groupby(avec.loc[aliment, "codpr"]).nunique()
    assert (par_codpr == 1).all(), par_codpr[par_codpr > 1]
    return avec, var


def test_correspondance_prod_id_et_blocs_alimentaires_2021():
    """prod_id existants ; un aliment garde le même numéro M dans les trois blocs (achat, don, autoconsommation) ;
    une justification qui cite « M<i> » pointe bien vers une variable en M<i> (garde contre la confusion entre
    numéro M et prod_id, trouvée à la relecture : repas hors ménage rattachés à 119 « Pilon et mortier »)."""
    avec, var = _blocs_alimentaires(pr.correspondance(pr.CIV_2021_PRODUITS))
    cite = avec["justification"].str.extract(r"\bM(\d+)\b")[0]
    sel = cite.notna() & avec["source"].eq("ehcvm_conso")
    assert sel.any()
    assert (var[sel].str.extract(r"M(\d+)$")[0] == cite[sel]).all()


@pytest.mark.parametrize(
    ("codpr", "modep", "label_env"),
    [
        ("Repas hors menage", "Achat", "Plats exterieurs"),
        ("Riz importé 1", "Achat", "Riz importe denicachia"),
        ("Riz importé 2", "Achat", "Riz importe de luxe"),
        ("Carburant pour motocyclette", "Achat", "Carburant"),
        ("Whisky et autres liqueurs", "Achat", "Autres boisson alcoolisee"),
        ("Bières industrielles", "Achat", "Biere"),
    ],
)
def test_correspondance_2018_rattachements_sensibles(codpr, modep, label_env):
    """Rattachements 2018 relus (erreurs trouvées en 2021 : numéro M pris pour un prod_id, whisky -> Fauteuil)."""
    avec = pr.correspondance(pr.CIV_2018_PRODUITS).dropna(subset=["prod_id"])
    assert avec.set_index(["codpr", "modep"])["label_env"].loc[(codpr, modep)] == label_env


def test_correspondance_prod_id_et_blocs_alimentaires_2018():
    _blocs_alimentaires(pr.correspondance(pr.CIV_2018_PRODUITS))
