"""Reproduction des fichiers TaxIneq (Stata) à partir des fichiers bruts de l'ESPS 2011.

Ces tests demandent les données sous licence de l'ANSD et les fichiers Stata livrés ; ils sont sautés sinon :

- ``OPENFISCA_SENEGAL_ESPS_2011`` : dossier DONNEES de l'ESPS 2011 ;
- ``OPENFISCA_SENEGAL_TAXINEQ`` : dossier contenant TaxeIneq_prdt_SEN.dta et TaxeIneq_inc_harm_SEN.dta (oracle,
  lu seulement ici).

Chaque colonne est comparée selon le statut déclaré dans :mod:`openfisca_ceq_afrique_ouest.data.esps_2011.lignage`.
Résultat au 15/12/2026 (branche lignage-pilote d'openfisca-senegal, repris au portage) : consommation, 281 395 lignes
appariées, 4 colonnes sur 5 strictement égales, la dépense au bruit de la simple précision sur 409 lignes (<= 0,0625
FCFA) ; revenus, 55 016 individus, 34 colonnes sur 36 strictement égales, les deux consommations du ménage au bruit
d'arrondi (<= 0,5 FCFA, relatif <= 1,2e-7).
"""

import os
from pathlib import Path

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.esps_2011.lignage import (
    CONSOMMATION,
    LIGNAGE,
    REVENUS,
)

ENQUETE = os.environ.get("OPENFISCA_SENEGAL_ESPS_2011")
ORACLE = os.environ.get("OPENFISCA_SENEGAL_TAXINEQ")

pytestmark = pytest.mark.skipif(
    not (ENQUETE and ORACLE and Path(ENQUETE).is_dir() and Path(ORACLE).is_dir()),
    reason="données de l'ESPS 2011 ou fichiers TaxIneq absents",
)

@pytest.fixture(scope="module")
def produits():
    from openfisca_ceq_afrique_ouest.data.esps_2011.production import construire

    return construire(Path(ENQUETE))


def test_effectifs(produits):
    consommation, revenus = produits
    assert len(consommation) == 281_395
    assert len(revenus) == 55_016
    assert revenus.hh_id.nunique() == 5_953
    assert not revenus.pers_id.duplicated().any()
    assert not consommation.duplicated(["hh_id", "prod_id"]).any()


def test_consommation(produits):
    """Chaque colonne tient le statut déclaré dans le lignage (strict, ou bruit d'arrondi déclaré)."""
    consommation, _ = produits
    oracle = pd.read_stata(Path(ORACLE) / "TaxeIneq_prdt_SEN.dta")
    assert LIGNAGE.orphans(CONSOMMATION, oracle.columns) == []
    assert LIGNAGE.orphans(CONSOMMATION, consommation.columns) == []
    assert LIGNAGE.compare(CONSOMMATION, oracle, consommation, ["hh_id", "prod_id"]) == {}


def test_revenus(produits):
    _, revenus = produits
    oracle = pd.read_stata(Path(ORACLE) / "TaxeIneq_inc_harm_SEN.dta", convert_categoricals=False)
    assert LIGNAGE.orphans(REVENUS, oracle.columns) == []
    assert LIGNAGE.orphans(REVENUS, revenus.columns) == []
    assert LIGNAGE.compare(REVENUS, oracle, revenus, ["pers_id"]) == {}


def test_les_statuts_ne_sont_pas_trop_genereux(produits):
    """Une colonne déclarée « rounded » doit réellement s'écarter de l'oracle (sinon la déclarer « verified »)."""
    consommation, revenus = produits
    for fichier, produit, cles in ((CONSOMMATION, consommation, ["hh_id", "prod_id"]), (REVENUS, revenus, ["pers_id"])):
        oracle = pd.read_stata(Path(ORACLE) / fichier, convert_categoricals=False).set_index(cles)
        obtenu = produit.set_index(cles).loc[oracle.index]
        for nom, colonne in LIGNAGE.file(fichier).items():
            if colonne.status == "rounded":
                assert (oracle[nom].astype(float) != obtenu[nom].astype(float)).any(), nom
