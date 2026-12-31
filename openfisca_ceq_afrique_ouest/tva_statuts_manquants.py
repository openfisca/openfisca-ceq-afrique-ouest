"""Statuts de TVA explicites pour les postes sans statut dans ``Produits_<ISO>.xlsx`` (décision Q373 a, 30/12/2026).

Sénégal : « Fêtes » (prod_id 122, repas de fêtes, code dédoublonné ``12.7.1_item_2``) et « Cérémonies »
(prod_id 121, ``12.7.1_item_1``) n'ont, dans ``Produits_SEN.xlsx``, ni statut de TVA ni statut de douane
(vérifié le 30/12/2026 : ce sont les deux seuls postes non durables sans statut de TVA, sur 107). Faute
d'une valeur dans toutes les colonnes lues par ``country_tax_rate_by_code_coicop`` (TVA, douane, part
d'importation, accise), ces deux lignes étaient jusqu'ici silencieusement absentes de la table des taux
(``pandas.DataFrame.dropna``) : le poste de consommation existe (``poste_12_7_1_item_1/2``), mais aucune
variable de TVA n'était générée pour lui (effet déjà nul sur la TVA, mais non documenté, non testé).

Décision de l'auteur (Q373 a, 30/12/2026) : les déclarer EXONÉRÉS, de façon explicite et testée (statu quo
rendu explicite), par cohérence avec l'agrégat ``dtot`` qui les exclut (rapport ANSD, EHCVM 2018, p. 19) et
parce que ce sont surtout des achats alimentaires. Une variante de sensibilité au taux normal (18 %) est
publiée à côté, dans ``docs/notes/out18-sen-2018-papier-338.md`` (§ 7), calculée par
``docs/notes/out18_variante_tva_fetes_ceremonies.py``.

Statut de douane : non demandé par Q373 a, posé ici à ``exonere`` par cohérence (poste domestique, non
importé) pour que la ligne soit complète (sinon la table la rejette encore) ; à vérifier si pertinent
(report, non bloquant pour la décision de TVA).
"""

import inspect
from dataclasses import dataclass, replace

import pandas as pd


@dataclass(frozen=True)
class StatutTvaManquant:
    """Statut de TVA (et des taxes voisines) posé pour un poste sans statut dans la nomenclature du pays."""

    code_coicop: str
    label: str
    tva: str
    droits_douane: str
    part_importation: float
    taxes_specifiques: str
    source: str
    effect: str

    def to_dict(self) -> dict:
        return {"code_coicop": self.code_coicop, "label": self.label, "tva": self.tva,
                "droits_douane": self.droits_douane, "part_importation": self.part_importation,
                "taxes_specifiques": self.taxes_specifiques, "source": self.source, "effect": self.effect,
                "status": "statut posé (nomenclature sans statut), Q373 a"}


SEN_STATUTS_TVA_MANQUANTS = (
    StatutTvaManquant(
        code_coicop="12.7.1_item_1",
        label="Ceremonies",
        tva="exonere",
        droits_douane="exonere",
        part_importation=0.0,
        taxes_specifiques="exonere",
        source="Produits_SEN.xlsx, prod_id 121 (Cérémonies) : statut TVA et douane absents ; Q373 a (30/12/2026)",
        effect="poste 121 (Cérémonies) traité comme exonéré de TVA, explicitement",
    ),
    StatutTvaManquant(
        code_coicop="12.7.1_item_2",
        label="Fetes",
        tva="exonere",
        droits_douane="exonere",
        part_importation=0.0,
        taxes_specifiques="exonere",
        source="Produits_SEN.xlsx, prod_id 122 (Fêtes, repas de fêtes) : statut TVA et douane absents ; "
               "Q373 a (30/12/2026)",
        effect="poste 122 (Fêtes) traité comme exonéré de TVA, explicitement",
    ),
)


#: Statuts posés, par pays (clé : nom de pays comme utilisé par ``country_tax_rate_by_code_coicop``).
STATUTS_TVA_MANQUANTS_PAR_PAYS = {
    "senegal": SEN_STATUTS_TVA_MANQUANTS,
}


def statuts_avec_tva(statuts, tva: str):
    """Copie de ``statuts`` avec la TVA remplacée par ``tva`` (douane et accise inchangées).

    Pour la variante de sensibilité (Q373 a) : ``tva="taux_normal"`` au lieu d'``"exonere"``, sur les
    mêmes postes (Fêtes, Cérémonies), sans toucher au reste de la nomenclature.
    """
    return tuple(replace(statut, tva=tva) for statut in statuts)


def appliquer_statuts_tva_manquants(tax_rate_by_code_coicop: pd.DataFrame, statuts) -> pd.DataFrame:
    """Ajoute à ``tax_rate_by_code_coicop`` les lignes des postes sans statut dans la nomenclature (``statuts``).

    Garde : chaque code de ``statuts`` doit être ABSENT de la table (sinon la nomenclature du paquet a changé
    -- le statut n'est peut-être plus manquant -- et l'ajout serait un doublon ou une correction silencieuse).
    """
    table = tax_rate_by_code_coicop
    present = set(table["code_coicop"].astype(str))
    rows = []
    for statut in statuts:
        if statut.code_coicop in present:
            raise ValueError(
                f"Statut TVA manquant {statut.code_coicop} ({statut.label}) : déjà présent dans la "
                "nomenclature ; le statut posé (Q373 a) serait un doublon ou périmé, à retirer.")
        rows.append({
            "code_coicop": statut.code_coicop,
            "label_variable": statut.label,
            "tva": statut.tva,
            "droits_douane": statut.droits_douane,
            "part_importation": statut.part_importation,
            "taxes_specifiques": statut.taxes_specifiques,
        })
    missing_rows = pd.DataFrame(rows)
    # Colonnes alignées sur la table d'origine (ordre et dtype) ; colonnes absentes de la table (pays sans
    # accise, ex. « taxes_specifiques ») ignorées.
    missing_rows = missing_rows[[colonne for colonne in table.columns if colonne in missing_rows.columns]]
    return pd.concat([table, missing_rows], ignore_index=True)


def add_coicop_item_to_tax_benefit_system(tax_benefit_system, country, statuts=None):
    """Recopie de ``openfisca_ceq...add_coicop_item_to_tax_benefit_system`` (mêmes appels, même ordre), avec
    les statuts de TVA manquants posés avant la génération des variables de taxe, et la douane assise sur la valeur
    hors accise (``excise_rate_by_code_coicop`` passé au générateur des dépenses hors taxes, openfisca-ceq >= 3.3.0,
    ceq#128). Sans statut manquant pour ``country`` et avec un cœur antérieur à 3.3.0, le résultat est identique à
    l'original. ``statuts`` : par défaut ceux de
    :data:`STATUTS_TVA_MANQUANTS_PAR_PAYS` (rail de référence, ``exonere``) ; passer le résultat de
    :func:`statuts_avec_tva` pour la variante de sensibilité au taux normal (Q373 a)."""
    from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
        build_label_by_code_coicop,
    )
    from openfisca_ceq.tools.indirect_taxation.excise_overrides import (
        apply_excise_overrides,
        load_excise_overrides,
    )
    from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
        country_tax_rate_by_code_coicop,
        excise_parameter_by_code_coicop,
    )
    from openfisca_ceq.tools.indirect_taxation.variables_generator import (
        generate_ad_valorem_tax_variables,
        generate_depenses_ht_postes_variables,
        generate_excise_variables,
        generate_fiscal_base_variables,
        generate_postes_variables,
        generate_tariff_base_variables,
        generate_tariff_variables,
    )

    filter_expression = "bien_durable == 0"
    label_by_code_coicop = (
        build_label_by_code_coicop(country, filter_expression=filter_expression)
        .filter(["label_variable"])
        .reset_index()
        .rename(columns={"deduplicated_code_coicop": "code_coicop"})
        .set_index("code_coicop")
        .to_dict()["label_variable"]
    )
    generate_postes_variables(tax_benefit_system, label_by_code_coicop)
    tax_rate_by_code_coicop = country_tax_rate_by_code_coicop(country, filter_expression=filter_expression)
    statuts = STATUTS_TVA_MANQUANTS_PAR_PAYS.get(country, ()) if statuts is None else statuts
    if statuts:
        tax_rate_by_code_coicop = appliquer_statuts_tva_manquants(tax_rate_by_code_coicop, statuts)
    tax_name = "tva"
    null_rates = ["exonere"]
    # Surcharges par produit (Q252 b) : prioritaires sur la colonne de la nomenclature.
    excise_rate_by_code_coicop = apply_excise_overrides(
        country,
        tax_rate_by_code_coicop,
        excise_parameter_by_code_coicop(country, tax_rate_by_code_coicop),
        load_excise_overrides(country),
    )
    # Douane assise sur la valeur hors accise (openfisca-ceq >= 3.3.0, ceq#128 ; #61, lacune 5) : le cœur retire
    # l'accise du poste avant la douane. Cœur plus ancien : comportement d'avant (douane sur un prix accise
    # comprise).
    if "excise_rate_by_code_coicop" in inspect.signature(generate_depenses_ht_postes_variables).parameters:
        generate_depenses_ht_postes_variables(tax_benefit_system, tax_name, tax_rate_by_code_coicop,
                                              null_rates=null_rates,
                                              excise_rate_by_code_coicop=excise_rate_by_code_coicop)
        tax_benefit_system.douane_hors_accise = True  # lu par typical_households.detail_columns
    else:
        generate_depenses_ht_postes_variables(tax_benefit_system, tax_name, tax_rate_by_code_coicop,
                                              null_rates=null_rates)
    generate_fiscal_base_variables(tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates)
    generate_tariff_base_variables(tax_benefit_system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    generate_ad_valorem_tax_variables(tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates)
    generate_tariff_variables(tax_benefit_system, "droits_douane", tax_rate_by_code_coicop, null_rates)
    generate_excise_variables(tax_benefit_system, excise_rate_by_code_coicop)
