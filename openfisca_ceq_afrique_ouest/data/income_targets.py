import logging

import pandas as pd
from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
    country_code_by_country,
)

from openfisca_ceq_afrique_ouest.data import config_parser, year_by_country

log = logging.getLogger(__name__)


GROSS_VALUE_ADDED = "VA Totale (LCU)"
HOUSEHOLD_CONSUMPTION = "Conso finale ménages (LCU)"


class CibleAbsente(LookupError):
    """Aucune cible de calage pour ce pays et cette année dans le classeur ``targets_file``."""


def read_target(country, variable, year=None):
    """Cible de calage (FCFA) de ``country`` pour l'année ``year``.

    ``year`` est l'année des DONNÉES (enquête), par défaut celle de :data:`year_by_country` (enquêtes 2011 et 2014).
    Aucune cible d'une autre année n'est prise à la place : le classeur n'a que SEN 2011-2012, MLI 2011 et CIV
    2014-2015, et caler l'EHCVM 2021 sur les comptes 2011 divisait la consommation par 1,34 (tbs-explorer#31).
    Une année absente lève :class:`CibleAbsente`."""
    assert variable in ["gross_value_added", "consumption"]
    target_variable = (
        GROSS_VALUE_ADDED if variable == "gross_value_added" else HOUSEHOLD_CONSUMPTION
    )
    code_country = country_code_by_country[country]
    year = year_by_country[country] if year is None else int(year)
    targets_file = config_parser.get("ceq", "targets_file")

    target = (
        pd.read_excel(targets_file, sheet_name="calage")
        .query("iso == @code_country")
        .query("year == @year")
        .query("DESC_3 == @target_variable")["montant"]
        .copy()
    )
    if len(target) == 0:
        raise CibleAbsente(
            f"Pas de cible « {target_variable} » pour {country} en {year} dans {targets_file} : calage impossible "
            "sur l'année des données (passer des cibles sourcées par ``cibles``)."
        )
    assert len(target) == 1, target
    target = target.values[0] * 1e9
    del code_country, target_variable, year
    log.info(
        f"{variable} target for {country} is {target / 1e9} Billion CFA"
    )
    return target


# if __name__ == "__main__":
#     country = "senegal"
#     for variable in ["gross_value_added", "consumption"]:
#         print(read_target(country, variable))
