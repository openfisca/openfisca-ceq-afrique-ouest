"""Sénégal 2018 (OUT-18) : configuration ``SEN_2018`` et garde sur données (sautée sans la collection).

Garde établie le 29/12/2026 : le tableau individuel et le fichier produits sont identiques, colonne à colonne, à la
recette tbs-explorer ``docs/notes/reproduction/senegal/ehcvm-2018.yaml`` (revenus au bit près ; ``cov_i_lien_cm`` et
``cov_i_classe_frequente`` diffèrent par construction : rang 2018 ici, code 2021 par le sens dans la recette ; la
production les ramène aux libellés ou les écrit manquantes).
"""

import dataclasses

import numpy as np
import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import produits as p
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018 as m
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r21
from openfisca_ceq_afrique_ouest.data.ehcvm.production import configurations
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection

TOTAUX_MD = {  # totaux pondérés (pond_i), milliards de FCFA
    # #96 (Q484 a, 02/01/2027), valeurs avant : rev_i_salaires_formels 982.638 ; rev_i_salaires_informels 945.765 ;
    # rev_i_independants_taxe 347.833 ; rev_i_independants_Ntaxe 699.203 ; rev_i_agricoles 189.158 ; rev_i_autres
    # 387.279 ; rev_i_autoconsommation 189.202 ; rev_i_loyers_imputes 806.385 ; cov_i_conso 8427.707.
    "rev_i_salaires_formels": 1004.954, "rev_i_salaires_informels": 999.923,
    # #91 (parts du ménage s17q12, s17q20, s10q22, héritées de SEN 2021) : avant, 356.184, 712.911 et 209.321.
    "rev_i_independants_taxe": 249.223, "rev_i_independants_Ntaxe": 470.619,
    "rev_i_agricoles": 170.165,  # avant #72 (SEN 2018, ventes de pêche non annualisées) : 93.549
    "rev_i_autres": 447.47, "rev_i_pensions": 131.831, "rev_i_locatifs": 75.860,
    "rev_i_autres_revenus_capital": 16.662, "rev_i_autres_transferts": 767.618,
    "rev_i_autoconsommation": 189.195, "rev_i_loyers_imputes": 805.979, "cov_i_conso": 8424.197,
}


def test_sen_2018_regles_2021_et_civ_inchangee():
    """SEN 2018 garde les options SEN 2021 ; CIV 2018 n'a aucune des nouvelles options."""
    for champ in ("bornage_agricole", "elevage_lait_transforme", "proprietaire_hors_registre",
                  "dons_en_nature_dans_revenus", "pension_alimentaire_en_transfert_prive", "parts_du_menage"):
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
    assert (len(inc), inc["hh_id"].nunique()) == (66109, 7156)  # Q483 a : 11 non-résidents retirés (66 120 avant)
    for colonne, attendu in TOTAUX_MD.items():
        assert (inc[colonne] * inc["pond_i"]).sum() / 1e9 == pytest.approx(attendu, abs=1e-3), colonne
    assert (inc["rev_i_transferts_publics"] * inc["pond_i"]).sum() / 1e9 == pytest.approx(37.307, abs=1e-3)
    # #96 (Q484 a) : salaires versés déduits, plus de marges au plancher (avant : 37 ; avant #91 : 40).
    assert journal["independants_2018"]["planchees"] == 48
    prdt = p.construire_produits(p.SEN_2018_PRODUITS)
    assert len(prdt) == 273055


def test_transferts_publics_sen_2018():
    """PNBSF (s15 code 16, 25 000 FCFA × réceptions plafonnées à 4) et bourses universitaires (s02q28) : les
    deux transferts monétaires du papier AFD n° 338 observables dans l'EHCVM 2018 (ajoutés après la garde de la
    recette tbs-explorer, qui les laisse manquants)."""
    if repertoire_collection(m.SEN_2018.enquete) is None:
        pytest.skip("collection EHCVM Sénégal 2018 introuvable")
    from openfisca_ceq_afrique_ouest.data.ehcvm.socle import verifier
    dossier = verifier(m.SEN_2018.enquete)
    demo = r21.demographie(m.SEN_2018, dossier)
    pnbsf, s15 = m.transferts_publics(m.SEN_2018, dossier, demo)
    assert len(s15) == 1211 and set(s15["code"]) == {16}
    assert pnbsf.sum() == pytest.approx(s15["montant"].sum())  # tout est attribué
    bourses = m.bourses_universitaires(m.SEN_2018, dossier, demo)
    poids = demo["pond_i"].to_numpy()
    assert (pnbsf * poids).sum() / 1e9 == pytest.approx(20.662, abs=1e-3)
    assert (bourses * poids).sum() / 1e9 == pytest.approx(16.646, abs=1e-3)


def test_peche_sen_2018_ventes_mensuelles_annualisees(tmp_path):
    """Issue #71, portée au Sénégal 2018 après #72 (docs/notes/out18-sen-2018-papier-338.md § 3) : vente
    mensuelle de saison (``s18q17``/``s18q23``, sénégal 2018) × nombre de mois « Oui » de la saison (18.06,
    ``s18_1_me``), charges sur 12 mois inchangées ; ménage vendeur sans mois renseigné : vente nulle, journalisée
    (aucun mois inventé). Données synthétiques (deux ménages d'un membre, propriétaire = premier pêcheur
    ``s18q02__0``)."""
    config = m.SEN_2018
    ids = {"grappe": [1, 2], "menage": [1, 1], "vague": [1, 1]}

    def ecrire(racine, **colonnes):
        pd.DataFrame({**ids, **colonnes}).to_parquet(tmp_path / f"{config.t(racine)}.parquet")

    def mois(oui):
        return {k: [("Oui" if k <= oui else "Non"), None] for k in range(1, 13)}

    ecrire("s18_1_me", s18q10=[20.0, 0.0], s18q11=[0.0, 0.0], s18q02__0=[1.0, 1.0],
           **{f"s18q06_1__{k}": v for k, v in mois(3).items()},
           **{f"s18q06_2__{k}": v for k, v in mois(2).items()})
    ecrire("s18_2_me", s18q08=[100.0, 0.0])
    ecrire("s18_3_me", s18q17=[100.0, 40.0])
    ecrire("s18_4_me", s18q23=[50.0, 0.0])
    ecrire("ehcvm_welfare", hhweight=[2.0, 3.0])
    demo = pd.DataFrame({**ids, "numind": [1, 1], "pond_i": [2.0, 3.0], "cov_i_lien_cm": [1.0, 1.0]})

    r21.JOURNAL_CORRECTIONS.pop(("sen", 2018), None)
    montants, n_avec, n_sans = m.peche_regles_2021(config, tmp_path, demo)
    # ménage 1 : 3 × 100 + 2 × 50 − (20 + 100) = 280 ; ménage 2 : aucun mois renseigné -> vente nulle, charges 0
    assert np.asarray(montants).tolist() == [280.0, 0.0]
    assert n_avec == 1 and n_sans == 0
    assert r21.JOURNAL_CORRECTIONS[("sen", 2018)]["peche_ventes_sans_mois"] == {
        "lignes": 1, "montant": 40.0, "montant_pondere": 120.0}

    # Règle antérieure à #71/#72 (peche_table_mois=None) : 100 + 50 − 120 = 30 ; 40 pour le ménage 2.
    avant, _, _ = m.peche_regles_2021(dataclasses.replace(config, peche_table_mois=None), tmp_path, demo)
    assert np.asarray(avant).tolist() == [30.0, 40.0]
