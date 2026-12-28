"""Impôt synthétique (impôt des petits contribuables) dans le cadre CEQ (issue #59, décisions Q218 a et Q254 b).

Champ : les non-salariés que l'enquête dit formels (``rev_i_independants_taxe``, variable du modèle
``revenu_non_salarie``) ; les informels (``revenu_informel_non_salarie``) ne paient pas l'impôt.

Assiette (Q254 b) : le chiffre d'affaires annuel de l'enquête brute là où il existe, colonne harmonisée facultative
``cov_i_chiffre_affaires`` (voir :data:`optional_person_variable_by_harmonized_variable`). Sinon, repli : le revenu non
salarial formel converti en chiffre d'affaires par un taux de marge (bénéfice / chiffre d'affaires),
:data:`TAUX_MARGE_BY_COUNTRY`.

Pays : le Mali seulement (openfisca-mali >= 3.3.0 porte ``impot_synthetique`` et ses entrées). La Côte d'Ivoire
suivra quand openfisca-cote-d-ivoire portera le barème. Le branchement est conditionnel : sans la variable
``impot_synthetique`` dans le système socio-fiscal du pays, rien ne change.

Classement CEQ : ``other_taxes`` (autres impôts directs), car ``personal_income_tax`` reste l'impôt sur les
traitements et salaires (``impot_revenu``). ``direct_taxes`` les somme tous deux.

Avertissements (docs/pipeline.md, section « Impôt synthétique ») :

- Mali 2011 (EMOP, fichier TaxIneq) : aucun chiffre d'affaires dans l'enquête (vérifié dans les cinq fichiers
  livrés) ; l'assiette est donc reconstituée par le taux de marge ; tous les assujettis sont traités en
  commerçants (grille par chiffre d'affaires, ou tarif des revendeurs sous le bas de la grille) : le tarif des
  artisans par nombre d'ouvriers n'est pas appliqué (activité et effectif non repris dans le fichier harmonisé ;
  ``w15`` et ``w19`` de la base P3 les porteraient) ; première année d'activité non observée (sans effet avant
  2014).
- Le taux de marge est une médiane d'enquête, pas une donnée fiscale : il ne dit rien de la sous-déclaration du
  chiffre d'affaires ni du non-recouvrement de l'impôt (l'impôt simulé est l'impôt dû, pas l'impôt payé).
"""

from openfisca_ceq import entities
from openfisca_core.model_api import YEAR, Variable, where

#: Taux de marge (bénéfice annuel / chiffre d'affaires annuel) des entreprises non agricoles formelles, par pays.
#: Mali : médiane pondérée (poids ménage ``hhweight``) de net/CA sur les 478 entreprises formelles à chiffre
#: d'affaires positif de l'EHCVM 2018 Mali (s10_2_me_mli2018 ; CA = (s10q46 + s10q48 + s10q50) x s10q59 ;
#: net = CA - (s10q47 + s10q49 + s10q51 à s10q54) x s10q59 - s10q55 - s10q56 ; formelle = NIF s10q30, RC s10q31
#: ou patente s10q55 > 0, même règle que ``data.ehcvm.revenus_2021.independants``). Résultats : médiane
#: pondérée 0,308, ratio agrégé pondéré 0,331 ; non pondéré : médiane 0,300 (EHCVM 2021 : 0,289). Calcul du
#: 28/12/2026 (issue #59). Choix de la médiane : robuste aux valeurs extrêmes (ratio agrégé 2021
#: négatif sous l'effet de quelques entreprises déficitaires).
TAUX_MARGE_BY_COUNTRY = {
    "mali": 0.308,
}

#: Colonnes harmonisées facultatives (lues si présentes, sinon repli). Le chiffre d'affaires est celui des seuls
#: non-salariés formels (0 ailleurs).
optional_person_variable_by_harmonized_variable = {
    "cov_i_chiffre_affaires": "chiffre_affaires_annuel_ht",
    "cov_i_nombre_ouvriers": "nombre_ouvriers",
}


def chiffre_affaires_depuis_revenu(revenu_non_salarie, taux_marge):
    """Chiffre d'affaires annuel reconstitué : revenu non salarial formel / taux de marge (0 si revenu <= 0)."""
    assert taux_marge > 0, taux_marge
    return where(revenu_non_salarie > 0, revenu_non_salarie / taux_marge, 0.0)


def chiffre_affaires_variable(taux_marge, core_variable):
    """``chiffre_affaires_annuel_ht`` du pays dotée d'une formule de repli (une valeur d'entrée la remplace)."""

    def formula(person, period):
        return chiffre_affaires_depuis_revenu(person("revenu_non_salarie", period), taux_marge)

    return type("chiffre_affaires_annuel_ht", (Variable,), {
        "value_type": float,
        "entity": core_variable.entity,
        "definition_period": YEAR,
        "label": core_variable.label + " ; repli : revenu non salarial formel / taux de marge",
        "formula": formula,
    })


class other_taxes(Variable):
    value_type = float
    entity = entities.Household
    definition_period = YEAR
    label = "Other taxes (autres impôts directs : impôt synthétique des petits contribuables)"

    def formula(household, period):
        return household.sum(household.members("impot_synthetique", period))


def add_impot_synthetique(reform, country):
    """Branche l'impôt synthétique si le système du pays le porte et qu'un taux de marge est connu ; renvoie un
    booléen (branché ou non)."""
    if "impot_synthetique" not in reform.variables:
        return False
    taux_marge = TAUX_MARGE_BY_COUNTRY.get(country)
    assert taux_marge is not None, f"Pas de taux de marge pour {country} (impot_synthetique présent)"
    reform.update_variable(chiffre_affaires_variable(taux_marge, reform.variables["chiffre_affaires_annuel_ht"]))
    reform.update_variable(other_taxes)
    return True
