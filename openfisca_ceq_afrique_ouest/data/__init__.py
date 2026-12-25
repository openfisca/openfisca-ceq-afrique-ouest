import configparser
import os
from pathlib import Path

# Get config directory using XDG Base Directory specification
# Fallback to ~/.config if XDG_CONFIG_HOME is not set
xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
if xdg_config_home:
    config_files_directory = os.path.join(xdg_config_home, "openfisca-survey-manager")
else:
    config_files_directory = os.path.join(
        Path.home(), ".config", "openfisca-survey-manager"
    )


config_parser = configparser.ConfigParser()
config_parser.read(os.path.join(config_files_directory, "raw_data.ini"))


year_by_country = {
    "cote_d_ivoire": 2014,
    "mali": 2011,
    "senegal": 2011,
}


def survey_year_of(country, survey_year=None):
    """Année d'enquête des fichiers de ``country`` : ``survey_year`` si donnée, sinon :data:`year_by_country`.

    Les fichiers sont lus dans la section ``[<country>]`` de ``raw_data.ini``, clés ``consommation_<année>`` et
    ``revenus_harmonises_<année>`` : une autre enquête du même pays (EHCVM 2018, 2021) s'ajoute par deux clés.
    """
    return year_by_country[country] if survey_year is None else int(survey_year)


def get_data_file_paths(country, year):
    file_paths = dict(config_parser.items(country))

    for key in [f"consommation_{year}", f"revenus_harmonises_{year}"]:
        assert key in file_paths, f"No path for {key}. Available entries are {file_paths.keys()}"

    return file_paths[f"consommation_{year}"], file_paths[
        f"revenus_harmonises_{year}"
    ]
