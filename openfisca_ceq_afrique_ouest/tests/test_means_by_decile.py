"""Moyennes par habitant et par décile (sans données)."""

from types import SimpleNamespace

import numpy as np
import pytest

from openfisca_ceq_afrique_ouest.results.inequality import means_by_decile


def scenario(arrays):
    return SimpleNamespace(
        year=2011,
        calculate_variable=lambda variable, period: np.asarray(arrays[variable], dtype=float),
    )


def test_moyennes_par_decile():
    arrays = {
        "number_of_people_per_household": [2, 1, 4, 0],
        "household_weight": [1.0, 3.0, 0.5, 2.0],
        "decile": [1, 1, 2, 2],
        "consumption": [10.0, 9.0, 40.0, 5.0],
        "disposable_income": [20.0, 6.0, 80.0, 0.0],
    }
    table = means_by_decile(
        scenario(arrays),
        variables=["consumption", "disposable_income"],
        decile_variable="decile",
    )
    # Décile 1 : par tête 5 (poids 2) et 9 (poids 3) ; décile 2 : 10 (poids 2), ménage vide (poids 0).
    assert table.loc[1, "consumption"] == pytest.approx((5 * 2 + 9 * 3) / 5)
    assert table.loc[2, "consumption"] == pytest.approx(10.0)
    assert table.loc[1, "disposable_income"] == pytest.approx((10 * 2 + 6 * 3) / 5)
    assert table["population_share_pct"].tolist() == pytest.approx([500 / 7, 200 / 7])
    # La moyenne des déciles, pondérée par leur population, est la moyenne par habitant
    # (un ménage sans personne ne compte pas).
    total = (10.0 * 1.0 + 9.0 * 3.0 + 40.0 * 0.5) / 7
    assert (table["consumption"] * table["population_share_pct"] / 100).sum() == pytest.approx(total)
