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


def test_agregat_par_enquete():
    """Q347 a : ``dtot`` pour le Sénégal EHCVM 2018 seulement ; les autres vagues gardent la somme des postes."""
    from openfisca_ceq_afrique_ouest.revenus_depuis_depense import agregat_disponible

    assert agregat_disponible("senegal", 2018) == "dtot"
    for pays, annee in (("senegal", 2021), ("senegal", 2011), ("mali", 2011), ("mali", 2021),
                        ("cote_d_ivoire", 2014), ("cote_d_ivoire", 2018)):
        assert agregat_disponible(pays, annee) == "consumption", (pays, annee)


def test_disponible_egal_dtot():
    """Avec ``agregat="dtot"``, le revenu disponible est l'agrégat de l'enquête, pas la somme des postes."""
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
    if "consumption" not in tbs.variables:
        from openfisca_ceq.entities import Household
        from openfisca_core.model_api import YEAR, Variable

        class consumption(Variable):
            value_type = float
            entity = Household
            definition_period = YEAR

        tbs.add_variable(consumption)
    appliquer_revenus_depuis_depense(tbs, agregat="dtot")
    assert tbs.variables["disposable_income"].name == "disposable_income"
    annee = "2018"
    entrees = {"consumption": 1000.0, "consommation_agregat_enquete": 1200.0, "direct_transfers": 50.0,
               "direct_taxes": 100.0, "contributions_health": 10.0, "other_contributions": 5.0, "pensions": 200.0,
               "contributions_pensions": 20.0, "indirect_taxes": 90.0, "indirect_subsidies": 0.0}
    simulation = SimulationBuilder().build_from_entities(tbs, {
        "persons": {"p": {}},
        "households": {"m": {"personne_de_reference": ["p"], **{k: {annee: v} for k, v in entrees.items()}}},
    })
    calc = {v: float(simulation.calculate(v, annee)[0]) for v in (
        "disposable_income", "net_market_income", "consumable_income")}
    assert calc == {"disposable_income": 1200.0, "net_market_income": 1150.0, "consumable_income": 1110.0}
    with pytest.raises(ValueError):
        appliquer_revenus_depuis_depense(tbs, agregat="autre")


def test_scenario_sen_2018_dtot():
    """Scénario SEN 2018 (données locales) : disponible = ``dtot``, total pondéré 8 427,7 Md FCFA ; la somme des
    postes (``consumption``, 7 152 Md) reste calculée pour les impôts indirects."""
    from openfisca_ceq_afrique_ouest.tests.conftest import _config

    reason = missing_package("senegal")
    if reason:
        pytest.skip(reason)
    parser = _config()
    if not parser.has_option("senegal", "revenus_harmonises_2018"):
        pytest.skip("raw_data.ini sans revenus_harmonises_2018 pour le Sénégal")
    from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

    sc = build_ceq_survey_scenario("senegal", year=2018, survey_year=2018, revenus_depuis_depense=True)
    assert sc.agregat_disponible == "dtot"

    def total_md(variable):
        return float((sc.calculate_variable(variable, period=2018)
                      * sc.calculate_variable("household_weight", period=2018)).sum()) / 1e9

    assert total_md("disposable_income") == pytest.approx(8427.7, abs=1.0)
    assert total_md("consommation_agregat_enquete") == pytest.approx(total_md("disposable_income"), rel=1e-9)
    # Somme des postes : 7 152,2 Md avec le cœur actuel, 7 266,6 Md avec la numérotation corrigée (openfisca-ceq#127).
    assert 7100 < total_md("consumption") < 7300
