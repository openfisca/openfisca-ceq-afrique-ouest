"""Santé imputée par coût unitaire et recours aux soins (décision Q221, issue #62), sans microdonnées."""

import pytest

from openfisca_ceq_afrique_ouest.data.health_unit_cost import (
    build_health_unit_cost_by_category_by_country,
)
from openfisca_ceq_afrique_ouest.tests.conftest import missing_package


def test_couts_sources_ghed_2021():
    """Coûts unitaires 2021 (GHED / recours EHCVM 2021), en FCFA."""
    couts = build_health_unit_cost_by_category_by_country()
    assert couts["senegal"] == {"health_out_patient": pytest.approx(2620), "health_in_patient": pytest.approx(64770)}
    assert couts["mali"] == {"health_out_patient": pytest.approx(410), "health_in_patient": pytest.approx(84800)}
    assert couts["cote_d_ivoire"] == {"health_out_patient": pytest.approx(2470),
                                      "health_in_patient": pytest.approx(28000)}


def test_recours_soins_petit_extrait():
    import pandas as pd

    from openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2021 import (
        SEN_2021,
        recours_soins,
    )

    s03 = pd.DataFrame({
        "s03q05": ["Oui", "Oui", "Non", None],
        "s03q07": ["Poste de santé", "Hôpital/Clinique privée", None, None],
        "s03q19": ["Non", "Oui", "Oui", "Oui"],
        "s03q20": [None, 2.0, 3.0, None],
        "s03q23": [None, "Hôpital national", "Hôpital/Clinique privée", "Autre public( Y compris maternite rural)"],
    })
    r = recours_soins(SEN_2021, s03)
    assert r["cov_i_sante_consult_publiques"].tolist() == [12.0, 0.0, 0.0, 0.0]
    assert r["cov_i_sante_hospit_publiques"].tolist() == [0.0, 2.0, 0.0, 1.0]


def test_colonnes_sante_noms_stata():
    """Noms de 32 caractères au plus : ``to_stata`` tronquerait un nom plus long, que le chargeur ne retrouverait
    plus (santé nulle sans erreur, constaté sur la production Sénégal 2021 du 28/12)."""
    from openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2021 import COLONNES_SANTE
    from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
        optional_person_variable_by_harmonized_variable,
    )

    assert set(COLONNES_SANTE) == set(optional_person_variable_by_harmonized_variable)
    assert all(len(colonne) <= 32 for colonne in COLONNES_SANTE)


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
    # Coût None : la formule posée par ceq() (coût sénégalais du fichier) reste en place.
    assert simulation.calculate("health_in_patient", annee)[0] == pytest.approx(64770.0)
    assert simulation.calculate("health_net_transfers", annee)[0] == pytest.approx(67770.0)


def test_cout_de_l_annee_de_l_enquete(tmp_path):
    """Q429 a : une ligne par année ; à défaut, la dernière année antérieure, sinon la première."""
    from openfisca_ceq_afrique_ouest.data.health_unit_cost import (
        build_health_unit_cost_by_year_by_country,
        unit_cost_for_year,
    )

    fichier = tmp_path / "couts.csv"
    fichier.write_text(
        'Country,"Harmonized category","Year","Spending (billions FCFA)","Number of users (millions)",'
        '"Unit cost (Thousands FCFA)","Status","Source"\n'
        'Senegal,"Out-patient",2018,10,2,1,"source","test"\n'
        'Senegal,"Out-patient",2021,10,2,5,"source","test"\n'
    )
    par_annee = build_health_unit_cost_by_year_by_country(fichier)["senegal"]
    assert unit_cost_for_year(par_annee, 2018) == {"health_out_patient": 1000.0}
    assert unit_cost_for_year(par_annee, 2019) == {"health_out_patient": 1000.0}
    assert unit_cost_for_year(par_annee, 2011) == {"health_out_patient": 1000.0}
    assert unit_cost_for_year(par_annee, 2024) == {"health_out_patient": 5000.0}
    assert build_health_unit_cost_by_category_by_country(fichier) == {"senegal": {"health_out_patient": 5000.0}}


def test_couts_senegal_2018():
    from openfisca_ceq_afrique_ouest.data.health_unit_cost import (
        build_health_unit_cost_by_year_by_country,
    )

    couts = build_health_unit_cost_by_year_by_country()
    assert couts["senegal"][2018] == {"health_out_patient": pytest.approx(1552),
                                      "health_in_patient": pytest.approx(85871)}
    assert couts["cote_d_ivoire"][2018] == {"health_out_patient": pytest.approx(3743),
                                            "health_in_patient": pytest.approx(28580)}


def test_formule_cout_par_annee():
    reason = missing_package("senegal")
    if reason:
        pytest.skip(reason)
    from openfisca_core.simulation_builder import SimulationBuilder

    from openfisca_ceq_afrique_ouest.ceq_framework import add_health_unit_cost, ceq
    from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class

    CountryTaxBenefitSystem = country_tax_benefit_system_class("senegal")
    CountryTaxBenefitSystem.legislation_country = "senegal"
    tbs = ceq(CountryTaxBenefitSystem())
    add_health_unit_cost(tbs, {2018: {"health_out_patient": 100.0, "health_in_patient": None},
                               2021: {"health_out_patient": 1000.0, "health_in_patient": None}})
    valeurs = {}
    for annee in ("2018", "2021"):
        simulation = SimulationBuilder().build_from_entities(tbs, {
            "persons": {"a": {"sante_consultations_publiques": {annee: 2}}},
            "households": {"m": {"personne_de_reference": ["a"]}},
        })
        valeurs[annee] = float(simulation.calculate("health_out_patient", annee)[0])
    assert valeurs == {"2018": 200.0, "2021": 2000.0}
