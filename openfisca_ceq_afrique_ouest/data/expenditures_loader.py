import logging

import pandas as pd
import slugify
from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
    build_label_by_code_coicop,
)

from openfisca_ceq_afrique_ouest.data import config_parser, survey_year_of

log = logging.getLogger(__name__)


def build_consumption_items_list(country):
    consumption_items = build_label_by_code_coicop(
        country, additional_variables=["prod_id"]
    )
    try:
        consumption_items.prod_id = (
            consumption_items.prod_id.astype(float).astype(int).astype(str)
        )
    except (ValueError, TypeError):
        consumption_items.prod_id = consumption_items.prod_id.astype(str)
    return consumption_items


def load_expenditures(country, survey_year=None):
    """Dépenses de l'enquête ``survey_year`` de ``country`` (par défaut : :data:`~openfisca_ceq_afrique_ouest.data.year_by_country`)."""
    missing_variables_by_country = {
        "mali": [
            "prix",
            "quantite",
        ],
        "senegal": [
            "prix",
            "quantite",
        ],
    }

    expenditures_variables = ["prod_id", "hh_id", "depense", "quantite", "prix"]
    if country == "cote_d_ivoire":
        expenditures_variables.remove("quantite")
        expenditures_variables.remove("prix")

    year = survey_year_of(country, survey_year)
    expenditures_data_path = config_parser.get(country, f"consommation_{year}")
    expenditures = pd.read_stata(expenditures_data_path)
    try:
        expenditures.prod_id = expenditures.prod_id.astype(int).astype(str)
    except (ValueError, TypeError):
        expenditures.prod_id = expenditures.prod_id.astype(str)

    country_expenditures_variables = set(expenditures_variables).difference(
        set(missing_variables_by_country.get(country, []))
    )

    assert country_expenditures_variables <= set(
        expenditures.columns
    ), f"{country}: missing variables {set(expenditures_variables).difference(set(expenditures.columns))}"

    # Checks
    consumption_items = build_consumption_items_list(country)

    missing_products_in_legislation = set(expenditures.prod_id.unique()).difference(
        set(consumption_items.prod_id.unique())
    )
    if missing_products_in_legislation:
        log.info(
            "Missing product in legislation: \n {}".format(
                
                    expenditures.reset_index()
                    .query("prod_id in @missing_products_in_legislation")
                    .filter(items=["label", "prod_id"])
                    .drop_duplicates()
                
            )
        )

    missing_products_in_expenditures = set(
        consumption_items.prod_id.unique()
    ).difference(set(expenditures.prod_id.unique()))
    if missing_products_in_expenditures:
        log.info(
            "Missing product in expenditures: \n {}".format(
                
                    expenditures.reset_index()
                    .query("prod_id in @missing_products_in_expenditures")
                    .filter(items=["label", "prod_id"])
                    .drop_duplicates()
                
            )
        )

    consumption_items.reset_index(inplace=True)
    if missing_products_in_legislation:
        expenditures = expenditures.query(
            "prod_id not in @missing_products_in_legislation"
        ).copy()

    consumption_items["poste_coicop"] = (
        "poste_"
        + consumption_items.deduplicated_code_coicop.apply(
            lambda x: slugify.slugify(x, separator="_")
        )
    )
    household_expenditures = expenditures.merge(
        consumption_items.reset_index()[["poste_coicop", "prod_id"]],
        on="prod_id",
        how="left",
    )
    household_expenditures = (
        household_expenditures.filter(["hh_id", "poste_coicop", "depense"], axis=1)
        .pivot(index="hh_id", columns="poste_coicop", values="depense")
        .reset_index()
    )

    irregular_columns = [
        column
        for column in household_expenditures.columns
        if (not str(column).startswith("poste_")) and (column != "hh_id")
    ]
    if irregular_columns:
        log.info(
            f"Irregular colums in household expenditures: {irregular_columns}"
        )
    return household_expenditures
