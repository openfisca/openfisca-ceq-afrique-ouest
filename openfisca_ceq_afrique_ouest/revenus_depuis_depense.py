"""Revenus construits à partir de la dépense (méthode CEQ des pays à fort informel).

Règle de l'auteur (25/12/2026, posée pour le Maroc, appliquée par roadmap à OUT-06 le 26/12) : dans les pays où
l'enquête mesure bien la dépense et mal le revenu, le revenu disponible est pris égal à la consommation. On remonte
ensuite la chaîne CEQ :

- revenu de marché net = revenu disponible - transferts directs ;
- revenu de marché + pensions = revenu de marché net + impôts directs + cotisations santé et autres ;
- revenu de marché = revenu de marché + pensions - pensions + cotisations retraite.

Les impôts directs, les cotisations et les transferts restent calculés par le modèle pays à partir des revenus
déclarés (salaires, pensions, revenus non salariés) : seuls les agrégats de revenu du ménage changent. Le revenu
consommable et le revenu final se déduisent du revenu disponible comme d'habitude (revenu disponible + subventions
indirectes - impôts indirects). Constat qui motive l'option sur l'EHCVM 2021 du Sénégal : 75,6 % des ménages
déclarent un revenu de marché inférieur à leur consommation, et 216 un revenu négatif
(docs/notes/cas-usage-out06-senegal-2021.md).
"""

from openfisca_ceq.entities import Household
from openfisca_core.model_api import YEAR, Variable


class disposable_income(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Disposable income (= consumption, income built from expenditure)"

    def formula(household, period):
        return household("consumption", period)


class net_market_income(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Net market income (built from expenditure)"

    def formula(household, period):
        return household("disposable_income", period) - household("direct_transfers", period)


class market_income_plus_pensions(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Market income plus net pensions (built from expenditure)"

    def formula(household, period):
        return (
            household("net_market_income", period)
            + household("direct_taxes", period)
            + household("contributions_health", period)
            + household("other_contributions", period)
        )


class market_income(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Market income (built from expenditure)"

    def formula(household, period):
        return (
            household("market_income_plus_pensions", period)
            - household("pensions", period)
            + household("contributions_pensions", period)
        )


VARIABLES = (disposable_income, net_market_income, market_income_plus_pensions, market_income)


def appliquer_revenus_depuis_depense(tax_benefit_system):
    """Remplace, dans ``tax_benefit_system`` (cadre CEQ déjà appliqué), les agrégats de revenu du ménage par leur
    construction à partir de la consommation. Rend les noms des variables remplacées."""
    for variable in VARIABLES:
        tax_benefit_system.update_variable(variable)
    return tuple(variable.__name__ for variable in VARIABLES)
