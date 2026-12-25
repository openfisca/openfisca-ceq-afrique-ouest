"""Année d'enquête paramétrable (LAB-24) : les loaders lisent les clés ``*_<année>`` de l'enquête demandée.

Synthétique : aucun fichier de données lu (les clés absentes échouent avant toute lecture). Imports différés :
``expenditures_loader`` charge la nomenclature d'openfisca-ceq, qui lit la section ``[ceq]`` de la configuration
(absente en CI) ; ce cas est alors sauté.
"""

import configparser

import pytest

from openfisca_ceq_afrique_ouest import data


def _charger(nom):
    if nom == "expenditures_loader":
        try:
            from openfisca_ceq_afrique_ouest.data.expenditures_loader import (
                load_expenditures,
            )
        except configparser.Error as erreur:
            pytest.skip(f"configuration openfisca-ceq absente : {erreur}")
        return load_expenditures
    from openfisca_ceq_afrique_ouest.data.income_loader import build_income_dataframes

    return build_income_dataframes


def test_annee_par_defaut_puis_demandee():
    assert data.survey_year_of("senegal") == data.year_by_country["senegal"]
    assert data.survey_year_of("senegal", 2021) == 2021
    assert data.survey_year_of("cote_d_ivoire", "2018") == 2018


@pytest.mark.parametrize("module, cle", [("expenditures_loader", "consommation_2099"),
                                         ("income_loader", "revenus_harmonises_2099")])
def test_les_loaders_lisent_la_cle_de_l_annee_demandee(monkeypatch, module, cle):
    charger = _charger(module)
    parser = configparser.ConfigParser()
    parser.add_section("senegal")
    monkeypatch.setattr(f"openfisca_ceq_afrique_ouest.data.{module}.config_parser", parser)
    with pytest.raises(configparser.NoOptionError, match=cle):
        charger("senegal", 2099)
