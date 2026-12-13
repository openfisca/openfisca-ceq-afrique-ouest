"""Désignation d'une personne de référence dans les ménages qui n'en ont pas (Mali, EMOP 2011).

Origine : au passage 3 de l'EMOP 2011 (INSTAT), le fichier de personnes ne garde que les membres
présents (M12 = 4) ; un chef décédé, absent ou parti est supprimé sans qu'une nouvelle personne de
référence soit désignée (148 ménages dans ``TaxeIneq_inc_harm_MLI.dta``). Voir
``openfisca_ceq_afrique_ouest.app.Mali.population_adjustments``.

Règle (décision du 13/12/2026, conventionnelle) : parmi les membres présents au lien de parenté
renseigné, le conjoint de l'ancien chef le plus âgé ; à défaut, le membre le plus âgé ; à égalité,
le plus petit identifiant de personne. Les autres liens de parenté restent codés par rapport à
l'ancien chef. Les revenus de l'ancien chef ne sont pas dans le fichier : on ne les impute pas.
"""

from __future__ import annotations

import logging

import pandas as pd

log = logging.getLogger(__name__)

CHEF = "Chef du menage"
CONJOINT = "Conjoint du CM"


def designer_personne_de_reference(
    income: pd.DataFrame,
    household_id: str = "hh_id",
    person_id: str = "pers_id",
    lien: str = "cov_i_lien_cm",
    age: str = "cov_i_age",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Renvoie une copie de ``income`` où chaque ménage sans chef en reçoit un, et la table des
    personnes désignées (ménage, personne, règle appliquée, ancien lien, âge, sexe s'il existe)."""
    has_chef = income[lien].eq(CHEF).groupby(income[household_id]).transform("any")
    candidates = income.loc[~has_chef & income[lien].notna()].copy()
    if candidates.empty:
        return income, pd.DataFrame(
            columns=[household_id, person_id, "regle", "ancien_lien", age])
    candidates["_conjoint"] = candidates[lien].eq(CONJOINT)
    candidates["_age"] = candidates[age].fillna(-1)
    ordered = candidates.sort_values(
        [household_id, "_conjoint", "_age", person_id], ascending=[True, False, False, True])
    chosen = ordered.groupby(household_id, sort=False).head(1)
    designated = pd.DataFrame({
        household_id: chosen[household_id].values,
        person_id: chosen[person_id].values,
        "regle": chosen["_conjoint"].map({True: "conjoint le plus âgé",
                                          False: "membre le plus âgé"}).values,
        "ancien_lien": chosen[lien].astype(str).values,
        age: chosen[age].values,
    })
    if "cov_i_sexe" in chosen.columns:
        designated["cov_i_sexe"] = chosen["cov_i_sexe"].astype(str).values
    result = income.copy()
    result.loc[chosen.index, lien] = CHEF
    without = set(income.loc[~has_chef, household_id]) - set(designated[household_id])
    if without:
        log.warning("%d households without any member with a known lien: %s",
                    len(without), sorted(without))
    log.warning(
        "%d households without a personne de référence: one designated (%s)",
        len(designated), designated["regle"].value_counts().to_dict())
    return result, designated
