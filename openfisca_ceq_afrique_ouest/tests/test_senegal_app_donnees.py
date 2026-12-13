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

from openfisca_ceq_afrique_ouest.app import COUNTRY
from openfisca_ceq_afrique_ouest.data import get_data_file_paths

POPULATION_2011 = 13_631_967
N_PERSONS, N_HOUSEHOLDS = 55_016, 5_953
INDIRECT = {"value_added_tax", "droits_douane", "indirect_taxes"}


@pytest.fixture(scope="module")
def reference():
    return simulate(COUNTRY)


@pytest.fixture(scope="module")
def reform():
    return simulate(COUNTRY, changes={COUNTRY.vat_rate: 0.20})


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


@pytest.fixture(scope="module")
def scenario_taxeineq():
    from openfisca_policy_app.engine import Options

    return COUNTRY.build_scenario(Options(variant="taxeineq", year=2011), None)


def test_rails_legal_et_taxeineq(scenario, scenario_taxeineq):
    """Le rail TaxeIneq rend exactement le calcul d'openfisca-ceq (nomenclature telle quelle, plafond
    maladie de la branche ceq) ; sur la TVA, le rail légal ne change que le poste « Repas hors domicile »,
    de 10/110 à 18/118 de la dépense TTC (il change aussi les cotisations maladie, voir
    test_rail_legal_plafond_maladie)."""
    from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
        add_coicop_item_to_tax_benefit_system,
    )

    from openfisca_ceq_afrique_ouest.app import apply_parameter_conventions
    from openfisca_ceq_afrique_ouest.survey_scenario import (
        CEQSurveyScenario,
        build_ceq_data,
    )

    system = COUNTRY.legislation_system()
    apply_parameter_conventions(system, COUNTRY.replication_conventions)
    add_coicop_item_to_tax_benefit_system(system, "senegal")
    native = CEQSurveyScenario(tax_benefit_system=system, year=2011, data=build_ceq_data("senegal", 2011))
    natif, taxeineq = native.simulations["baseline"], scenario_taxeineq.simulations["baseline"]
    legal = scenario.simulations["baseline"]
    assert scenario.extra["variant"] == "reference" and len(scenario.extra["classification_overrides"]) == 1
    assert scenario_taxeineq.extra["classification_overrides"] == []

    def get(simulation, variable):
        return np.asarray(simulation.calculate(variable, 2011), dtype=float)

    for variable in ("value_added_tax", "droits_douane", "indirect_taxes", "consumable_income",
                     "final_income", "tva_taux_reduit", "tva_taux_normal"):
        np.testing.assert_array_equal(get(taxeineq, variable), get(natif, variable), err_msg=variable)
    poste = get(legal, "poste_11_1_1_1_1")
    np.testing.assert_array_equal(poste, get(taxeineq, "poste_11_1_1_1_1"))
    # Plus aucun produit au taux réduit : le générateur ne crée pas la variable du rail légal.
    assert "tva_taux_reduit" not in legal.tax_benefit_system.variables
    np.testing.assert_allclose(get(legal, "value_added_tax") - get(taxeineq, "value_added_tax"),
                               poste * (0.18 / 1.18 - 0.10 / 1.10), rtol=1e-6, atol=1.0)  # float32 : écarts < 1 FCFA
    np.testing.assert_array_equal(get(legal, "droits_douane"), get(taxeineq, "droits_douane"))
    weight = get(legal, "household_weight")
    hausse = float(((get(legal, "value_added_tax") - get(taxeineq, "value_added_tax")) * weight).sum())
    assert 0 < hausse < 0.02 * float((get(taxeineq, "value_added_tax") * weight).sum())


def test_rail_legal_plafond_maladie(scenario, scenario_taxeineq):
    """Rail légal (openfisca-senegal >= 0.17) : plafond maladie de 60 000 en 2011 ; seuls les salariés au-dessus
    de 60 000 FCFA par mois voient leur cotisation maladie baisser, à salaire net d'enquête fixe."""
    legal, taxeineq = scenario.simulations["baseline"], scenario_taxeineq.simulations["baseline"]

    def get(simulation, variable):
        return np.asarray(simulation.calculate(variable, 2011), dtype=float)

    brut = get(taxeineq, "salaire_brut")
    sante_legal, sante_taxeineq = get(legal, "sante_salarie"), get(taxeineq, "sante_salarie")
    assert (sante_legal <= sante_taxeineq + 1e-3).all()
    changed = sante_legal < sante_taxeineq - 1
    assert changed.any() and (brut[changed] > 12 * 60000).all()
    np.testing.assert_allclose(sante_legal[brut <= 12 * 60000], sante_taxeineq[brut <= 12 * 60000], atol=1e-3)
    assert scenario_taxeineq.extra["parameter_conventions"][0]["value"] == 250000
    assert scenario.extra["parameter_conventions"] == []


def test_rail_legal_cgu_tranche_unique(scenario, scenario_taxeineq):
    """Rail légal (openfisca-senegal >= 0.18) : CGU forfaitaire de la seule tranche atteinte ; rail TaxeIneq :
    montants cumulés (convention, branche ceq). La CGU légale ne dépasse jamais la cumulée ; 310 personnes
    au-delà de la 1re tranche (mesure du 14/12/2026). Sous 0.17 (barème sans type), les rails coïncident."""
    import importlib.metadata

    legal, taxeineq = scenario.simulations["baseline"], scenario_taxeineq.simulations["baseline"]

    def get(simulation, variable):
        return np.asarray(simulation.calculate(variable, 2011), dtype=float)

    cgu_legal, cgu_taxeineq = get(legal, "contribution_globale_unique"), get(taxeineq, "contribution_globale_unique")
    version = tuple(int(x) for x in importlib.metadata.version("openfisca-senegal").split(".")[:2])
    if version < (0, 18):
        np.testing.assert_array_equal(cgu_legal, cgu_taxeineq)
        return
    assert (cgu_legal <= cgu_taxeineq).all()
    assert int((cgu_legal < cgu_taxeineq).sum()) == 310
    conventions = [c["status"] for c in scenario_taxeineq.extra["parameter_conventions"][1:]]
    assert conventions == ["convention de réplication"] * 3
