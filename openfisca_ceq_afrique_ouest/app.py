"""Cœur commun des adaptateurs TaxeIneq (Sénégal, Mali, Côte d'Ivoire) pour openfisca-policy-app (contrat ``Country``).

Les classes pays et leurs points d'entrée vivent depuis le 16/12/2026 dans les dépôts
public-policy-labs/senegal (``public_policy_lab_senegal.app``), public-policy-labs/mali
(``public_policy_lab_mali.app``) et public-policy-labs/cote-divoire (``public_policy_lab_cote_divoire.app``) :
un dépôt par pays. Les adaptateurs importent d'ici ``TaxeIneqCountry``, les types de conventions et
d'ajustements, ``TAX_PARAMETERS``, ``CUMULATED_BRACKETS`` et ``_catalog`` (nom privé, à garder ou à
rendre public avant de le changer). Ce module garde :class:`TaxeIneqCountry`, les
conventions de réplication et les reclassements.

Base : enquêtes harmonisées TaxeIneq du pays, 2011 (Côte d'Ivoire : 2014) ; revenus
``TaxeIneq_inc_harm_<ISO>.dta``, dépenses ``TaxeIneq_prdt_<ISO>.dta``, nomenclature ``Produits_<ISO>.xlsx``
(ISO = SEN, MLI ou CIV), lues hors dépôt par la configuration d'openfisca-data-manager, ex-survey-manager
(``raw_data.ini``, sections ``[ceq]``, ``[senegal]``, ``[mali]`` et ``[cote_d_ivoire]``).
Législation : ``openfisca-senegal`` (>= 0.18), ``openfisca-mali`` (>= 2.4) ou ``openfisca-cote-d-ivoire``,
augmenté du cadre CEQ (:mod:`openfisca_ceq_afrique_ouest.ceq_framework`) et des postes de consommation.

Limites (v0, mise au point) :

- aucun calage (``inflate=False``) : les montants sont ceux de l'enquête, en FCFA 2011 ;
- aucun seuil de pauvreté : le taux de pauvreté vaut ``nan`` ;
- accises ad valorem par produit (décisions Q220 a, Q252 b ; #61), comme le générateur du cœur : taux de la
  colonne d'accise de la nomenclature, et surcharges par produit du cœur (``excise_overrides``) sur les deux
  rails (décision Q431 b). Accises spécifiques (produits pétroliers, alcools au volume) non calculées ;
  Sénégal avant 2013 : 0 (taux à partir du CGI 2012) ;
- deux rails (champ ``variant`` des options) : ``reference``, rail légal par défaut, applique les
  reclassements de :class:`ClassificationOverride` (Sénégal : repas hors domicile à 18 %) ;
  ``taxeineq`` reprend la nomenclature TaxeIneq + surcharges d'accises Q431 b (repas hors domicile à 10 %) et les
  conventions de paramètres de :class:`ParameterConvention` (Sénégal : plafond maladie de 250 000 FCFA
  en 2011, valeur de la branche ``ceq`` ; le droit, à partir d'openfisca-senegal 0.17, dit 60 000) et de
  :class:`ScaleTypeConvention` (Sénégal : barèmes forfaitaires de la CGU lus en montants cumulés comme la
  branche ``ceq`` ; le droit, à partir d'openfisca-senegal 0.18, dit montant de la seule tranche atteinte) ;
- Mali : 148 ménages sans ligne de chef reçoivent une personne de référence désignée parmi les
  présents (``population_adjustments`` de l'adaptateur Mali) ; 23 personnes au lien de parenté manquant
  sont retirées (``population_exclusions``) ;
- la réforme s'applique aux paramètres à partir de l'année simulée (2011) ; les dépenses sont TTC et
  fixes (pas de répercussion sur les prix ni sur les quantités).

Cas types (contrat d'openfisca-policy-app >= 0.9) : :mod:`openfisca_ceq_afrique_ouest.typical_households` ; actifs
pour un pays dont le paquet a un module ``cas_types`` (Sénégal : openfisca-senegal >= 0.20 ; Mali :
openfisca-mali >= 2.5 ; Côte d'Ivoire : openfisca-cote-d-ivoire >= 1.8), désactivés sinon
(l'onglet ne s'affiche pas).

Le module s'importe sans données ni package pays (le registre du moteur le charge) ; les données ne
sont lues que par :meth:`TaxeIneqCountry.reference_system`, :meth:`TaxeIneqCountry.build_scenario` et
:meth:`TaxeIneqCountry.data_fingerprint`.

Points d'entrée (déclarés par les dépôts pays) : ``senegal = "public_policy_lab_senegal.app:COUNTRY"``,
``mali = "public_policy_lab_mali.app:COUNTRY"`` et ``cote-divoire = "public_policy_lab_cote_divoire.app:COUNTRY"``.
"""

from __future__ import annotations

import configparser
import hashlib
import os
from dataclasses import dataclass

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

try:  # openfisca-policy-app >= 0.9 (contrat Cas types)
    from openfisca_policy_app.engine.typical_households import (
        Field,
        Step,
        TypicalHousehold,
        WageAxis,
    )
except ImportError:  # pas de panneau Cas types : les méthodes du contrat sont désactivées
    Field = Step = TypicalHousehold = WageAxis = None

from openfisca_ceq_afrique_ouest import typical_households as typical
from openfisca_ceq_afrique_ouest.config_directory import config_directory
from openfisca_ceq_afrique_ouest.replis import (
    ConventionalFallback,
    apply_conventional_fallbacks,
)
from openfisca_ceq_afrique_ouest.replis import parameter_node as _parameter

#: ``0`` : instance sans microdonnées (lab public, cas types seuls) ; aucune lecture de l'enquête, cascade des cas types
#: arrêtée au revenu disponible. Posée dans le service.env de l'instance (public-policy-labs/deploy).
MICRODATA_VARIABLE = "POLICY_APP_MICRODATA"


def microdata_enabled() -> bool:
    """Faux quand ``POLICY_APP_MICRODATA=0`` (instance publique sans données)."""
    return os.environ.get(MICRODATA_VARIABLE, "1") != "0"


#: Année de législation des cas types d'une instance publique (``POLICY_APP_MICRODATA=0``), posée dans le lab.env de
#: l'instance (public-policy-labs/deploy). Sans effet sur une instance à données, dont l'année est celle de l'enquête.
YEAR_VARIABLE = "POLICY_APP_YEAR"


def public_year() -> int | None:
    """Année de ``POLICY_APP_YEAR`` quand l'instance est sans microdonnées, sinon ``None``."""
    if microdata_enabled():
        return None
    value = os.environ.get(YEAR_VARIABLE, "").strip()
    if not value:
        return None
    if not value.isdigit():
        raise ValueError(f"{YEAR_VARIABLE}={value!r} : année attendue (ex. 2023).")
    return int(value)


TYPICAL_METHODS = ("typical_households", "typical_household_fields", "typical_household", "typical_cascades",
                   "typical_wage", "typical_readings")

SURVEY_YEAR = 2011

TAX_PARAMETERS = "prelevements_obligatoires.impots_indirects"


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
# (nomenclature TaxeIneq + surcharges d'accises Q431 b).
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


def add_consumption_items(system, country: str, overrides=(), excise_overrides=True):
    """Postes de consommation et taxes indirectes par produit, comme
    ``openfisca_ceq...add_coicop_item_to_tax_benefit_system``, avec les reclassements du rail légal.

    Recopie de la fonction d'openfisca-ceq 2.2 (mêmes appels, même ordre) pour insérer les
    reclassements entre la lecture de la nomenclature et la génération des variables ; sans
    reclassement, le résultat est identique (testé sur le Sénégal 2011).

    Accises (Q220 a, #61) : comme le cœur 3.2, colonne d'accise de la nomenclature, et surcharges par
    produit (Q252 b) si ``excise_overrides`` ; ``droits_accises`` alimente ``excise_taxes``. Avec un
    cœur qui retire l'accise avant la douane (``excise_rate_by_code_coicop``, openfisca-ceq#128), le
    dictionnaire des accises lui est aussi passé.
    """
    import inspect

    from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
        build_label_by_code_coicop,
        build_tax_rate_by_code_coicop,
    )
    from openfisca_ceq.tools.indirect_taxation.excise_overrides import (
        apply_excise_overrides,
        load_excise_overrides,
    )
    from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
        excise_by_country,
        excise_parameter_by_code_coicop,
        indirect_tax_by_country,
    )
    from openfisca_ceq.tools.indirect_taxation.variables_generator import (
        generate_ad_valorem_tax_variables,
        generate_depenses_ht_postes_variables,
        generate_excise_variables,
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
    fillna = {"part_importation": 0} if "part_importation" in tax_variables else {}
    if country in excise_by_country:
        excise_column = excise_by_country[country][0]
        tax_variables.append(excise_column)
        fillna[excise_column] = "exonere"
    tax_rate_by_code_coicop = build_tax_rate_by_code_coicop(
        country, tax_variables, fillna=fillna or None, filter_expression=filter_expression)
    tax_rate_by_code_coicop = apply_classification_overrides(tax_rate_by_code_coicop, overrides)
    excise_rate_by_code_coicop = excise_parameter_by_code_coicop(country, tax_rate_by_code_coicop)
    if excise_overrides:
        excise_rate_by_code_coicop = apply_excise_overrides(
            country, tax_rate_by_code_coicop, excise_rate_by_code_coicop, load_excise_overrides(country))
    null_rates = ["exonere"]
    if "excise_rate_by_code_coicop" in inspect.signature(generate_depenses_ht_postes_variables).parameters:
        generate_depenses_ht_postes_variables(system, "tva", tax_rate_by_code_coicop, null_rates=null_rates,
                                              excise_rate_by_code_coicop=excise_rate_by_code_coicop)
        system.douane_hors_accise = True  # lu par typical_households.detail_columns (douane par poste)
    else:
        generate_depenses_ht_postes_variables(system, "tva", tax_rate_by_code_coicop, null_rates=null_rates)
    generate_fiscal_base_variables(system, "tva", tax_rate_by_code_coicop, null_rates)
    generate_tariff_base_variables(system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    generate_ad_valorem_tax_variables(system, "tva", tax_rate_by_code_coicop, null_rates)
    generate_tariff_variables(system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    generate_excise_variables(system, excise_rate_by_code_coicop)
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


def _survey_manager_config() -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.read(config_directory() / "raw_data.ini")
    return parser


def available_survey_years(country: str, parser: configparser.ConfigParser | None = None) -> tuple[int, ...]:
    """Années dont la section ``[<country>]`` de ``raw_data.ini`` porte les deux fichiers de l'enquête
    (``consommation_<année>`` et ``revenus_harmonises_<année>``, voir :func:`openfisca_ceq_afrique_ouest.data.survey_year_of`),
    dans l'ordre croissant. C'est la configuration du déploiement qui décide des enquêtes proposées."""
    parser = parser if parser is not None else _survey_manager_config()
    if not parser.has_section(country):
        return ()
    keys = set(parser.options(country))
    years = {int(key.rsplit("_", 1)[1]) for key in keys
             if key.startswith("consommation_") and key.rsplit("_", 1)[1].isdigit()}
    return tuple(sorted(year for year in years if f"revenus_harmonises_{year}" in keys))


def _year_suffix(key: str) -> int | None:
    suffix = key.rsplit("_", 1)[-1]
    return int(suffix) if "_" in key and suffix.isdigit() else None


#: Nom de l'enquête harmonisée TaxeIneq de référence de chaque pays (étiquette du choix d'enquête) ; les autres
#: années sont des EHCVM recodées au format TaxeIneq (``data.ehcvm``, provisoires).
SURVEY_NAMES = {"senegal": "ESPS-II", "mali": "EMOP", "cote_d_ivoire": "ENV"}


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
        "warning.provisional": ("Enquête {survey} recodée au format TaxeIneq, provisoire : catégorie CGU, secteurs "
                                "d'activité et de calage non observés, transferts publics à zéro ; méthode à "
                                "valider avec les coauteurs de TaxeIneq."),
        "warning.data": ("Base harmonisée TaxeIneq {year}, sans calage : montants de l'enquête, en FCFA {year}. "
                         "Aucun oracle chiffré : les résultats sont des constats de mise au point."),
        "warning.demo_year": "Législation de {year} (cas types au 1er janvier {year}).",
        "link.guide": "Guide de la législation (portail)",
        "link.parameters": "Paramètres de la législation (explorateur)",
        "warning.demo": ("Démonstration sur cas types : aucune enquête n'est branchée (pas d'agrégats ni "
                         "d'indicateurs d'inégalité). Les impôts indirects (TVA, droits de douane) ne sont pas "
                         "imputés : la cascade s'arrête au revenu disponible."),
        "warning.poverty": "Aucun seuil de pauvreté : le taux de pauvreté n'est pas calculé.",
        "warning.excises": "Accises : taux ad valorem par produit seulement ; accises spécifiques (produits pétroliers, alcools au volume) non calculées.",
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
        "warning.provisional": ("{survey} survey recoded into the TaxeIneq format, provisional: CGU category, "
                                "activity and calibration sectors not observed, public transfers set to zero; "
                                "method to be validated with the TaxeIneq co-authors."),
        "warning.data": ("TaxeIneq harmonised data {year}, not calibrated: survey amounts, in {year} FCFA. "
                         "No numerical oracle: results are development findings."),
        "warning.demo_year": "{year} legislation (typical households on 1 January {year}).",
        "link.guide": "Legislation guide (portal, in French)",
        "link.parameters": "Legislation parameters (explorer)",
        "warning.demo": ("Demonstration on typical households: no survey is connected (no aggregates or "
                         "inequality indicators). Indirect taxes (VAT, customs duties) are not imputed: the "
                         "cascade stops at disposable income."),
        "warning.poverty": "No poverty line: the poverty headcount is not computed.",
        "warning.excises": "Excises: ad valorem rates by product only; specific excises (oil products, alcohol by volume) not computed.",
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


# Dossier du guide de la législation sur le portail (tax-benefit.org/<dossier>/fr/), par code du pays.
GUIDES = {"sn": "senegal", "ml": "mali", "ci": "cote-divoire"}


def _catalog(name_fr: str, name_en: str) -> Catalog:
    return Catalog({
        "fr": {"country.name": name_fr, **_TEXTS["fr"], **typical.TEXTS["fr"]},
        "en": {"country.name": name_en, **_TEXTS["en"], **typical.TEXTS["en"]},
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
        self._fingerprints = {}
        self.applied_fallbacks: list[ConventionalFallback] = []
        self._applied_fallbacks = {}  # année d'enquête -> replis appliqués
        self._typical_tables = {}
        self._country_system = None
        self._cases = typical.cases_module(self.legislation_country) if Step is not None else None
        if not microdata_enabled():
            # Sans microdonnées, les impôts indirects ne sont pas dans la cascade : leurs barèmes ne s'éditent pas.
            self.parameter_sections = tuple(s for s in self.parameter_sections
                                            if not all(p.startswith(TAX_PARAMETERS) for p in s.parameters))
        if self._cases is None:  # pas de cas types : l'onglet ne s'affiche pas (contrat non rempli)
            for method in TYPICAL_METHODS:
                setattr(self, method, None)

    # --- enquêtes (choix d'openfisca-policy-app >= 0.15) ----------------------------------------------

    def default_options(self):
        """Options par défaut ; instance publique avec ``POLICY_APP_YEAR`` : législation de cette année."""
        year = public_year()
        return super().default_options() if year is None else self.options_class(year=year)

    @property
    def survey_years(self) -> tuple[int, ...]:
        """Enquêtes proposées : celles que ``raw_data.ini`` déclare (:func:`available_survey_years`), l'enquête de
        référence :attr:`survey_year` comprise. Une seule (cas des déploiements actuels) : pas de choix proposé.
        Instance sans microdonnées : aucun choix d'enquête."""
        if not microdata_enabled():
            return (int(self.survey_year),)
        return tuple(sorted(set(available_survey_years(self.legislation_country)) | {int(self.survey_year)}))

    def survey_dataset_year(self, options=None) -> int:
        """Année de l'enquête lue sous ``options`` (``dataset_year`` d'openfisca-policy-app >= 0.15, sinon
        :attr:`survey_year`). Instance publique avec ``POLICY_APP_YEAR`` : cette année, qui fixe aussi celle des
        replis conventionnels (aucune enquête n'est lue)."""
        year = public_year()
        if year is not None:
            return year
        if options is None:
            return int(self.survey_year)
        dataset_year = getattr(super(), "dataset_year", None)
        return int(dataset_year(options)) if dataset_year is not None else int(self.survey_year)

    def survey_label(self, year: int, language: str | None = None) -> str:
        """``ESPS-II 2011``, ``ENV 2014``… pour l'enquête de référence, ``EHCVM <année>`` pour les autres."""
        if int(year) == int(self.survey_year):
            name = SURVEY_NAMES.get(self.legislation_country, "TaxeIneq")
        else:
            name = "EHCVM"
        return f"{name} {year}"

    def provisional(self, options=None) -> bool:
        """Enquête autre que la base TaxeIneq de référence : EHCVM recodée, provisoire (``data.ehcvm``)."""
        if not microdata_enabled():
            return False
        return self.survey_dataset_year(options) != int(self.survey_year)

    # --- systèmes ---------------------------------------------------------------------------------

    def legislation_system(self, survey_year: int | None = None):
        """Système du pays augmenté du cadre CEQ, sans les postes de consommation (sans données). Les replis
        conventionnels sont ceux qui manquent au 1er janvier de ``survey_year`` (défaut : :attr:`survey_year`)."""
        from openfisca_ceq_afrique_ouest.ceq_framework import ceq
        from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class

        system = country_tax_benefit_system_class(self.legislation_country)()
        # openfisca-senegal le pose lui-même ; openfisca-mali non.
        system.legislation_country = self.legislation_country
        system = ceq(system)
        year = int(self.survey_year if survey_year is None else survey_year)
        self.applied_fallbacks = apply_conventional_fallbacks(system, self.conventional_fallbacks, year)
        self._applied_fallbacks[year] = list(self.applied_fallbacks)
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

    def links(self, language=None) -> list[tuple[str, str]]:
        """Pages du pays hors de l'app, sous « À propos » : guide de la législation du portail et explorateur des
        paramètres (parameters.<code>.tax-benefit.org, en ligne depuis le 30/12/2026). Pays sans page connue : aucun."""
        guide = GUIDES.get(self.code)
        if guide is None:
            return []
        return [(self.label("link.guide", language), f"https://tax-benefit.org/{guide}/fr/"),
                (self.label("link.parameters", language), f"https://parameters.{self.code}.tax-benefit.org/")]

    def warnings(self, options, language=None) -> list[str]:
        """Limites de la base et conventions de la variante, affichées par l'interface générique."""
        if not microdata_enabled():
            # Instance publique : ni base, ni enquête, ni consommation ; seules restent les conventions et les replis
            # de paramètres, qui changent la législation des cas types.
            out = [self.label("warning.demo", language)]
            if public_year() is not None:
                out.append(self.label("warning.demo_year", language, year=self.year(options)))
            out += [self.label("warning.convention", language, parameter=c.parameter, value=c.value,
                               legal_value=c.legal_value) for c in self.conventions(options)]
            fallbacks = self._applied_fallbacks.get(self.survey_dataset_year(options), self.conventional_fallbacks)
            out += [self.label("warning.fallback", language, parameter=f.parameter, fallback=f.fallback)
                    for f in fallbacks]
            return out
        year = self.year(options)
        survey_year = self.survey_dataset_year(options)
        out = [self.label("warning.provisional", language, survey=self.survey_label(survey_year, language))] \
            if self.provisional(options) else []
        out += [self.label(key, language, year=year)
                for key in ("warning.data", "warning.poverty", "warning.excises", "warning.behaviour")]
        out += [self.label("warning.override", language, label=o.label, legal=o.legal, tax=o.tax.upper(),
                           expected=o.expected) for o in self.overrides(options)]
        out += [self.label("warning.convention", language, parameter=c.parameter, value=c.value,
                           legal_value=c.legal_value) for c in self.conventions(options)]
        # Replis effectivement appliqués pour cette enquête quand son système est construit, sinon tous les replis.
        fallbacks = self._applied_fallbacks.get(survey_year, self.conventional_fallbacks)
        out += [self.label("warning.fallback", language, parameter=f.parameter, fallback=f.fallback)
                for f in fallbacks]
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
        ``reference``. Construit une fois par instance, par variante et par enquête."""
        variant = self.variant(options)
        survey_year = self.survey_dataset_year(options)
        key = (variant, survey_year)
        if key not in self._reference_systems:
            system = self.legislation_system(survey_year)
            apply_parameter_conventions(system, self.conventions(options))
            # Sans microdonnées (POLICY_APP_MICRODATA=0) : ni postes de consommation ni nomenclature des produits,
            # dont les cas types de l'instance publique se passent (cascade arrêtée au revenu disponible).
            if microdata_enabled():
                # Surcharges d'accise sur les deux rails, taxeineq compris (Q431 b).
                add_consumption_items(system, self.legislation_country, self.overrides(options))
            self._reference_systems[key] = system
        return self._reference_systems[key]

    # --- scénario ---------------------------------------------------------------------------------

    def build_scenario(self, options, reform) -> Scenario:
        from openfisca_ceq_afrique_ouest.survey_scenario import (
            CEQSurveyScenario,
            build_ceq_data,
        )

        year = self.year(options)
        survey_year = self.survey_dataset_year(options)
        system = self.reference_system(options)
        data = build_ceq_data(self.legislation_country, year, survey_year=survey_year)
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
            "survey_year": survey_year,
            "provisional_survey": self.provisional(options),
            "conventional_fallbacks": [fallback.to_dict()
                                       for fallback in self._applied_fallbacks.get(survey_year, ())],
            "population_exclusions": [exclusion.to_dict() for exclusion in self.population_exclusions],
            "population_adjustments": [adjustment.to_dict()
                                       for adjustment in self.population_adjustments],
        }
        return Scenario(simulations=simulations, period=str(year), native=native, extra=extra)

    # --- cas types (contrat d'openfisca-policy-app >= 0.9, voir typical_households) ---------------------

    @property
    def _flags(self):
        return typical.CASES[self.legislation_country].flags

    def _smig(self, options) -> float:
        """SMIG mensuel du paquet pays au 1er janvier de l'année simulée."""
        if self._country_system is None:
            from openfisca_ceq_afrique_ouest.pays import (
                country_tax_benefit_system_class,
            )

            self._country_system = country_tax_benefit_system_class(self.legislation_country)()
        return self._cases.smig_mensuel(self._country_system, self.year(options))

    def typical_households(self, options, language=None) -> dict:
        smig = self._smig(options)
        return {name: TypicalHousehold(definition["libelle"],
                                       typical.values_from_definition(definition, self._flags),
                                       float(definition["salaires_smig"][0]) * smig)
                for name, definition in self._cases.definitions().items()}

    def typical_household_fields(self, language=None) -> tuple:
        def label(key):
            return self.label(f"typical.field.{key}", language)

        fields = (
            Field("couple", label("couple"), "checkbox", False),
            Field("conjoint_smig", label("conjoint_smig"), "number", 0.0, min=0, max=50, step=0.5),
            Field("nombre_enfants", label("nombre_enfants"), "integer", 0, min=0, max=12),
            Field("pension_smig", label("pension_smig"), "number", 0.0, min=0, max=50, step=0.5),
        )
        statuses = typical.CASES[self.legislation_country].statuses
        if statuses:
            fields += (Field("statut", label("statut"), "select", statuses[0],
                             choices={s: self.label(f"typical.status.{s}", language) for s in statuses}),)
        flags = tuple(Field(key, fr if language != "en" else en, "checkbox", False) for key, fr, en in self._flags)
        return fields + flags

    def typical_household(self, values, options):
        changes = typical.modifications(values, 1.0, self._flags)
        self._cases.valider("cas personnalisé", {"libelle": "", **changes})  # lève ValueError
        normalised = typical.values_from_definition(changes, self._flags)
        return TypicalHousehold("typical.custom_case", normalised, 0.0)

    def typical_wage(self, options):
        return WageAxis("typical.axis", "typical.unit", reference=self._smig(options),
                        reference_label="typical.smig", default_max=10)

    def typical_readings(self, language=None) -> dict:
        return {reading: self.label(f"typical.reading.{reading}", language) for reading in typical.READINGS}

    def _typical_table(self, options, reform=None) -> dict:
        """Ménages de l'enquête pour l'imputation (simulation de la variante, mise en cache sans réforme)."""
        year = self.year(options)
        if reform is not None:
            scenario = self.build_scenario(options, reform)
            return typical.survey_table(scenario.simulations[REFORM], str(year))
        key = (self.variant(options), year, self.survey_dataset_year(options))
        if key not in self._typical_tables:
            scenario = self.build_scenario(options, None)
            self._typical_tables[key] = typical.survey_table(scenario.simulations[BASELINE], str(year))
        return self._typical_tables[key]

    def typical_cascades(self, household, wages, options, reading, reform=None) -> list:
        from openfisca_core.simulation_builder import SimulationBuilder

        if reading not in typical.READINGS:
            raise ValueError(f"Lecture inconnue : {reading!r} (attendu : {', '.join(typical.READINGS)}).")
        year = self.year(options)
        smig = self._smig(options)
        system = self.reference_system(options)
        if reform is not None:
            system = reform(system)
        base = next(iter(self._cases.definitions()))
        situations = [self._cases.situation(base, year, self._country_system,
                                            **typical.modifications(household.values, wage / smig, self._flags))
                      for wage in wages]
        simulation = SimulationBuilder().build_from_entities(system, typical.merged_situation(situations))
        a = typical.household_amounts(simulation, str(year))
        values = household.values
        # Sans microdonnées (instance publique, POLICY_APP_MICRODATA=0) : cascade arrêtée au revenu disponible, sans
        # imputation de la TVA et des droits de douane par les ménages de l'enquête (qui ne sont pas lus).
        shares = typical.impute(self._typical_table(options, reform), 1 + bool(values.get("couple")),
                                int(values.get("nombre_enfants") or 0), True, a["disposable"]) \
            if microdata_enabled() else None
        imputed = f"typical.imputed.{shares['level']}" if shares else None
        cascades = []
        for i in range(len(wages)):
            def step(key, amount, measure="relative", **kwargs):
                return Step(key, f"typical.step.{key}", float(amount), measure, **kwargs)

            employee = (step("employee_pensions", -a["employee_pensions"][i]),
                        step("employee_health", -a["employee_health"][i]))
            steps = []
            if reading == "labour_cost":
                employer = (step("employer_pensions", -a["employer_pensions"][i]),
                            step("employer_health", -a["employer_health"][i]),
                            step("employer_other", -a["employer_other"][i]))
                steps += [step("labour_cost", a["labour_cost"][i] + a["pensions"][i], "absolute"),
                          step("employer_contributions", sum(s.amount for s in employer), components=employer),
                          step("gross", 0.0, "total")]
            else:
                steps.append(step("gross", a["gross_wages"][i] + a["pensions"][i], "absolute"))
            disposable = float(a["disposable"][i])
            steps += [step("employee_contributions", sum(s.amount for s in employee), components=employee),
                      step("income_tax", -a["income_tax"][i]),
                      step("disposable", 0.0, "total")]
            if shares:
                for tax in typical.IMPUTED:
                    # Détail par division COICOP (LAB-07) : mêmes voisins, divisions nulles omises ; la marche
                    # vaut la somme de ses divisions (égale à sa part imputée, par linéarité, à l'arrondi près).
                    parts = tuple(step(key, -shares[key][i] * disposable, imputed=imputed)
                                  for key in typical.detail_keys(shares, tax) if shares[key][i] != 0)
                    amount = sum(s.amount for s in parts) if parts else -shares[tax][i] * disposable
                    steps.append(step(tax, amount, imputed=imputed, components=parts))
                steps.append(step("consumable", 0.0, "total"))
            cascades.append(steps)
        return cascades

    # --- contrat de données (openfisca-policy-app >= 0.12, outils de débogage seulement) ------------------

    def lineage(self, options=None) -> tuple:
        """Lignage des colonnes des enquêtes harmonisées (voir :func:`contrat_donnees.lignage`)."""
        from openfisca_ceq_afrique_ouest.contrat_donnees import lignage

        return lignage(self.legislation_country)

    def targets(self, options=None) -> tuple:
        """Recettes fiscales simulées et consommation finale des ménages (voir :func:`contrat_donnees.cibles`)."""
        from openfisca_ceq_afrique_ouest.contrat_donnees import cibles

        return cibles(self.legislation_country, self.survey_dataset_year(options))

    # --- identité des données ---------------------------------------------------------------------

    def data_files(self, survey_year: int | None = None) -> dict[str, str]:
        """Fichiers lus : revenus et dépenses de l'enquête ``survey_year`` (section du pays ; défaut :
        :attr:`survey_year`), nomenclature des produits. Les clés de la section suffixées par une autre année
        (autre enquête du pays) sont écartées : l'empreinte d'une enquête ne change pas quand on en ajoute une."""
        year = int(self.survey_year if survey_year is None else survey_year)
        parser = _survey_manager_config()
        section = self.legislation_country
        files = {key: path for key, path in (parser.items(section) if parser.has_section(section) else ())
                 if _year_suffix(key) in (None, year)}
        directory = parser.get("ceq", "consumption_items_directory", fallback=None)
        if directory:
            files["nomenclature"] = os.path.join(directory, f"Produits_{self.iso}.xlsx")
        return files

    def data_fingerprint(self, options) -> str | None:
        """SHA-256 des fichiers de :meth:`data_files` de l'enquête lue (noms de fichiers et contenus, pas les
        chemins). ``None`` sans microdonnées (instance publique) : aucune enquête n'est lue, l'app affiche « non
        déclarée » au lieu de l'empreinte du vide (e3b0c442…)."""
        if not microdata_enabled():
            return None
        year = self.survey_dataset_year(options)
        if year not in self._fingerprints:
            digest = hashlib.sha256()
            for key, path in sorted(self.data_files(year).items()):
                digest.update(f"{key}={os.path.basename(path)}:{_sha256(path)}\n".encode())
            self._fingerprints[year] = digest.hexdigest()
        return self._fingerprints[year]
