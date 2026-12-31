"""Câblage CEQ pour les études Afrique de l'Ouest.

Ce module porte ce qui était historiquement codé en dur dans le cœur openfisca-ceq et
qui est en réalité propre à l'étude CEQ-Afrique :

- les variables d'enquête concrètes (secteur_activite, survey_income, categorie_cgu, …),
- la table des types d'activité ``labor_type_by_index``,
- la réforme ``ceq`` qui greffe le framework générique du cœur
  (:func:`openfisca_ceq.tools.tax_benefit_system_ceq_completion.add_ceq_framework`) en lui
  injectant les données de l'étude : mapping de revenus harmonisés, variables ``custom``
  multi-pays, variables d'enquête ci-dessous et coûts unitaires d'éducation par pays.
"""

import logging

from openfisca_ceq import entities
from openfisca_ceq.tools.tax_benefit_system_ceq_completion import (
    add_ceq_education_unit_cost,
    add_ceq_framework,
)
from openfisca_core.model_api import YEAR, Enum, Variable, not_, select
from openfisca_core.reforms import Reform

from openfisca_ceq_afrique_ouest.data.education_unit_cost import (
    build_unit_cost_by_category_by_country,
)
from openfisca_ceq_afrique_ouest.data.health_unit_cost import (
    build_health_unit_cost_by_year_by_country,
    unit_cost_for_year,
)
from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
    multi_country_custom_ceq_variables,
    non_ceq_input_by_harmonized_variable,
)
from openfisca_ceq_afrique_ouest.impot_synthetique import add_impot_synthetique

log = logging.getLogger(__name__)


unit_cost_by_category_by_country = build_unit_cost_by_category_by_country()
health_unit_cost_by_year_by_country = build_health_unit_cost_by_year_by_country()

MALI_PART_INFORMEL_NON_SALARIE = 1.0


class cadre(Variable):
    value_type = bool
    entity = entities.Person
    definition_period = YEAR
    label = "L'individu est un cadre salarié"


class categorie_cgu(Variable):
    """Catégorie de contribution globale unique (CGU) de l'indépendant, entrée lue dans l'enquête.

    Convention (décision Q217 a de l'auteur, 27/12/2026, issue #58, suite de #3) : l'éligibilité à la CGU
    n'est pas recalculée. La catégorie de l'enquête (``cov_i_categorie_CGU``) est prise telle quelle comme
    entrée ; aucune règle d'éligibilité (seuil de chiffre d'affaires) n'est codée, ni ici ni dans
    openfisca-senegal. Hors CGU (valeur manquante) : -1. Voir docs/pipeline.md, « Conventions ».
    """

    # prod A: revendeurs de ciments et de denrées alimentaires
    # prod B: autres commerçants ou revendeurs (CGU )
    # [CGU comm/prod A < CGU comm/prod B < CGU service] -> 0, 1 ,2
    # NaNs are -1
    value_type = int
    entity = entities.Person
    default_value = -1  # hors CGU (comme openfisca-senegal) : 0 inverserait un revenu nul en 5 000 F
    definition_period = YEAR
    label = "Index de la catgeorie CGU de l'individu"


class homme(Variable):
    value_type = bool
    entity = entities.Person
    definition_period = YEAR
    label = "L'individu est un homme (cov_i_sexe)"


labor_type_by_index = {
    0: "Inactive",
    1: "Formal public wage worker",
    2: "Formal private wage worker",
    3: "Informal wage worker",
    4: "Informal independent worker",
    5: "Agricultural worker",
}


class TypesLaborType(Enum):
    __order__ = "inactive formal_public_wage_worker formal_private_wage_worker informal_wage_worker informal_independent_worker agricultural_worker"
    inactive = ("Inactive",)
    formal_public_wage_worker = ("Formal public wage worker",)
    formal_private_wage_worker = ("Formal private wage worker",)
    informal_wage_worker = ("Informal wage worker",)
    informal_independent_worker = ("Informal independent worker",)
    agricultural_worker = ("Agricultural worker",)


class labor_type(Variable):
    value_type = Enum
    possible_values = TypesLaborType
    default_value = TypesLaborType.inactive
    entity = entities.Household
    definition_period = YEAR
    label = "Activité de la personne de référence du ménage"

    def formula(household, period):
        secteur_activite = household.personne_de_reference("secteur_activite", period)
        # Actif agricole < Salarie/dependant formel < Salarie/dependant informel <Independant
        secteur_public = household.personne_de_reference("secteur_public", period)
        return select(
            [
                secteur_activite == -1,  # Inactif ?
                (secteur_activite == 1) & secteur_public,  # Formal public wage worker
                (secteur_activite == 1)
                & not_(secteur_public),  # Formal private wage worker
                secteur_activite == 2,  # Informal wage worker
                secteur_activite == 3,  # Informal independent worker
                secteur_activite == 0,  # Agricultural worker
            ],
            [
                0,
                1,
                2,
                3,
                4,
                5,
            ],
        )


class number_of_people_per_household(Variable):
    value_type = int
    entity = entities.Household
    definition_period = YEAR
    label = "Nombre d'individus par ménage"

    def formula(household, period):
        return household.nb_persons()


class revenu_non_salarie_total(Variable):
    value_type = float
    entity = entities.Person
    definition_period = YEAR
    label = "Revenu non salarié total"

    def formula(person, period):
        return person("revenu_informel_non_salarie", period) + person(
            "revenu_non_salarie", period
        )


class secteur_activite(Variable):
    value_type = int
    entity = entities.Person
    definition_period = YEAR
    label = "Secteur d'activité de l'individu"
    # [Actif agricole < Salarie/dependant formel < Salarie/dependant informel <Independant]


class secteur_formel(Variable):
    value_type = bool
    entity = entities.Person
    definition_period = YEAR
    label = "Secteur formel"


class secteur_public(Variable):
    value_type = bool
    entity = entities.Person
    definition_period = YEAR
    label = "L'individu est un salarié du secteur public"


class survey_income(Variable):
    value_type = float
    entity = entities.Household
    definition_period = YEAR
    label = "Revenus produits par l'enquête"

    def formula(household, period):
        return (
            household("autoconsumption", period)  # "rev_i_autoconsommation"
            + household.sum(household.members("other_income", period))  # "rev_i_autres"
            + household.sum(
                household.members("gifts_sales_durables", period)
            )  # "rev_i_autres_transferts"
            + household("imputed_rent", period)  # "rev_i_loyers_imputes"
            + household("direct_transfers", period)  # "rev_i_transferts_publics"
            + household.sum(
                household.members("revenu_agricole", period)
            )  # "rev_i_agricoles"
            + household.sum(
                household.members("autres_revenus_du_capital", period)
            )  # "rev_i_autres_revenus_capital"
            + household.sum(
                household.members("revenu_informel_non_salarie", period)
            )  # "rev_i_independants_Ntaxe"
            + household.sum(
                household.members("revenu_non_salarie", period)
            )  # "rev_i_independants_taxe"
            + household.sum(
                household.members("revenu_locatif", period)
            )  # "rev_i_locatifs"
            + household.sum(
                household.members("pension_retraite", period)
            )  # "rev_i_pensions"
            + household.sum(
                household.members("salaire", period)
            )  # "rev_i_salaires_formels"
            + household.sum(
                household.members("revenu_informel_salarie", period)
            )  # "rev_i_salaires_informels"
        )


class urbain(Variable):
    value_type = bool
    entity = entities.Person
    definition_period = YEAR
    label = "L'individu vit en milieu urbain (par opposition à rural)"


# For matching with original data


class hh_id(Variable):
    value_type = int
    entity = entities.Household
    definition_period = YEAR
    label = "hh_id"


class pers_id(Variable):
    value_type = int
    entity = entities.Person
    definition_period = YEAR
    label = "pers_id"


class sante_consultations_publiques(Variable):
    """Recours aux soins ambulatoires publics, en nombre d'épisodes par an (décision Q221, issue #62).

    Entrée lue dans l'enquête ; 0 si l'enquête ne la fournit pas.
    """

    value_type = float
    entity = entities.Person
    definition_period = YEAR
    label = "Nombre annuel de consultations dans un établissement de santé public"


class sante_hospitalisations_publiques(Variable):
    """Hospitalisations dans un établissement public, en nombre par an (décision Q221, issue #62)."""

    value_type = float
    entity = entities.Person
    definition_period = YEAR
    label = "Nombre annuel d'hospitalisations dans un établissement de santé public"


#: Variable CEQ du cœur -> variable de recours (personne) dont elle est le produit par le coût unitaire.
RECOURS_BY_HEALTH_VARIABLE = {
    "health_out_patient": "sante_consultations_publiques",
    "health_in_patient": "sante_hospitalisations_publiques",
}


def add_health_unit_cost(tax_benefit_system, unit_cost_by_variable):
    """Donne une formule coût unitaire × recours aux variables santé du cœur (décision Q221, issue #62).

    Même méthode que l'éducation : chaque recours d'un membre du ménage à un établissement public vaut le coût
    unitaire de la catégorie. Une catégorie sans coût sourcé (``None``) garde sa valeur par défaut (0) : rien
    n'est inventé, un avertissement le signale.

    ``unit_cost_by_variable`` : ``{variable: coût}``, ou ``{année: {variable: coût}}`` (décision Q429 a, coût de
    l'année de l'enquête). Dans le second cas, la formule prend le coût de l'année de la période simulée, qui est
    l'année de l'enquête dans un calcul ex post (``year == survey_year``) ; à défaut, la dernière année antérieure
    (:func:`.health_unit_cost.unit_cost_for_year`).
    """
    if unit_cost_by_variable and all(isinstance(key, int) for key in unit_cost_by_variable):
        by_year = unit_cost_by_variable
    else:
        by_year = None
    for variable_name, recours in RECOURS_BY_HEALTH_VARIABLE.items():
        if by_year is not None:
            costs_by_year = {year: costs.get(variable_name) for year, costs in by_year.items()}
            if all(cost is None for cost in costs_by_year.values()):
                log.warning(
                    "Coût unitaire de %s à sourcer pour %s : transfert de santé laissé à 0",
                    variable_name, tax_benefit_system.legislation_country,
                )
                continue

            def year_formula_creator(costs_by_year, recours, variable_name=variable_name):
                def formula(household, period):
                    cost = unit_cost_for_year(
                        {year: {variable_name: cost} for year, cost in costs_by_year.items()}, period.start.year,
                    ).get(variable_name)
                    if cost is None:
                        log.warning("Coût unitaire de %s à sourcer en %s : 0", variable_name, period.start.year)
                        return household.empty_array()
                    return household.sum(household.members(recours, period)) * cost

                return formula

            core_variable = tax_benefit_system.variables[variable_name]
            tax_benefit_system.update_variable(type(variable_name, (Variable,), {
                "value_type": float,
                "entity": core_variable.entity,
                "definition_period": YEAR,
                "label": core_variable.label,
                "formula": year_formula_creator(costs_by_year, recours),
            }))
            continue
        cost = unit_cost_by_variable.get(variable_name)
        if cost is None:
            log.warning(
                "Coût unitaire de %s à sourcer pour %s : transfert de santé laissé à 0",
                variable_name, tax_benefit_system.legislation_country,
            )
            continue

        def formula_creator(cost, recours):
            def formula(household, period):
                return household.sum(household.members(recours, period)) * cost

            return formula

        core_variable = tax_benefit_system.variables[variable_name]
        tax_benefit_system.update_variable(type(variable_name, (Variable,), {
            "value_type": float,
            "entity": core_variable.entity,
            "definition_period": YEAR,
            "label": core_variable.label,
            "formula": formula_creator(cost, recours),
        }))


# Variables d'enquête de l'étude, injectées dans le framework générique du cœur.
AFRIQUE_OUEST_SURVEY_VARIABLES = [
    sante_consultations_publiques,
    sante_hospitalisations_publiques,
    revenu_non_salarie_total,
    cadre,
    categorie_cgu,
    homme,
    labor_type,
    secteur_public,
    secteur_activite,
    secteur_formel,
    survey_income,
    urbain,
    number_of_people_per_household,
    hh_id,
    pers_id,
]


class ceq(Reform):
    name = "CEQ enhanced tax and benefit system"

    def apply(self):
        add_ceq_framework(
            self,
            harmonized_income_mapping=non_ceq_input_by_harmonized_variable,
            custom_variables=multi_country_custom_ceq_variables,
            extra_variables=AFRIQUE_OUEST_SURVEY_VARIABLES,
        )
        assert self.legislation_country is not None
        add_ceq_education_unit_cost(
            self, unit_cost_by_category_by_country[self.legislation_country]
        )
        add_health_unit_cost(
            self, health_unit_cost_by_year_by_country.get(self.legislation_country, {})
        )
        # Impôt synthétique (issue #59) : branché si le pays le porte (Mali, openfisca-mali >= 3.3.0).
        add_impot_synthetique(self, self.legislation_country)
