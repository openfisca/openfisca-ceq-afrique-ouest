"""Lignage des colonnes et cibles externes des pays TaxeIneq (contrat optionnel d'openfisca-policy-app 0.12).

Lus par les outils de débogage des données (tbs-explorer) seulement, pas par le moteur de l'app. Les classes
``ColumnLineage`` et ``Target`` n'existent qu'à partir d'openfisca-policy-app 0.12 : elles sont importées
tardivement et, avant 0.12, :func:`lignage` et :func:`cibles` rendent un tuple vide.

Cibles (fichier ``[ceq] targets_file`` de ``raw_data.ini``, classeur ``recettes_fiscales_3P_ASR.xlsx``) :

- recettes fiscales de la feuille ``tableau_16`` (celle de :mod:`openfisca_ceq_afrique_ouest.data.tax_targets`),
  lignes marquées « YES » (simulées) seulement. L'en-tête dit « Millions FCFA » mais les montants sont en
  **milliards** (Mali : 873,9 de recettes totales en 2011 ; ``tax_targets`` compare d'ailleurs aux agrégats
  simulés divisés par 1e9). L'année des chiffres n'est **pas** toujours celle de l'enquête : voir
  :data:`ANNEE_TABLEAU_16` ;
- consommation finale des ménages de la feuille ``calage`` (comptabilité nationale, année de l'enquête), celle de
  :mod:`openfisca_ceq_afrique_ouest.data.income_targets`. La valeur ajoutée totale n'a pas de pendant simulé.
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path

from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
    ceq_input_by_harmonized_variable,
    ceq_intermediate_by_harmonized_variable,
    data_by_model_weight_variable,
    household_variables,
    model_by_data_id_variable,
    model_by_data_role_index_variable,
    non_ceq_input_by_harmonized_variable,
    other_model_by_harmonized_person_variable,
)

#: Libellé de pays de la feuille ``tableau_16`` et code ISO de la feuille ``calage``.
LIBELLE_TABLEAU_16 = {"mali": "Mali", "senegal": "Senegal", "cote_d_ivoire": "Cote d'Ivoire"}
ISO = {"mali": "MLI", "senegal": "SEN", "cote_d_ivoire": "CIV"}

#: Année des chiffres de ``tableau_16``, établie en les rapprochant des lignes détaillées de la feuille ``calage``
#: (18/12/2026). Mali : 2011 (ITS 57,6, TVA 282,2 = 2011). Sénégal : **2012** (impôt sur le revenu 238,1, TVA 519,1,
#: IPRES + CSS 72,49 + 22,914 = 95,404 : lignes 2012 ; 2011 donnerait 211,4 et 518,9) alors que l'enquête est de
#: 2011. Côte d'Ivoire : **2015** (TVA 732,5, droits à l'importation 261,5 + 228,59 = 490,09, cotisations
#: 231,81 + 151,73 = 383,54 : lignes 2015 ; 2014 donnerait 617,9) alors que l'enquête est de 2014.
ANNEE_TABLEAU_16 = {"mali": 2011, "senegal": 2012, "cote_d_ivoire": 2015}

#: Ligne de ``tableau_16`` → variable simulée. Les sous-lignes d'accises (produits pétroliers ; alcool, tabac…)
#: n'ont pas de pendant séparé : seule la ligne « Excise taxes » est reprise. Les totaux (« Direct taxes »,
#: « Indirect taxes ») comprennent des impôts non simulés (sociétés, autres) et ne sont pas repris.
VARIABLE_PAR_LIGNE = {
    "Personal Income Taxes": "personal_income_tax",
    "Social Security Contributions": "social_security_contributions",
    "VAT": "value_added_tax",
    "Import Taxes": "customs_duties",
    "Excise taxes": "excise_taxes",
}
#: Limites connues du calcul, rappelées dans la note de la cible.
NOTE_PAR_VARIABLE = {
    "excise_taxes": " ; accises non calculées (``excise_taxes`` sans formule dans openfisca-ceq, voir l'en-tête "
                    "de :mod:`openfisca_ceq_afrique_ouest.app`) : simulé nul",
}
SOUS_LIGNES_ACCISES = ("on Oil Derivates", "on alcohol, tabac and other non-oil derivatives")

CONSOMMATION_MENAGES = "Conso finale ménages (LCU)"
MILLIARD = 1e9


def fichier_des_cibles() -> str | None:
    """Chemin ``[ceq] targets_file`` de ``raw_data.ini`` (openfisca-survey-manager), ``None`` s'il manque."""
    directory = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    parser = configparser.ConfigParser()
    parser.read(directory / "openfisca-survey-manager" / "raw_data.ini")
    chemin = parser.get("ceq", "targets_file", fallback=None)
    return chemin if chemin and os.path.exists(chemin) else None


def _classes():
    try:
        from openfisca_policy_app.engine import ColumnLineage, Target
    except ImportError:  # openfisca-policy-app < 0.12
        return None
    return ColumnLineage, Target


def cibles(country: str, survey_year: int, targets_file: str | None = None) -> tuple:
    """Cibles externes de ``country`` : recettes simulées de ``tableau_16`` et consommation finale des ménages
    de ``calage`` (année ``survey_year``). Vide sans fichier de cibles ou avant openfisca-policy-app 0.12."""
    classes = _classes()
    targets_file = targets_file or fichier_des_cibles()
    if classes is None or targets_file is None:
        return ()
    _, Target = classes
    import pandas as pd

    source = os.path.basename(targets_file)
    resultat = []
    tableau = pd.read_excel(targets_file, sheet_name="tableau_16", header=[0, 1], index_col=0)
    pays = tableau[LIBELLE_TABLEAU_16[country]]
    annee = ANNEE_TABLEAU_16[country]
    decalage = (f" ; chiffres {annee} pour une enquête {survey_year} : écart attendu de l'ordre de la croissance"
                if annee != survey_year else "")
    for ligne, variable in VARIABLE_PAR_LIGNE.items():
        lignes = SOUS_LIGNES_ACCISES if ligne == "Excise taxes" else (ligne,)
        if not all(str(pays.loc[sous, "Included in the analysis (YES/NO)"]).strip() == "YES" for sous in lignes):
            continue
        resultat.append(Target(
            variable, float(pays.loc[ligne, "Millions FCFA"]) * MILLIARD, measure="sum", year=annee,
            label=f"Recettes : {ligne}", source=f"{source}, feuille tableau_16",
            note="montant en milliards malgré l'en-tête « Millions FCFA » ; recettes administratives, assiette "
                 "plus large que l'enquête" + decalage + NOTE_PAR_VARIABLE.get(variable, "")))
    calage = pd.read_excel(targets_file, sheet_name="calage")
    conso = calage.loc[(calage["iso"] == ISO[country]) & (calage["year"] == survey_year)
                       & (calage["DESC_3"] == CONSOMMATION_MENAGES)]
    if len(conso) == 1:
        resultat.append(Target(
            "consumption", float(conso["montant"].iloc[0]) * MILLIARD, measure="sum", year=survey_year,
            label="Consommation finale des ménages (comptes nationaux)", source=f"{source}, feuille calage",
            note="comptabilité nationale : l'enquête la sous-estime d'ordinaire"))
    return tuple(resultat)


def lignage(country: str, missing: dict[str, list[str]] | None = None) -> tuple:
    """Lignage des colonnes des enquêtes harmonisées (revenus et covariables) vers les variables du modèle,
    d'après :mod:`openfisca_ceq_afrique_ouest.data_ceq_correspondence`. Les colonnes absentes pour le pays
    (``missing_revenus_by_country`` du chargeur) sont marquées dans la note. Les dépenses (postes de
    consommation) ne sont pas décrites. Vide avant openfisca-policy-app 0.12."""
    classes = _classes()
    if classes is None:
        return ()
    ColumnLineage, _ = classes
    if missing is None:
        from openfisca_ceq_afrique_ouest.data.income_loader import (
            missing_revenus_by_country as missing,
        )
    absentes = set(missing.get(country, ()))
    etape = "openfisca_ceq_afrique_ouest.data.income_loader:build_income_dataframes"
    correspondances = {}
    for table in (model_by_data_id_variable, model_by_data_role_index_variable, ceq_input_by_harmonized_variable,
                  ceq_intermediate_by_harmonized_variable, non_ceq_input_by_harmonized_variable,
                  other_model_by_harmonized_person_variable):
        correspondances.update(table)
    correspondances.update({colonne: variable for variable, colonne in data_by_model_weight_variable.items()})
    return tuple(
        ColumnLineage(
            table="household" if colonne in household_variables or colonne == "pond_m" else "person",
            column=colonne, variables=(variable,), step=etape,
            note=f"colonne absente de l'enquête ({country})" if colonne in absentes else "")
        for colonne, variable in sorted(correspondances.items()))
