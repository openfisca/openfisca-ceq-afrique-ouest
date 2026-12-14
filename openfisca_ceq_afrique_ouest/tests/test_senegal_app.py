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


def test_conventions_du_rail_taxeineq():
    """Rail « taxeineq » : plafond maladie de la branche ceq (250 000) en 2011 ; rail légal : valeur
    d'openfisca-senegal (60 000 jusqu'au 2013-02-17, >= 0.17) ; le garde refuse un paquet qui ne porte
    plus la valeur légale attendue (ex. openfisca-senegal 0.16)."""
    from openfisca_senegal import CountryTaxBenefitSystem

    from openfisca_ceq_afrique_ouest.app import _parameter, apply_parameter_conventions

    assert COUNTRY.conventions(Options(year=2011)) == ()
    convention, *_ = COUNTRY.conventions(Options(variant="taxeineq", year=2011))
    system = CountryTaxBenefitSystem(coicop=False)
    plafond = _parameter(system, convention.parameter)
    assert [plafond(date) for date in ("2011-01-01", "2013-02-17", "2013-02-18")] == [60000, 60000, 250000]
    apply_parameter_conventions(system, COUNTRY.replication_conventions)
    assert [plafond(date) for date in ("2010-12-31", "2011-01-01", "2013-02-17", "2013-02-18")] == [
        60000, 250000, 250000, 250000]
    assert plafond.metadata["convention_replication"]["legal_value"] == 60000
    with pytest.raises(ValueError, match="attendu 60000"):
        apply_parameter_conventions(system, COUNTRY.replication_conventions)


@pytest.mark.parametrize("variant", ["reference", "taxeineq"])
def test_tva_par_produit(legislation, variant):
    """Repris de openfisca-senegal (tests/formulas/impots_indirects/tva.yaml, retiré en 0.17 : les postes
    viennent de la nomenclature lue ici) : chaussures (3.2.1) au taux normal de 18 %, charbon de bois
    (4.5.4.1.1, article 1) exonéré ; dépenses TTC de 100 FCFA, 2011 (2016 dans l'original, même taux).
    Les deux rails classent ces produits de la même façon."""
    from openfisca_core.simulations import SimulationBuilder

    system = COUNTRY.reference_system(Options(variant=variant, year=2011))
    simulation = SimulationBuilder().build_from_entities(system, {
        "persons": {"p": {}},
        "households": {"h": {"personne_de_reference": ["p"], "poste_3_2_1": {"2011": 100},
                             "poste_4_5_4_1_1_item_1": {"2011": 100}}},
    })

    def get(variable):
        return float(simulation.calculate(variable, 2011)[0])

    assert get("depenses_ht_poste_3_2_1") == pytest.approx(100 / 1.18, abs=1e-4)
    assert get("tva_taux_normal") == pytest.approx(0.18 * 100 / 1.18, abs=1e-4)
    assert get("depenses_ht_poste_4_5_4_1_1_item_1") == pytest.approx(100, abs=1e-4)
    assert get("depenses_ht_tva_exonere") == pytest.approx(100, abs=1e-4)
    assert get("tva") == pytest.approx(0.18 * 100 / 1.18, abs=1e-4)


def test_convention_cgu_tranches_cumulees():
    """Rail « taxeineq » : barèmes forfaitaires de la CGU (2007-2012) lus en montants cumulés, comme la
    branche ceq ; rail légal (openfisca-senegal >= 0.18) : montant de la seule tranche atteinte. Sous
    openfisca-senegal 0.17 (barème sans type, déjà cumulé), la convention est sans objet et le dit."""
    import importlib.metadata

    import numpy as np

    from openfisca_senegal import CountryTaxBenefitSystem

    from openfisca_ceq_afrique_ouest.app import (
        CUMULATED_BRACKETS,
        ScaleTypeConvention,
        _parameter,
        apply_parameter_conventions,
    )

    conventions = [c for c in COUNTRY.replication_conventions if isinstance(c, ScaleTypeConvention)]
    assert len(conventions) == 3 and all(c.value == CUMULATED_BRACKETS for c in conventions)
    system = CountryTaxBenefitSystem(coicop=False)
    bareme = _parameter(system, "prelevements_obligatoires.impots_directs.cgu.montants.prestataires_service")
    typed = bareme.metadata.get("type") == "single_amount"
    version = tuple(int(x) for x in importlib.metadata.version("openfisca-senegal").split(".")[:2])
    assert typed == (version >= (0, 18))
    # Prestataires de service, ancien CGI art. 77 ter : 10 000 / 20 000 (> 330 000) / 40 000 / 80 000 ...
    revenu = np.array([100000.0, 400000.0, 600000.0])
    legal = bareme("2011-01-01").calc(revenu)
    apply_parameter_conventions(system, COUNTRY.replication_conventions)
    cumule = bareme("2011-01-01").calc(revenu)
    np.testing.assert_array_equal(cumule, [10000, 30000, 70000])
    if typed:
        np.testing.assert_array_equal(legal, [10000, 20000, 40000])
        assert bareme.metadata["convention_replication"]["status"] == "convention de réplication"
    else:
        assert bareme.metadata["convention_replication"]["status"].startswith("sans objet")
    bareme.metadata["type"] = "single_amount_x"
    with pytest.raises(ValueError, match="attendu 'single_amount'"):
        conventions[2].apply(bareme)


def test_interface_hooks():
    """Crochets de l'interface générique (openfisca-policy-app >= 0.2) : variantes, sections, avertissements."""
    pytest.importorskip("openfisca_policy_app.shiny")
    from dataclasses import replace

    from openfisca_ceq_afrique_ouest.app import COUNTRY, VARIANTS

    assert COUNTRY.variants == VARIANTS
    for variant in VARIANTS:
        assert COUNTRY.label(f"variant.{variant}", "fr") != f"variant.{variant}"
    for section in COUNTRY.parameter_sections:
        assert COUNTRY.label(section.label, "en") != section.label
    reference = COUNTRY.warnings(COUNTRY.default_options(), "fr")
    taxeineq = COUNTRY.warnings(replace(COUNTRY.default_options(), variant="taxeineq"), "fr")
    assert any("Repas hors domicile" in w for w in reference) and not any("Repas" in w for w in taxeineq)
    assert any("plafond_mensuel" in w for w in taxeineq) and not any("plafond_mensuel" in w for w in reference)


def test_parameter_sections_exist_in_the_senegal_system(legislation):
    """Les sections de l'interface générique nomment des paramètres du système sénégalais (raw_data.ini [ceq] requis)."""
    from openfisca_policy_app.engine import parameter_node

    system = legislation
    for section in COUNTRY.parameter_sections:
        for path in section.parameters:
            parameter_node(system.parameters, path)
