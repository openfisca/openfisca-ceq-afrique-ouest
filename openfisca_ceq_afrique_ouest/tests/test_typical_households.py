"""Cas types (contrat d'openfisca-policy-app >= 0.9) : mécanique sans données, puis Sénégal sur données."""

import numpy as np
import pytest

from openfisca_ceq_afrique_ouest import typical_households as typical
from openfisca_ceq_afrique_ouest.tests.conftest import missing_data, missing_package

FLAGS = (("cadre", "Cadre", "Executive"),)


def test_values_and_modifications_round_trip():
    definition = {"salaires_smig": [3, 1.5], "nombre_enfants": 2, "pension_smig": 0, "statut": "celibataire",
                  "cadre": True}
    values = typical.values_from_definition(definition, FLAGS)
    assert values == {"couple": True, "conjoint_smig": 1.5, "nombre_enfants": 2, "pension_smig": 0.0,
                      "statut": "celibataire", "cadre": True}
    changes = typical.modifications(values, 4.0, FLAGS)
    assert changes["salaires_smig"] == [4.0, 1.5]
    single = typical.modifications({**values, "couple": False}, 2.0, FLAGS)
    assert single["salaires_smig"] == [2.0]


def test_merged_situation():
    one = {"persons": {"reference": {"x": 1}, "enfant_1": {}},
           "households": {"menage": {"personne_de_reference": ["reference"], "enfants": ["enfant_1"]}}}
    merged = typical.merged_situation([one, one])
    assert set(merged["persons"]) == {"reference_0", "enfant_1_0", "reference_1", "enfant_1_1"}
    assert merged["households"]["menage_1"] == {"personne_de_reference": ["reference_1"], "enfants": ["enfant_1_1"]}


def synthetic_table(n=1000):
    rng = np.random.default_rng(0)
    disposable = rng.lognormal(13, 1, n)
    return {"weight": np.ones(n), "adults": rng.integers(1, 5, n), "children": rng.integers(0, 6, n),
            "male": rng.random(n) < 0.7, "disposable": disposable, "vat": 0.1 * disposable,
            "customs": 0.02 * disposable}


def test_cell_widens():
    table = synthetic_table()
    _, level = typical.cell(table, 2, 1, True, k=10)
    assert level == 0
    mask, level = typical.cell(table, 2, 1, True, k=500)
    assert level > 0 and mask.sum() >= 500
    mask, level = typical.cell(table, 2, 1, True, k=10_000)
    assert level == len(typical.LEVELS) - 1 and mask.all()


def test_impute_shares():
    shares = typical.impute(synthetic_table(), 2, 2, True, [1e5, 1e6])
    assert shares["vat"] == pytest.approx([0.1, 0.1])
    assert shares["customs"] == pytest.approx([0.02, 0.02])


# --- détail par produit (LAB-07), sans données ------------------------------------------------------------------


def detailed_table(n=1000):
    """Table synthétique avec colonnes de détail par division ; chaque marche est la somme de ses divisions."""
    rng = np.random.default_rng(1)
    table = synthetic_table(n)
    table["weight"] = rng.uniform(0.5, 3, n)
    for tax, divisions in (("vat", ("01", "04", "07", "12")), ("customs", ("01", "03"))):
        for d in divisions:
            table[f"{tax}_{d}"] = rng.uniform(0, 0.05, n) * table["disposable"] * (rng.random(n) < 0.8)
        table[tax] = sum(table[f"{tax}_{d}"] for d in divisions)
    return table


def test_division():
    assert typical.division("1_1_1_4_1_item_2") == "01"
    assert typical.division("12_7_1_1_1_item_1") == "12"
    assert typical.division("01_1") == "01"
    assert typical.division("13_1") == typical.division("x_1") == "00"


def test_impute_detail_sums_to_step():
    """Mêmes voisins, même formule : la somme des parts imputées des divisions est la part imputée de la marche."""
    table = detailed_table()
    shares = typical.impute(table, 2, 1, True, [3e4, 4e5, 1e6, 1e8], k=50)
    assert typical.detail_keys(shares, "vat") == ["vat_01", "vat_04", "vat_07", "vat_12"]
    assert typical.detail_keys(shares, "customs") == ["customs_01", "customs_03"]
    for tax in typical.IMPUTED:
        total = sum(shares[key] for key in typical.detail_keys(shares, tax))
        assert total == pytest.approx(shares[tax], rel=1e-12)
        assert (shares[tax] > 0).all()
    # sans colonnes de détail : mêmes parts agrégées, aucune composante
    bare = {key: value for key, value in table.items() if "_" not in key}
    plain = typical.impute(bare, 2, 1, True, [3e4, 4e5, 1e6, 1e8], k=50)
    assert set(plain) == {"vat", "customs", "level"}
    assert plain["vat"] == pytest.approx(shares["vat"], rel=1e-12)


def test_detail_columns():
    """TVA = TTC − HT, douane = HT − HT hors douane, par poste, sommes par division ; contrôle de la somme."""
    amounts = {}
    for slug, (ttc, ht, hd) in {"1_1_1": (118, 100, 80), "1_2_item_1": (50, 50, 50), "7_1": (110, 100, 100),
                                "12_1": (0, 0, 0)}.items():
        amounts.update({f"poste_{slug}": ttc, f"depenses_ht_poste_{slug}": ht, f"depenses_ht_hd_poste_{slug}": hd})

    def value(name):
        return np.array([amounts[name], 2 * amounts[name]], dtype=float)

    columns = typical.detail_columns(amounts, value, {"vat": [28, 56], "customs": [20, 40]})
    assert set(columns) == {"vat_01", "vat_07", "vat_12", "customs_01", "customs_07", "customs_12"}
    assert columns["vat_01"] == pytest.approx([18, 36]) and columns["vat_07"] == pytest.approx([10, 20])
    assert columns["customs_01"] == pytest.approx([20, 40]) and not columns["customs_07"].any()
    with pytest.warns(UserWarning, match="somme des divisions"):
        columns = typical.detail_columns(amounts, value, {"vat": [28, 58], "customs": [20, 40]})
    assert set(columns) == {"customs_01", "customs_07", "customs_12"}
    assert typical.detail_columns({"poste_1": 0}, value, {"vat": [0, 0]}) == {}  # sans variables par poste


def test_detail_columns_douane_hors_accise():
    """Accise retirée avant la douane (openfisca-ceq#128) : v = 100, part importée 0,5, tarif 0,2, accise 0,5.
    HT hors douane = 100 ; HT = 100 × 1,5 × 1,1 = 165 ; accise = 165 × 0,5 / 1,5 = 55 ; douane = 10."""
    amounts = {"poste_2_2": 165 * 1.18, "depenses_ht_poste_2_2": 165, "depenses_ht_hd_poste_2_2": 100,
               "droits_accises_poste_2_2": 55}

    def value(name):
        return np.array([amounts[name]], dtype=float)

    columns = typical.detail_columns(amounts, value, {"customs": [10]}, douane_hors_accise=True)
    assert columns["customs_02"] == pytest.approx([10])
    with pytest.warns(UserWarning, match="somme des divisions"):  # sans le drapeau : 65, écart signalé
        assert typical.detail_columns(amounts, value, {"customs": [10]}) == {}


def test_detail_columns_core_generator():
    """Identités de :data:`typical.POSTE_TAXES` sur le générateur d'openfisca-ceq et le système du Sénégal (sans
    enquête) : produit exonéré, produit non importé, tarif exonéré ; somme des divisions = TVA et droits de douane."""
    if missing_package("senegal"):
        pytest.skip(missing_package("senegal"))
    pd = pytest.importorskip("pandas")
    from openfisca_ceq.tools.indirect_taxation import variables_generator as generator
    from openfisca_core.simulation_builder import SimulationBuilder

    from openfisca_ceq_afrique_ouest.app import TaxeIneqCountry, _catalog

    class Senegal(TaxeIneqCountry):
        code = "sn"
        legislation_country = "senegal"
        iso = "SEN"
        catalog = _catalog("Sénégal", "Senegal")

    system = Senegal().legislation_system()
    nomenclature = pd.DataFrame({
        "code_coicop": ["1.1.1", "1.1.2", "7.1.1", "12.1", "4.1.1_item_1"],
        "tva": ["taux_normal", "exonere", "taux_reduit", "taux_normal", "exonere"],
        "droits_douane": ["consommation_finale", "consommation_finale", "equipements", "exonere", "exonere"],
        "part_importation": [0.5, 1.0, 0.0, 0.3, 0.0],
    })
    generator.generate_postes_variables(system, {code: code for code in nomenclature.code_coicop})
    null_rates = ["exonere"]
    generator.generate_depenses_ht_postes_variables(system, "tva", nomenclature, null_rates=null_rates)
    generator.generate_fiscal_base_variables(system, "tva", nomenclature, null_rates)
    generator.generate_tariff_base_variables(system, "droits_douane", nomenclature, null_rates)
    generator.generate_ad_valorem_tax_variables(system, "tva", nomenclature, null_rates)
    generator.generate_tariff_variables(system, "droits_douane", nomenclature, null_rates)
    simulation = SimulationBuilder().build_default_simulation(system, count=3)
    period = "2019"
    rng = np.random.default_rng(2)
    for name in system.variables:
        if name.startswith("poste_"):
            simulation.set_input(name, period, rng.uniform(0, 1e5, 3))

    def value(variable):
        return np.asarray(simulation.calculate(variable, period), dtype=float)

    aggregates = {tax: value(variable) for tax, variable in typical.IMPUTED.items()}
    assert (aggregates["vat"] > 0).all() and (aggregates["customs"] > 0).all()
    columns = typical.detail_columns(system.variables, value, aggregates)
    for tax in typical.IMPUTED:
        total = sum(columns[key] for key in typical.detail_keys(columns, tax))
        assert total == pytest.approx(aggregates[tax], rel=1e-5)  # float32 d'OpenFisca
    assert not columns["vat_04"].any() and not columns["customs_04"].any()  # exonéré, non importé
    assert not columns["customs_07"].any() and columns["vat_07"].all()     # non importé, taux réduit
    assert not columns["customs_12"].any()                                  # tarif exonéré


@pytest.mark.parametrize("reading", typical.READINGS)
def test_senegal_cascade_detail_synthetic(monkeypatch, reading):
    """Cascade avec une table d'enquête synthétique (aucune enquête lue) : marches TVA et douane dépliables, une
    composante par division non nulle, somme des composantes = la marche ; table sans détail : non dépliables."""
    if missing_package("senegal"):
        pytest.skip(missing_package("senegal"))
    pytest.importorskip("openfisca_senegal.cas_types")
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    from openfisca_ceq_afrique_ouest.app import TaxeIneqCountry, _catalog

    tables = {"detail": detailed_table()}
    tables["bare"] = {key: value for key, value in tables["detail"].items() if "_" not in key}

    class Senegal(TaxeIneqCountry):
        code = "sn"
        legislation_country = "senegal"
        iso = "SEN"
        catalog = _catalog("Sénégal", "Senegal")
        table = "detail"

        def reference_system(self, options=None):  # sans postes de consommation (ni nomenclature)
            return self.legislation_system(self.survey_dataset_year(options))

        def _typical_table(self, options, reform=None):
            return tables[self.table]

        def build_scenario(self, options, reform=None):
            raise AssertionError("enquête lue")

    monkeypatch.setenv("POLICY_APP_MICRODATA", "1")
    monkeypatch.delenv("POLICY_APP_YEAR", raising=False)
    country = Senegal()
    options = country.default_options()
    household = country.typical_households(options, "fr")["couple_2_enfants"]
    steps = engine.grid_cascades(country, household, [household.wage, 3 * household.wage], options, reading,
                                 language="fr")
    for cascade in steps:
        engine.check_cascade(cascade)
        by_key = {s["key"]: s for s in cascade}
        for tax in typical.IMPUTED:
            parts = by_key[tax]["components"]
            assert parts and all(c["amount"] < 0 and c["imputed"] for c in parts)
            assert sum(c["amount"] for c in parts) == pytest.approx(by_key[tax]["amount"], abs=1e-6)
            assert {c["key"] for c in parts} <= set(typical.detail_keys(tables["detail"], tax))
        assert by_key["vat"]["components"][0]["label"].startswith("− TVA : alimentation")
    Senegal.table = "bare"
    bare = engine.grid_cascades(Senegal(), household, [household.wage], options, reading)[0]
    by_key = {s["key"]: s for s in bare}
    assert not by_key["vat"]["components"] and not by_key["customs"]["components"]
    assert by_key["vat"]["amount"] == pytest.approx(
        {s["key"]: s for s in steps[0]}["vat"]["amount"], rel=1e-9)


# --- Sénégal, sur données --------------------------------------------------------------------------------------

reason = missing_data("senegal") or missing_package("senegal")


@pytest.fixture(scope="module")
def senegal():
    if reason:
        pytest.skip(reason)
    pytest.importorskip("openfisca_senegal.cas_types")
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    from openfisca_ceq_afrique_ouest.app import TaxeIneqCountry, _catalog

    class Senegal(TaxeIneqCountry):
        code = "sn"
        legislation_country = "senegal"
        iso = "SEN"
        catalog = _catalog("Sénégal", "Senegal")

    country = Senegal()
    return country, engine, country.default_options()


@pytest.mark.parametrize("reading", typical.READINGS)
def test_senegal_grid(senegal, reading):
    country, engine, options = senegal
    assert engine.supported(country)
    households = country.typical_households(options, "fr")
    axis = engine.wage_axis(country, options, "fr")
    assert axis.reference == pytest.approx(209.10 * 173.33)
    for household in households.values():
        cascades = engine.grid_cascades(country, household, engine.wage_grid(axis.base, 10), options, reading,
                                        language="fr")
        assert len(cascades) == engine.N_POINTS
        disposable = [s["label"] for s in cascades[0]].index("Revenu disponible")
        assert all(s["imputed"] for s in cascades[0][disposable + 1:] if s["measure"] != "total")
        # LAB-07 : TVA et douane dépliables par division COICOP, somme des divisions = la marche
        for s in cascades[0][disposable + 1:]:
            if s["key"] in typical.IMPUTED:
                assert s["components"], s["key"]
                assert sum(c["amount"] for c in s["components"]) == pytest.approx(s["amount"], abs=0.5)


def test_senegal_disposable_income_is_ceq(senegal):
    """Le revenu disponible de la cascade (brut − cotisations salariales − impôt) est celui du cadre CEQ."""
    country, engine, options = senegal
    household = country.typical_households(options, "fr")["couple_2_enfants"]
    steps = engine.grid_cascades(country, household, [household.wage], options, "ceq")[0]
    amounts = {s["key"]: s["amount"] for s in steps}
    # à la main (openfisca-senegal, tests/test_cas_types.py) : 1 304 759 − 87 466 − 39 227
    assert amounts["gross"] + amounts["employee_contributions"] + amounts["income_tax"] == pytest.approx(
        1_178_066, abs=2)
    assert -0.3 < amounts["vat"] / 1_178_066 < 0


def test_senegal_custom_household(senegal):
    country, _, options = senegal
    with pytest.raises(ValueError):
        country.typical_household({"couple": False, "nombre_enfants": -1}, options)
    household = country.typical_household({"couple": True, "conjoint_smig": 1, "nombre_enfants": 3}, options)
    assert household.values["couple"] and household.values["nombre_enfants"] == 3


@pytest.mark.parametrize("reading", typical.READINGS)
def test_senegal_without_microdata(monkeypatch, reading):
    """Instance publique (POLICY_APP_MICRODATA=0) : l'enquête n'est jamais lue, cascade arrêtée au revenu disponible."""
    if missing_package("senegal"):
        pytest.skip(missing_package("senegal"))
    pytest.importorskip("openfisca_senegal.cas_types")
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    from openfisca_ceq_afrique_ouest.app import TaxeIneqCountry, _catalog

    class Senegal(TaxeIneqCountry):
        code = "sn"
        legislation_country = "senegal"
        iso = "SEN"
        catalog = _catalog("Sénégal", "Senegal")

        def build_scenario(self, options, reform=None):
            raise AssertionError("enquête lue sans microdonnées")

    monkeypatch.setenv("POLICY_APP_MICRODATA", "0")
    country = Senegal()
    options = country.default_options()
    household = country.typical_households(options, "fr")["couple_2_enfants"]
    steps = engine.grid_cascades(country, household, [household.wage], options, reading)[0]
    assert steps[-1]["key"] == "disposable"
    assert not any(s["imputed"] for s in steps)
    assert country.parameter_sections == ()   # TVA et douane, hors de la cascade, ne s'éditent pas
    warnings = country.warnings(options, "fr")
    assert warnings[0].startswith("Démonstration sur cas types")
    assert not any(w.startswith(("Base harmonisée", "Enquête ")) for w in warnings)
    assert country.data_fingerprint(options) is None  # « À propos » : pas d'empreinte du vide (e3b0c442…)


def test_public_year(monkeypatch):
    """``POLICY_APP_YEAR`` ne vaut que sans microdonnées ; une valeur non numérique est refusée."""
    from openfisca_ceq_afrique_ouest.app import public_year

    monkeypatch.setenv("POLICY_APP_YEAR", "2023")
    monkeypatch.delenv("POLICY_APP_MICRODATA", raising=False)
    assert public_year() is None
    monkeypatch.setenv("POLICY_APP_MICRODATA", "0")
    assert public_year() == 2023
    monkeypatch.setenv("POLICY_APP_YEAR", "")
    assert public_year() is None
    monkeypatch.setenv("POLICY_APP_YEAR", "vingt")
    with pytest.raises(ValueError):
        public_year()


PUBLIC_YEARS = (
    # openfisca-senegal >= 0.29.14 : revenu_foncier_brut calculable après 2012 (openfisca-senegal#147).
    pytest.param("senegal", "SEN", 2023, "couple_2_enfants"),
    pytest.param("cote_d_ivoire", "CIV", 2024, None),
    pytest.param("mali", "MLI", 2026, None),
)


@pytest.mark.parametrize(("legislation", "iso", "year", "name"), PUBLIC_YEARS)
def test_public_year_typical_households(monkeypatch, legislation, iso, year, name):
    """Instance publique avec ``POLICY_APP_YEAR`` (Q22) : cas types calculés dans l'année, année dans l'avertissement."""
    if missing_package(legislation):
        pytest.skip(missing_package(legislation))
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    from openfisca_ceq_afrique_ouest.app import TaxeIneqCountry, _catalog

    class Country(TaxeIneqCountry):
        code = iso[:2].lower()
        legislation_country = legislation
        catalog = _catalog(legislation, legislation)

        def build_scenario(self, options, reform=None):
            raise AssertionError("enquête lue sans microdonnées")

    Country.iso = iso
    monkeypatch.setenv("POLICY_APP_MICRODATA", "0")
    monkeypatch.setenv("POLICY_APP_YEAR", str(year))
    country = Country()
    options = country.default_options()
    assert country.year(options) == year
    assert country.survey_dataset_year(options) == year and not country.provisional(options)
    households = country.typical_households(options, "fr")
    household = households[name] if name else next(iter(households.values()))
    steps = engine.grid_cascades(country, household, [household.wage], options, "ceq")[0]
    assert steps[-1]["key"] == "disposable"
    assert f"Législation de {year} (cas types au 1er janvier {year})." in country.warnings(options, "fr")


# --- Mali, sur données -----------------------------------------------------------------------------------------

reason_mali = missing_data("mali") or missing_package("mali")


@pytest.fixture(scope="module")
def mali():
    if reason_mali:
        pytest.skip(reason_mali)
    pytest.importorskip("openfisca_mali.cas_types")
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    # adaptateur du lab (replis conventionnels : droits de douane avant 2015, TVA réduite avant 2012)
    lab = pytest.importorskip("public_policy_lab_mali.app")
    country = lab.Mali()
    return country, engine, country.default_options()


def test_mali_fields_without_status(mali):
    country, _, _ = mali
    keys = [field.key for field in country.typical_household_fields("fr")]
    assert keys == ["couple", "conjoint_smig", "nombre_enfants", "pension_smig"]


@pytest.mark.parametrize("reading", typical.READINGS)
def test_mali_grid(mali, reading):
    country, engine, options = mali
    assert engine.supported(country)
    axis = engine.wage_axis(country, options, "fr")
    assert axis.reference == 28_460
    for household in country.typical_households(options, "fr").values():
        cascades = engine.grid_cascades(country, household, engine.wage_grid(axis.base, 10), options, reading,
                                        language="fr")
        assert len(cascades) == engine.N_POINTS


def test_mali_disposable_income_is_ceq(mali):
    country, engine, options = mali
    household = country.typical_households(options, "fr")["couple_2_enfants"]
    steps = engine.grid_cascades(country, household, [household.wage], options, "ceq")[0]
    amounts = {s["key"]: s["amount"] for s in steps}
    # à la main (openfisca-mali >= 2.6, tests/test_cas_types.py) : 1 024 560 − 68 236 − (57 436 − 19 126),
    # réduction de deux points de la loi n°08-002 (2 % × 956 324 = 19 126) comprise
    assert amounts["gross"] + amounts["employee_contributions"] + amounts["income_tax"] == pytest.approx(
        918_014, abs=2)
    assert -0.3 < amounts["vat"] / 918_014 < 0


# --- Côte d'Ivoire, sur données --------------------------------------------------------------------------------

reason_civ = missing_data("cote_d_ivoire") or missing_package("cote_d_ivoire")


@pytest.fixture(scope="module")
def cote_d_ivoire():
    if reason_civ:
        pytest.skip(reason_civ)
    pytest.importorskip("openfisca_cote_d_ivoire.cas_types")
    engine = pytest.importorskip("openfisca_policy_app.engine.typical_households")
    lab = pytest.importorskip("public_policy_lab_cote_divoire.app")
    country = lab.CoteDIvoire()
    return country, engine, country.default_options()


def test_cote_d_ivoire_status_choices(cote_d_ivoire):
    country, _, _ = cote_d_ivoire
    status = next(field for field in country.typical_household_fields("fr") if field.key == "statut")
    assert list(status.choices) == ["celibataire", "veuf"]


@pytest.mark.parametrize("reading", typical.READINGS)
def test_cote_d_ivoire_grid(cote_d_ivoire, reading):
    country, engine, options = cote_d_ivoire
    assert engine.supported(country)
    axis = engine.wage_axis(country, options, "fr")
    assert axis.reference == 60_000
    for household in country.typical_households(options, "fr").values():
        cascades = engine.grid_cascades(country, household, engine.wage_grid(axis.base, 10), options, reading,
                                        language="fr")
        assert len(cascades) == engine.N_POINTS


def test_cote_d_ivoire_disposable_income_is_ceq(cote_d_ivoire):
    country, engine, options = cote_d_ivoire
    household = country.typical_households(options, "fr")["couple_2_enfants"]
    steps = engine.grid_cascades(country, household, [household.wage], options, "ceq")[0]
    amounts = {s["key"]: s["amount"] for s in steps}
    # à la main (openfisca-cote-d-ivoire, tests/test_cas_types.py) : 2 160 000 − 136 080 (CNPS) − 96 664
    # (IGR, IS et CN)
    assert amounts["gross"] + amounts["employee_contributions"] + amounts["income_tax"] == pytest.approx(
        1_927_256, abs=2)
    assert -0.3 < amounts["vat"] / 1_927_256 < 0
