"""Adaptateur Mali sur la base harmonisée TaxeIneq 2011 (données locales, ignoré en CI).

Taux 2011 : la nomenclature ``Produits_MLI.xlsx`` classe 4 produits dans des catégories qu'openfisca-mali
(>= 2.4) date, sources à l'appui, après 2011 : ``tva.taux_reduit`` (5 %, loi n° 2011-078, effet
2012-01-01 ; produit 79) et ``droits_douane.biens_specifiques`` (35 %, TEC CEDEAO, 2015-01-01 ; produits
105, 113, 114). L'adaptateur leur applique un repli conventionnel tracé (taux normal, bande à 20 %) :
voir ``Mali.conventional_fallbacks``. Les montants qui en dépendent ne sont pas du droit établi.

Population : la construction désigne une personne de référence dans les 148 ménages qui n'en ont pas
(la ligne du chef manque déjà au fichier brut INSTAT, EMOP 2011, passage 3) et retire 23 personnes au lien
de parenté manquant ; la somme des poids vaut 16 037 438,6 contre 16 042 084 pour les ``pond_i`` du
fichier (-0,03 %). Motif, origine, règle et limites : ``Mali.population_adjustments`` et
``Mali.population_exclusions``, tracés dans ``Scenario.extra``.
"""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("openfisca_policy_app")
pytest.importorskip("openfisca_mali")

from openfisca_policy_app.engine import simulate

from openfisca_ceq_afrique_ouest.app import MALI
from openfisca_ceq_afrique_ouest.data import get_data_file_paths

N_PERSONS_FILE, N_HOUSEHOLDS_FILE, POND_I_FILE = 78_140, 6_938, 16_042_084
N_PERSONS, N_HOUSEHOLDS, WEIGHT_SUM = 78_117, 6_938, 16_037_438.6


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
    (exclusion,) = MALI.population_exclusions
    assert (N_HOUSEHOLDS_FILE - N_HOUSEHOLDS, N_PERSONS_FILE - N_PERSONS) == (
        exclusion.households, exclusion.persons)
    assert 1 - WEIGHT_SUM / POND_I_FILE == pytest.approx(exclusion.weight_share, abs=5e-4)
    assert scenario.extra["population_exclusions"] == [exclusion.to_dict()]
    (adjustment,) = MALI.population_adjustments
    assert scenario.extra["population_adjustments"] == [adjustment.to_dict()]
    _, income_path = get_data_file_paths("mali", 2011)
    data = pd.read_stata(income_path, columns=["hh_id", "cov_i_lien_cm", "pond_i"])
    sans_chef = ~data.cov_i_lien_cm.eq("Chef du menage").groupby(data.hh_id).transform("any")
    assert (data.loc[sans_chef, "hh_id"].nunique(), int(sans_chef.sum())) == (
        adjustment.households, adjustment.persons)
    share = data.loc[sans_chef, "pond_i"].sum() / data.pond_i.sum()
    assert share == pytest.approx(adjustment.weight_share, abs=5e-5)
    households = simulation.populations["household"]
    assert (households.nb_persons(households.entity.PERSONNE_DE_REFERENCE) == 1).all()


def test_simulation_reference():
    result = simulate(MALI)
    assert result.aggregates_baseline["value_added_tax"] > 0
    assert result.aggregates_baseline["droits_douane"] > 0
