"""Tests sans données de la comparaison des tables finales (appariement par clé, écarts rapportés)."""

import numpy as np
import pandas as pd

from openfisca_ceq_afrique_ouest.tools.comparer_donnees_finales import (
    comparer_tables,
    rapport,
)


def _reference():
    return pd.DataFrame(
        {
            "pers_id": [1, 2, 3],
            "revenu": [10.0, np.nan, 30.0],
            "sexe": pd.Categorical(["f", "h", "f"]),
        }
    )


def test_identique_malgre_ordre_different():
    reference = _reference()
    candidat = reference.iloc[::-1].reset_index(drop=True)
    c = comparer_tables(reference, candidat, "person", cle="pers_id")
    assert c.identique
    assert c.colonnes_strictement_egales == 3


def test_ecarts_rapportes():
    reference = _reference()
    candidat = reference.copy()
    candidat.loc[0, "revenu"] = 10.5
    candidat.loc[1, "revenu"] = 20.0  # manquant d'un seul côté
    candidat["sexe"] = pd.Categorical(["f", "f", "f"])
    c = comparer_tables(reference, candidat, "person", cle="pers_id")
    assert not c.identique
    par_colonne = {e.colonne: e for e in c.ecarts}
    assert par_colonne["revenu"].lignes == 2
    assert par_colonne["revenu"].ecart_max == 0.5
    assert par_colonne["sexe"].lignes == 1
    assert c.colonnes_strictement_egales == 1
    assert "revenu : montants, 2 lignes" in rapport([c])


def test_cles_et_colonnes_d_un_seul_cote():
    reference = _reference()
    candidat = reference.iloc[:2].drop(columns="sexe").assign(autre=0)
    c = comparer_tables(reference, candidat, "person", cle="pers_id")
    assert c.cles_seulement_reference == 1
    assert c.colonnes_seulement_reference == ["sexe"]
    assert c.colonnes_seulement_candidat == ["autre"]
    assert not c.identique
