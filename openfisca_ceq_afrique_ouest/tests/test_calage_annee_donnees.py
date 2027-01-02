"""Calage : cibles de l'année des données, jamais celles d'une autre année (tbs-explorer#31, Q494 a)."""

import configparser

import pandas as pd
import pytest

try:  # la nomenclature d'openfisca-ceq lit la section [ceq] de raw_data.ini dès l'import (absente en CI)
    from openfisca_ceq_afrique_ouest.data import income_targets
    from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario
except configparser.Error as erreur:
    pytest.skip(f"configuration [ceq] absente : {erreur}", allow_module_level=True)


@pytest.fixture
def classeur(tmp_path, monkeypatch):
    fichier = tmp_path / "cibles.xlsx"
    lignes = [
        {"iso": "SEN", "year": 2011, "DESC_3": income_targets.GROSS_VALUE_ADDED, "montant": 7595.151},
        {"iso": "SEN", "year": 2011, "DESC_3": income_targets.HOUSEHOLD_CONSUMPTION, "montant": 7129.7572},
    ]
    pd.DataFrame(lignes).to_excel(fichier, sheet_name="calage", index=False)
    parser = configparser.ConfigParser()
    parser["ceq"] = {"targets_file": str(fichier)}
    monkeypatch.setattr(income_targets, "config_parser", parser)
    return fichier


def test_cible_de_l_annee_des_donnees(classeur):
    assert income_targets.read_target("senegal", "consumption") == pytest.approx(7129.7572e9)
    assert income_targets.read_target("senegal", "consumption", 2011) == pytest.approx(7129.7572e9)


def test_pas_de_cible_d_une_autre_annee(classeur):
    """L'EHCVM 2021 n'est plus calée sur les comptes 2011 (consommation × 0,746 avant le correctif)."""
    with pytest.raises(income_targets.CibleAbsente):
        income_targets.read_target("senegal", "consumption", 2021)
    with pytest.raises(income_targets.CibleAbsente):
        income_targets.read_target("senegal", "gross_value_added", 2021)


def test_calage_hors_cas_central():
    """Q494 a : aucun calage par défaut (cas central des études d'incidence)."""
    import inspect

    parametres = inspect.signature(build_ceq_survey_scenario).parameters
    assert parametres["inflate"].default is False
    assert parametres["cibles_calage"].default is None
