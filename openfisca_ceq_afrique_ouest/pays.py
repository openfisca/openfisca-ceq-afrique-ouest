"""Classe du système socio-fiscal de chaque pays, sans rien importer d'openfisca-ceq.

Séparé de :mod:`openfisca_ceq_afrique_ouest.survey_scenario` (qui le réexporte), dont l'import lit la nomenclature
des produits (``raw_data.ini``) : les cas types d'une instance sans données (``POLICY_APP_MICRODATA=0``) n'en ont pas.
"""

from __future__ import annotations


def country_tax_benefit_system_class(country):
    """Classe TBS du package pays, importée paresseusement.

    Les packages pays (openfisca-senegal / -mali / -cote-d-ivoire) sont des
    dépendances lourdes et optionnelles : on n'importe que celui demandé, pour
    pouvoir travailler sur un seul pays sans avoir les trois installés.
    """
    if country == "senegal":
        from openfisca_senegal import CountryTaxBenefitSystem
    elif country == "mali":
        from openfisca_mali import CountryTaxBenefitSystem
    elif country == "cote_d_ivoire":
        from openfisca_cote_d_ivoire import CountryTaxBenefitSystem
    else:
        raise ValueError(
            f"Pays inconnu : {country!r} (attendu : senegal, mali, cote_d_ivoire)."
        )
    return CountryTaxBenefitSystem
