"""Adaptateur Sénégal de l'app multi-pays, sans données d'enquête (tourne en CI)."""

import pytest

pytest.importorskip("openfisca_policy_app")
pytest.importorskip("openfisca_senegal")

from openfisca_policy_app.engine import Options, cache_key
from openfisca_policy_app.engine.reform import reform_class
from openfisca_policy_app.engine.registry import load_country

from openfisca_ceq_afrique_ouest.app import COUNTRY
from openfisca_ceq_afrique_ouest.tests.conftest import missing_data

# Variables créées avec les postes de consommation (lecture de la nomenclature des produits).
FROM_CONSUMPTION_ITEMS = {"droits_douane", "consumption"}


@pytest.fixture(scope="module")
def legislation():
    # Le système passe par openfisca_ceq, qui lit la section [ceq] de raw_data.ini dès l'import.
    reason = missing_data()
    if reason:
        pytest.skip(reason)
    return COUNTRY.legislation_system()


def test_registre():
    assert load_country("senegal") is COUNTRY
    assert COUNTRY.code == "sn" and COUNTRY.currency == "FCFA" and COUNTRY.survey_year == 2011


def test_catalogue_complet():
    texts = COUNTRY.texts()
    assert texts.missing("en") == []
    keys = {COUNTRY.name} | {a.label for a in COUNTRY.aggregates} | {c.label for c in COUNTRY.income_concepts}
    assert keys <= set(COUNTRY.catalog.keys())
    assert COUNTRY.label("aggregate.value_added_tax", "fr") == "TVA"
    assert COUNTRY.label("aggregate.value_added_tax", "en") == "VAT"


def test_variables_declarees(legislation):
    declared = ({a.variable for a in COUNTRY.aggregates} | {c.variable for c in COUNTRY.income_concepts}
                | set(COUNTRY.weights.values()) | {COUNTRY.people_variable})
    assert declared - FROM_CONSUMPTION_ITEMS <= set(legislation.variables)
    for concept in COUNTRY.income_concepts:
        assert legislation.variables[concept.variable].entity.key == COUNTRY.household_entity


def test_reforme_tva(legislation):
    reform = reform_class({COUNTRY.vat_rate: 0.20}, COUNTRY.survey_year)(legislation)

    def rate(system, instant):
        return system.parameters(instant).prelevements_obligatoires.impots_indirects.tva.taux_normal

    assert rate(reform, "2011-01-01") == pytest.approx(0.20)
    assert rate(reform, "2010-12-31") == pytest.approx(0.18)
    assert rate(legislation, "2011-01-01") == pytest.approx(0.18)   # la référence n'est pas modifiée


def test_cle_de_cache(monkeypatch):
    monkeypatch.setattr(COUNTRY, "_fingerprint", "empreinte-factice")
    options = COUNTRY.default_options()
    assert options == Options(year=2011)
    reference = cache_key(COUNTRY.cache_content(options, {}))
    assert reference == cache_key(COUNTRY.cache_content(Options(year=2011), {}))
    assert reference != cache_key(COUNTRY.cache_content(options, {COUNTRY.vat_rate: 0.2}))


def test_reclassements_du_rail_legal(monkeypatch):
    """Rail légal (variante « reference ») : repas hors domicile à 18 % ; rail « taxeineq » : aucun
    reclassement ; une variante inconnue est refusée ; les deux rails ont des clés de cache différentes."""
    (override,) = COUNTRY.overrides(Options(year=2011))
    assert (override.code_coicop, override.tax, override.expected, override.legal) == (
        "11.1.1.1.1", "tva", "taux_reduit", "taux_normal")
    assert COUNTRY.overrides(Options(variant="taxeineq", year=2011)) == ()
    with pytest.raises(ValueError, match="Variante inconnue"):
        COUNTRY.overrides(Options(variant="wb", year=2011))
    monkeypatch.setattr(COUNTRY, "_fingerprint", "empreinte-factice")
    assert cache_key(COUNTRY.cache_content(Options(year=2011), {})) != cache_key(
        COUNTRY.cache_content(Options(variant="taxeineq", year=2011), {}))


def test_apply_classification_overrides():
    import pandas as pd

    from openfisca_ceq_afrique_ouest.app import apply_classification_overrides

    table = pd.DataFrame({"code_coicop": ["11.1.1.1.1", "1.1.1"], "tva": ["taux_reduit", "taux_normal"]})
    result = apply_classification_overrides(table, COUNTRY.classification_overrides)
    assert result.tva.tolist() == ["taux_normal", "taux_normal"]
    assert table.tva.tolist() == ["taux_reduit", "taux_normal"]   # l'entrée n'est pas modifiée
    with pytest.raises(ValueError, match="attendu"):
        apply_classification_overrides(result, COUNTRY.classification_overrides)
