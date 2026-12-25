"""Tests sans données en CI, tests sur données en local.

Les enquêtes harmonisées (TaxeIneq) et la nomenclature des produits ne sont pas publiques : elles sont lues
hors dépôt par la configuration d'openfisca-data-manager, ex-survey-manager (``raw_data.ini``, sections ``[ceq]`` et une
section par pays). Sans cette configuration, les modules de test qui les lisent dès l'import sont ignorés à
la collecte ; un pays dont les données ou le paquet OpenFisca manquent est sauté, avec la raison.
"""

import configparser
import importlib.util
import os
from pathlib import Path

import pytest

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
]


def _config() -> configparser.ConfigParser:
    directory = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    parser = configparser.ConfigParser()
    parser.read(directory / "openfisca-survey-manager" / "raw_data.ini")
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


def pytest_collection_modifyitems(config, items):
    for item in items:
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
