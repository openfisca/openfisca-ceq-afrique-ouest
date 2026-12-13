"""Règle de désignation d'une personne de référence (sans données)."""

import pandas as pd

from openfisca_ceq_afrique_ouest.data.personne_de_reference import (
    CHEF,
    designer_personne_de_reference,
)

LIENS = ["Chef du menage", "Conjoint du CM", "Enfant du chef/conjoint du CM",
         "Pere/mere du CM/conjoint du CM"]


def _income(rows):
    data = pd.DataFrame(rows, columns=["hh_id", "pers_id", "cov_i_lien_cm", "cov_i_age"])
    data["cov_i_lien_cm"] = pd.Categorical(data["cov_i_lien_cm"], categories=LIENS, ordered=True)
    return data


def test_regle():
    income = _income([
        ("A", "A01", "Chef du menage", 50),       # déjà un chef : inchangé
        ("A", "A02", "Conjoint du CM", 45),
        ("B", "B02", "Conjoint du CM", 30),       # conjoint le plus âgé
        ("B", "B03", "Conjoint du CM", 35),
        ("B", "B04", "Pere/mere du CM/conjoint du CM", 70),
        ("C", "C02", "Enfant du chef/conjoint du CM", 20),  # pas de conjoint : le plus âgé
        ("C", "C03", "Pere/mere du CM/conjoint du CM", 60),
        ("D", "D02", "Enfant du chef/conjoint du CM", 20),  # égalité : plus petit identifiant
        ("D", "D03", "Enfant du chef/conjoint du CM", 20),
        ("E", "E02", None, 40),                   # lien manquant : jamais désigné
        ("E", "E03", "Enfant du chef/conjoint du CM", 10),
    ])
    result, designated = designer_personne_de_reference(income)
    chefs = result.loc[result.cov_i_lien_cm == CHEF, "pers_id"].tolist()
    assert chefs == ["A01", "B03", "C03", "D02", "E03"]
    assert designated.set_index("hh_id").regle.to_dict() == {
        "B": "conjoint le plus âgé", "C": "membre le plus âgé", "D": "membre le plus âgé",
        "E": "membre le plus âgé"}
    assert income.cov_i_lien_cm.eq(CHEF).sum() == 1  # l'entrée n'est pas modifiée
    assert result.cov_i_lien_cm.dtype == income.cov_i_lien_cm.dtype


def test_sans_menage_a_corriger():
    income = _income([("A", "A01", "Chef du menage", 50)])
    result, designated = designer_personne_de_reference(income)
    assert designated.empty and result.equals(income)
