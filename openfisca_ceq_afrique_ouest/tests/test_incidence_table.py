"""incidence_table transmet ``digits`` et ``period`` à ses appels par impôt (scénario factice, sans données)."""

import pandas as pd

from openfisca_ceq_afrique_ouest.results.inequality import incidence_table


class _Scenario:
    year = 2021

    def __init__(self):
        self.periodes = []

    def compute_pivot_table(self, aggfunc, values, index, period, concat_axis):
        self.periodes.append(period)
        return pd.DataFrame({"a": [1.0, 2.0], "b": [1.0, 1.0], "revenu": [3.0, 7.0]}, index=[1, 2])[values]


def test_digits_et_period_transmis():
    scenario = _Scenario()
    table = incidence_table(scenario, "revenu", ["a", "b"], by_variable="decile", period=2018, digits=4)
    assert table["a"].tolist() == [0.3333, 0.2857]
    assert table["b"].tolist() == [0.3333, 0.1429]
    assert scenario.periodes == [2018, 2018]
