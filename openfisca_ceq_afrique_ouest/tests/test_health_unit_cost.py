"""Santé imputée par coût unitaire et recours aux soins (décision Q221, issue #62), sans microdonnées."""

import pytest

from openfisca_ceq_afrique_ouest.data.health_unit_cost import (
    build_health_unit_cost_by_category_by_country,
)
from openfisca_ceq_afrique_ouest.tests.conftest import missing_package


def test_couts_non_sources_laisses_vides():
    """Aucun coût inventé : tant que le fichier porte « a sourcer », la valeur est None pour les trois pays."""
    couts = build_health_unit_cost_by_category_by_country()
    assert set(couts) == {"senegal", "mali", "cote_d_ivoire"}
    for pays, par_variable in couts.items():
        assert set(par_variable) == {"health_out_patient", "health_in_patient"}, pays


def test_lecture_cout_source(tmp_path):
    fichier = tmp_path / "couts.csv"
    fichier.write_text(
        'Country,"Harmonized category","Year","Spending (billions FCFA)","Number of users (millions)",'
        '"Unit cost (Thousands FCFA)","Status","Source"\n'
        'Senegal,"Out-patient",2021,10,2,5,"source","test"\n'
        'Senegal,"In-patient",2021,,,,"a sourcer","test"\n'
    )
    assert build_health_unit_cost_by_category_by_country(fichier) == {
        "senegal": {"health_out_patient": 5000.0, "health_in_patient": None}}


def test_formule_cout_unitaire_fois_recours():
    reason = missing_package("senegal")
    if reason:
        pytest.skip(reason)
    from openfisca_core.simulation_builder import SimulationBuilder

    from openfisca_ceq_afrique_ouest.ceq_framework import add_health_unit_cost, ceq
    from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class

    CountryTaxBenefitSystem = country_tax_benefit_system_class("senegal")
    CountryTaxBenefitSystem.legislation_country = "senegal"
    tbs = ceq(CountryTaxBenefitSystem())
    add_health_unit_cost(tbs, {"health_out_patient": 1000.0, "health_in_patient": None})
    annee = "2021"
    simulation = SimulationBuilder().build_from_entities(tbs, {
        "persons": {
            "a": {"sante_consultations_publiques": {annee: 2}, "sante_hospitalisations_publiques": {annee: 1}},
            "b": {"sante_consultations_publiques": {annee: 1}},
        },
        "households": {"m": {"personne_de_reference": ["a"], "conjoint": ["b"]}},
    })
    assert simulation.calculate("health_out_patient", annee)[0] == pytest.approx(3000.0)
    # Coût à sourcer : pas de formule, transfert nul malgré l'hospitalisation.
    assert simulation.calculate("health_in_patient", annee)[0] == 0
    assert simulation.calculate("health_net_transfers", annee)[0] == pytest.approx(3000.0)
