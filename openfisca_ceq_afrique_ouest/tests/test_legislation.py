"""Système législatif du Sénégal augmenté du cadre CEQ, sans données d'enquête (tourne en CI)."""

import pytest

openfisca_senegal = pytest.importorskip("openfisca_senegal")

from openfisca_ceq_afrique_ouest.ceq_framework import ceq


@pytest.fixture(scope="module")
def system():
    return ceq(openfisca_senegal.CountryTaxBenefitSystem())


def test_variables_ceq(system):
    for name in ("market_income", "disposable_income", "consumable_income", "value_added_tax",
                 "number_of_people_per_household", "household_weight", "person_weight",
                 "statut_matrimonial"):
        assert name in system.variables, name


def test_taux_de_tva_2011(system):
    tva = system.parameters("2011-01-01").prelevements_obligatoires.impots_indirects.tva
    assert tva.taux_normal == pytest.approx(0.18)
    assert tva.taux_reduit == pytest.approx(0.10)
