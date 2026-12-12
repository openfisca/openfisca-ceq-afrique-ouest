"""Adaptateur Sénégal pour openfisca-policy-app (contrat ``Country``).

Base : enquête harmonisée TaxeIneq du Sénégal, 2011 (revenus ``TaxeIneq_inc_harm_SEN.dta``, dépenses
``TaxeIneq_prdt_SEN.dta``, nomenclature ``Produits_SEN.xlsx``), lue hors dépôt par la configuration
d'openfisca-survey-manager (``raw_data.ini``). Législation : ``openfisca-senegal`` (branche ``ceq``)
augmenté du cadre CEQ (:mod:`openfisca_ceq_afrique_ouest.ceq_framework`) et des postes de consommation.

Limites (v0, mise au point) :

- aucun calage (``inflate=False``) : les montants sont ceux de l'enquête, en FCFA 2011 ;
- aucun seuil de pauvreté : le taux de pauvreté vaut ``nan`` ;
- la réforme s'applique aux paramètres à partir de l'année simulée (2011) ; les dépenses sont TTC et
  fixes (pas de répercussion sur les prix ni sur les quantités).

Le module s'importe sans données (le registre du moteur le charge) ; les données ne sont lues que par
:meth:`Senegal.reference_system`, :meth:`Senegal.build_scenario` et :meth:`Senegal.data_fingerprint`.

Point d'entrée : ``senegal = "openfisca_ceq_afrique_ouest.app:COUNTRY"``.
"""

from __future__ import annotations

import configparser
import hashlib
import os
from pathlib import Path

from openfisca_policy_app.engine import (
    Aggregate,
    Catalog,
    Country,
    IncomeConcept,
    Scenario,
)
from openfisca_policy_app.engine.country import BASELINE, REFORM

LEGISLATION_COUNTRY = "senegal"
SURVEY_YEAR = 2011
VAT_RATE = "prelevements_obligatoires.impots_indirects.tva.taux_normal"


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


class Senegal(Country):
    code = "sn"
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
    catalog = Catalog({
        "fr": {
            "country.name": "Sénégal",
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
            "country.name": "Senegal",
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
    })

    def __init__(self):
        self._reference_system = None
        self._fingerprint = None

    # --- systèmes ---------------------------------------------------------------------------------

    def legislation_system(self):
        """Système sénégalais augmenté du cadre CEQ, sans les postes de consommation (sans données)."""
        from openfisca_senegal import CountryTaxBenefitSystem

        from openfisca_ceq_afrique_ouest.ceq_framework import ceq

        return ceq(CountryTaxBenefitSystem())

    def reference_system(self):
        """Système de référence complet : législation, cadre CEQ et postes de consommation (lit la
        nomenclature des produits). Construit une fois par instance."""
        if self._reference_system is None:
            from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
                add_coicop_item_to_tax_benefit_system,
            )

            system = self.legislation_system()
            add_coicop_item_to_tax_benefit_system(system, LEGISLATION_COUNTRY)
            self._reference_system = system
        return self._reference_system

    # --- scénario ---------------------------------------------------------------------------------

    def build_scenario(self, options, reform) -> Scenario:
        from openfisca_ceq_afrique_ouest.survey_scenario import (
            CEQSurveyScenario,
            build_ceq_data,
        )

        year = self.year(options)
        system = self.reference_system()
        data = build_ceq_data(LEGISLATION_COUNTRY, year)
        if reform is None:
            native = CEQSurveyScenario(tax_benefit_system=system, year=year, data=data)
        else:
            native = CEQSurveyScenario(tax_benefit_system=reform(system),
                                       baseline_tax_benefit_system=system, year=year, data=data)
        native.legislation_country = native.data_country = LEGISLATION_COUNTRY
        simulations = {BASELINE: native.simulations["baseline"]}
        if reform is not None:
            simulations[REFORM] = native.simulations["reform"]
        return Scenario(simulations=simulations, period=str(year), native=native)

    # --- identité des données ---------------------------------------------------------------------

    def data_files(self) -> dict[str, str]:
        """Fichiers lus : revenus et dépenses (section ``[senegal]``), nomenclature des produits."""
        parser = _survey_manager_config()
        files = dict(parser.items(LEGISLATION_COUNTRY)) if parser.has_section(LEGISLATION_COUNTRY) else {}
        directory = parser.get("ceq", "consumption_items_directory", fallback=None)
        if directory:
            files["nomenclature"] = os.path.join(directory, "Produits_SEN.xlsx")
        return files

    def data_fingerprint(self, options) -> str:
        """SHA-256 des fichiers de :meth:`data_files` (noms de fichiers et contenus, pas les chemins)."""
        if self._fingerprint is None:
            digest = hashlib.sha256()
            for key, path in sorted(self.data_files().items()):
                digest.update(f"{key}={os.path.basename(path)}:{_sha256(path)}\n".encode())
            self._fingerprint = digest.hexdigest()
        return self._fingerprint


COUNTRY = Senegal()
