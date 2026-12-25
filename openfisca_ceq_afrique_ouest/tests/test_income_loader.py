"""Somme par ménage indépendante de l'ordre des lignes (sans données)."""

import numpy as np
import pandas as pd

from openfisca_ceq_afrique_ouest.data.income_loader import sommer_par_groupe


def test_somme_independante_de_l_ordre():
    # Ménage sénégalais 70014 (ESPS 2011) : 13 parts de 2 571,43 et une de 362 571,44, en simple précision.
    # En simple précision, l'ordre du fichier Stata donne 396 000 et l'ordre par pers_id 396 000,06.
    part, grosse = 2571.428466796875, 362571.4375
    ordre_stata = np.array([part] * 12 + [grosse, part], dtype="float32")
    ordre_pers_id = np.array([part] * 8 + [grosse] + [part] * 5, dtype="float32")
    assert np.cumsum(ordre_stata)[-1] == np.float32(396000.0)
    assert np.cumsum(ordre_pers_id)[-1] == np.float32(396000.0625)
    a = sommer_par_groupe(pd.DataFrame({"hh_id": ["70014"] * 14, "rev": ordre_stata}), "hh_id")
    b = sommer_par_groupe(pd.DataFrame({"hh_id": ["70014"] * 14, "rev": ordre_pers_id}), "hh_id")
    valeurs = ordre_stata
    assert a.rev.dtype == np.float64
    assert a.rev.iloc[0] == b.rev.iloc[0]
    assert a.rev.iloc[0] == valeurs.astype("float64").sum()
