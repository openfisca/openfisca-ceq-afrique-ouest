"""Choix d'enquête dans l'adaptateur (LAB-24, openfisca-policy-app >= 0.15) : ``TaxeIneqCountry.survey_years``.

Synthétique : configuration ``raw_data.ini`` en mémoire, fichiers temporaires ; ni données ni simulation.
"""

import configparser

import pytest

pytest.importorskip("openfisca_policy_app.engine")

from openfisca_ceq_afrique_ouest import app


def _parser(tmp_path, keys):
    parser = configparser.ConfigParser()
    parser.add_section("senegal")
    for key in keys:
        path = tmp_path / f"{key}.dta"
        path.write_bytes(key.encode())
        parser.set("senegal", key, str(path))
    return parser


BASE = ("consommation_2011", "revenus_harmonises_2011")
EHCVM = ("consommation_2021", "revenus_harmonises_2021")


@pytest.fixture
def senegal(monkeypatch, tmp_path):
    def make(keys):
        parser = _parser(tmp_path, keys)
        monkeypatch.setattr(app, "_survey_manager_config", lambda: parser)

        class Senegal(app.TaxeIneqCountry):
            code = "sn"
            legislation_country = "senegal"
            iso = "SEN"
            catalog = app._catalog("Sénégal", "Senegal")

        return Senegal()

    return make


def test_annees_disponibles(tmp_path):
    parser = _parser(tmp_path, (*BASE, *EHCVM, "consommation_2018"))  # 2018 incomplète
    assert app.available_survey_years("senegal", parser) == (2011, 2021)
    assert app.available_survey_years("mali", parser) == ()


def test_une_seule_enquete_pas_de_choix(senegal):
    country = senegal(BASE)
    options = country.default_options()
    assert country.survey_years == (2011,)
    assert country.survey_dataset_year(options) == 2011
    assert not country.provisional(options)
    assert not any("provisoire" in w for w in country.warnings(options, "fr"))


def test_choix_d_enquete(senegal):
    country = senegal((*BASE, *EHCVM))
    assert country.survey_years == (2011, 2021)
    options = country.options_class(year=2021)
    assert country.survey_dataset_year(options) == 2021
    assert country.provisional(options)
    assert country.survey_label(2011) == "ESPS-II 2011"
    assert country.survey_label(2021) == "EHCVM 2021"
    assert "EHCVM 2021" in country.warnings(options, "fr")[0]
    assert "provisional" in country.warnings(options, "en")[0]
    assert not country.provisional(country.default_options())


def test_empreinte_par_enquete_et_stable(senegal):
    seule = senegal(BASE)
    reference = seule.data_fingerprint(seule.default_options())
    country = senegal((*BASE, *EHCVM))
    # Ajouter une enquête ne change pas l'empreinte de la base de référence (exports déjà publiés).
    assert country.data_fingerprint(country.default_options()) == reference
    assert set(country.data_files(2021)) == set(EHCVM)
    assert country.data_fingerprint(country.options_class(year=2021)) != reference


def test_liens_guide_et_explorateur(senegal):
    pays = senegal(BASE)
    assert [u for _, u in pays.links("fr")] == ["https://tax-benefit.org/senegal/fr/",
                                                "https://parameters.sn.tax-benefit.org/"]
    assert pays.links("en")[1][0] == "Legislation parameters (explorer)"
    assert set(app.GUIDES) == {"sn", "ml", "ci"}
