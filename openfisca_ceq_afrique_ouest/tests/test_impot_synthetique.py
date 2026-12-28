"""Impôt synthétique dans le cadre CEQ (issue #59, Q218 a, Q254 b), sans microdonnées."""

import numpy as np
import pytest

from openfisca_ceq_afrique_ouest.impot_synthetique import (
    TAUX_MARGE_BY_COUNTRY,
    chiffre_affaires_depuis_revenu,
)
from openfisca_ceq_afrique_ouest.tests.conftest import missing_package


def test_chiffre_affaires_depuis_revenu():
    ca = chiffre_affaires_depuis_revenu(np.array([0.0, -10.0, 308_000.0]), 0.308)
    assert ca.tolist() == pytest.approx([0.0, 0.0, 1_000_000.0])


def tax_benefit_system(country):
    from openfisca_ceq_afrique_ouest.ceq_framework import ceq
    from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class

    if missing_package(country):
        pytest.skip(missing_package(country))
    CountryTaxBenefitSystem = country_tax_benefit_system_class(country)
    CountryTaxBenefitSystem.legislation_country = country
    return ceq(CountryTaxBenefitSystem())


def simuler(tbs, year, personnes):
    from openfisca_core.simulations import SimulationBuilder

    noms = list(personnes)
    situation = {
        "persons": personnes,
        "households": {"m": {"personne_de_reference": [noms[0]], "autres_membres": noms[1:]}},
    }
    return SimulationBuilder().build_from_entities(tbs, situation)


@pytest.fixture(scope="module")
def mali():
    tbs = tax_benefit_system("mali")
    if "impot_synthetique" not in tbs.variables:
        pytest.skip("openfisca-mali < 3.3.0 : pas d'impôt synthétique")
    return tbs


def test_mali_2011_repli_taux_marge(mali):
    """Revenu formel 3 M FCFA -> CA 3 M / 0,308 = 9,74 M FCFA -> grille des commerçants de 2008 (2011)."""
    year = "2011"
    sim = simuler(mali, year, {
        "formel": {"revenu_non_salarie": {year: 3_000_000}},
        "informel": {"revenu_informel_non_salarie": {year: 3_000_000}},
    })
    ca = sim.calculate("chiffre_affaires_annuel_ht", year)
    assert ca == pytest.approx([3_000_000 / TAUX_MARGE_BY_COUNTRY["mali"], 0.0])
    impot = sim.calculate("impot_synthetique", year)
    assert impot[0] > 0 and impot[1] == 0
    assert sim.calculate("other_taxes", year) == pytest.approx([impot.sum()])
    assert sim.calculate("direct_taxes", year) == pytest.approx(
        sim.calculate("personal_income_tax", year) + impot.sum())


def test_mali_chiffre_affaires_d_enquete_prime(mali):
    """Un chiffre d'affaires fourni (enquête brute) remplace le repli ; 2021 : 3 % du CA HT sous le plafond."""
    year = "2021"
    sim = simuler(mali, year, {
        "a": {"revenu_non_salarie": {year: 3_000_000}, "chiffre_affaires_annuel_ht": {year: 20_000_000}},
        "b": {"chiffre_affaires_annuel_ht": {year: 60_000_000}},  # au-dessus du plafond : régime réel
    })
    assert sim.calculate("impot_synthetique", year) == pytest.approx([600_000, 0])


def test_cote_d_ivoire_inchange():
    tbs = tax_benefit_system("cote_d_ivoire")
    if "impot_synthetique" in tbs.variables:
        pytest.skip("barème ivoirien présent : branchement à écrire (taux de marge CIV)")
    assert "chiffre_affaires_annuel_ht" not in tbs.variables
    assert tbs.variables["other_taxes"].formulas == {} or not tbs.variables["other_taxes"].formulas
