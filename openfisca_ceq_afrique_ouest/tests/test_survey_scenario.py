import logging

import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data import year_by_country
from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario
from openfisca_ceq_afrique_ouest.tests.conftest import missing_data, missing_package

log = logging.getLogger(__name__)


@pytest.mark.parametrize("country, year", list(year_by_country.items()))
def test(country, year):
    survey_scenario = build_ceq_survey_scenario(legislation_country=country, year=year)
    assert survey_scenario is not None
    assert not survey_scenario.tax_benefit_system.variables[
        "eleve_enseignement_niveau"
    ].is_neutralized


@pytest.mark.parametrize("country", ["mali"])
def test_simulation_croisee(country, caplog):
    """Législation du Sénégal sur les données du Mali (2011).

    Le scénario se construit et les revenus se calculent ; mais les produits viennent de la
    nomenclature du Sénégal : les postes des données maliennes qui n'y sont pas sont ignorés,
    avec un avertissement, et la consommation est sous-estimée (voir docs/pipeline.md).
    """
    for package in ("senegal",):
        reason = missing_package(package) or missing_data(package)
        if reason:
            pytest.skip(f"{package} : {reason}")
    year = year_by_country[country]
    native = build_ceq_survey_scenario(legislation_country=country, year=year)
    assert native.postes_ignores == ()
    with caplog.at_level(logging.WARNING):
        croise = build_ceq_survey_scenario(
            legislation_country="senegal", data_country=country, year=year
        )
    assert (croise.legislation_country, croise.data_country) == ("senegal", country)
    assert croise.postes_ignores
    assert any("Simulation croisée" in message for message in caplog.messages)
    assert croise.compute_aggregate("household_weight", period=year) == pytest.approx(
        native.compute_aggregate("household_weight", period=year), rel=0
    )
    assert croise.compute_aggregate("market_income", period=year) > 0
    assert croise.compute_aggregate(
        "consumption", period=year
    ) < native.compute_aggregate("consumption", period=year)


@pytest.mark.parametrize("country", ["mali", "cote_d_ivoire"])
def test_douane_biens_specifiques_avant_2015(country):
    """Option A (décision du 25/12/2026) : avant 2015, les « biens spécifiques » de la nomenclature
    paient la bande consommation finale (20 %) ; les impôts indirects se calculent, le repli est tracé."""
    from openfisca_ceq_afrique_ouest.replis import (
        BIENS_SPECIFIQUES_AVANT_2015,
        parameter_node,
    )

    year = year_by_country[country]
    assert year < 2015
    scenario = build_ceq_survey_scenario(legislation_country=country, year=year)
    assert scenario.replis_appliques == (BIENS_SPECIFIQUES_AVANT_2015,)
    parametre = parameter_node(scenario.tax_benefit_system, BIENS_SPECIFIQUES_AVANT_2015.parameter)
    assert parametre(f"{year}-01-01") == pytest.approx(0.20)
    assert parametre("2015-01-01") == pytest.approx(0.35)
    assert parametre.metadata["repli_conventionnel"]["stop"] == "2014-12-31"
    assert scenario.compute_aggregate("indirect_taxes", period=year) > 0
    assert scenario.compute_aggregate("nontaxable_income", period=year) > 0


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
        ceq_input_by_harmonized_variable,
        ceq_intermediate_by_harmonized_variable,
        non_ceq_input_by_harmonized_variable,
    )

    country = "senegal"
    year = year_by_country[country]
    survey_scenario = build_ceq_survey_scenario(
        legislation_country=country, year=year, adjust_indirect_taxation=True
    )
    assert not survey_scenario.tax_benefit_system.variables[
        "eleve_enseignement_niveau"
    ].is_neutralized
    ceq_by_harmonized_variable = {}
    ceq_by_harmonized_variable.update(ceq_input_by_harmonized_variable)
    ceq_by_harmonized_variable.update(ceq_intermediate_by_harmonized_variable)
    ceq_by_harmonized_variable.update(non_ceq_input_by_harmonized_variable)

    data = [
        (
            harmonized_variable,
            openfisca_variable,
            survey_scenario.compute_aggregate(openfisca_variable, period=year) / 1e9,
        )
        for harmonized_variable, openfisca_variable in ceq_by_harmonized_variable.items()
    ]
    log.info(pd.DataFrame(data, columns=["harmonized", "openfisca", "aggregate"]))
    # BIM

    # for variable in variables:
    #     log.info(
    #         "{variable}: {aggregate} billions FCFA".format(
    #             variable = variable,
    #             aggregate = int(round(survey_scenario.compute_aggregate(variable, period = survey_scenario.year) / 1e9))
    #             )
    #         )

    from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
        indirect_tax_by_country,
    )

    indirect_tax_variables = [
        variable
        for tax in indirect_tax_by_country[country]
        for variable in survey_scenario.tax_benefit_system.variables
        if tax in variable
    ]
    log.info(indirect_tax_variables)

    log.info(
        pd.DataFrame(
            index=indirect_tax_variables,
            columns=["aggregate"],
            data=[
                survey_scenario.compute_aggregate(variable, period=year) / 1e9
                for variable in indirect_tax_variables
            ],
        )
    )

    log.info(survey_scenario.compute_aggregate("salaire_super_brut", period=year) / 1e9)
