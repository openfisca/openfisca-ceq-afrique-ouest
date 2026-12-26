"""Dossier de configuration des données (raw_data.ini, config.ini).

Même ordre que openfisca-data-manager 7.8 (décision Q67 b) :
``$OPENFISCA_DATA_MANAGER_CONFIG_DIR`` > ``$XDG_CONFIG_HOME/openfisca-data-manager`` > ancien dossier
``$XDG_CONFIG_HOME/openfisca-survey-manager`` (repli, avec avertissement). Si aucun n'existe, le nouveau.
"""

import os
import warnings
from pathlib import Path

NEW = "openfisca-data-manager"
LEGACY = "openfisca-survey-manager"


def config_directory() -> Path:
    explicit = os.environ.get("OPENFISCA_DATA_MANAGER_CONFIG_DIR")
    if explicit:
        return Path(explicit)
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    if (base / NEW).is_dir():
        return base / NEW
    if (base / LEGACY).is_dir():
        warnings.warn(f"dossier de configuration {base / LEGACY} : ancien nom, utiliser {base / NEW} "
                      "(openfisca-data-manager migrate-config-directory)", DeprecationWarning, stacklevel=2)
        return base / LEGACY
    return base / NEW
