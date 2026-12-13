"""Adaptateur Mali sur la base harmonisée TaxeIneq 2011 (données locales, ignoré en CI).

État au 13/12/2026 : le scénario se construit, mais les impôts indirects ne se calculent pas encore.
La nomenclature ``Produits_MLI.xlsx`` classe 4 produits dans des catégories qu'openfisca-mali (>= 2.4)
date, sources à l'appui, après 2011 : ``tva.taux_reduit`` (5 %, loi n° 2011-078, effet 2012-01-01 ;
produit 79) et ``droits_douane.biens_specifiques`` (35 %, TEC CEDEAO, 2015-01-01 ; produits 105, 113,
114). Le choix du traitement en 2011 (reclassement, nomenclature datée) reste à trancher.

Population : la construction retire 148 ménages sans personne de référence (1 876 personnes) ; la somme
des poids vaut 15 663 141,5 contre 16 042 084 pour les ``pond_i`` du fichier (-2,4 %).
"""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("openfisca_policy_app")
pytest.importorskip("openfisca_mali")

from openfisca_core.errors import ParameterNotFoundError
from openfisca_policy_app.engine import simulate

from openfisca_ceq_afrique_ouest.app import MALI
from openfisca_ceq_afrique_ouest.data import get_data_file_paths

N_PERSONS_FILE, N_HOUSEHOLDS_FILE, POND_I_FILE = 78_140, 6_938, 16_042_084
N_PERSONS, N_HOUSEHOLDS, WEIGHT_SUM = 76_264, 6_790, 15_663_141.5


@pytest.fixture(scope="module")
def scenario():
    return MALI.build_scenario(MALI.default_options(), None)


def test_population(scenario):
    _, income_path = get_data_file_paths("mali", 2011)
    data = pd.read_stata(income_path, columns=["hh_id", "pond_i"])
    assert (len(data), data.hh_id.nunique()) == (N_PERSONS_FILE, N_HOUSEHOLDS_FILE)
    assert float(data.pond_i.sum()) == pytest.approx(POND_I_FILE, abs=0.5)
    simulation = scenario.simulations["baseline"]
    person_weight = np.asarray(simulation.calculate("person_weight", scenario.period), dtype=float)
    household_weight = np.asarray(simulation.calculate("household_weight", scenario.period), dtype=float)
    assert (len(person_weight), len(household_weight)) == (N_PERSONS, N_HOUSEHOLDS)
    assert person_weight.sum() == pytest.approx(WEIGHT_SUM, abs=0.5)


@pytest.mark.xfail(raises=ParameterNotFoundError, strict=True,
                   reason="catégories de la nomenclature absentes de la législation 2011 (voir module)")
def test_simulation_reference():
    result = simulate(MALI)
    assert result.aggregates_baseline["value_added_tax"] > 0
