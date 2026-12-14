"""Adaptateur Mali de l'app multi-pays, sans données d'enquête (tourne en CI)."""

import pytest

pytest.importorskip("openfisca_policy_app")
pytest.importorskip("openfisca_mali")

from openfisca_policy_app.engine import Options, cache_key
from openfisca_policy_app.engine.reform import reform_class
from openfisca_policy_app.engine.registry import load_country

from openfisca_ceq_afrique_ouest.app import MALI
from openfisca_ceq_afrique_ouest.tests.conftest import missing_data

# Variables créées avec les postes de consommation (lecture de la nomenclature des produits).
FROM_CONSUMPTION_ITEMS = {"droits_douane", "consumption"}


@pytest.fixture(scope="module")
def legislation():
    # Le système passe par openfisca_ceq, qui lit la section [ceq] de raw_data.ini dès l'import.
    reason = missing_data()
    if reason:
        pytest.skip(reason)
    return MALI.legislation_system()


def test_registre():
    assert load_country("mali") is MALI
    assert MALI.code == "ml" and MALI.currency == "FCFA" and MALI.survey_year == 2011
    assert MALI.legislation_country == "mali" and MALI.iso == "MLI"


def test_catalogue_complet():
    assert MALI.texts().missing("en") == []
    keys = {MALI.name} | {a.label for a in MALI.aggregates} | {c.label for c in MALI.income_concepts}
    assert keys <= set(MALI.catalog.keys())
    assert MALI.label("country.name", "fr") == "Mali"
    assert MALI.label("aggregate.value_added_tax", "en") == "VAT"


def test_variables_declarees(legislation):
    declared = ({a.variable for a in MALI.aggregates} | {c.variable for c in MALI.income_concepts}
                | set(MALI.weights.values()) | {MALI.people_variable})
    assert declared - FROM_CONSUMPTION_ITEMS <= set(legislation.variables)
    for concept in MALI.income_concepts:
        assert legislation.variables[concept.variable].entity.key == MALI.household_entity


def test_reforme_tva(legislation):
    reform = reform_class({MALI.vat_rate: 0.20}, MALI.survey_year)(legislation)

    def rate(system, instant):
        return system.parameters(instant).prelevements_obligatoires.impots_indirects.tva.taux_normal

    assert rate(reform, "2011-01-01") == pytest.approx(0.20)
    assert rate(reform, "2010-12-31") == pytest.approx(0.18)
    assert rate(legislation, "2011-01-01") == pytest.approx(0.18)   # la référence n'est pas modifiée


def test_cle_de_cache(monkeypatch):
    monkeypatch.setattr(MALI, "_fingerprint", "empreinte-factice")
    options = MALI.default_options()
    assert options == Options(year=2011)
    reference = cache_key(MALI.cache_content(options, {}))
    assert reference != cache_key(MALI.cache_content(options, {MALI.vat_rate: 0.2}))


def test_replis_conventionnels(legislation):
    """Taux absents en 2011 : repli conventionnel tracé, borné à la veille de la valeur légale."""
    assert [f.parameter.rsplit(".", 1)[1] for f in MALI.applied_fallbacks] == [
        "taux_reduit", "biens_specifiques"]
    taxes = legislation.parameters.prelevements_obligatoires.impots_indirects
    assert taxes.tva.taux_reduit("2011-06-30") == pytest.approx(0.18)
    assert taxes.tva.taux_reduit("2012-01-01") == pytest.approx(0.05)
    assert taxes.droits_douane.biens_specifiques("2014-12-31") == pytest.approx(0.20)
    assert taxes.droits_douane.biens_specifiques("2015-01-01") == pytest.approx(0.35)
    trace = taxes.tva.taux_reduit.metadata["repli_conventionnel"]
    assert trace["status"] == "conventionnel" and trace["stop"] == "2011-12-31"
    assert "2011-078" in trace["source"]
    assert taxes.tva.taux_reduit("2010-12-31") is None  # avant l'année simulée : rien n'est inventé


def test_ajustements_et_exclusions_documentes():
    """La désignation d'une personne de référence dans les 148 ménages sans chef et le retrait des
    23 personnes sans lien sont déclarés (effectifs vérifiés sur données dans
    ``test_mali_app_donnees``)."""
    (adjustment,) = MALI.population_adjustments
    assert (adjustment.households, adjustment.persons) == (148, 1_853)
    record = adjustment.to_dict()
    assert record["status"] == "conventionnel"
    assert "passage 3" in record["origin"] and "M12" in record["origin"]
    assert "conjoint" in record["rule"] and "pas imputés" in record["limit"]
    (exclusion,) = MALI.population_exclusions
    assert (exclusion.households, exclusion.persons) == (0, 23)
    assert exclusion.to_dict()["status"] == "retrait documenté, non corrigé"


def test_parameter_sections_exist_in_the_mali_system(legislation):
    """Les sections de l'interface générique nomment des paramètres du système malien (raw_data.ini [ceq] requis)."""
    from openfisca_policy_app.engine import parameter_node

    from openfisca_ceq_afrique_ouest.app import MALI

    system = legislation
    for section in MALI.parameter_sections:
        for path in section.parameters:
            parameter_node(system.parameters, path)
