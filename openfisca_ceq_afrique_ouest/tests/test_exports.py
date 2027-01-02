"""Exports reproductibles (issue #57) sur un scénario factice, sans données."""

import datetime
import json

import numpy as np
import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.results import exports

DECILE = exports.DECILE_VARIABLE


class _Scenario:
    year = 2011
    replis_appliques = ()
    postes_ignores = ("poste_02_1_1",)

    def __init__(self):
        n = 20
        revenu = np.linspace(100.0, 2000.0, n)
        self.arrays = {
            "household_weight": np.full(n, 10.0),
            "number_of_people_per_household": np.full(n, 2.0),
            DECILE: np.repeat(np.arange(1, 11), 2),
            "market_income": revenu,
            "market_income_plus_pensions": revenu,
            "gross_income": revenu * 1.05,
            "disposable_income": revenu * 0.95,
            "consumable_income": revenu * 0.85,
            "final_income": revenu * 0.9,
            "consumption": revenu * 0.8,
            "direct_taxes": revenu * 0.05,
            "indirect_taxes": revenu * 0.1,
            "direct_transfers": np.full(n, 10.0),
            "in_kind_transfers": np.full(n, 20.0),
        }
        self.tax_benefit_system = type("TBS", (), {"variables": {"market_income": None, "poste_01_1_1": None}})()

    def calculate_variable(self, variable, period=None):
        return self.arrays[variable]

    def compute_pivot_table(self, aggfunc, values, index, period, concat_axis=None):
        frame = pd.DataFrame({v: self.arrays[v] * self.arrays["household_weight"] for v in values})
        frame[index] = self.arrays[index]
        return frame.groupby(index).sum()[values]

    def create_data_frame_by_entity(self, variables, index=False):
        assert "poste_01_1_1" not in variables
        return {
            "household": pd.DataFrame({v: self.arrays[v] for v in variables}),
            "person": pd.DataFrame(),
        }


def test_nom_dossier_date():
    assert exports.nom_dossier("mali", "mali", 2011, datetime.date(2026, 12, 28)) == "2026-12-28_mali_mali_2011"


def test_commande_ecrit_bases_tableaux_et_parametres(tmp_path):
    appels = []

    def construire(legislation, **kwargs):
        appels.append((legislation, kwargs))
        return _Scenario()

    dossier = exports.main(
        ["--pays", "mali", "--annee", "2011", "--legislation", "senegal", "--sortie", str(tmp_path), "--sans-graphes"],
        build_scenario=construire,
        lire_recettes=lambda pays, annee: [],
    )
    assert appels == [
        (
            "senegal",
            {"year": 2011, "data_country": "mali", "inflate": False, "survey_year": None, "revenus_depuis_depense": False},
        )
    ]
    assert dossier.parent == tmp_path
    assert dossier.name == exports.nom_dossier("senegal", "mali", 2011)
    fichiers = {chemin.name for chemin in dossier.iterdir()}
    assert fichiers == {
        "menages.csv",
        "inegalites.csv",
        "moyennes_par_decile.csv",
        "incidence_par_decile.csv",
        "coefficients_passage.csv",
        "parametres.json",
    }
    incidence = pd.read_csv(dossier / "incidence_par_decile.csv", index_col=0)
    assert incidence["direct_taxes"].tolist() == pytest.approx([0.05] * 10)
    assert incidence.index.tolist() == list(range(1, 11))
    moyennes = pd.read_csv(dossier / "moyennes_par_decile.csv", index_col=0)
    assert moyennes["population_share_pct"].sum() == pytest.approx(100.0)
    inegalites = pd.read_csv(dossier / "inegalites.csv", index_col=0)
    assert set(inegalites.index) == {"Gini", "Bottom 40 %", "Top 10 %"}
    parametres = json.loads((dossier / "parametres.json").read_text(encoding="utf-8"))
    assert parametres["legislation"] == "senegal"
    assert parametres["postes_ignores"] == ["poste_02_1_1"]
    assert parametres["coefficients_passage"] == "aucune recette publiée pour l'année de l'enquête"
    assert parametres["avertissements"] == []


def test_graphes(tmp_path):
    pytest.importorskip("matplotlib")
    chemins = exports.exporter(_Scenario(), tmp_path / "sortie", variables=["market_income"])
    noms = {chemin.name for chemin in chemins}
    assert {"moyennes_par_decile.png", "incidence_par_decile.png"} <= noms


def test_avertissements_dans_les_exports(tmp_path):
    """Q500 a (#108) : un agrégat non publiable seul est repris dans parametres.json et AVERTISSEMENTS.md."""
    avertissement = {"variable": "other_income", "colonne": "rev_i_autres", "motif": "deux ménages portent 23 %",
                     "source": "#108"}
    dossier = exports.main(
        ["--pays", "mali", "--annee", "2011", "--sortie", str(tmp_path), "--sans-graphes"],
        build_scenario=lambda legislation, **kwargs: _Scenario(),
        lire_recettes=lambda pays, annee: [],
        lire_avertissements=lambda pays, annee: [avertissement],
    )
    parametres = json.loads((dossier / "parametres.json").read_text(encoding="utf-8"))
    assert parametres["avertissements"] == [
        "other_income (rev_i_autres) : non publiable seul ; deux ménages portent 23 % (#108)"]
    assert "non publiable seul" in (dossier / "AVERTISSEMENTS.md").read_text(encoding="utf-8")


def test_registre_des_avertissements():
    from openfisca_ceq_afrique_ouest.contrat_donnees import avertissements

    civ = avertissements("cote_d_ivoire", 2021)
    assert [(a["variable"], a["colonne"]) for a in civ] == [("other_income", "rev_i_autres")]
    assert "23 %" in civ[0]["motif"] and "192,0 Md" in civ[0]["motif"] and "Q500 a" in civ[0]["source"]
    assert avertissements("cote_d_ivoire", 2018) == [] and avertissements("mali", 2011) == []
