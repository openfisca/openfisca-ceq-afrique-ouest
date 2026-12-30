"""Statuts de TVA posés pour les postes sans statut dans la nomenclature (décision Q373 a, 30/12/2026).

Sénégal : « Fêtes » (prod 122) et « Cérémonies » (prod 121) n'ont pas de statut TVA dans ``Produits_SEN.xlsx`` ;
ils sont déclarés exonérés explicitement (:mod:`openfisca_ceq_afrique_ouest.tva_statuts_manquants`), au lieu
d'être silencieusement absents de la table des taux.
"""

import pandas as pd
import pytest
from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
    country_tax_rate_by_code_coicop,
)

from openfisca_ceq_afrique_ouest.tva_statuts_manquants import (
    SEN_STATUTS_TVA_MANQUANTS,
    add_coicop_item_to_tax_benefit_system,
    appliquer_statuts_tva_manquants,
)


def _config_disponible():
    try:
        country_tax_rate_by_code_coicop("senegal")
    except Exception:  # noqa: BLE001
        return False
    return True


pytestmark = pytest.mark.skipif(not _config_disponible(), reason="nomenclature Produits_SEN.xlsx introuvable")


def test_fetes_ceremonies_absents_de_la_table_brute():
    """Garde de non-régression : si ce test casse, la nomenclature a changé -- revoir la décision Q373 a."""
    table = country_tax_rate_by_code_coicop("senegal")
    assert "12.7.1_item_1" not in set(table.code_coicop)
    assert "12.7.1_item_2" not in set(table.code_coicop)


def test_statuts_poses_explicitement():
    table = country_tax_rate_by_code_coicop("senegal")
    completee = appliquer_statuts_tva_manquants(table, SEN_STATUTS_TVA_MANQUANTS)
    assert len(completee) == len(table) + 2
    par_code = completee.set_index("code_coicop")
    for code in ("12.7.1_item_1", "12.7.1_item_2"):
        assert par_code.loc[code, "tva"] == "exonere"
        assert par_code.loc[code, "droits_douane"] == "exonere"


def test_doublon_refuse():
    table = country_tax_rate_by_code_coicop("senegal")
    ligne = pd.DataFrame([{"code_coicop": "12.7.1_item_1", "label_variable": "Ceremonies",
                            "tva": "exonere", "droits_douane": "exonere",
                            "part_importation": 0.0, "taxes_specifiques": "exonere"}])
    deja_la = pd.concat([table, ligne], ignore_index=True)
    with pytest.raises(ValueError, match="déjà présent"):
        appliquer_statuts_tva_manquants(deja_la, SEN_STATUTS_TVA_MANQUANTS)


def test_tva_postes_fetes_ceremonies_generee():
    """Les variables de TVA, absentes avant Q373 a, existent désormais pour les deux postes."""
    from openfisca_ceq import CountryTaxBenefitSystem as CEQTaxBenefitSystem

    tbs = CEQTaxBenefitSystem()
    add_coicop_item_to_tax_benefit_system(tbs, "senegal")
    for suffixe in ("item_1", "item_2"):
        assert f"depenses_ht_poste_12_7_1_{suffixe}" in tbs.variables
        assert f"poste_12_7_1_{suffixe}" in tbs.variables
