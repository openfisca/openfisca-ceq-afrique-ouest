"""Coefficients de passage par instrument : recette publiée / recette simulée (issue #102 ; Q494 a, Q461 a).

Le cas central des études d'incidence n'est pas calé sur les comptes. Le coefficient de passage est donc affiché à
côté des résultats, et jamais appliqué. Les recettes publiées viennent de
:func:`openfisca_ceq_afrique_ouest.contrat_donnees.recettes_publiees`, qui ne prend jamais une autre année que celle
de l'enquête, sauf pour les enquêtes TaxIneQ où le classeur porte sa propre année. Cette année est rendue dans la
colonne ``annee_publiee``, et ``meme_annee`` la compare à l'année simulée.
"""

import pandas as pd

COLONNES = ["variable", "libelle", "annee_simulee", "annee_publiee", "meme_annee", "simule_md", "publie_md",
            "coefficient", "source", "consulte_le", "note"]


def coefficients_de_passage(survey_scenario, recettes=None):
    """Tableau des coefficients de passage du scénario (une ligne par recette publiée dont la variable existe).

    ``recettes`` : liste de :func:`~openfisca_ceq_afrique_ouest.contrat_donnees.recettes_publiees` (par défaut, celle
    du pays des données et de ``survey_scenario.survey_year``). Tableau vide (colonnes :data:`COLONNES`) sans recette
    publiée ; ``coefficient`` vaut NaN quand le simulé est nul."""
    if recettes is None:
        from openfisca_ceq_afrique_ouest.contrat_donnees import recettes_publiees
        from openfisca_ceq_afrique_ouest.data import survey_year_of

        pays = getattr(survey_scenario, "data_country", None) or survey_scenario.legislation_country
        annee = getattr(survey_scenario, "survey_year", None) or survey_year_of(pays)
        recettes = recettes_publiees(pays, annee)
    if not recettes:
        return pd.DataFrame(columns=COLONNES)
    variables = survey_scenario.tax_benefit_systems["baseline"].variables
    lignes = []
    for recette in recettes:
        if recette["variable"] not in variables:
            continue
        simule = float(survey_scenario.compute_aggregate(recette["variable"], period=survey_scenario.year))
        publie = float(recette["montant"])
        lignes.append({
            "variable": recette["variable"], "libelle": recette["libelle"],
            "annee_simulee": int(survey_scenario.year), "annee_publiee": int(recette["annee"]),
            "meme_annee": int(recette["annee"]) == int(survey_scenario.year),
            "simule_md": simule / 1e9, "publie_md": publie / 1e9,
            "coefficient": publie / simule if simule else float("nan"),
            "source": recette["source"], "consulte_le": recette.get("consulte_le", ""), "note": recette["note"],
        })
    return pd.DataFrame(lignes, columns=COLONNES)
