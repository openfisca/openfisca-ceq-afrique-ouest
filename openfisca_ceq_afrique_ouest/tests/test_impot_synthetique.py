"""Impôt synthétique dans le cadre CEQ (issue #59, Q218 a, Q254 b), sans microdonnées."""

import numpy as np
import pytest

from openfisca_ceq_afrique_ouest.impot_synthetique import (
    TAUX_MARGE_BY_COUNTRY,
    chiffre_affaires_depuis_revenu,
    optional_variables,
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
    menage = next(entity for entity in tbs.entities if not entity.is_person)
    roles = {role.plural or role.key for role in menage.roles}
    reference = "personnes_de_reference" if "personnes_de_reference" in roles else "personne_de_reference"
    situation = {
        "persons": personnes,
        "households": {"m": {reference: [noms[0]], "autres_membres": noms[1:]}},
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


@pytest.fixture(scope="module")
def cote_d_ivoire():
    tbs = tax_benefit_system("cote_d_ivoire")
    if "impot_petits_contribuables" not in tbs.variables:
        pytest.skip("openfisca-cote-d-ivoire < 2.5.0 : pas d'impôt des petits contribuables")
    return tbs


def test_cote_d_ivoire_sans_taux_de_marge():
    """Paramètre explicite non fixé (décision attendue) : pas de repli par le revenu."""
    assert "cote_d_ivoire" in TAUX_MARGE_BY_COUNTRY and TAUX_MARGE_BY_COUNTRY["cote_d_ivoire"] is None
    assert optional_variables("cote_d_ivoire") == {
        "cov_i_chiffre_affaires": "chiffre_affaires", "cov_i_activite_commerciale": "activite_commerciale"}
    assert optional_variables("senegal") == {}


def test_cote_d_ivoire_2014_chiffre_affaires_d_enquete(cote_d_ivoire):
    """2014 : impôt synthétique (CGI art. 77) sur le CA d'enquête ; sans CA, revenu formel seul -> 0 (pas de repli)."""
    year = "2014"
    sim = simuler(cote_d_ivoire, year, {
        "a": {"revenu_non_salarie": {year: 3_000_000}, "chiffre_affaires": {year: 8_500_000}},
        "b": {"revenu_non_salarie": {year: 3_000_000}},
        "c": {"chiffre_affaires": {year: 60_000_000}},  # régime réel
    })
    impot = sim.calculate("impot_petits_contribuables", year)
    assert impot == pytest.approx([368_550, 0, 0])  # 737 100 x 0,5 (test du paquet pays)
    assert sim.calculate("other_taxes", year) == pytest.approx([368_550])
    assert sim.calculate("direct_taxes", year) == pytest.approx(
        sim.calculate("personal_income_tax", year) + 368_550)


def test_cote_d_ivoire_2021_regime_entreprenant(cote_d_ivoire):
    """2021 : TCE (CA <= 5 M) et TEE ; activité non commerciale par défaut (taux « autres activités »)."""
    year = "2021"
    sim = simuler(cote_d_ivoire, year, {
        "a": {"chiffre_affaires": {year: 4_000_000}},
        "b": {"chiffre_affaires": {year: 20_000_000}},
    })
    assert sim.calculate("impot_petits_contribuables", year) == pytest.approx([100_000, 1_000_000])
    assert sim.calculate("other_taxes", year) == pytest.approx([1_100_000])


def test_cote_d_ivoire_2021_commerce(cote_d_ivoire):
    """Q271 a : branche commerce -> taux « commerce » (TCE 2 %, TEE 4 % ; openfisca-cote-d-ivoire 2.5.0)."""
    year = "2021"
    sim = simuler(cote_d_ivoire, year, {
        "a": {"chiffre_affaires": {year: 4_000_000}, "activite_commerciale": {year: True}},
        "b": {"chiffre_affaires": {year: 20_000_000}, "activite_commerciale": {year: True}},
    })
    assert sim.calculate("impot_petits_contribuables", year) == pytest.approx([80_000, 800_000])


def test_cote_d_ivoire_homonyme_impot_synthetique(cote_d_ivoire):
    """openfisca-cote-d-ivoire >= 2.5.0 porte aussi une variable ``impot_synthetique`` (composante d'avant 2021) :
    le branchement par pays somme ``impot_petits_contribuables`` (toutes composantes), jamais l'homonyme malien."""
    from openfisca_ceq_afrique_ouest.impot_synthetique import BRANCHEMENT_BY_COUNTRY

    assert "impot_synthetique" in cote_d_ivoire.variables
    assert BRANCHEMENT_BY_COUNTRY["cote_d_ivoire"]["impot"] == "impot_petits_contribuables"
    assert "impot_petits_contribuables" in cote_d_ivoire.variables["other_taxes"].label
    year = "2021"
    sim = simuler(cote_d_ivoire, year, {"a": {"chiffre_affaires": {year: 4_000_000}}})
    assert sim.calculate("impot_synthetique", year) == pytest.approx([0])  # supprimé en 2021
    assert sim.calculate("other_taxes", year) == pytest.approx([100_000])


def test_env_2015_chiffre_affaires_formels():
    import pandas as pd

    from openfisca_ceq_afrique_ouest.data.env_2015.chiffre_affaires import (
        ajouter_chiffre_affaires,
        chiffre_affaires_par_personne,
        couverture,
    )

    activites = pd.DataFrame({"hhid": [1001.0, 1001.0, 2003.0], "pid": [1.0, 2.0, 1.0],
                              "chiffre_affaire": [8_500_000.0, None, 4_000_000.0]})
    revenus = pd.DataFrame({"pers_id": ["100101", "100102", "200301", "200302"],
                            "rev_i_independants_taxe": [3e6, 1e6, 0.0, None]})
    sortie = ajouter_chiffre_affaires(revenus, chiffre_affaires_par_personne(activites))
    # 200301 : CA d'un indépendant non formel -> 0 ; 200302 absent d'actgenrevenu -> 0
    assert sortie.cov_i_chiffre_affaires.tolist() == [8_500_000.0, 0.0, 0.0, 0.0]
    assert couverture(sortie) == {"formels": 2, "avec_chiffre_affaires": 1, "sans_chiffre_affaires": 1}


def test_env_2015_activite_commerciale():
    """Q271 a : codes 50000 à 52999 d'``f3b_codentreprise`` (vente, réparation de véhicules, commerce de gros et de
    détail) ; restauration (55210) et téléboutiques (64221) hors commerce ; formels seulement."""
    import pandas as pd

    from openfisca_ceq_afrique_ouest.data.env_2015.chiffre_affaires import (
        ajouter_chiffre_affaires,
        chiffre_affaires_par_personne,
        commerce_par_personne,
    )

    activites = pd.DataFrame({"hhid": [1001.0, 1001.0, 2003.0, 2003.0], "pid": [1.0, 2.0, 1.0, 2.0],
                              "chiffre_affaire": [8e6, 2e6, 4e6, 3e6],
                              "f3b_codentreprise": [52460.0, 55210.0, 51310.0, 64221.0]})
    revenus = pd.DataFrame({"pers_id": ["100101", "100102", "200301", "200302", "300101"],
                            "rev_i_independants_taxe": [3e6, 1e6, 0.0, 1e6, 1e6]})
    sortie = ajouter_chiffre_affaires(
        revenus, chiffre_affaires_par_personne(activites), commerce_par_personne(activites))
    # 200301 : commerce mais non formel -> 0 ; 300101 absent d'actgenrevenu -> 0
    assert sortie.cov_i_activite_commerciale.tolist() == [1.0, 0.0, 0.0, 0.0, 0.0]


def test_income_loader_env_2015_sans_afd():
    """Q272 b : sans ``[env_2015] afd`` dans raw_data.ini, avertissement et revenus inchangés ; autres enquêtes
    ignorées."""
    import configparser

    import pandas as pd

    from openfisca_ceq_afrique_ouest.data.income_loader import (
        joindre_chiffre_affaires_env_2015,
    )

    revenus = pd.DataFrame({"pers_id": ["100101"], "rev_i_independants_taxe": [3e6]})
    parser = configparser.ConfigParser()
    with pytest.warns(UserWarning, match="env_2015"):
        sortie = joindre_chiffre_affaires_env_2015(revenus, "cote_d_ivoire", 2014, parser)
    assert list(sortie.columns) == list(revenus.columns)
    parser.read_string("[env_2015]\nafd = /chemin/absent\n")
    with pytest.warns(UserWarning, match="introuvable"):
        joindre_chiffre_affaires_env_2015(revenus, "cote_d_ivoire", 2014, parser)
    assert joindre_chiffre_affaires_env_2015(revenus, "cote_d_ivoire", 2021, parser) is revenus
    assert joindre_chiffre_affaires_env_2015(revenus, "mali", 2014, parser) is revenus
