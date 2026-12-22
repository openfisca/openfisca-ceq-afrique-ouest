"""Graphes et lignage de la préparation de l'ENV 2015 (sans données, sauf les do-files TaxIneq).

Lignage des colonnes et graphe des variables : openfisca_data_manager.lineage (``Lineage``, ``VariableGraph``, depuis
7.6). Le test de copie conforme du module du socle (``_lignage.py``) n'a plus d'objet.
"""

import os
from pathlib import Path

import pytest
from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data.env_2015.lignage import (
    CONSOMMATION,
    LIGNAGE,
    MODULES,
    REVENUS,
    TITRE,
)

DOSSIER_DATA = Path(__file__).resolve().parents[1] / "data" / "env_2015"
TAXINEQ = os.environ.get("OPENFISCA_COTE_D_IVOIRE_TAXINEQ")


def test_etapes_et_variables_brutes():
    assert LIGNAGE.check_steps() == []


def test_documentation_a_jour():
    """``data/env_2015/LIGNAGE.md`` = ``python -m openfisca_ceq_afrique_ouest.data.env_2015 lignage >
    openfisca_ceq_afrique_ouest/data/env_2015/LIGNAGE.md``."""
    attendu = LIGNAGE.to_markdown(TITRE, labels=MARKDOWN_LABELS_FR)
    assert (DOSSIER_DATA / "LIGNAGE.md").read_text(encoding="utf-8") == attendu


@pytest.mark.skipif(not (TAXINEQ and (Path(TAXINEQ) / "do").is_dir()), reason="do-files TaxIneq absents")
def test_lignes_des_do_files():
    assert LIGNAGE.check_references(Path(TAXINEQ) / "do") == []


def test_cibles_conformes_a_la_correspondance_du_modele():
    from openfisca_ceq_afrique_ouest import data_ceq_correspondence as correspondance

    attendu = {
        **correspondance.model_by_data_id_variable,
        **correspondance.model_by_data_role_index_variable,
        **correspondance.ceq_input_by_harmonized_variable,
        **correspondance.ceq_intermediate_by_harmonized_variable,
        **correspondance.non_ceq_input_by_harmonized_variable,
        **correspondance.other_model_by_harmonized_person_variable,
    }
    attendu.update({colonne: variable for variable, colonne in correspondance.data_by_model_weight_variable.items()})
    attendu = {c: v for c, v in attendu.items() if c in LIGNAGE.file(REVENUS)}
    assert LIGNAGE.check_targets("openfisca-ceq-afrique-ouest", attendu) == []


def test_colonnes_declarees():
    from openfisca_ceq_afrique_ouest.data.env_2015.ceq import COLONNES_REVENUS

    assert LIGNAGE.orphans(REVENUS, COLONNES_REVENUS) == []
    assert LIGNAGE.orphans(CONSOMMATION, ["hh_id", "prod_id", "depense", "bien_durable"]) == []


def test_graphes_sans_variable_morte():
    """Toute variable calculée d'une étape sert une colonne de son fichier."""
    from openfisca_ceq_afrique_ouest.data.env_2015.production import SORTIES

    for etape, module in MODULES.items():
        assert set(module.GRAPHE.nodes) - module.GRAPHE.upstream(SORTIES[etape]) == set(), etape


def test_graphe_des_menages():
    """Les entrées de l'étape 1a sont des colonnes des sections de l'ENV et des fichiers AFD, nommées dans le
    lignage."""
    from openfisca_ceq_afrique_ouest.data.env_2015 import menages
    from openfisca_ceq_afrique_ouest.data.env_2015.lignage import SOURCES_1A

    assert set(menages.GRAPHE.inputs()) == set(SOURCES_1A)
