"""Coûts unitaires des services publics de santé (décision Q221 de l'auteur, 27/12/2026, issue #62).

Même méthode que l'éducation (``education_unit_cost.py``) : la dépense publique courante d'une catégorie de soins
(ambulatoire, hospitalisation) divisée par le nombre de recours dans l'enquête donne un coût unitaire ; chaque
recours d'un individu à un établissement public vaut ce coût unitaire comme transfert en nature
(``health_out_patient``, ``health_in_patient``).

Les coûts vivent dans ``assets/unit_cost_of_health_public_service_by_country.csv``. Une ligne sans coût unitaire
(statut « a sourcer ») n'est pas inventée : la catégorie reste sans valeur (``None``) et le transfert vaut 0, avec
un avertissement.
"""

import importlib.resources
import logging
import os

import pandas as pd
import slugify

assets_directory = str(importlib.resources.files("openfisca_ceq_afrique_ouest") / "assets")

HEALTH_UNIT_COST_FILE = "unit_cost_of_health_public_service_by_country.csv"

#: Catégorie harmonisée du fichier -> variable CEQ du cœur.
VARIABLE_BY_CATEGORY = {
    "out_patient": "health_out_patient",
    "in_patient": "health_in_patient",
}

log = logging.getLogger(__name__)


def build_health_unit_cost_by_year_by_country(path=None):
    """``{pays: {année: {variable CEQ: coût unitaire en FCFA, ou None si à sourcer}}}`` (décision Q429 a).

    Une ligne par pays, catégorie et année : dépense GHED de l'année N divisée par les recours de l'EHCVM N.
    """
    df = pd.read_csv(path or os.path.join(assets_directory, HEALTH_UNIT_COST_FILE))
    df.columns = [slugify.slugify(column, separator="_") for column in df.columns]
    df["country"] = df.country.apply(lambda x: slugify.slugify(x, separator="_"))
    df["harmonized_category"] = df.harmonized_category.apply(lambda x: slugify.slugify(x, separator="_"))
    inconnues = set(df.harmonized_category) - set(VARIABLE_BY_CATEGORY)
    assert not inconnues, f"Catégories de santé inconnues : {inconnues}"
    result = {}
    for row in df.itertuples():
        cost = row.unit_cost_thousands_fcfa
        result.setdefault(row.country, {}).setdefault(int(row.year), {})[
            VARIABLE_BY_CATEGORY[row.harmonized_category]] = None if pd.isna(cost) else float(cost) * 1000
    return result


def unit_cost_for_year(unit_cost_by_variable_by_year, year):
    """Coûts de l'année ``year`` ; à défaut, ceux de la dernière année antérieure, sinon de la première année
    disponible (avec un avertissement : le coût n'est pas celui de l'année de l'enquête)."""
    if not unit_cost_by_variable_by_year:
        return {}
    years = sorted(unit_cost_by_variable_by_year)
    if year in unit_cost_by_variable_by_year:
        return unit_cost_by_variable_by_year[year]
    earlier = [candidate for candidate in years if candidate < year]
    chosen = earlier[-1] if earlier else years[0]
    log.warning("Coûts unitaires de santé de %s utilisés pour %s (pas de ligne pour cette année)", chosen, year)
    return unit_cost_by_variable_by_year[chosen]


def build_health_unit_cost_by_category_by_country(path=None, year=None):
    """``{pays: {variable CEQ: coût unitaire en FCFA, ou None si à sourcer}}`` pour ``year`` (défaut : la
    dernière année du fichier), voir :func:`unit_cost_for_year`."""
    return {
        country: unit_cost_for_year(by_year, max(by_year) if year is None else year)
        for country, by_year in build_health_unit_cost_by_year_by_country(path).items()
    }
