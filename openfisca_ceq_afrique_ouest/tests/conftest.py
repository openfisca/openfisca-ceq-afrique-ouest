"""Tests sans données en CI, tests sur données en local.

Les enquêtes harmonisées (TaxeIneq) et la nomenclature des produits ne sont pas publiques : elles sont lues
hors dépôt par la configuration d'openfisca-data-manager, ex-survey-manager (``raw_data.ini``, sections ``[ceq]`` et une
section par pays). Sans cette configuration, les modules de test qui les lisent dès l'import sont ignorés à
la collecte ; un pays dont les données ou le paquet OpenFisca manquent est sauté, avec la raison.
"""

import configparser
import importlib.util
import os

import pytest

from openfisca_ceq_afrique_ouest import registre_enquetes
from openfisca_ceq_afrique_ouest.config_directory import config_directory

COUNTRY_PACKAGES = {
    "senegal": "openfisca_senegal",
    "mali": "openfisca_mali",
    "cote_d_ivoire": "openfisca_cote_d_ivoire",
}

# Modules de test qui lisent les données dès l'import (directement ou par survey_scenario).
DATA_TEST_MODULES = [
    "test_calibration.py",
    "test_indirect_tax_variables_generator.py",
    "test_input_data.py",
    "test_survey_scenario.py",
    "test_tva_statuts_manquants.py",
    "test_tva_statuts_corriges.py",
]


def _config() -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.read(config_directory() / "raw_data.ini")
    return parser


def missing_data(country: str | None = None) -> str | None:
    """Raison pour laquelle les données manquent (``None`` si elles sont là)."""
    parser = _config()
    if not parser.has_section("ceq"):
        return "raw_data.ini sans section [ceq] (données non publiques)"
    directory = parser.get("ceq", "consumption_items_directory", fallback="")
    if not os.path.isdir(directory):
        return f"nomenclature des produits absente : {directory!r}"
    if country is None:
        return None
    if not parser.has_section(country):
        return f"raw_data.ini sans section [{country}]"
    absent = [path for _, path in parser.items(country) if not os.path.exists(path)]
    return f"fichiers absents : {absent}" if absent else None


def missing_package(country: str) -> str | None:
    package = COUNTRY_PACKAGES.get(country)
    if package and importlib.util.find_spec(package) is None:
        return f"paquet {package} non installé"
    return None


collect_ignore = DATA_TEST_MODULES if missing_data() else []

# --- Régimes d'enquête (Q338 b) ---------------------------------------------------------------------------------
# Chaque test à données est rattaché à l'enquête (pays, vague) qu'il lit ; le marqueur de régime (``reproduction`` ou
# ``ex_post``) vient du registre (``openfisca_ceq_afrique_ouest/registre_enquetes.csv``) : promouvoir une vague, c'est
# changer sa ligne du registre, pas les tests. Voir docs/donnees/regimes.md.

# Enquête de référence (fichiers TaxIneq) de chaque pays : tests paramétrés par ``country`` des modules à données,
# cas types sur données (fixtures ``senegal``, ``mali``, ``cote_d_ivoire`` de test_typical_households).
ENQUETE_DE_REFERENCE = {
    "senegal": "sen-esps-2011",
    "mali": "mli-emop-2011",
    "cote_d_ivoire": "civ-env-2015",
}

# Tests à données rattachés à une enquête : ``module`` (tout le module), ``module::test`` (toutes ses variantes) ou
# ``module::test[id]`` (une variante). La clé la plus précise l'emporte. test_registre_enquetes.py vérifie que chaque
# clé désigne un test qui existe.
TESTS_A_DONNEES = {
    # reproduction : fichiers TaxIneq de l'étude de 2020
    "test_esps_2011_reproduction_taxineq.py": "sen-esps-2011",
    "test_esps_2011_lignage.py::test_lignes_des_do_files": "sen-esps-2011",
    "test_emop_2011_reproduction_taxineq.py": "mli-emop-2011",
    "test_emop_2011_lignage.py::test_lignes_des_do_files": "mli-emop-2011",
    "test_contrat_donnees.py::test_cibles_du_classeur_reel": "mli-emop-2011",
    "test_env_2015_reproduction_taxineq.py": "civ-env-2015",
    "test_env_2015_lignage.py::test_lignes_des_do_files": "civ-env-2015",
    # EHCVM
    "test_ehcvm_revenus_2021_sen.py": "sen-ehcvm-2021",
    "test_ehcvm_produits_sen.py": "sen-ehcvm-2021",
    "test_ehcvm_revenus_2021_mli.py": "mli-ehcvm-2021",
    "test_ehcvm_produits_mli.py": "mli-ehcvm-2021",
    "test_ehcvm_revenus_2021.py::test_garde_civ_2021_par_le_generique": "civ-ehcvm-2021",
    "test_ehcvm_production.py::test_produire_civ_2021_provisoire": "civ-ehcvm-2021",
    "test_ehcvm_produits.py::test_garde_produits[2021]": "civ-ehcvm-2021",
    "test_ehcvm_produits.py::test_garde_produits_sensible_a_une_mutation[2021]": "civ-ehcvm-2021",
    "test_ehcvm_produits.py::test_garde_produits[2018]": "civ-ehcvm-2018",
    "test_ehcvm_produits.py::test_garde_produits_sensible_a_une_mutation[2018]": "civ-ehcvm-2018",
    "test_ehcvm_revenus_2018.py::test_garde_inc_2018": "civ-ehcvm-2018",
    "test_ehcvm_revenus_2018.py::test_garde_inc_2018_sensible_a_une_mutation": "civ-ehcvm-2018",
    "test_ehcvm_revenus_2018_sen.py::test_garde_sen_2018": "sen-ehcvm-2018",
    **{
        f"test_ehcvm_socle.py::test_tables_du_builder_dans_les_collections[{pays}{annee}]": f"{pays}-ehcvm-{annee}"
        for pays in registre_enquetes.PAYS
        for annee in (2018, 2021)
    },
}

FIXTURES_SUR_DONNEES = {"test_typical_households": ENQUETE_DE_REFERENCE}


def enquete_du_test(item) -> str | None:
    """Clé de l'enquête (``sen-ehcvm-2021``) lue par ``item``, ou ``None`` pour un test sans données."""
    module = item.module.__name__.rsplit(".", 1)[-1]
    fichier = module + ".py"
    for cle in (f"{fichier}::{item.name}", f"{fichier}::{item.originalname}", fichier):
        if cle in TESTS_A_DONNEES:
            return TESTS_A_DONNEES[cle]
    callspec = getattr(item, "callspec", None)
    country = callspec.params.get("country") if callspec else None
    if fichier in DATA_TEST_MODULES and country in ENQUETE_DE_REFERENCE:
        return ENQUETE_DE_REFERENCE[country]
    for fixture, enquete in FIXTURES_SUR_DONNEES.get(module, {}).items():
        if fixture in getattr(item, "fixturenames", ()):
            return enquete
    return None


def pytest_configure(config):
    for enquete in registre_enquetes.charger().values():
        config.addinivalue_line(
            "markers", f"{enquete.marqueur}: test sur les données {enquete.cle} (régime {enquete.regime})"
        )


def _marquer_regime(item, enquetes):
    cle = enquete_du_test(item)
    if cle is None:
        return
    if cle not in enquetes:
        raise pytest.UsageError(f"{item.nodeid} : enquête {cle!r} absente de registre_enquetes.csv")
    enquete = enquetes[cle]
    item.add_marker(getattr(pytest.mark, enquete.regime))
    item.add_marker(getattr(pytest.mark, enquete.marqueur))


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    enquetes = registre_enquetes.charger()
    for item in items:
        _marquer_regime(item, enquetes)
        callspec = getattr(item, "callspec", None)
        country = callspec.params.get("country") if callspec else None
        if country is None:
            continue
        # test_input_data lit les fichiers sans le paquet pays.
        needs_package = item.module.__name__.rsplit(".", 1)[-1] != "test_input_data"
        reason = (needs_package and missing_package(country)) or missing_data(country)
        if reason:
            item.add_marker(pytest.mark.skip(reason=f"{country} : {reason}"))


# Variables d'instance publique (lab.env d'un lab sans données) : les tests partent du mode microdonnées, quel que
# soit l'environnement du poste ; ceux qui testent l'instance publique les posent eux-mêmes (monkeypatch).
PUBLIC_INSTANCE_VARIABLES = ("POLICY_APP_MICRODATA", "POLICY_APP_YEAR")


@pytest.fixture(autouse=True, scope="session")
def _without_public_instance_variables():
    with pytest.MonkeyPatch.context() as patch:
        for name in PUBLIC_INSTANCE_VARIABLES:
            patch.delenv(name, raising=False)
        yield
