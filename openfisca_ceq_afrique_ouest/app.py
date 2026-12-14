"""Adaptateurs Sénégal et Mali pour openfisca-policy-app (contrat ``Country``).

Base : enquêtes harmonisées TaxeIneq 2011 du pays (revenus ``TaxeIneq_inc_harm_<ISO>.dta``, dépenses
``TaxeIneq_prdt_<ISO>.dta``, nomenclature ``Produits_<ISO>.xlsx``, ISO = SEN ou MLI), lues hors dépôt
par la configuration d'openfisca-data-manager, ex-survey-manager (``raw_data.ini``, sections ``[senegal]`` et ``[mali]``).
Législation : ``openfisca-senegal`` (>= 0.18) ou ``openfisca-mali`` (>= 2.4), augmenté du
cadre CEQ (:mod:`openfisca_ceq_afrique_ouest.ceq_framework`) et des postes de consommation.

Limites (v0, mise au point) :

- aucun calage (``inflate=False``) : les montants sont ceux de l'enquête, en FCFA 2011 ;
- aucun seuil de pauvreté : le taux de pauvreté vaut ``nan`` ;
- accises non calculées : ``excise_taxes`` n'a pas de formule dans openfisca-ceq et le générateur des
  taxes par produit ne traite que la TVA et les droits de douane ; les impôts indirects sont donc la
  TVA plus la douane (Sénégal 2011 : ``excise_taxes`` nul pour les 5 953 ménages, vérifié le 13/12/2026) ;
- deux rails (champ ``variant`` des options) : ``reference``, rail légal par défaut, applique les
  reclassements de :class:`ClassificationOverride` (Sénégal : repas hors domicile à 18 %) ;
  ``taxeineq`` reprend la nomenclature TaxeIneq telle quelle (repas hors domicile à 10 %) et les
  conventions de paramètres de :class:`ParameterConvention` (Sénégal : plafond maladie de 250 000 FCFA
  en 2011, valeur de la branche ``ceq`` ; le droit, à partir d'openfisca-senegal 0.17, dit 60 000) et de
  :class:`ScaleTypeConvention` (Sénégal : barèmes forfaitaires de la CGU lus en montants cumulés comme la
  branche ``ceq`` ; le droit, à partir d'openfisca-senegal 0.18, dit montant de la seule tranche atteinte) ;
- Mali : 148 ménages sans ligne de chef reçoivent une personne de référence désignée parmi les
  présents (voir ``Mali.population_adjustments``) ; 23 personnes au lien de parenté manquant sont
  retirées (``Mali.population_exclusions``) ;
- la réforme s'applique aux paramètres à partir de l'année simulée (2011) ; les dépenses sont TTC et
  fixes (pas de répercussion sur les prix ni sur les quantités).

Le module s'importe sans données ni package pays (le registre du moteur le charge) ; les données ne
sont lues que par :meth:`TaxeIneqCountry.reference_system`, :meth:`TaxeIneqCountry.build_scenario` et
:meth:`TaxeIneqCountry.data_fingerprint`.

Points d'entrée : ``senegal = "openfisca_ceq_afrique_ouest.app:COUNTRY"`` et
``mali = "openfisca_ceq_afrique_ouest.app:MALI"``.
"""

from __future__ import annotations

import configparser
import datetime
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from openfisca_policy_app.engine import (
    Aggregate,
    Catalog,
    Country,
    IncomeConcept,
    Scenario,
)

try:  # openfisca-policy-app >= 0.2 (sections de paramètres de l'interface générique)
    from openfisca_policy_app.engine import ParameterSection
except ImportError:  # 0.1.x : pas d'interface, sections ignorées
    from collections import namedtuple

    ParameterSection = namedtuple("ParameterSection", "label parameters")
from openfisca_policy_app.engine.country import BASELINE, REFORM

SURVEY_YEAR = 2011

TAX_PARAMETERS = "prelevements_obligatoires.impots_indirects"


@dataclass(frozen=True)
class ConventionalFallback:
    """Repli conventionnel : catégorie de la nomenclature absente de la législation à la date simulée.

    Tant que ``parameter`` n'a aucune valeur à la date, il reçoit la valeur de ``fallback`` à cette
    date, jusqu'à la veille de sa première valeur légale. Ce n'est pas du droit : c'est une convention
    de mise au point, tracée dans les métadonnées du paramètre (clé ``repli_conventionnel``) et dans
    ``Scenario.extra``, à remplacer par la valeur légale quand elle sera établie (``source``).
    Limite : la valeur est copiée, une réforme de ``fallback`` ne s'y propage pas.
    """

    parameter: str
    fallback: str
    source: str

    def to_dict(self) -> dict:
        return {"parameter": self.parameter, "fallback": self.fallback, "source": self.source,
                "status": "conventionnel"}


@dataclass(frozen=True)
class ClassificationOverride:
    """Reclassement d'un produit de la nomenclature pour une taxe, sur le rail légal seulement.

    La nomenclature TaxeIneq (``Produits_<ISO>.xlsx``, feuille lue par openfisca-ceq) classe le produit
    ``code_coicop`` en ``expected`` pour la taxe ``tax`` ; le rail légal (variante ``reference``) le
    classe en ``legal``, le rail TaxeIneq (variante ``taxeineq``) garde ``expected``. Si la nomenclature
    ne contient plus ``expected`` pour ce produit, la construction s'arrête (le reclassement serait
    sans objet ou faux). Trace : ``Scenario.extra``, clé ``classification_overrides``.
    """

    code_coicop: str
    label: str
    tax: str
    expected: str
    legal: str
    source: str
    effect: str

    def to_dict(self) -> dict:
        return {"code_coicop": self.code_coicop, "label": self.label, "tax": self.tax,
                "taxeineq": self.expected, "legal": self.legal, "source": self.source,
                "effect": self.effect, "status": "rail légal"}


# Variantes (champ ``variant`` des ``Options`` du moteur) : ``reference`` = rail légal (droit applicable,
# avec les reclassements :class:`ClassificationOverride`) ; ``taxeineq`` = rail de réplication
# (nomenclature TaxeIneq telle quelle).
VARIANTS = ("reference", "taxeineq")


def apply_classification_overrides(tax_rate_by_code_coicop, overrides):
    """Applique les reclassements à la table de la nomenclature (copie) ; vérifie le classement attendu."""
    table = tax_rate_by_code_coicop.copy()
    for override in overrides:
        rows = table.code_coicop == override.code_coicop
        found = table.loc[rows, override.tax].tolist()
        if found != [override.expected]:
            raise ValueError(
                f"Reclassement de {override.code_coicop} ({override.label}) : la nomenclature donne "
                f"{override.tax} = {found}, attendu [{override.expected!r}].")
        table.loc[rows, override.tax] = override.legal
    return table


def add_consumption_items(system, country: str, overrides=()):
    """Postes de consommation et taxes indirectes par produit, comme
    ``openfisca_ceq...add_coicop_item_to_tax_benefit_system``, avec les reclassements du rail légal.

    Recopie de la fonction d'openfisca-ceq 2.2 (mêmes appels, même ordre) pour insérer les
    reclassements entre la lecture de la nomenclature et la génération des variables ; sans
    reclassement, le résultat est identique (testé sur le Sénégal 2011).
    """
    from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
        build_label_by_code_coicop,
        build_tax_rate_by_code_coicop,
    )
    from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
        indirect_tax_by_country,
    )
    from openfisca_ceq.tools.indirect_taxation.variables_generator import (
        generate_ad_valorem_tax_variables,
        generate_depenses_ht_postes_variables,
        generate_fiscal_base_variables,
        generate_postes_variables,
        generate_tariff_base_variables,
        generate_tariff_variables,
    )

    filter_expression = "bien_durable == 0"
    label_by_code_coicop = (
        build_label_by_code_coicop(country, filter_expression=filter_expression)
        .filter(["label_variable"])
        .reset_index()
        .rename(columns={"deduplicated_code_coicop": "code_coicop"})
        .set_index("code_coicop")
        .to_dict()["label_variable"]
    )
    generate_postes_variables(system, label_by_code_coicop)
    # Copie : la fonction d'openfisca-ceq ajoute « part_importation » à la liste globale.
    tax_variables = list(indirect_tax_by_country[country])
    if "droits_douane" in tax_variables and "part_importation" not in tax_variables:
        tax_variables.append("part_importation")
    fillna = {"part_importation": 0} if "part_importation" in tax_variables else None
    tax_rate_by_code_coicop = build_tax_rate_by_code_coicop(
        country, tax_variables, fillna=fillna, filter_expression=filter_expression)
    tax_rate_by_code_coicop = apply_classification_overrides(tax_rate_by_code_coicop, overrides)
    null_rates = ["exonere"]
    generate_depenses_ht_postes_variables(system, "tva", tax_rate_by_code_coicop, null_rates=null_rates)
    generate_fiscal_base_variables(system, "tva", tax_rate_by_code_coicop, null_rates)
    generate_tariff_base_variables(system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    generate_ad_valorem_tax_variables(system, "tva", tax_rate_by_code_coicop, null_rates)
    generate_tariff_variables(system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    return system


@dataclass(frozen=True)
class PopulationExclusion:
    """Unités retirées du fichier d'enquête par la construction des données, avec le motif.

    Trace documentaire (``Scenario.extra``, clé ``population_exclusions``) : le retrait lui-même est
    fait par :func:`openfisca_ceq_afrique_ouest.survey_scenario.build_ceq_data` ; les effectifs sont
    vérifiés par les tests sur données.
    """

    households: int
    persons: int
    weight_share: float
    reason: str
    origin: str
    limit: str
    status: str = "retrait documenté, non corrigé"

    def to_dict(self) -> dict:
        return {"households": self.households, "persons": self.persons,
                "weight_share": self.weight_share, "reason": self.reason, "origin": self.origin,
                "limit": self.limit, "status": self.status}


@dataclass(frozen=True)
class PopulationAdjustment:
    """Correction conventionnelle appliquée au fichier d'enquête par la construction des données.

    Trace documentaire (``Scenario.extra``, clé ``population_adjustments``) : la correction est faite
    à la lecture (:mod:`openfisca_ceq_afrique_ouest.data.personne_de_reference`) ; les effectifs sont
    vérifiés par les tests sur données.
    """

    households: int
    persons: int
    weight_share: float
    rule: str
    reason: str
    origin: str
    limit: str
    status: str = "conventionnel"

    def to_dict(self) -> dict:
        return {"households": self.households, "persons": self.persons,
                "weight_share": self.weight_share, "rule": self.rule, "reason": self.reason,
                "origin": self.origin, "limit": self.limit, "status": self.status}


@dataclass(frozen=True)
class ParameterConvention:
    """Valeur de paramètre imposée sur le rail de réplication seulement (variante ``taxeineq``).

    Le rail de réplication reproduit le calcul de référence (branche ``ceq`` d'openfisca-senegal, 2020),
    y compris ses valeurs que le droit corrige depuis ; ``parameter`` reçoit ``value`` de ``start`` à
    ``stop`` (inclus). Le rail légal garde la valeur du paquet pays. Trace : métadonnées du paramètre
    (clé ``convention_replication``) et ``Scenario.extra``, clé ``parameter_conventions``.
    """

    parameter: str
    start: str
    stop: str
    value: float
    legal_value: float
    source: str
    effect: str

    def to_dict(self) -> dict:
        return {"parameter": self.parameter, "start": self.start, "stop": self.stop,
                "value": self.value, "legal_value": self.legal_value, "source": self.source,
                "effect": self.effect, "status": "convention de réplication"}


    def apply(self, parameter) -> None:
        """Vérifie d'abord que le paramètre porte bien la valeur légale attendue au début de la période
        (sinon la convention serait sans objet ou fausse), puis impose la valeur."""
        from openfisca_core.periods import instant as to_instant

        found = parameter(self.start)
        if found != self.legal_value:
            raise ValueError(
                f"Convention sur {self.parameter} : le paquet pays donne {found} au "
                f"{self.start}, attendu {self.legal_value}.")
        parameter.update(start=to_instant(self.start), stop=to_instant(self.stop), value=self.value)
        parameter.metadata["convention_replication"] = self.to_dict()


CUMULATED_BRACKETS = "tranches cumulées"


@dataclass(frozen=True)
class ScaleTypeConvention:
    """Lecture d'un barème à montants imposée sur le rail de réplication seulement (variante ``taxeineq``).

    Un barème à montants marqué ``type: single_amount`` rend le montant de la seule tranche atteinte ;
    sans ce type, openfisca-core additionne les montants de toutes les tranches atteintes
    (``MarginalAmountTaxScale``). ``value`` = « tranches cumulées » retire le type sur toutes les dates du
    barème. Garde : le paquet doit porter ``type: single_amount`` (openfisca-senegal >= 0.18) ; un barème
    sans type (paquet antérieur, déjà lu en tranches cumulées) laisse la convention sans objet, tracé par
    ``status`` ; tout autre type est refusé. Trace : comme :class:`ParameterConvention`.
    """

    parameter: str
    value: str
    legal_value: str
    source: str
    effect: str
    status: str = "convention de réplication"

    def to_dict(self) -> dict:
        return {"parameter": self.parameter, "value": self.value, "legal_value": self.legal_value,
                "source": self.source, "effect": self.effect, "status": self.status}

    def apply(self, parameter) -> None:
        if self.value != CUMULATED_BRACKETS or self.legal_value != "single_amount":
            raise ValueError(f"Convention sur {self.parameter} : lecture non prise en charge.")
        found = parameter.metadata.get("type")
        if found is None:
            record = dict(self.to_dict(), status="sans objet : le paquet pays lit déjà en tranches cumulées")
        elif found == self.legal_value:
            del parameter.metadata["type"]
            record = self.to_dict()
        else:
            raise ValueError(
                f"Convention sur {self.parameter} : le paquet pays donne le type {found!r}, "
                f"attendu {self.legal_value!r}.")
        parameter.metadata["convention_replication"] = record


def apply_parameter_conventions(system, conventions) -> None:
    """Impose les conventions de réplication (:class:`ParameterConvention`, :class:`ScaleTypeConvention`),
    chacune après sa garde. À appeler avant tout calcul (le système garde les paramètres par instant)."""
    for convention in conventions:
        convention.apply(_parameter(system, convention.parameter))


def _parameter(system, path: str):
    node = system.parameters
    for name in path.split("."):
        node = node.children[name]
    return node


def apply_conventional_fallbacks(system, fallbacks, year: int) -> list[ConventionalFallback]:
    """Applique les replis dont le paramètre n'a pas de valeur au 1er janvier de ``year`` ; renvoie
    ceux qui ont été appliqués (les autres sont sans objet à cette date)."""
    instant = f"{year}-01-01"
    applied = []
    for fallback in fallbacks:
        parameter = _parameter(system, fallback.parameter)
        starts = sorted(value.instant_str for value in parameter.values_list)
        if starts and starts[0] <= instant:
            continue
        value = _parameter(system, fallback.fallback)(instant)
        stop = None
        if starts:
            stop = (datetime.date.fromisoformat(starts[0]) - datetime.timedelta(days=1)).isoformat()
        from openfisca_core.periods import instant as to_instant

        parameter.update(start=to_instant(instant), stop=to_instant(stop) if stop else None, value=value)
        parameter.metadata["repli_conventionnel"] = {**fallback.to_dict(), "start": instant,
                                                     "stop": stop, "value": value}
        applied.append(fallback)
    return applied


def _survey_manager_config() -> configparser.ConfigParser:
    directory = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    parser = configparser.ConfigParser()
    parser.read(directory / "openfisca-survey-manager" / "raw_data.ini")
    return parser


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


_TEXTS = {
    "fr": {
        "variant.reference": "Rail légal (droit applicable)",
        "variant.taxeineq": "Rail de réplication TaxeIneq",
        "section.vat": "TVA",
        "section.customs": "Droits de douane",
        "section.income_tax": "Impôt sur le revenu",
        "section.cgu": "Contribution globale unique (CGU)",
        "warning.data": ("Base harmonisée TaxeIneq {year}, sans calage : montants de l'enquête, en FCFA {year}. "
                         "Aucun oracle chiffré : les résultats sont des constats de mise au point."),
        "warning.poverty": "Aucun seuil de pauvreté : le taux de pauvreté n'est pas calculé.",
        "warning.excises": "Accises non calculées : les impôts indirects sont la TVA plus les droits de douane.",
        "warning.behaviour": ("Dépenses TTC fixes : une réforme des impôts indirects ne change ni les prix ni les "
                              "quantités ; la réforme s'applique à partir de {year}."),
        "warning.override": "Rail légal : « {label} » classé en {legal} pour la {tax} (TaxeIneq : {expected}).",
        "warning.convention": "Rail de réplication : {parameter} = {value} (droit : {legal_value}).",
        "warning.fallback": ("Repli conventionnel (pas du droit) : {parameter} reçoit la valeur de {fallback} ; "
                             "une réforme de {fallback} ne s'y propage pas."),
        "aggregate.value_added_tax": "TVA",
        "aggregate.droits_douane": "Droits de douane",
        "aggregate.indirect_taxes": "Impôts indirects",
        "aggregate.personal_income_tax": "Impôt sur le revenu",
        "aggregate.contributions_pensions": "Cotisations retraite",
        "aggregate.direct_transfers": "Transferts directs",
        "aggregate.consumption": "Consommation",
        "aggregate.disposable_income": "Revenu disponible",
        "aggregate.consumable_income": "Revenu consommable",
        "concept.market_income": "Revenu de marché",
        "concept.disposable_income": "Revenu disponible",
        "concept.consumable_income": "Revenu consommable",
        "concept.final_income": "Revenu final",
    },
    "en": {
        "variant.reference": "Legal rail (applicable law)",
        "variant.taxeineq": "TaxeIneq replication rail",
        "section.vat": "VAT",
        "section.customs": "Customs duties",
        "section.income_tax": "Personal income tax",
        "section.cgu": "Single global contribution (CGU)",
        "warning.data": ("TaxeIneq harmonised data {year}, not calibrated: survey amounts, in {year} FCFA. "
                         "No numerical oracle: results are development findings."),
        "warning.poverty": "No poverty line: the poverty headcount is not computed.",
        "warning.excises": "Excises not computed: indirect taxes are VAT plus customs duties.",
        "warning.behaviour": ("Fixed tax-inclusive spending: an indirect-tax reform changes neither prices nor "
                              "quantities; the reform applies from {year} on."),
        "warning.override": "Legal rail: “{label}” classified as {legal} for {tax} (TaxeIneq: {expected}).",
        "warning.convention": "Replication rail: {parameter} = {value} (law: {legal_value}).",
        "warning.fallback": ("Conventional fallback (not law): {parameter} takes the value of {fallback}; "
                             "a reform of {fallback} does not reach it."),
        "aggregate.value_added_tax": "VAT",
        "aggregate.droits_douane": "Customs duties",
        "aggregate.indirect_taxes": "Indirect taxes",
        "aggregate.personal_income_tax": "Personal income tax",
        "aggregate.contributions_pensions": "Pension contributions",
        "aggregate.direct_transfers": "Direct transfers",
        "aggregate.consumption": "Consumption",
        "aggregate.disposable_income": "Disposable income",
        "aggregate.consumable_income": "Consumable income",
        "concept.market_income": "Market income",
        "concept.disposable_income": "Disposable income",
        "concept.consumable_income": "Consumable income",
        "concept.final_income": "Final income",
    },
}


def _catalog(name_fr: str, name_en: str) -> Catalog:
    return Catalog({
        "fr": {"country.name": name_fr, **_TEXTS["fr"]},
        "en": {"country.name": name_en, **_TEXTS["en"]},
    })


class TaxeIneqCountry(Country):
    """Pays de la base harmonisée TaxeIneq : seuls diffèrent le package de législation et les fichiers.

    Les sous-classes fixent ``code``, ``legislation_country`` (section de ``raw_data.ini`` et nom du pays
    pour openfisca-ceq), ``iso`` (suffixe de la nomenclature) et ``catalog``.
    """

    legislation_country: str
    iso: str
    # Chemin du taux normal de TVA dans la législation du pays (surchargeable par pays).
    vat_rate = "prelevements_obligatoires.impots_indirects.tva.taux_normal"
    name = "country.name"
    currency = "FCFA"
    survey_year = SURVEY_YEAR
    aggregates = (
        Aggregate("value_added_tax", "aggregate.value_added_tax", sign=-1, group="indirect_taxes"),
        Aggregate("droits_douane", "aggregate.droits_douane", sign=-1, group="indirect_taxes"),
        Aggregate("indirect_taxes", "aggregate.indirect_taxes", sign=-1, group="indirect_taxes"),
        Aggregate("personal_income_tax", "aggregate.personal_income_tax", sign=-1, group="direct_taxes"),
        Aggregate("contributions_pensions", "aggregate.contributions_pensions", sign=-1,
                  group="contributions"),
        Aggregate("direct_transfers", "aggregate.direct_transfers", sign=1, group="direct_transfers"),
        Aggregate("consumption", "aggregate.consumption"),
        Aggregate("disposable_income", "aggregate.disposable_income"),
        Aggregate("consumable_income", "aggregate.consumable_income"),
    )
    income_concepts = (
        IncomeConcept("market_income", "concept.market_income"),
        IncomeConcept("disposable_income", "concept.disposable_income"),
        IncomeConcept("consumable_income", "concept.consumable_income"),
        IncomeConcept("final_income", "concept.final_income"),
    )
    weights = {"household": "household_weight", "person": "person_weight"}  # noqa: RUF012 (contrat Country)
    household_entity = "household"
    people_variable = "number_of_people_per_household"
    # Interface générique (openfisca-policy-app >= 0.2) : variantes et paramètres proposés à l'édition.
    variants = VARIANTS
    # Sections communes (impôts indirects) ; chaque pays ajoute ses impôts directs.
    parameter_sections = (
        ParameterSection("section.vat", (f"{TAX_PARAMETERS}.tva",)),
        ParameterSection("section.customs", (f"{TAX_PARAMETERS}.droits_douane",)),
    )

    # Replis conventionnels des catégories absentes à la date simulée (voir ConventionalFallback).
    conventional_fallbacks: tuple[ConventionalFallback, ...] = ()
    population_exclusions: tuple[PopulationExclusion, ...] = ()
    population_adjustments: tuple[PopulationAdjustment, ...] = ()
    # Reclassements de produits du rail légal (variante « reference »), voir ClassificationOverride.
    classification_overrides: tuple[ClassificationOverride, ...] = ()
    # Valeurs de paramètres du rail de réplication (variante « taxeineq »), voir ParameterConvention.
    replication_conventions: tuple[ParameterConvention | ScaleTypeConvention, ...] = ()

    def __init__(self):
        self._reference_systems = {}
        self._fingerprint = None
        self.applied_fallbacks: list[ConventionalFallback] = []

    # --- systèmes ---------------------------------------------------------------------------------

    def legislation_system(self):
        """Système du pays augmenté du cadre CEQ, sans les postes de consommation (sans données)."""
        from openfisca_ceq_afrique_ouest.ceq_framework import ceq
        from openfisca_ceq_afrique_ouest.survey_scenario import (
            country_tax_benefit_system_class,
        )

        system = country_tax_benefit_system_class(self.legislation_country)()
        # openfisca-senegal le pose lui-même ; openfisca-mali non.
        system.legislation_country = self.legislation_country
        system = ceq(system)
        self.applied_fallbacks = apply_conventional_fallbacks(
            system, self.conventional_fallbacks, self.survey_year)
        return system

    @staticmethod
    def variant(options) -> str:
        variant = getattr(options, "variant", "reference") if options is not None else "reference"
        if variant not in VARIANTS:
            raise ValueError(f"Variante inconnue : {variant!r} (attendu : {', '.join(VARIANTS)}).")
        return variant

    def overrides(self, options=None) -> tuple[ClassificationOverride, ...]:
        return self.classification_overrides if self.variant(options) == "reference" else ()

    def conventions(self, options=None) -> tuple[ParameterConvention | ScaleTypeConvention, ...]:
        return self.replication_conventions if self.variant(options) == "taxeineq" else ()

    def warnings(self, options, language=None) -> list[str]:
        """Limites de la base et conventions de la variante, affichées par l'interface générique."""
        year = self.year(options)
        out = [self.label(key, language, year=year)
               for key in ("warning.data", "warning.poverty", "warning.excises", "warning.behaviour")]
        out += [self.label("warning.override", language, label=o.label, legal=o.legal, tax=o.tax.upper(),
                           expected=o.expected) for o in self.overrides(options)]
        out += [self.label("warning.convention", language, parameter=c.parameter, value=c.value,
                           legal_value=c.legal_value) for c in self.conventions(options)]
        out += [self.label("warning.fallback", language, parameter=f.parameter, fallback=f.fallback)
                for f in self.conventional_fallbacks]
        return out

    def cache_content(self, options, changes: dict[str, float]) -> dict:
        """Clé de cache du moteur, plus les reclassements de la variante (un changement de
        reclassement invalide les résultats en cache)."""
        content = super().cache_content(options, changes)
        content["classification_overrides"] = [override.to_dict() for override in self.overrides(options)]
        content["parameter_conventions"] = [convention.to_dict() for convention in self.conventions(options)]
        return content

    def reference_system(self, options=None):
        """Système de référence complet : législation, cadre CEQ et postes de consommation (lit la
        nomenclature des produits), avec les reclassements du rail légal pour la variante
        ``reference``. Construit une fois par instance et par variante."""
        variant = self.variant(options)
        if variant not in self._reference_systems:
            system = self.legislation_system()
            apply_parameter_conventions(system, self.conventions(options))
            add_consumption_items(system, self.legislation_country, self.overrides(options))
            self._reference_systems[variant] = system
        return self._reference_systems[variant]

    # --- scénario ---------------------------------------------------------------------------------

    def build_scenario(self, options, reform) -> Scenario:
        from openfisca_ceq_afrique_ouest.survey_scenario import (
            CEQSurveyScenario,
            build_ceq_data,
        )

        year = self.year(options)
        system = self.reference_system(options)
        data = build_ceq_data(self.legislation_country, year)
        if reform is None:
            native = CEQSurveyScenario(tax_benefit_system=system, year=year, data=data)
        else:
            native = CEQSurveyScenario(tax_benefit_system=reform(system),
                                       baseline_tax_benefit_system=system, year=year, data=data)
        native.legislation_country = native.data_country = self.legislation_country
        simulations = {BASELINE: native.simulations["baseline"]}
        if reform is not None:
            simulations[REFORM] = native.simulations["reform"]
        extra = {
            "variant": self.variant(options),
            "classification_overrides": [override.to_dict() for override in self.overrides(options)],
            "parameter_conventions": [convention.to_dict() for convention in self.conventions(options)],
            "conventional_fallbacks": [fallback.to_dict() for fallback in self.applied_fallbacks],
            "population_exclusions": [exclusion.to_dict() for exclusion in self.population_exclusions],
            "population_adjustments": [adjustment.to_dict()
                                       for adjustment in self.population_adjustments],
        }
        return Scenario(simulations=simulations, period=str(year), native=native, extra=extra)

    # --- identité des données ---------------------------------------------------------------------

    def data_files(self) -> dict[str, str]:
        """Fichiers lus : revenus et dépenses (section du pays), nomenclature des produits."""
        parser = _survey_manager_config()
        section = self.legislation_country
        files = dict(parser.items(section)) if parser.has_section(section) else {}
        directory = parser.get("ceq", "consumption_items_directory", fallback=None)
        if directory:
            files["nomenclature"] = os.path.join(directory, f"Produits_{self.iso}.xlsx")
        return files

    def data_fingerprint(self, options) -> str:
        """SHA-256 des fichiers de :meth:`data_files` (noms de fichiers et contenus, pas les chemins)."""
        if self._fingerprint is None:
            digest = hashlib.sha256()
            for key, path in sorted(self.data_files().items()):
                digest.update(f"{key}={os.path.basename(path)}:{_sha256(path)}\n".encode())
            self._fingerprint = digest.hexdigest()
        return self._fingerprint



class Senegal(TaxeIneqCountry):
    code = "sn"
    legislation_country = "senegal"
    iso = "SEN"
    catalog = _catalog("Sénégal", "Senegal")
    parameter_sections = TaxeIneqCountry.parameter_sections + (
        ParameterSection("section.income_tax", (
            "prelevements_obligatoires.impots_directs.bareme_impot_progressif",
            "prelevements_obligatoires.impots_directs.abattement_proportionnel")),
    )
    # Décision du 13/12/2026 : rail légal à 18 %, rail TaxeIneq à 10 % (variante « taxeineq »).
    classification_overrides = (
        ClassificationOverride(
            code_coicop="11.1.1.1.1", label="Repas hors domicile", tax="tva",
            expected="taux_reduit", legal="taux_normal",
            source="Taux normal de 18 % : art. 299 du CGI de 1992 réécrit par la loi 2001-07 (puis art. "
                   "369 du CGI 2012). En 2011, le taux de 10 % ne vise que l'hébergement et la "
                   "restauration des établissements d'hébergement touristique agréés (texte instituant "
                   "le 10 % non retrouvé). Seule la feuille Prdts+taxe_SEN de Produits_SEN.xlsx dit 10 % ; "
                   "les feuilles plus anciennes du classeur disent 18 %.",
            effect="Environ 1,1 % de la consommation non durable ; la TVA sur ce poste passe de 10 % "
                   "à 18 % à dépenses TTC fixes. Non traité : la restauration informelle (non-assujettis "
                   "au forfait ou à la CGU) y est taxée comme la formelle."),
    )
    # Décision du 14/12/2026 : un seul openfisca-senegal (>= 0.18 depuis la publication du 14/12, droit corrigé) ; le rail TaxeIneq
    # remet la valeur de la branche ceq.
    replication_conventions = (
        ParameterConvention(
            parameter="prelevements_obligatoires.prelevements_sociaux.maladie.plafond_mensuel",
            start="2011-01-01", stop="2013-02-17", value=250000.0, legal_value=60000.0,
            source="Branche ceq d'openfisca-senegal (7c9b696) : 250 000 dès 2011. Droit (openfisca-senegal "
                   "0.17) : 60 000 jusqu'au 2013-02-18 (décret n° 75-895, lu dans le rapport de présentation "
                   "du décret n° 2012-832), puis 250 000 (arrêté interministériel n° 2159 du 18-02-2013).",
            effect="Cotisation maladie (2 % salarié, 2 % employeur) des salaires mensuels entre 60 000 et "
                   "250 000 FCFA, et par l'inversion, leur salaire brut reconstitué."),
    ) + tuple(
        # Décision du 14/12/2026 (option A) : openfisca-senegal 0.18 lit les barèmes forfaitaires de la CGU
        # d'avant 2013 en montant unique de la tranche atteinte (CGI, art. 77 ter) ; la branche ceq
        # additionnait les montants des tranches atteintes.
        ScaleTypeConvention(
            parameter=f"prelevements_obligatoires.impots_directs.cgu.montants.{scale}",
            value=CUMULATED_BRACKETS, legal_value="single_amount",
            source="Branche ceq d'openfisca-senegal (7c9b696) : barème sans type, lu par openfisca-core en "
                   "montants cumulés. Droit (openfisca-senegal 0.18, ancien CGI art. 77 ter) : montant "
                   "forfaitaire de la seule tranche atteinte.",
            effect="CGU (contribution_globale_unique, formule 2007-2012) des personnes de la catégorie CGU "
                   "au-delà de la 1re tranche, et par l'inversion leur revenu non salarial brut. Mesure du "
                   "14/12/2026 (2011, sans calage) : 310 personnes, CGU pondérée 34,6 Md FCFA cumulée contre "
                   "12,0 Md en tranche unique.")
        for scale in ("revendeurs_ciment_et_denrees_alimentaires", "autres_producteurs_et_revendeurs",
                      "prestataires_service")
    )


class Mali(TaxeIneqCountry):
    code = "ml"
    legislation_country = "mali"
    iso = "MLI"
    catalog = _catalog("Mali", "Mali")
    parameter_sections = TaxeIneqCountry.parameter_sections + (
        ParameterSection("section.income_tax", (
            "prelevements_obligatoires.impots_directs.impot_traitement_salaire",)),
    )
    # Valeurs retenues le 13/12/2026, conventionnelles : en 2011, TVA à 18 % sans taux réduit
    # obligatoire (OMC WT/TPR/S/236, § 70) ; TEC UEMOA à 4 bandes, sans bande à 35 % (§ 61).
    conventional_fallbacks = (
        ConventionalFallback(
            f"{TAX_PARAMETERS}.tva.taux_reduit", f"{TAX_PARAMETERS}.tva.taux_normal",
            "Taux réduit de 5 % en vigueur au 2012-01-01 (loi n° 2011-078) ; avant : taux normal "
            "(OMC WT/TPR/S/236, § 70). Exonération éventuelle des ordinateurs non vérifiée."),
        ConventionalFallback(
            f"{TAX_PARAMETERS}.droits_douane.biens_specifiques",
            f"{TAX_PARAMETERS}.droits_douane.consommation_finale",
            "Bande à 35 % du TEC CEDEAO au 2015-01-01 ; avant : TEC UEMOA à 4 bandes, plafond 20 % "
            "(OMC WT/TPR/S/236, § 61). Classement SH des produits non vérifié."),
    )
    # Diagnostic du 13/12/2026 sur les fichiers bruts INSTAT (EMOP 2011, passages 1 à 4) et le
    # questionnaire du passage 3 ; règle de désignation décidée le 13/12/2026 (conventionnelle).
    population_adjustments = (
        PopulationAdjustment(
            households=148, persons=1_853, weight_share=0.0233,
            rule="Personne de référence désignée parmi les présents : le conjoint de l'ancien chef "
                 "le plus âgé (110 ménages), à défaut le membre le plus âgé (38) ; à égalité, le "
                 "plus petit identifiant. Les autres liens restent codés par rapport à l'ancien chef.",
            reason="Ménages sans personne de référence : aucun membre 01 ni lien « chef » dans le "
                   "fichier de personnes.",
            origin="Fichier brut INSTAT EMOP 2011, passage 3 (Base_Individu_Definitif_P3.dta) : il "
                   "ne garde que les membres présents (M12 = 4) ; un chef décédé, absent ou parti est "
                   "supprimé sans nouvelle personne de référence, et TaxeIneq (2b-gen-inc-data.do) "
                   "reprend le fichier tel quel. Au passage 4, 100 des 145 chefs retrouvés ont "
                   "M12 différent de 4 (décédés 40, partis 32, absents 28), contre 3 % des autres "
                   "chefs ; 45 sont notés présents (cause non expliquée pour eux). Les chefs "
                   "répartis entre plusieurs logements (inscrits là où ils ont dormi) ne sont pas "
                   "surreprésentés (situation de famille comparable à celle des autres chefs). "
                   "Question posée à l'INSTAT.",
            limit="Les revenus de l'ancien chef ne sont pas dans le fichier et ne sont pas imputés : "
                  "les revenus de ces ménages sont ceux des présents au passage 3. Personnes "
                  "désignées : 130 femmes, 18 hommes, âge médian 40 ans, 5 mineurs (de 2 à 17 ans, "
                  "ménages de 1 à 5 personnes)."),
    )
    population_exclusions = (
        PopulationExclusion(
            households=0, persons=23, weight_share=0.0003,
            reason="Personnes au lien de parenté manquant (9 ménages, qui gardent leurs autres "
                   "membres).",
            origin="Fichier TaxeIneq (cov_i_lien_cm manquant) ; non remonté au fichier brut.",
            limit="Somme des poids des personnes 16 037 438,6 contre 16 042 084 (-0,03 %)."),
    )


COUNTRY = Senegal()
MALI = Mali()
