"""App multipays : accises par produit dans ``add_consumption_items`` (Q220 a, Q252 b ; #61, lacune 4), sans données."""
import pandas as pd
import pytest

try:
    from openfisca_ceq.tools.indirect_taxation import (
        consumption_items_nomenclature as nomenclature,
    )
    from openfisca_ceq.tools.indirect_taxation import excise_overrides
except Exception as error:  # noqa: BLE001 (configuration des nomenclatures absente)
    pytest.skip(f"nomenclatures non configurées : {error}", allow_module_level=True)

from openfisca_ceq import CountryTaxBenefitSystem

from openfisca_ceq_afrique_ouest.app import add_consumption_items

CODES = ["02.2.1", "01.1.1"]


@pytest.fixture
def nomenclature_factice(monkeypatch):
    appels = {}

    def label_by_code_coicop(country, filter_expression=None):
        return pd.DataFrame(
            {"deduplicated_code_coicop": CODES, "label_variable": ["cigarettes", "riz"]}
        ).set_index("deduplicated_code_coicop")

    def tax_rate_by_code_coicop(country, tax_variables, fillna=None, filter_expression=None):
        appels["tax_variables"] = list(tax_variables)
        return pd.DataFrame({
            "code_coicop": CODES,
            "label": ["cigarettes", "riz"],
            "tva": ["normal", "exonere"],
            "droits_douane": ["consommation_finale", "exonere"],
            "part_importation": [0.5, 0.0],
            "taxes_specifiques": ["tabac_cigarettes", "exonere"],
        })

    surcharges = []

    def apply(country, table, excise_rate_by_code_coicop, overrides):
        surcharges.append(country)
        return excise_rate_by_code_coicop

    monkeypatch.setattr(nomenclature, "build_label_by_code_coicop", label_by_code_coicop)
    monkeypatch.setattr(nomenclature, "build_tax_rate_by_code_coicop", tax_rate_by_code_coicop)
    monkeypatch.setattr(excise_overrides, "apply_excise_overrides", apply)
    monkeypatch.setattr(excise_overrides, "load_excise_overrides", lambda country: [])
    return appels, surcharges


@pytest.mark.parametrize("avec_surcharges", [True, False])
def test_accises_generees(nomenclature_factice, avec_surcharges):
    appels, surcharges = nomenclature_factice
    system = add_consumption_items(CountryTaxBenefitSystem(), "senegal", excise_overrides=avec_surcharges)
    assert "taxes_specifiques" in appels["tax_variables"]
    assert "droits_accises" in system.variables
    assert "droits_accises_poste_02_2_1" in system.variables
    assert "droits_accises_poste_01_1_1" not in system.variables
    # Le paramètre excise_overrides=False reste possible ; l'app passe les surcharges sur les deux rails (Q431 b).
    assert surcharges == (["senegal"] if avec_surcharges else [])

