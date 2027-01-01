import logging
from typing import ClassVar

import numpy as np
import pandas as pd
from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
    build_label_by_code_coicop,
)
from openfisca_core import periods
from openfisca_core.model_api import YEAR, Variable, where
from openfisca_policy.scenarios.abstract_scenario import AbstractSurveyScenario
from scipy.optimize import fsolve
from slugify import slugify

from openfisca_ceq_afrique_ouest.ceq_framework import ceq
from openfisca_ceq_afrique_ouest.data.expenditures_loader import load_expenditures
from openfisca_ceq_afrique_ouest.data.income_loader import build_income_dataframes
from openfisca_ceq_afrique_ouest.data.income_targets import read_target
from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
    ceq_input_by_harmonized_variable,
    ceq_intermediate_by_harmonized_variable,
    data_by_model_weight_variable,
    model_by_data_id_variable,
    non_ceq_input_by_harmonized_variable,
    optional_person_variable_by_harmonized_variable,
    other_model_by_harmonized_person_variable,
)
from openfisca_ceq_afrique_ouest.impot_synthetique import (
    optional_variables as impot_synthetique_optional_variables,
)
from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class
from openfisca_ceq_afrique_ouest.replis import (
    STUDY_FALLBACKS,
    apply_conventional_fallbacks,
)
from openfisca_ceq_afrique_ouest.tva_statuts_manquants import (
    add_coicop_item_to_tax_benefit_system,
)

log = logging.getLogger(__name__)


class CEQSurveyScenario(AbstractSurveyScenario):
    weight_variable_by_entity: ClassVar[dict] = {
        "household": "household_weight",
        "person": "person_weight",
    }
    legislation_country = None
    data_country = None
    postes_ignores = ()  # simulations croisées : postes des données absents de la nomenclature
    replis_appliques = ()  # replis conventionnels appliqués (replis.STUDY_FALLBACKS), tracés
    varying_variable = None

    @property
    def tax_benefit_system(self):
        # Compat : openfisca-survey-manager >= 6.2 remplace self.tax_benefit_system
        # (singulier) par self.tax_benefit_systems (dict nommé). On expose un alias
        # en lecture sur la simulation "baseline" pour le code consommateur (notebooks,
        # tools/results, …).
        return self.tax_benefit_systems["baseline"]

    def __init__(
        self,
        tax_benefit_system=None,
        baseline_tax_benefit_system=None,
        year=None,
        data=None,
        use_marginal_tax_rate=False,
        varying_variable=None,
        variation_factor=0.03,
    ):
        super().__init__()
        assert year is not None
        self.year = year
        # openfisca-survey-manager >= 6.2 : new_simulation lit self.period.
        self.period = year

        assert tax_benefit_system is not None
        # openfisca-survey-manager >= 6.2: set_tax_benefit_systems prend un dict nommé
        # (plus de self.tax_benefit_system singulier ; voir self.tax_benefit_systems).
        if baseline_tax_benefit_system is not None:
            self.set_tax_benefit_systems(
                tax_benefit_systems={
                    "reform": tax_benefit_system,
                    "baseline": baseline_tax_benefit_system,
                },
            )
        else:
            self.set_tax_benefit_systems(
                tax_benefit_systems={"baseline": tax_benefit_system},
            )

        if use_marginal_tax_rate:
            assert varying_variable is not None
            assert varying_variable in self.tax_benefit_systems["baseline"].variables
            self.variation_factor = variation_factor
            self.varying_variable = varying_variable

        if data is None:
            return

        if "input_data_frame_by_entity_by_period" in data:
            period = periods.period(year)
            dataframe_variables = set()
            for entity_dataframe in data["input_data_frame_by_entity_by_period"][
                period
            ].values():
                if not isinstance(entity_dataframe, pd.DataFrame):
                    continue
                dataframe_variables = dataframe_variables.union(
                    set(entity_dataframe.columns)
                )
            self.used_as_input_variables = list(
                set(tax_benefit_system.variables.keys()).intersection(
                    dataframe_variables
                )
            )

        elif "input_data_frame" in data:
            input_data_frame = data.get("input_data_frame")
            self.used_as_input_variables = list(
                set(tax_benefit_system.variables.keys()).intersection(
                    set(input_data_frame.columns)
                )
            )

        self.init_from_data(data=data, use_marginal_tax_rate=use_marginal_tax_rate)

    def compute_pivot_table(self, *args, simulation=None, **kwargs):
        # openfisca-survey-manager >= 6.2 : compute_pivot_table n'auto-résout pas
        # simulation=None (contrairement à compute_aggregate). On défaute sur l'unique
        # simulation quand il n'y en a qu'une, pour garder les notebooks inchangés.
        if simulation is None and len(self.simulations) == 1:
            simulation = next(iter(self.simulations.keys()))
        return super().compute_pivot_table(*args, simulation=simulation, **kwargs)

    def inflate_to_match_gross_valued_added_and_consumption(self, cibles=None):
        """Mise à l'échelle vers les comptes nationaux : 12 revenus vers la valeur ajoutée, postes de consommation
        vers la consommation finale des ménages. VARIANTE, jamais le cas central des études d'incidence (Q494 a, en
        application de Q461 a) : ``build_ceq_survey_scenario(inflate=False)`` par défaut.

        Les cibles sont celles de l'année des DONNÉES (``self.survey_year``), et non plus celles de
        :data:`~openfisca_ceq_afrique_ouest.data.year_by_country` (2011 pour le Sénégal, appliquées par erreur à
        l'EHCVM 2021 : tbs-explorer#31). Sans cible de cette année dans le classeur,
        :class:`~openfisca_ceq_afrique_ouest.data.income_targets.CibleAbsente` est levée, sauf si ``cibles``
        (``{"gross_value_added": …, "consumption": …}``, FCFA, sourcées par l'appelant) est fourni.

        Les coefficients appliqués (cible / agrégat avant calage) sont rendus dans ``self.coefficients_calage``."""
        country = self.data_country
        annee = getattr(self, "survey_year", None)
        cibles = dict(cibles or {})
        gross_value_added_target = cibles.get("gross_value_added")
        if gross_value_added_target is None:
            gross_value_added_target = read_target(country, "gross_value_added", annee)
        consumption_target = cibles.get("consumption")
        if consumption_target is None:
            consumption_target = read_target(country, "consumption", annee)
        self.coefficients_calage = {}
        self.income_variables = income_variables = [
            "autoconsumption",
            "other_income",
            "gifts_sales_durables",
            "imputed_rent",
            "revenu_agricole",
            "autres_revenus_du_capital_brut",
            "revenu_informel_non_salarie",
            "revenu_informel_salarie",
            "revenu_non_salarie_brut",
            "revenu_foncier_brut",
            "pension_retraite_brut",
            "salaire_super_brut",
        ]

        target_variable_by_input_variable = {"salaire_brut": "salaire_super_brut"}
        self.coefficients_calage["revenus"] = gross_value_added_target / self._somme_agregats(income_variables)
        self.inflate_variables_sum_to_target(
            target_variables=income_variables,
            target=gross_value_added_target,
            period=self.year,
            target_variable_by_input_variable=target_variable_by_input_variable,
        )
        consumption_variables = [
            _variable
            for _variable in self.tax_benefit_systems["baseline"].variables
            if _variable.startswith("poste_")
        ]
        self.coefficients_calage["consommation"] = consumption_target / self._somme_agregats(consumption_variables)
        self.inflate_variables_sum_to_target(
            target_variables=consumption_variables,
            target=consumption_target,
            period=self.year,
        )
        self.cibles_calage = {"annee_donnees": annee, "source": "appelant" if cibles else "classeur",
                              "gross_value_added": gross_value_added_target, "consumption": consumption_target}
        log.info("Calage (variante) %s %s : coefficients %s", country, annee, self.coefficients_calage)

    def _somme_agregats(self, variables):
        total = 0.0
        for variable in variables:
            agregat = self.compute_aggregate(variable, period=self.year, missing_variable_default_value=0)
            total += 0.0 if np.isnan(agregat) else agregat
        return total

    def inflate_variables_sum_to_target(
        self, target_variables, target, period, target_variable_by_input_variable=None
    ):
        if target_variable_by_input_variable is None:
            target_variable_by_input_variable = {}
        for target_variable in target_variables:
            assert target_variable in self.tax_benefit_systems["baseline"].variables

        aggregate_by_variable = {
            target_variable: self.compute_aggregate(
                    target_variable,
                    period=period,
                    missing_variable_default_value=0,
                )
            for target_variable in target_variables
        }
        for variable, aggregate in list(aggregate_by_variable.items()):
            if np.isnan(aggregate):
                aggregate_by_variable[variable] = 0

        total = sum(aggregate_by_variable.values())
        assert total != 0
        share_by_variable = {
            target_variable: aggregate_by_variable[target_variable] / total
            for target_variable in target_variables
        }
        for _variable, share in share_by_variable.items():
            assert not np.isnan(share), f"NaN ({share}) share for variable {_variable}"

        for (
            input_variable,
            target_variable,
        ) in target_variable_by_input_variable.items():
            self.reach_target(
                target_variable,
                share_by_variable[target_variable] * target,
                input_variable,
                period,
            )

        target_by_variable = {
            target_variable: share_by_variable[target_variable] * target
            for target_variable in target_variables
            if (
                target_variable not in target_variable_by_input_variable.values()
                and share_by_variable[target_variable] != 0
            )
        }

        self.inflate(target_by_variable=target_by_variable, period=period)

        return share_by_variable, target_by_variable

    def reach_target(
        self, variable, target, input_variable, period, inflator_first_guess=1.1
    ):
        simulation = self.simulations["baseline"]
        initial_input_array = simulation.calculate_add(
            input_variable, period=period
        )

        def compute_error(inflator):
            input_array = inflator * initial_input_array
            simulation.delete_arrays(
                variable, period=period
            )  # delete existing arrays
            simulation.delete_arrays(
                input_variable, period=period
            )  # delete existing arrays
            simulation.set_input(
                input_variable, period, input_array
            )  # insert inflated array

            aggregate = self.compute_aggregate(variable, period=period)
            error = aggregate - target
            return error

        result = fsolve(compute_error, inflator_first_guess)

        log.info(
            f"Inflate {input_variable} by {result} to have aggregate of {variable} == {target}"
        )
        simulation.delete_arrays(variable, period=period)
        simulation.delete_arrays(input_variable, period=period)
        simulation.set_input(input_variable, period, result * initial_input_array)


def build_ceq_data(country, year=None, survey_year=None, agregat_enquete=False):
    """Données CEQ de ``country`` : enquête ``survey_year`` (par défaut celle de
    :data:`~openfisca_ceq_afrique_ouest.data.year_by_country`), indépendante de ``year`` (année simulée).

    ``agregat_enquete`` : lit aussi l'agrégat de consommation de l'enquête (``consommation_agregat_enquete``)."""
    household_expenditures = load_expenditures(country, survey_year)
    person, household_income = build_income_dataframes(country, survey_year, agregat_enquete=agregat_enquete)

    households_missing_in_income = set(household_expenditures.hh_id).difference(
        set(household_income.hh_id)
    )
    if households_missing_in_income:
        log.debug(
            f"Households missing in income: \n {households_missing_in_income}"
        )
    households_missing_in_expenditures = set(household_income.hh_id).difference(
        set(household_expenditures.hh_id)
    )
    if households_missing_in_expenditures:
        log.debug(
            f"Households missing in expenditures: \n {households_missing_in_expenditures}"
        )

    household = household_income.merge(household_expenditures, on="hh_id", how="left")
    log.info(
        f"{country}: keeping only {len(household_income.hh_id.unique())} households from income data but {len(household_expenditures.hh_id.unique())} are present in expenditures data"
    )

    assert person.cov_i_lien_cm.dtype == pd.CategoricalDtype(
        categories=[
            "Chef du menage",
            "Conjoint du CM",
            "Enfant du chef/conjoint du CM",
            "Pere/mere du CM/conjoint du CM",
            "Autre parent du CM/conjoint du CM",
            "Autres personnes non apparentees",
            "Domestique",
        ],
        ordered=True,
    )

    person.rename(columns={"cov_i_lien_cm": "household_role_index"}, inplace=True)

    # assert (person.household_role_index.cat.codes != -1).all(), \
    #     "{}: there are {} NaN household_role_index".format(
    #             country,
    #             (person.household_role_index.cat.codes == -1).sum(),
    #             )

    if (person.household_role_index.cat.codes == -1).any():
        person = person.loc[person.household_role_index.cat.codes != -1].copy()

    assert (person.household_role_index.cat.codes != -1).all()
    person.household_role_index = person.household_role_index.cat.codes.clip(0, 3)

    if country == "mali":
        # Ménage 098105 : deux lignes « Chef du menage ». On garde comme chef le plus petit
        # identifiant de personne (règle d'égalité de data.personne_de_reference ; c'est aussi le plus
        # âgé), l'autre devient conjoint. Ne dépend pas de l'ordre des lignes, que le tri de Stata ne
        # fixe pas (constaté par tools.comparer_donnees_finales, OUT-05).
        chefs = person.loc[
            (person.hh_id == "098105") & (person.household_role_index == 0)
        ].sort_values("pers_id")
        person.loc[chefs.index[1:], "household_role_index"] = 1

        one_personne_de_reference = (
            person.query("household_role_index == 0")
            .groupby("hh_id")["household_role_index"]
            .count()
            == 1
        )

        problematic_hh_id = one_personne_de_reference.loc[
            ~one_personne_de_reference
        ].index.tolist()
        assert one_personne_de_reference.all(), "Problem with households: {}".format(
            person.loc[
                person.hh_id.isin(problematic_hh_id), ["household_role_index", "hh_id"]
            ]
        )

        if country == "mali":
            # Les 148 ménages sans ligne de chef (EMOP 2011, passage 3) en reçoivent un dès la
            # lecture (data.personne_de_reference, Mali.population_adjustments). Garde-fou : un
            # ménage encore sans personne de référence serait retiré, avec un avertissement.
            hh_id_with_missing_personne_de_reference = set(household.hh_id).difference(
                set(person.loc[person.household_role_index == 0, "hh_id"].unique())
            )
            if hh_id_with_missing_personne_de_reference:
                log.warning(
                    "mali: %d households without a personne de référence removed (%d persons)",
                    len(hh_id_with_missing_personne_de_reference),
                    int(person.hh_id.isin(hh_id_with_missing_personne_de_reference).sum()),
                )
            person = person.loc[
                ~person.hh_id.isin(hh_id_with_missing_personne_de_reference)
            ].copy()
            household = household.loc[
                ~household.hh_id.isin(hh_id_with_missing_personne_de_reference)
            ].copy()

    # else:
    #     assert person.household_role_index.min() == 1
    #     person.household_role_index = (person.household_role_index - 1).clip(0, 3).astype(int)

    assert (person.household_role_index == 0).sum() == len(household), (
        f"Only {(person.household_role_index == 0).sum()} personne de reference for {len(household)} households",
        "Household without personne de reference are: {}".format(
            set(household.hh_id).difference(
                set(person.loc[person.household_role_index == 0, "hh_id"].unique())
            )
        ),
    )

    assert (person.household_role_index == 0).sum() == len(
        person.hh_id.unique()
    ), f"Only {(person.household_role_index == 0).sum()} personne de reference for {len(person.hh_id.unique())} unique households IDs"

    model_by_data_weight_variable = {
        v: k for k, v in data_by_model_weight_variable.items()
    }

    model_variable_by_person_variable = {}
    variables = [
        ceq_input_by_harmonized_variable,
        ceq_intermediate_by_harmonized_variable,
        model_by_data_id_variable,
        non_ceq_input_by_harmonized_variable,
        model_by_data_weight_variable,
        other_model_by_harmonized_person_variable,
        optional_person_variable_by_harmonized_variable,
        impot_synthetique_optional_variables(country),  # noms des variables du pays (#59)
    ]
    for item in variables:
        model_variable_by_person_variable.update(item)

    household.rename(columns=model_variable_by_person_variable, inplace=True)
    person.rename(columns=model_variable_by_person_variable, inplace=True)

    # for original_variable, openfisca_variable in other_model_by_harmonized_person_variable.items():
    #     if openfisca_variable in person.columns:
    #         print(original_variable)
    #         print(person[openfisca_variable].value_counts(dropna = False))
    #         print(person[openfisca_variable].dtype)
    #         try:
    #             person[openfisca_variable].cat
    #         except Exception:
    #             pass
    #     else:
    #         print("{} not available for {}".format(original_variable, country))

    assert person.cadre.dtype == pd.CategoricalDtype(
        categories=["non-cadre", "cadre"], ordered=True
    )
    person.cadre = person.cadre == "cadre"
    if "activite_commerciale" in person.columns:  # 0/1 harmonisé -> booléen du pays (#59, Q271 a)
        person["activite_commerciale"] = person["activite_commerciale"].fillna(0) > 0

    assert person.categorie_cgu.dtype == pd.CategoricalDtype(
        categories=["CGU comm/prod A", "CGU comm/prod B", "CGU service"], ordered=True
    )
    person.categorie_cgu = person.categorie_cgu.cat.codes  # int

    assert person.eleve_enseignement_niveau.dtype == pd.CategoricalDtype(
        categories=["Maternelle", "Primaire", "Secondaire", "Superieur"],
        ordered=True,
    )
    person.eleve_enseignement_niveau = person.eleve_enseignement_niveau.cat.codes

    if country == "mali":  # Variable absente pour le Mali
        person["eleve_enseignement_public"] = True
    else:
        assert person.eleve_enseignement_public.dtype == pd.CategoricalDtype(
            categories=["public", "prive"], ordered=True
        )
        person.eleve_enseignement_public = person.eleve_enseignement_public == "public"

    assert person.secteur_activite.dtype == pd.CategoricalDtype(
        categories=[
            "Actif agricole",
            "Salarie/dependant formel",
            "Salarie/dependant informel",
            "Independant",
        ],
        ordered=True,
    )
    person.secteur_activite = person.secteur_activite.cat.codes

    assert person.secteur_formel.dtype == pd.CategoricalDtype(
        categories=["formel", "informel"], ordered=True
    )
    person.secteur_formel = person.secteur_formel == "formel"

    assert person.secteur_public.dtype == pd.CategoricalDtype(
        categories=["public", "prive"], ordered=True
    )
    person.secteur_public = person.secteur_public == "public"

    assert (
        person.statut_marital.dtype
        == pd.CategoricalDtype(
            categories=["Marie", "Celibataire", "Veuf, Divorce", "Non concerne"],
            ordered=True,
        )
        or person.statut_marital.dtype
        == pd.CategoricalDtype(
            categories=["Marie", "Celibataire", "Veuf, Divorce"], ordered=True
        )  # Needed only for CIV
    )
    person.statut_marital = person.statut_marital.cat.codes

    assert set(person.homme.astype(str).unique()) <= {"femme", "homme"}, person.homme.unique()
    person.homme = person.homme.astype(str) == "homme"

    assert person.urbain.dtype == pd.CategoricalDtype(
        categories=["urbain", "rural"], ordered=True
    )
    person.urbain = person.urbain == "urbain"

    assert "person_weight" in person
    assert "household_weight" in household
    person["pers_id"] = person.person_id.astype(int)
    household["hh_id"] = household.household_id.astype(int)
    person.person_id = (person.person_id.rank() - 1).astype(int)
    person.household_id = (person.household_id.rank() - 1).astype(int)
    household.household_id = (household.household_id.rank() - 1).astype(int)
    input_data_frame_by_entity = {"household": household, "person": person}
    input_data_frame_by_entity_by_period = {
        periods.period(year): input_data_frame_by_entity
    }
    data = {
        "input_data_frame_by_entity_by_period": input_data_frame_by_entity_by_period
    }
    return data


def postes_absents(tax_benefit_system, data_country):
    """Postes non durables de la nomenclature de ``data_country`` absents de ``tax_benefit_system``.

    Les produits du système viennent de la nomenclature du pays de la législation
    (``add_coicop_item_to_tax_benefit_system``) ; dans une simulation croisée, les dépenses des données
    sur les produits qu'elle ne connaît pas ne sont pas lues.
    """
    codes = build_label_by_code_coicop(
        data_country, filter_expression="bien_durable == 0"
    ).index
    postes = {"poste_{}".format(slugify(code, separator="_")) for code in codes}
    return tuple(sorted(postes - set(tax_benefit_system.variables)))


def build_ceq_survey_scenario(
    legislation_country,
    year=None,
    data_country=None,
    inflate=False,
    adjust_indirect_taxation=False,
    survey_year=None,
    revenus_depuis_depense=False,
    cibles_calage=None,
):
    """Scénario CEQ ; ``survey_year`` : enquête de ``data_country`` (défaut : ``year_by_country``).

    ``inflate`` : calage sur les comptes nationaux de l'année des données, en VARIANTE seulement (Q494 a : aucun
    calage au cas central des études d'incidence). ``cibles_calage`` : cibles sourcées à la place du classeur (voir
    :meth:`CEQSurveyScenario.inflate_to_match_gross_valued_added_and_consumption`).

    ``revenus_depuis_depense`` : revenu disponible = consommation, revenus de marché reconstruits en ajoutant les
    impôts directs et les cotisations et en retranchant les transferts (voir :mod:`.revenus_depuis_depense`).
    L'agrégat de consommation dépend de l'enquête des données : ``dtot`` du producteur pour le Sénégal EHCVM 2018
    (Q347 a), somme des postes ailleurs (:data:`.revenus_depuis_depense.AGREGAT_DISPONIBLE_PAR_ENQUETE`) ; il est
    rendu dans ``scenario.agregat_disponible``.
    """
    if data_country is None:
        data_country = legislation_country

    CountryTaxBenefitSystem = country_tax_benefit_system_class(legislation_country)
    CountryTaxBenefitSystem.legislation_country = legislation_country
    tax_benefit_system = ceq(CountryTaxBenefitSystem())
    # Replis conventionnels de l'étude (droits de douane des « biens spécifiques » avant 2015, voir replis.py).
    replis_appliques = (
        apply_conventional_fallbacks(tax_benefit_system, STUDY_FALLBACKS, year) if year is not None else []
    )
    add_coicop_item_to_tax_benefit_system(tax_benefit_system, legislation_country)
    revenus_remplaces = ()
    agregat = None
    if revenus_depuis_depense:
        from openfisca_ceq_afrique_ouest.data import survey_year_of
        from openfisca_ceq_afrique_ouest.revenus_depuis_depense import (
            agregat_disponible,
            appliquer_revenus_depuis_depense,
        )

        agregat = agregat_disponible(data_country, survey_year_of(data_country, survey_year))
        revenus_remplaces = appliquer_revenus_depuis_depense(tax_benefit_system, agregat=agregat)
    if adjust_indirect_taxation:
        from openfisca_ceq.entities import Household

        class consumable_income(Variable):
            value_type = float
            entity = Household
            definition_period = YEAR
            label = "Consumable income"

            def formula(household, period):
                disposable_income = household("disposable_income", period)
                consumption = household("consumption", period)
                indirect_subsidies = household("indirect_subsidies", period)
                indirect_taxes = household("indirect_taxes", period)
                return where(
                    consumption > 0,
                    disposable_income
                    * (1 - (indirect_taxes - indirect_subsidies) / consumption),
                    disposable_income,
                )

        tax_benefit_system.update_variable(consumable_income)

    data = build_ceq_data(data_country, year, survey_year=survey_year, agregat_enquete=agregat == "dtot")

    scenario = CEQSurveyScenario(
        tax_benefit_system=tax_benefit_system,
        year=year,
        data=data,
    )

    scenario.legislation_country = legislation_country
    scenario.data_country = data_country
    from openfisca_ceq_afrique_ouest.data import survey_year_of

    scenario.survey_year = survey_year_of(data_country, survey_year)
    scenario.replis_appliques = tuple(replis_appliques)
    scenario.revenus_depuis_depense = revenus_remplaces
    scenario.agregat_disponible = agregat
    if data_country != legislation_country:
        scenario.postes_ignores = postes_absents(tax_benefit_system, data_country)
        if scenario.postes_ignores:
            log.warning(
                "Simulation croisée (législation %s, données %s) : %d postes de consommation des données "
                "absents de la nomenclature de la législation, ignorés (consommation sous-estimée) : %s",
                legislation_country,
                data_country,
                len(scenario.postes_ignores),
                ", ".join(scenario.postes_ignores),
            )
    if not inflate:
        return scenario

    scenario.inflate_to_match_gross_valued_added_and_consumption(cibles=cibles_calage)

    return scenario
