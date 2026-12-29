"""``excise_taxes`` = ``droits_accises`` du générateur du cœur (décision Q220 a), sans données."""

from openfisca_ceq import CountryTaxBenefitSystem, entities
from openfisca_core.model_api import YEAR, Variable
from openfisca_core.simulations import SimulationBuilder

from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
    excise_taxes,
    multi_country_custom_ceq_variables,
)


class droits_accises(Variable):
    value_type = float
    entity = entities.Household
    definition_period = YEAR
    label = "Droits d'accises (test)"


def calculate(system, households):
    situation = {"persons": {}, "households": {}}
    for index, values in enumerate(households):
        situation["persons"][f"p{index}"] = {}
        situation["households"][f"h{index}"] = {
            "personnes_de_reference": [f"p{index}"],
            **{name: {"2021": value} for name, value in values.items()},
        }
    simulation = SimulationBuilder().build_from_entities(system, situation)
    return simulation.calculate("excise_taxes", "2021")


def test_excise_taxes_reprend_droits_accises():
    assert excise_taxes in multi_country_custom_ceq_variables
    system = CountryTaxBenefitSystem()
    system.add_variable(droits_accises)
    system.update_variable(excise_taxes)
    assert list(calculate(system, [{"droits_accises": 55}, {}])) == [55, 0]


def test_excise_taxes_nul_sans_generateur():
    system = CountryTaxBenefitSystem()
    system.update_variable(excise_taxes)
    assert list(calculate(system, [{}])) == [0]
