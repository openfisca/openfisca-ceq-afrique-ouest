"""Coefficients de passage par instrument (issue #102, Q494 a), sur un scénario factice."""

import math
from typing import ClassVar

from openfisca_ceq_afrique_ouest.results.coefficients_passage import (
    COLONNES,
    coefficients_de_passage,
)


class _Scenario:
    year = 2021
    tax_benefit_systems: ClassVar[dict] = {"baseline": type("TBS", (), {"variables": {"value_added_tax": None, "excise_taxes": None}})()}
    aggregats: ClassVar[dict] = {"value_added_tax": 848.1e9, "excise_taxes": 0.0}

    def compute_aggregate(self, variable, period=None):
        return self.aggregats[variable]


def _recette(variable, montant_md, annee=2021):
    return {"variable": variable, "montant": montant_md * 1e9, "annee": annee, "libelle": variable,
            "source": "source", "consulte_le": "2027-01-01", "note": ""}


def test_coefficient_publie_sur_simule():
    table = coefficients_de_passage(_Scenario(), [_recette("value_added_tax", 913.501), _recette("excise_taxes", 252.0),
                                                  _recette("customs_duties", 392.61), _recette("value_added_tax", 1, 2012)])
    assert list(table.columns) == COLONNES
    assert table["variable"].tolist() == ["value_added_tax", "excise_taxes", "value_added_tax"]  # douane non simulée
    assert math.isclose(table.loc[0, "coefficient"], 913.501 / 848.1)
    assert math.isnan(table.loc[1, "coefficient"])  # simulé nul
    assert table["meme_annee"].tolist() == [True, True, False]


def test_sans_recette_publiee():
    table = coefficients_de_passage(object(), [])
    assert table.empty and list(table.columns) == COLONNES
