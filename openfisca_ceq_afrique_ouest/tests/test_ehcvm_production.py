"""Production des fichiers TaxeIneq depuis l'EHCVM (LAB-24) : recodages par libellé, colonnes à décider, lecture.

Synthétique sauf le dernier test (sauté sans la collection EHCVM Côte d'Ivoire 2021).
"""

import dataclasses
import json

import numpy as np
import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import production as prod
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018 as r18
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r21
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection
from openfisca_ceq_afrique_ouest.data.income_loader import lire_stata_etiquete


def _inc(lien, mstat, n=None):
    n = n or len(lien)
    return pd.DataFrame({
        "cov_i_lien_cm": lien, "cov_i_statut_matrimonial": mstat,
        "cov_i_sexe": [1.0] * n, "cov_m_urbain_rural": [2.0] * n,
        "cov_i_type_ecole": [1.0, 0.0, np.nan][:n] + [np.nan] * max(0, n - 3),
        "cov_i_secteur_publique_prive": [0.0] * n, "cov_i_secteur_formel_informel": [1.0] * n,
    })


def test_normaliser():
    assert prod.normaliser("Séparé(e)") == "separe(e)"
    assert prod.normaliser("Frère, sœur") == "frere, soeur"
    assert prod.normaliser("  Conjoint ( e ) ") == "conjoint ( e )"


def test_lien_et_statut_par_libelle_pas_par_rang():
    # SEN 2021 : 11 modalités de lien (rang 8 = Neveu/Nièce) ; CIV 2018 : 10 (rang 8 = Autres parents).
    sen = prod.harmoniser(_inc([1.0, 8.0, 10.0], [4.0, 7.0, np.nan]), r21.SEN_2021)
    assert sen["cov_i_lien_cm"].tolist() == [1.0, 5.0, 6.0]
    assert sen["cov_i_statut_matrimonial"].tolist() == [1.0, 3.0, 4.0]  # union libre, séparé, manquant
    civ = prod.harmoniser(_inc([8.0, 9.0, 10.0], [1.0, 2.0, 5.0]), r18.CIV_2018)
    assert civ["cov_i_lien_cm"].tolist() == [5.0, 6.0, 7.0]
    assert civ["cov_i_statut_matrimonial"].tolist() == [2.0, 1.0, 3.0]  # célibataire, monogame, veuf
    assert sen["cov_i_type_ecole"].tolist()[:2] == [1.0, 2.0] and np.isnan(sen["cov_i_type_ecole"].iloc[2])
    assert sen["cov_i_secteur_publique_prive"].eq(2.0).all() and sen["cov_i_secteur_formel_informel"].eq(1.0).all()


def test_libelle_ou_valeur_inconnus_arretent():
    config = r21.SEN_2021
    codes = dict(config.codes, lien=(*config.codes["lien"][:-1], "Locataire"))
    with pytest.raises(prod.LibelleInconnu, match="Locataire"):
        prod.harmoniser(_inc([1.0], [1.0]), type(config)(**{**config.__dict__, "codes": codes}))
    with pytest.raises(prod.LibelleInconnu, match="rangs hors"):
        prod.harmoniser(_inc([12.0], [1.0]), config)
    inc = _inc([1.0], [1.0])
    inc["cov_i_type_ecole"] = 2.0
    with pytest.raises(prod.LibelleInconnu, match="hors 0/1"):
        prod.harmoniser(inc, config)


def test_colonnes_a_decider_et_revenus_vides():
    inc = pd.DataFrame({c: [1.0] for c in prod.A_DECIDER} | {"rev_i_salaires_formels": [5.0],
                                                             "rev_i_transferts_publics": [np.nan]})
    with pytest.raises(SystemExit, match="rev_i_transferts_publics"):
        prod.preparer(inc, provisoire=False)
    out, vides = prod.preparer(inc, provisoire=True)
    assert vides == ["rev_i_transferts_publics"] and out["rev_i_transferts_publics"].tolist() == [0.0]
    assert out[list(prod.A_DECIDER)].isna().all().all() and out["rev_i_salaires_formels"].tolist() == [5.0]
    with pytest.raises(SystemExit, match="colonnes à décider"):
        prod.produire("sen", 2021, "/nulle/part", provisoire=False)


def test_sante_par_defaut_et_sans_sante():
    class Builder:
        def __init__(self, avec_sante):
            self.appels = []
            if avec_sante:
                self.COLONNES_SANTE = list(r21.COLONNES_SANTE)

        def construire(self, config, **options):
            self.appels.append(options)
            return pd.DataFrame({"x": [1.0]})

    b21 = Builder(avec_sante=True)
    assert prod.construire_revenus(b21, None)[1] == r21.COLONNES_SANTE
    assert b21.appels == [{"sante": True, "chiffre_affaires": True}]
    assert prod.construire_revenus(b21, None, sante=False)[1] == [] and b21.appels[-1] == {"chiffre_affaires": True}
    assert prod.construire_revenus(b21, None, sante=False, chiffre_affaires=False)[1] == []
    assert b21.appels[-1] == {}
    b_sans = Builder(avec_sante=False)  # module sans builder de recours
    assert prod.construire_revenus(b_sans, None)[1] == [] and b_sans.appels == [{"chiffre_affaires": True}]
    # Recours 2018 codés (Q429 a) : même liste de colonnes qu'en 2021.
    assert r18.COLONNES_SANTE == r21.COLONNES_SANTE


def test_ligne_de_commande_sante(monkeypatch):
    recus = []
    monkeypatch.setattr(prod, "produire", lambda *a: recus.append(a) or {
        "enquete": {}, "provisoire": True, "revenus_mis_a_zero": [], "colonnes_sante": [], "effectifs": {}})
    base = ["produire", "--pays", "sen", "--millesime", "2021", "--sortie", "/nulle/part", "--provisoire"]
    prod.main(base)
    prod.main([*base, "--sans-sante"])
    prod.main([*base, "--sans-chiffre-affaires"])
    assert [a[-2:] for a in recus] == [(True, True), (False, True), (True, False)]


def test_colonne_etiquetee_entierement_manquante_garde_ses_categories(tmp_path):
    chemin = tmp_path / "t.dta"
    pd.DataFrame({"a": [1.0, 2.0], "cov_i_cadre": [np.nan, np.nan]}).to_stata(
        chemin, write_index=False, version=118,
        value_labels={"a": {1: "x", 2: "y"}, "cov_i_cadre": {1: "non-cadre", 2: "cadre"}})
    lu = lire_stata_etiquete(chemin)
    assert lu["cov_i_cadre"].dtype == pd.CategoricalDtype(["non-cadre", "cadre"], ordered=True)
    assert lu["cov_i_cadre"].isna().all() and lu["a"].dtype.categories.tolist() == ["x", "y"]


@pytest.mark.skipif(repertoire_collection(r21.CIV_2021.enquete) is None,
                    reason="collection EHCVM Côte d'Ivoire 2021 introuvable")
def test_produire_civ_2021_provisoire(tmp_path):
    sortie = tmp_path / "civ2021"
    fiche = prod.produire("civ", 2021, sortie, provisoire=True)
    assert json.loads((sortie / "fiche.json").read_text())["provisoire"] is True
    assert fiche["colonnes_sante"] == r21.COLONNES_SANTE
    assert fiche["raw_data_ini"] == {"consommation_2021": "TaxeIneq_prdt_CIV.dta",
                                     "revenus_harmonises_2021": "TaxeIneq_inc_harm_CIV.dta"}
    inc = lire_stata_etiquete(sortie / "TaxeIneq_inc_harm_CIV.dta")
    assert inc["cov_i_lien_cm"].dtype.categories.tolist()[0] == "Chef du menage"
    assert (inc["cov_i_lien_cm"] == "Chef du menage").sum() == inc["hh_id"].nunique()
    assert inc["cov_i_cadre"].isna().all() and len(inc["cov_i_cadre"].cat.categories) == 2


def test_chiffre_affaires_independants_formels(monkeypatch):
    """#59 : ventes du mois x mois d'activité, entreprises formelles seules (NIF, RC ou patente), sommées par
    propriétaire ; 12 mois si s10q59 manque et l'entreprise est active ; 0 pour les informels et les absents."""
    oui, non = r21.CIV_2021.oui, "Non"
    s10 = pd.DataFrame({
        "grappe": [1, 1, 1, 1], "menage": [1, 1, 1, 1], "vague": [1, 1, 1, 1],
        "s10q15__0": [1.0, 1.0, 2.0, None],
        "s10q17a": [r21.BRANCHE_COMMERCE + ", détail et réparation", "Hotel et restauration",
                    r21.BRANCHE_COMMERCE + ", détail et réparation", None],
        "s10q46": [100.0, 50.0, 1000.0, 7.0], "s10q48": [0.0, 10.0, 0.0, 0.0], "s10q50": [0.0, None, 0.0, 0.0],
        "s10q55": [0.0, 5.0, 0.0, 0.0], "s10q58": [oui, oui, oui, oui], "s10q59": [6.0, None, 12.0, 12.0],
        "s10q30": [oui, non, non, oui], "s10q31": [non, non, non, non],
    })
    monkeypatch.setattr(r21, "table", lambda dossier, nom, colonnes: s10[colonnes])
    demo = pd.DataFrame({"grappe": [1, 1, 1], "menage": [1, 1, 1], "vague": [1, 1, 1], "numind": [1, 2, 3],
                         "pond_i": [1.0, 1.0, 1.0], "cov_i_lien_cm": [1.0, 2.0, 3.0]})
    config = dataclasses.replace(r21.CIV_2021, proprietaire_hors_registre=None)
    ca = r21.chiffre_affaires_independants(config, None, demo)
    # personne 1 : 100 x 6 (NIF) + 60 x 12 (patente, mois manquant -> 12) ; personne 2 : informelle ; 3 : absente
    assert ca.tolist() == [600.0 + 720.0, 0.0, 0.0]
    # Q271 a : personne 1, commerce (600) contre restauration (720) -> pas principalement commerce ;
    # personne 2 : commerce mais informelle -> 0
    assert r21.activite_commerciale_independants(config, None, demo).tolist() == [0.0, 0.0, 0.0]
    s10.loc[0, "s10q46"] = 200.0  # commerce 1 200 contre 720 -> commerce
    assert r21.activite_commerciale_independants(config, None, demo).tolist() == [1.0, 0.0, 0.0]
