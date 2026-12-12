"""Adaptateur Sénégal sur la base harmonisée TaxeIneq 2011 (données locales, ignoré en CI).

Critères de la PR 6 du plan de l'app multi-pays : référence et réforme de TVA, Gini dans [0, 1], poids
égaux à la population de référence à 0,1 %. La population de référence est la somme des ``pond_i`` de
``TaxeIneq_inc_harm_SEN.dta`` (13 631 967, décision du 13/12/2026) : le critère compare les poids à
eux-mêmes et garde la construction (aucune personne perdue ni dupliquée) ; ce n'est pas un contrôle
externe (projection ANSD 2011 : 12 855 153).
"""

import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("openfisca_policy_app")

from openfisca_policy_app.engine import simulate

from openfisca_ceq_afrique_ouest.app import COUNTRY, VAT_RATE
from openfisca_ceq_afrique_ouest.data import get_data_file_paths

POPULATION_2011 = 13_631_967
N_PERSONS, N_HOUSEHOLDS = 55_016, 5_953
INDIRECT = {"value_added_tax", "droits_douane", "indirect_taxes"}


@pytest.fixture(scope="module")
def reference():
    return simulate(COUNTRY)


@pytest.fixture(scope="module")
def reform():
    return simulate(COUNTRY, changes={VAT_RATE: 0.20})


@pytest.fixture(scope="module")
def scenario():
    return COUNTRY.build_scenario(COUNTRY.default_options(), None)


def test_population(reform, scenario):
    _, income_path = get_data_file_paths("senegal", 2011)
    pond_i = pd.read_stata(income_path, columns=["pond_i"]).pond_i
    assert len(pond_i) == N_PERSONS
    assert float(pond_i.sum()) == pytest.approx(POPULATION_2011, abs=0.5)
    assert reform.n_households == N_HOUSEHOLDS
    simulation = scenario.simulations["baseline"]
    person_weight = np.asarray(simulation.calculate("person_weight", scenario.period), dtype=float)
    assert len(person_weight) == N_PERSONS
    assert person_weight.sum() == pytest.approx(POPULATION_2011, rel=1e-3)


def test_gini(reference, reform):
    for result in (reference, reform):
        for stats in (result.stats_baseline, result.stats_reform):
            gini = stats["summary"]["gini"]
            assert gini.notna().all()
            assert ((gini >= 0) & (gini <= 1)).all(), gini.to_dict()


def test_reference_sans_reforme(reference):
    assert reference.unchanged
    assert reference.aggregates_reform == reference.aggregates_baseline
    assert reference.aggregates_baseline["value_added_tax"] > 0


def test_reforme_tva(reference, reform):
    b, r = reform.aggregates_baseline, reform.aggregates_reform
    assert {k: b[k] for k in reference.aggregates_baseline} == pytest.approx(reference.aggregates_baseline,
                                                                             rel=1e-12)
    # Prix TTC fixes : la TVA du taux normal passe de 18/118 à 20/120 de la dépense, soit +9,3 % ; les
    # postes au taux réduit ou exonérés ne bougent pas.
    hausse = r["value_added_tax"] / b["value_added_tax"] - 1
    assert 0 < hausse < (0.20 / 1.20) / (0.18 / 1.18) - 1
    for variable in ("personal_income_tax", "contributions_pensions", "direct_transfers", "consumption",
                     "disposable_income"):
        assert r[variable] == b[variable], variable
    assert r["consumable_income"] < b["consumable_income"]
    gini_b = reform.stats_baseline["summary"].loc["disposable_income", "gini"]
    gini_r = reform.stats_reform["summary"].loc["disposable_income", "gini"]
    assert gini_r == gini_b


def test_agregats_egaux_au_scenario_natif(scenario):
    """Le calcul générique (``Country.aggregate``) rend les agrégats du scénario natif d'openfisca-survey-manager."""
    native = scenario.native
    for aggregate in COUNTRY.aggregates:
        expected = native.compute_aggregate(aggregate.variable, period=2011, simulation="baseline")
        assert COUNTRY.aggregate(scenario, aggregate.variable, "baseline") == pytest.approx(expected, rel=1e-6)


def test_export_json(reform):
    exported = reform.to_dict()
    assert exported["country"] == "sn" and exported["n_households"] == N_HOUSEHOLDS
    assert set(exported["aggregates"]["reform"]) >= {a.variable for a in COUNTRY.aggregates}
    assert all(not math.isnan(row["gini"]) for row in exported["statistics"]["reform"]["summary"])
    assert np.isfinite(list(exported["aggregates"]["reform"].values())).all()
