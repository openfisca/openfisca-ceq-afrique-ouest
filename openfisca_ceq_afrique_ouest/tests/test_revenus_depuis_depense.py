"""Revenus construits à partir de la dépense : ménage synthétique, législation du Sénégal (sans microdonnées)."""

import pytest

from openfisca_ceq_afrique_ouest.tests.conftest import missing_package


def test_chaine_depuis_la_depense():
    reason = missing_package("senegal")
    if reason:
        pytest.skip(reason)
    from openfisca_core.simulation_builder import SimulationBuilder

    from openfisca_ceq_afrique_ouest.ceq_framework import ceq
    from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class
    from openfisca_ceq_afrique_ouest.revenus_depuis_depense import (
        appliquer_revenus_depuis_depense,
    )

    CountryTaxBenefitSystem = country_tax_benefit_system_class("senegal")
    CountryTaxBenefitSystem.legislation_country = "senegal"
    tbs = ceq(CountryTaxBenefitSystem())
    if "consumption" not in tbs.variables:  # posee par add_coicop_item_to_tax_benefit_system (nomenclature, hors CI)
        from openfisca_ceq.entities import Household
        from openfisca_core.model_api import YEAR, Variable

        class consumption(Variable):
            value_type = float
            entity = Household
            definition_period = YEAR

        tbs.add_variable(consumption)
    assert appliquer_revenus_depuis_depense(tbs) == (
        "disposable_income", "net_market_income", "market_income_plus_pensions", "market_income")
    annee = "2021"
    entrees = {"consumption": 1000.0, "direct_transfers": 50.0, "direct_taxes": 100.0, "contributions_health": 10.0,
               "other_contributions": 5.0, "pensions": 200.0, "contributions_pensions": 20.0,
               "indirect_taxes": 90.0, "indirect_subsidies": 0.0}
    simulation = SimulationBuilder().build_from_entities(tbs, {
        "persons": {"p": {}},
        "households": {"m": {"personne_de_reference": ["p"], **{k: {annee: v} for k, v in entrees.items()}}},
    })
    calc = {v: float(simulation.calculate(v, annee)[0]) for v in (
        "disposable_income", "net_market_income", "market_income_plus_pensions", "market_income", "consumable_income")}
    assert calc == {"disposable_income": 1000.0, "net_market_income": 950.0, "market_income_plus_pensions": 1065.0,
                    "market_income": 885.0, "consumable_income": 910.0}
