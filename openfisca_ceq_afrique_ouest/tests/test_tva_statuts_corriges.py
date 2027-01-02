"""Statut de TVA corrigé pour un poste que la nomenclature classe contre le droit (décision Q502 a, 02/01/2027).

Côte d'Ivoire : « Produits pharmaceutiques » (prod_id 40) est au taux normal dans ``Produits_CIV.xlsx`` ; le CGI
(art. 355) exonère les médicaments (issue #110). La correction est explicite et gardée
(:mod:`openfisca_ceq_afrique_ouest.tva_statuts_manquants`).
"""

import pandas as pd
import pytest
from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
    country_tax_rate_by_code_coicop,
)

from openfisca_ceq_afrique_ouest.tva_statuts_manquants import (
    CIV_STATUTS_TVA_CORRIGES,
    add_coicop_item_to_tax_benefit_system,
    appliquer_statuts_tva_corriges,
)

FILTRE = "bien_durable == 0"


def _config_disponible():
    try:
        country_tax_rate_by_code_coicop("cote_d_ivoire", filter_expression=FILTRE)
    except Exception:  # noqa: BLE001
        return False
    return True


pytestmark = pytest.mark.skipif(not _config_disponible(), reason="nomenclature Produits_CIV.xlsx introuvable")


def test_produits_pharmaceutiques_au_taux_normal_dans_la_table_brute():
    """Garde de non-régression : si ce test casse, la nomenclature a changé -- revoir la correction Q502 a."""
    par_code = country_tax_rate_by_code_coicop("cote_d_ivoire", filter_expression=FILTRE).set_index("code_coicop")
    assert par_code.loc["6.1.1_item_2", "label_variable"] == "Produits pharmaceutiques"
    assert par_code.loc["6.1.1_item_2", "tva"] == "taux_normal"


def test_statut_corrige_explicitement():
    table = country_tax_rate_by_code_coicop("cote_d_ivoire", filter_expression=FILTRE)
    corrigee = appliquer_statuts_tva_corriges(table, CIV_STATUTS_TVA_CORRIGES)
    assert len(corrigee) == len(table)
    assert corrigee.set_index("code_coicop").loc["6.1.1_item_2", "tva"] == "exonere"
    autres = corrigee["code_coicop"] != "6.1.1_item_2"
    pd.testing.assert_frame_equal(corrigee[autres], table[autres])
    assert table.set_index("code_coicop").loc["6.1.1_item_2", "tva"] == "taux_normal"  # entrée intacte


def test_nomenclature_changee_refusee():
    table = country_tax_rate_by_code_coicop("cote_d_ivoire", filter_expression=FILTRE)
    deja_corrigee = appliquer_statuts_tva_corriges(table, CIV_STATUTS_TVA_CORRIGES)
    with pytest.raises(ValueError, match="périmée"):
        appliquer_statuts_tva_corriges(deja_corrigee, CIV_STATUTS_TVA_CORRIGES)
    sans_la_ligne = table[table["code_coicop"] != "6.1.1_item_2"]
    with pytest.raises(ValueError, match="0 ligne"):
        appliquer_statuts_tva_corriges(sans_la_ligne, CIV_STATUTS_TVA_CORRIGES)


def test_tva_du_poste_nulle_dans_le_systeme():
    """Un ménage qui achète 1 000 F de produits pharmaceutiques ne paie pas de TVA ; sans correction : 18 %."""
    from openfisca_core.simulation_builder import SimulationBuilder

    from openfisca_ceq_afrique_ouest.ceq_framework import ceq
    from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class

    pytest.importorskip("openfisca_cote_d_ivoire")
    year = "2021"

    def tva(corrections):
        classe = country_tax_benefit_system_class("cote_d_ivoire")
        classe.legislation_country = "cote_d_ivoire"  # comme survey_scenario.build_tax_benefit_system
        tbs = ceq(classe())
        add_coicop_item_to_tax_benefit_system(tbs, "cote_d_ivoire", corrections=corrections)
        situation = {"persons": {"a": {}}, "households": {"h": {
            "personnes_de_reference": ["a"], "poste_6_1_1_item_2": {year: 1000.0}}}}
        return float(SimulationBuilder().build_from_entities(tbs, situation).calculate("tva", year)[0])

    assert tva(None) == pytest.approx(0.0, abs=0.01)
    assert tva(()) == pytest.approx(1000.0 * 0.18 / 1.18, abs=0.05)
