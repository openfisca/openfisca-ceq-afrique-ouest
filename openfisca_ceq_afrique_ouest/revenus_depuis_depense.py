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

Agrégat de consommation pris comme revenu disponible (décision Q347 a de l'auteur, 30/12/2026, chantier OUT-18) :

- par défaut, ``consumption`` : somme des postes de consommation non durables du fichier produits (cœur
  ``openfisca_ceq``) ; régime de SEN 2021, MLI et CIV, inchangé ;
- pour les enquêtes de :data:`AGREGAT_DISPONIBLE_PAR_ENQUETE` (Sénégal EHCVM 2018), ``consommation_agregat_enquete`` :
  l'agrégat ``dtot`` du fichier ``ehcvm_welfare`` du producteur, pris TEL QUEL (colonne ``cov_m_conso`` du fichier
  revenus harmonisés, voir :func:`~openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2021.consommation`).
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


class consommation_agregat_enquete(Variable):
    """Agrégat de consommation annuel du ménage publié avec l'enquête (EHCVM : ``dtot`` d'``ehcvm_welfare``).

    Lu tel quel dans la colonne ``cov_m_conso`` du fichier revenus harmonisés (une valeur répétée par membre,
    prise une fois par ménage). Pour l'EHCVM 2018 du Sénégal (vérifié ménage par ménage sur les 7 156 ménages,
    ``~/rendus-brouillons/q347/faits.md``) : ``dtot`` = somme des ``depan`` d'``ehcvm_conso`` hors code 152
    « Repas de fêtes et cérémonies », divisée par le déflateur temporel ``def_temp``. Il comprend les achats
    alimentaires et non alimentaires, les repas hors ménage, l'autoconsommation, les dons reçus en nature,
    l'éducation, la santé, les loyers payés, le loyer imputé (806 Md) et la valeur d'usage des biens durables
    (783 Md) ; il exclut les cérémonies, les achats de durables, de terrains et de logements, et les transferts
    versés. Total pondéré : 8 427,7 Md FCFA (somme des postes du fichier produits : 7 152,2 Md). C'est la
    définition du CEQ Handbook (2022, vol. 1, ch. 6, § 4.1) avec la valeur d'usage des durables.
    """

    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Survey consumption aggregate (EHCVM dtot)"


class disposable_income_agregat_enquete(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Disposable income (= survey consumption aggregate dtot, income built from expenditure)"

    def formula(household, period):
        return household("consommation_agregat_enquete", period)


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

#: Agrégat de consommation pris comme revenu disponible, par enquête ``(pays des données, année d'enquête)`` ;
#: absent = ``"consumption"`` (somme des postes). ``"dtot"`` : agrégat du producteur (Q347 a, 30/12/2026).
AGREGAT_DISPONIBLE_PAR_ENQUETE = {("senegal", 2018): "dtot"}


def agregat_disponible(data_country, survey_year):
    """``"dtot"`` ou ``"consumption"`` pour l'enquête ``survey_year`` de ``data_country``."""
    return AGREGAT_DISPONIBLE_PAR_ENQUETE.get((data_country, int(survey_year)), "consumption")


def appliquer_revenus_depuis_depense(tax_benefit_system, agregat="consumption"):
    """Remplace, dans ``tax_benefit_system`` (cadre CEQ déjà appliqué), les agrégats de revenu du ménage par leur
    construction à partir de la consommation. Rend les noms des variables remplacées.

    ``agregat`` : ``"consumption"`` (somme des postes, défaut) ou ``"dtot"`` (agrégat de l'enquête, variable
    d'entrée ``consommation_agregat_enquete``)."""
    if agregat not in ("consumption", "dtot"):
        raise ValueError(f"agrégat inconnu : {agregat!r}")
    for variable in VARIABLES:
        tax_benefit_system.update_variable(variable)
    if agregat == "dtot":
        tax_benefit_system.add_variable(consommation_agregat_enquete)
        # openfisca_core lit les attributs dans le ``__dict__`` propre de la classe et le nom dans ``__name__`` :
        # copie de la classe sous le nom ``disposable_income``.
        attributs = {k: v for k, v in vars(disposable_income_agregat_enquete).items() if not k.startswith("__")}
        disponible = type("disposable_income", (Variable,), attributs)
        tax_benefit_system.update_variable(disponible)
    return tuple(variable.__name__ for variable in VARIABLES)
