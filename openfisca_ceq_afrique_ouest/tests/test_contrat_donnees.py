"""Lignage et cibles externes des pays TaxeIneq (contrat optionnel d'openfisca-policy-app 0.12)."""

import pandas as pd
import pytest

engine = pytest.importorskip("openfisca_policy_app.engine")
if not hasattr(engine, "Target"):
    pytest.skip("openfisca-policy-app < 0.12", allow_module_level=True)

from openfisca_ceq_afrique_ouest.contrat_donnees import (
    ANNEE_TABLEAU_16,
    cibles,
    fichier_des_cibles,
    lignage,
)

LIGNES = ["Total tax revenue", "Personal Income Taxes", "Social Security Contributions", "Corporate Income Tax",
          "VAT", "Import Taxes", "Excise taxes", "on Oil Derivates",
          "on alcohol, tabac and other non-oil derivatives"]


def _classeur(tmp_path, inclus_alcool="YES"):
    colonnes = pd.MultiIndex.from_product([["Mali", "Senegal", "Cote d'Ivoire"],
                                           ["Millions FCFA", "Included in the analysis (YES/NO)"]])
    inclus = ["-", "YES", "YES", "NO", "YES", "YES", "-", "YES", inclus_alcool]
    valeurs = [10.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 1.5, 4.5]
    tableau = pd.DataFrame([[v, i] * 3 for v, i in zip(valeurs, inclus)], index=LIGNES, columns=colonnes)
    calage = pd.DataFrame({"iso": ["SEN", "SEN"], "year": [2011, 2012],
                           "DESC_3": ["Conso finale ménages (LCU)"] * 2, "montant": [7129.7572, 7471.6261]})
    chemin = tmp_path / "cibles.xlsx"
    with pd.ExcelWriter(chemin) as writer:
        calage.to_excel(writer, sheet_name="calage", index=False)
        tableau.to_excel(writer, sheet_name="tableau_16")
    return str(chemin)


def test_cibles_lignes_simulees_en_milliards(tmp_path):
    resultat = {c.variable: c for c in cibles("senegal", 2011, _classeur(tmp_path))}
    assert set(resultat) == {"personal_income_tax", "social_security_contributions", "value_added_tax",
                             "customs_duties", "excise_taxes", "consumption"}
    assert resultat["value_added_tax"].value == 4e9 and resultat["value_added_tax"].year == ANNEE_TABLEAU_16["senegal"]
    assert "2012 pour une enquête 2011" in resultat["value_added_tax"].note
    assert resultat["consumption"].year == 2011 and resultat["consumption"].value == pytest.approx(7129.7572e9)
    # Une sous-ligne d'accises non simulée : pas de cible d'accises.
    assert "excise_taxes" not in {c.variable for c in cibles("mali", 2011, _classeur(tmp_path, inclus_alcool="-"))}
    assert all("pour une enquête" not in c.note for c in cibles("mali", 2011, _classeur(tmp_path)))


def test_lignage_des_colonnes_harmonisees():
    colonnes = {c.column: c for c in lignage("mali")}
    assert colonnes["rev_i_salaires_formels"].variables == ("salaire",)
    assert colonnes["rev_i_salaires_formels"].table == "person"
    assert colonnes["rev_i_autoconsommation"].table == "household"
    assert colonnes["pond_m"].variables == ("household_weight",) and colonnes["pond_m"].table == "household"
    assert "absente" in colonnes["rev_i_pensions"].note and not colonnes["rev_i_salaires_formels"].note
    assert not {c.column: c for c in lignage("senegal")}["rev_i_pensions"].note


@pytest.mark.skipif(fichier_des_cibles() is None, reason="pas de fichier de cibles ([ceq] targets_file)")
def test_cibles_du_classeur_reel():
    resultat = {c.variable: c for c in cibles("mali", 2011)}
    assert resultat["personal_income_tax"].value == pytest.approx(57.6e9)
    assert resultat["value_added_tax"].value == pytest.approx(282.2e9)
    assert resultat["consumption"].value == pytest.approx(4283.357e9)
    assert {c.variable: c for c in cibles("cote_d_ivoire", 2014)}["value_added_tax"].year == 2015


def test_pas_de_recettes_d_une_autre_annee(tmp_path):
    """Issue #102 : une enquête 2018 ou 2021 ne reçoit pas les recettes 2011-2015 du classeur ; Sénégal 2021 lit les
    recettes sourcées du dépôt (data/recettes_publiees.yaml)."""
    from openfisca_ceq_afrique_ouest.contrat_donnees import recettes_publiees

    classeur = _classeur(tmp_path)
    assert recettes_publiees("senegal", 2012, classeur) == [
        r for r in recettes_publiees("senegal", 2012, classeur) if r["variable"] == "consumption"]
    assert recettes_publiees("cote_d_ivoire", 2018, classeur) == []
    sen_2021 = {c.variable: c for c in cibles("senegal", 2021, classeur)}
    assert set(sen_2021) == {"personal_income_tax", "social_security_contributions", "value_added_tax",
                             "customs_duties", "excise_taxes", "consumption"}
    assert sen_2021["value_added_tax"].value == pytest.approx(913.501e9) and sen_2021["value_added_tax"].year == 2021
    assert "rapport d'exécution budgétaire 2022-T4" in sen_2021["value_added_tax"].source
    assert all(c.year == 2021 for c in sen_2021.values())
