"""Sénégal 2018 (OUT-18) : configuration ``SEN_2018`` et garde sur données (sautée sans la collection).

Garde établie le 29/12/2026 : le tableau individuel et le fichier produits sont identiques, colonne à colonne, à la
recette tbs-explorer ``docs/notes/reproduction/senegal/ehcvm-2018.yaml`` (revenus au bit près ; ``cov_i_lien_cm`` et
``cov_i_classe_frequente`` diffèrent par construction : rang 2018 ici, code 2021 par le sens dans la recette ; la
production les ramène aux libellés ou les écrit manquantes).
"""

import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as p
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018 as m
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r21
from openfisca_ceq_afrique_ouest.data.ehcvm.production import configurations
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection

TOTAUX_MD = {  # totaux pondérés (pond_i), milliards de FCFA
    "rev_i_salaires_formels": 982.638, "rev_i_salaires_informels": 945.765,
    "rev_i_independants_taxe": 356.184, "rev_i_independants_Ntaxe": 712.911, "rev_i_agricoles": 93.549,
    "rev_i_autres": 387.279, "rev_i_pensions": 131.831, "rev_i_locatifs": 75.860,
    "rev_i_autres_revenus_capital": 16.662, "rev_i_autres_transferts": 767.618,
    "rev_i_autoconsommation": 189.202, "rev_i_loyers_imputes": 806.385, "cov_i_conso": 8427.707,
}


def test_sen_2018_regles_2021_et_civ_inchangee():
    """SEN 2018 garde les options SEN 2021 ; CIV 2018 n'a aucune des nouvelles options."""
    for champ in ("bornage_agricole", "elevage_lait_transforme", "proprietaire_hors_registre",
                  "dons_en_nature_dans_revenus", "pension_alimentaire_en_transfert_prive"):
        assert getattr(m.SEN_2018, champ) == getattr(r21.SEN_2021, champ)
    assert m.SEN_2018.numeros_membre_negatifs_manquants
    assert not m.CIV_2018.numeros_membre_negatifs_manquants
    assert m.SEN_2018.facteur_hhid == 1000 and m.CIV_2018.facteur_hhid == 100
    assert "sen" in m.PAYS_REGLES_2021 and "civ" not in m.PAYS_REGLES_2021


def test_production_trouve_sen_2018():
    config, config_produits, module = configurations("sen", 2018)
    assert config is m.SEN_2018 and config_produits is p.SEN_2018_PRODUITS and module is m


def test_correspondance_sen_2018():
    c = p.correspondance(p.SEN_2018_PRODUITS)
    assert len(c) == 599
    assert not c.duplicated(["source", "codpr", "modep"]).any()
    assert c.loc[c["prod_id"].notna(), "label_env"].ne("").all()


def test_garde_sen_2018():
    if repertoire_collection(m.SEN_2018.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2018 introuvable")
    journal = {}
    inc = m.construire(m.SEN_2018, journal=journal)
    assert (len(inc), inc["hh_id"].nunique()) == (66120, 7156)
    for colonne, attendu in TOTAUX_MD.items():
        assert (inc[colonne] * inc["pond_i"]).sum() / 1e9 == pytest.approx(attendu, abs=1e-3), colonne
    assert inc["rev_i_transferts_publics"].isna().all()  # aucun barème SEN : bénéficiaires journalisés seulement
    assert journal["independants_2018"]["planchees"] == 40
    assert r21.JOURNAL_S15[("sen", 2018)].set_index("code").loc[16, "menages"] == 1211
    prdt = p.construire_produits(p.SEN_2018_PRODUITS)
    assert len(prdt) == 273055
