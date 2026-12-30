import logging
import warnings
from pathlib import Path

import pandas as pd

from openfisca_ceq_afrique_ouest.data import config_parser, survey_year_of
from openfisca_ceq_afrique_ouest.data.personne_de_reference import (
    designer_personne_de_reference,
)
from openfisca_ceq_afrique_ouest.data_ceq_correspondence import (
    ceq_input_by_harmonized_variable,
    ceq_intermediate_by_harmonized_variable,
    data_by_model_weight_variable,
    model_by_data_id_variable,
    model_by_data_role_index_variable,
    non_ceq_input_by_harmonized_variable,
    optional_person_variable_by_harmonized_variable,
    variables_by_entity,
)
from openfisca_ceq_afrique_ouest.impot_synthetique import (
    optional_person_variable_by_harmonized_variable as impot_synthetique_optional_variables,
)

log = logging.getLogger(__name__)


missing_revenus_by_country = {
    "cote_d_ivoire": [
        # 'rev_i_independants',
    ],
    "mali": [
        "cov_i_type_ecole",
        # 'rev_i_independants_taxe',
        # 'rev_i_independants_Ntaxe',
        "rev_i_locatifs",
        "rev_i_autres_revenus_capital",
        "rev_i_pensions",
        "rev_i_transferts_publics",
    ],
    "senegal": [
        # 'rev_i_independants',
    ],
}


def sommer_par_groupe(dataframe, group_id_variable):
    """Somme par groupe, les colonnes en simple précision converties en double avant la somme.

    Le résultat ne dépend pas de l'ordre des lignes dans le groupe (à la précision double près).
    """
    float32_columns = dataframe.select_dtypes(include="float32").columns
    return dataframe.astype(dict.fromkeys(float32_columns, "float64")).groupby(
        group_id_variable
    ).sum()


def lire_stata_etiquete(chemin):
    """``pd.read_stata``, avec les catégories de TOUTES les étiquettes d'une colonne étiquetée.

    pandas ne garde que les catégories observées quand une colonne est entièrement manquante (catégories vides) :
    cas des colonnes à décider des fichiers EHCVM provisoires (:mod:`.ehcvm.production`). Les catégories sont alors
    reprises des étiquettes de valeurs du fichier, dans l'ordre des codes ; les autres colonnes sont inchangées.
    """
    donnees = pd.read_stata(chemin)
    vides = [c for c in donnees.columns
             if isinstance(donnees[c].dtype, pd.CategoricalDtype) and len(donnees[c].cat.categories) == 0]
    if vides:
        with pd.io.stata.StataReader(chemin) as lecteur:
            etiquettes = lecteur.value_labels()
        for colonne in vides:
            # Jeu d'étiquettes du nom de la colonne : convention de ``DataFrame.to_stata(value_labels=…)``.
            if colonne in etiquettes:
                libelles = [libelle for _, libelle in sorted(etiquettes[colonne].items())]
                donnees[colonne] = pd.Categorical([None] * len(donnees), categories=libelles, ordered=True)
    return donnees


#: Enquête ENV 2015 de Côte d'Ivoire : millésime des revenus harmonisés ``revenus_harmonises_2014`` (raw_data.ini).
ANNEE_ENV_2015 = 2014


def joindre_chiffre_affaires_env_2015(income, country, year, parser=None):
    """Côte d'Ivoire, ENV 2015 (Q272 b) : joint à la lecture ``cov_i_chiffre_affaires`` et
    ``cov_i_activite_commerciale`` (:func:`.env_2015.chiffre_affaires.depuis_afd`) si ``raw_data.ini`` porte
    ``[env_2015] afd = <dossier AFD>`` ; sinon avertissement, revenus inchangés (impôt des petits contribuables nul).
    Le fichier harmonisé livré (``TaxeIneq_inc_harm_CIV``) n'est jamais réécrit."""
    if country != "cote_d_ivoire" or year != ANNEE_ENV_2015 or "cov_i_chiffre_affaires" in income.columns:
        return income
    parser = config_parser if parser is None else parser
    afd = parser.get("env_2015", "afd", fallback=None)
    if not afd or not (Path(afd) / "actgenrevenu.dta").is_file():
        message = (
            "ENV 2015 (Côte d'Ivoire) : chiffre d'affaires non joint, "
            + (f"actgenrevenu.dta introuvable dans {afd}" if afd else "pas de clé afd dans la section [env_2015] de raw_data.ini")
            + " ; l'impôt des petits contribuables vaudra 0.")
        warnings.warn(message, stacklevel=2)
        log.warning(message)
        return income
    from openfisca_ceq_afrique_ouest.data.env_2015.chiffre_affaires import (
        couverture,
        depuis_afd,
    )

    income = depuis_afd(income, afd)
    log.info("ENV 2015 : chiffre d'affaires joint depuis %s (%s)", afd, couverture(income))
    return income


def build_income_dataframes(country, survey_year=None, agregat_enquete=False):
    """Revenus harmonisés de l'enquête ``survey_year`` de ``country`` (par défaut : :data:`~openfisca_ceq_afrique_ouest.data.year_by_country`).

    ``agregat_enquete`` : ajoute au ménage ``consommation_agregat_enquete``, la colonne ``cov_m_conso`` (agrégat de
    consommation de l'enquête, ``dtot`` pour l'EHCVM ; répétée par membre, prise une fois par ménage, jamais sommée).
    Voir :mod:`openfisca_ceq_afrique_ouest.revenus_depuis_depense` (Q347 a)."""
    year = survey_year_of(country, survey_year)
    income_data_path = config_parser.get(country, f"revenus_harmonises_{year}")
    model_variable_by_person_variable = {}
    variables = [
        ceq_input_by_harmonized_variable,
        ceq_intermediate_by_harmonized_variable,
        model_by_data_id_variable,
        non_ceq_input_by_harmonized_variable,
    ]
    for item in variables:
        model_variable_by_person_variable.update(item)

    income = lire_stata_etiquete(income_data_path)
    income = joindre_chiffre_affaires_env_2015(income, country, year)

    if country == "mali":
        # 148 ménages sans ligne de chef (EMOP 2011, passage 3) : une personne de référence est
        # désignée parmi les présents (voir data.personne_de_reference et Mali.population_adjustments).
        income, _ = designer_personne_de_reference(income)

    for variable in income.columns:
        if variable.startswith("rev"):
            assert (
                income[variable].notnull().any()
            ), f"{variable} income variable for {country} is all null"

    assert set(model_variable_by_person_variable.keys()).difference(
        set(missing_revenus_by_country.get(country, []))
    ) <= set(income.columns), "Missing {} in {} income data source".format(
        set(model_variable_by_person_variable.keys())
        .difference(set(missing_revenus_by_country.get(country, [])))
        .difference(set(income.columns)),
        country,
    )

    data_by_model_id_variable = {v: k for k, v in model_by_data_id_variable.items()}
    data_by_model_role_index_variable = {
        v: k for k, v in model_by_data_role_index_variable.items()
    }

    dataframe_by_entity = {}
    for entity, variables in variables_by_entity.items():
        data_entity_id = data_by_model_id_variable[f"{entity}_id"]
        data_entity_weight = data_by_model_weight_variable["person_weight"]

        filtered_variables = list(
            set(variables).difference(set(missing_revenus_by_country.get(country, [])))
        )
        if entity == "person":  # colonnes facultatives (recours aux soins) : lues si présentes
            filtered_variables += [
                colonne for colonne in optional_person_variable_by_harmonized_variable
                if colonne in income.columns
            ]
            # Chiffre d'affaires et ouvriers (impôt synthétique, #59) : lus si présents, sinon repli par taux de marge
            filtered_variables += [
                colonne for colonne in impot_synthetique_optional_variables if colonne in income.columns
            ]

        data_group_entity_ids = []
        data_group_entity_role_index = []
        if entity == "person":
            for group_entity in variables_by_entity:
                if group_entity == "person":
                    continue

                data_group_entity_ids += [
                    data_by_model_id_variable[f"{group_entity}_id"]
                ]
                data_group_entity_role_index += [
                    data_by_model_role_index_variable[
                        f"{group_entity}_role_index"
                    ]
                ]

        dataframe = income[
            filtered_variables
            + [
                data_entity_id,
                data_entity_weight,
            ]
            + data_group_entity_ids
            + data_group_entity_role_index
        ].copy()

        if entity != "person":
            person_weight_variable = data_by_model_weight_variable["person_weight"]
            group_id_variable = data_by_model_id_variable[f"{group_entity}_id"]
            household_weight = dataframe.groupby(group_id_variable)[
                person_weight_variable
            ].mean()

            weight_by_group_ok = (
                dataframe.groupby(group_id_variable)[person_weight_variable].nunique()
                == 1
            )
            problematic_group_id = (
                weight_by_group_ok.reset_index()
                .query(f"~{person_weight_variable}")[group_id_variable]
                .tolist()
            )
            assert weight_by_group_ok.all(), f"Problematic weights:\n{dataframe.loc[dataframe[group_id_variable].isin(problematic_group_id)]}"

            # Somme en double précision : en simple précision (revenus des .dta), le total du ménage dépend
            # de l'ordre de ses lignes au dernier bit (OUT-05, Sénégal, direct_transfers). Stata somme aussi
            # en double (collapse, egen total).
            dataframe = sommer_par_groupe(
                dataframe, data_by_model_id_variable[f"{group_entity}_id"]
            )
            del dataframe[data_by_model_weight_variable["person_weight"]]
            dataframe["household_weight"] = household_weight.values
            dataframe = dataframe.reset_index()

        dataframe_by_entity[entity] = dataframe

    if agregat_enquete:
        hh_id = data_by_model_id_variable["household_id"]
        assert "cov_m_conso" in income.columns, f"cov_m_conso absent du fichier revenus de {country} {year}"
        par_menage = income.groupby(hh_id)["cov_m_conso"]
        assert (par_menage.nunique(dropna=False) == 1).all(), "cov_m_conso non constant dans un ménage"
        agregat = par_menage.first().astype("float64").rename("consommation_agregat_enquete")
        assert agregat.notna().all(), f"{int(agregat.isna().sum())} ménages sans cov_m_conso"
        household = dataframe_by_entity["household"]
        dataframe_by_entity["household"] = household.merge(
            agregat.reset_index(), on=hh_id, how="left", validate="1:1"
        )

    log.info(
        "For country {}: {} persons and {} households".format(
            country,
            len(dataframe_by_entity["person"]),
            len(dataframe_by_entity["household"]),
        )
    )
    assert (
        len(dataframe_by_entity["person"])
        == dataframe_by_entity["person"].pers_id.nunique()
    )
    assert (
        len(dataframe_by_entity["household"])
        == dataframe_by_entity["person"].hh_id.nunique()
    )
    return dataframe_by_entity["person"], dataframe_by_entity["household"]


if __name__ == "__main__":
    # for country in year_by_country.keys():
    import sys

    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    country = "senegal"
    person_dataframe, household_dataframe = build_income_dataframes(country)
