import warnings

from openfisca_ceq_afrique_ouest.config_directory import config_directory


def test_env_var_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFISCA_DATA_MANAGER_CONFIG_DIR", str(tmp_path / "x"))
    assert config_directory() == tmp_path / "x"


def test_new_then_legacy(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENFISCA_DATA_MANAGER_CONFIG_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config_directory() == tmp_path / "openfisca-data-manager"  # aucun : le nouveau
    (tmp_path / "openfisca-survey-manager").mkdir()
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert config_directory() == tmp_path / "openfisca-survey-manager"
    assert any(issubclass(x.category, DeprecationWarning) for x in w)
    (tmp_path / "openfisca-data-manager").mkdir()
    assert config_directory() == tmp_path / "openfisca-data-manager"
