"""Impôt synthétique (impôt des petits contribuables) dans le cadre CEQ (issue #59, décisions Q218 a et Q254 b).

Champ : les non-salariés que l'enquête dit formels (``rev_i_independants_taxe``, variable du modèle
``revenu_non_salarie``) ; les informels (``revenu_informel_non_salarie``) ne paient pas l'impôt.

Assiette (Q254 b) : le chiffre d'affaires annuel de l'enquête brute là où il existe, colonne harmonisée facultative
``cov_i_chiffre_affaires`` (voir :data:`optional_person_variable_by_harmonized_variable`). Sinon, repli : le revenu non
salarial formel converti en chiffre d'affaires par un taux de marge (bénéfice / chiffre d'affaires),
:data:`TAUX_MARGE_BY_COUNTRY`.

Pays (:data:`BRANCHEMENT_BY_COUNTRY`) :

- Mali (openfisca-mali >= 3.3.0) : ``impot_synthetique``, assiette ``chiffre_affaires_annuel_ht``.
- Côte d'Ivoire (openfisca-cote-d-ivoire >= 2.5.0) : ``impot_petits_contribuables`` (impôt synthétique, CGI art. 77,
  jusqu'en 2020 ; TCE, TEE et IME depuis 2021), assiette ``chiffre_affaires`` (CA TTC annuel) ;
  ``activite_commerciale`` lue dans ``cov_i_activite_commerciale`` (branche commerce de l'enquête, Q271 a ; taux
  « commerce » de la TCE et de la TEE depuis 2021) ; ``adherent_cga`` laissé à faux partout (non observé : borne
  haute). Pas de taux de marge (paramètre
  explicite ``None``, à décider, comme la question du taux malien) : sans chiffre d'affaires d'enquête, l'assiette
  vaut 0 et l'impôt aussi (avertissement au branchement). Le chiffre d'affaires existe dans l'ENV 2015
  (:func:`openfisca_ceq_afrique_ouest.data.env_2015.chiffre_affaires.ajouter_chiffre_affaires`) et dans les EHCVM
  2018 et 2021 (section 10 : :func:`openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2021.chiffre_affaires_independants`,
  écrit par défaut par la production EHCVM).

Le branchement est conditionnel : sans la variable d'impôt dans le système socio-fiscal du pays, rien ne change.

Classement CEQ : ``other_taxes`` (autres impôts directs), car ``personal_income_tax`` reste l'impôt sur le revenu
du ménage (``impot_revenu`` : au Mali, ITS, IRF et IRVM depuis openfisca-mali 3.4.0, Q432 b ; au Sénégal, impôt sur
le revenu et contribution globale foncière depuis openfisca-senegal 0.30.0, Q433 a). ``direct_taxes`` les somme.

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

import logging

from openfisca_ceq import entities
from openfisca_core.model_api import YEAR, Variable, where

log = logging.getLogger(__name__)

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
    # Côte d'Ivoire : paramètre explicite non fixé (décision de l'auteur attendue ; écarts forts entre enquêtes,
    # à pondérer). ``None`` : pas de repli, l'assiette vient du seul chiffre d'affaires d'enquête.
    "cote_d_ivoire": None,
}

#: Variables du système pays : impôt (personne, sommé en ``other_taxes``) et assiette (chiffre d'affaires annuel).
BRANCHEMENT_BY_COUNTRY = {
    "mali": {"impot": "impot_synthetique", "chiffre_affaires": "chiffre_affaires_annuel_ht"},
    "cote_d_ivoire": {"impot": "impot_petits_contribuables", "chiffre_affaires": "chiffre_affaires"},
}

#: Colonnes harmonisées facultatives par pays (lues si présentes, sinon repli). Le chiffre d'affaires est celui des
#: seuls non-salariés formels (0 ailleurs).
optional_person_variable_by_harmonized_variable_by_country = {
    "mali": {
        "cov_i_chiffre_affaires": "chiffre_affaires_annuel_ht",
        "cov_i_nombre_ouvriers": "nombre_ouvriers",
    },
    "cote_d_ivoire": {
        "cov_i_chiffre_affaires": "chiffre_affaires",
        # 0/1 -> booléen (survey_scenario) ; Q271 a : branche commerce. ``adherent_cga`` n'est pas lu : faux partout
        # (non observé ; borne haute de l'impôt, la réduction CGA n'étant jamais appliquée).
        "cov_i_activite_commerciale": "activite_commerciale",
    },
}

#: Toutes les colonnes facultatives, tous pays (filtre de lecture de ``income_loader``).
optional_person_variable_by_harmonized_variable = {
    colonne: variable
    for colonnes in optional_person_variable_by_harmonized_variable_by_country.values()
    for colonne, variable in colonnes.items()
}


def optional_variables(country):
    """Colonnes harmonisées facultatives de ``country`` -> variables de son système (vide si pays non branché)."""
    return optional_person_variable_by_harmonized_variable_by_country.get(country, {})


def chiffre_affaires_depuis_revenu(revenu_non_salarie, taux_marge):
    """Chiffre d'affaires annuel reconstitué : revenu non salarial formel / taux de marge (0 si revenu <= 0)."""
    assert taux_marge > 0, taux_marge
    return where(revenu_non_salarie > 0, revenu_non_salarie / taux_marge, 0.0)


def chiffre_affaires_variable(taux_marge, core_variable):
    """Variable d'assiette du pays dotée d'une formule de repli (une valeur d'entrée la remplace)."""

    def formula(person, period):
        return chiffre_affaires_depuis_revenu(person("revenu_non_salarie", period), taux_marge)

    return type(core_variable.name, (Variable,), {
        "value_type": float,
        "entity": core_variable.entity,
        "definition_period": YEAR,
        "label": core_variable.label + " ; repli : revenu non salarial formel / taux de marge",
        "formula": formula,
    })


def other_taxes_variable(impot):
    """``other_taxes`` du ménage : somme de l'impôt ``impot`` de ses membres."""

    def formula(household, period):
        return household.sum(household.members(impot, period))

    return type("other_taxes", (Variable,), {
        "value_type": float,
        "entity": entities.Household,
        "definition_period": YEAR,
        "label": f"Other taxes (autres impôts directs : {impot}, petits contribuables)",
        "formula": formula,
    })


def add_impot_synthetique(reform, country):
    """Branche l'impôt des petits contribuables si le système du pays le porte ; renvoie un booléen (branché ou
    non). Repli par taux de marge seulement si le taux du pays est fixé (sinon : chiffre d'affaires d'enquête seul,
    avertissement)."""
    branchement = BRANCHEMENT_BY_COUNTRY.get(country)
    if branchement is None or branchement["impot"] not in reform.variables:
        return False
    assert country in TAUX_MARGE_BY_COUNTRY, f"Taux de marge de {country} non déclaré (None si non fixé)"
    taux_marge = TAUX_MARGE_BY_COUNTRY[country]
    if taux_marge is None:
        log.warning(
            "Impôt des petits contribuables (%s) : pas de taux de marge, assiette = chiffre d'affaires d'enquête "
            "(cov_i_chiffre_affaires) seulement ; sans cette colonne, l'impôt vaut 0.", country)
    else:
        reform.update_variable(
            chiffre_affaires_variable(taux_marge, reform.variables[branchement["chiffre_affaires"]]))
    reform.update_variable(other_taxes_variable(branchement["impot"]))
    return True
