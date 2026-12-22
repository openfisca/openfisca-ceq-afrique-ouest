"""Graphe des variables de la préparation de l'EMOP 2011 (sans données).

Portés depuis la branche ``data-enquete-2011`` d'openfisca-mali (``tests/data/test_lignage.py``). Le test de copie
conforme de ``_lignage.py`` n'a plus d'objet : la copie est remplacée par openfisca_data_manager.lineage (colonnes)
et son graphe des variables (``VariableGraph``, ``variable``, depuis openfisca-data-manager 7.6, commun avec l'ENV 2015).
"""

import os
from pathlib import Path

import pytest
from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data.emop_2011.lignage import LIGNAGE, REVENUS, TITRE

DOSSIER_DATA = Path(__file__).resolve().parents[1] / "data" / "emop_2011"


def test_etapes_et_variables_brutes():
    assert LIGNAGE.check_steps() == []


def test_documentation_a_jour():
    """``data/emop_2011/LIGNAGE.md`` = ``python -m openfisca_ceq_afrique_ouest.data.emop_2011 lignage >
    openfisca_ceq_afrique_ouest/data/emop_2011/LIGNAGE.md``."""
    attendu = LIGNAGE.to_markdown(TITRE, labels=MARKDOWN_LABELS_FR)
    assert (DOSSIER_DATA / "LIGNAGE.md").read_text(encoding="utf-8") == attendu


@pytest.mark.skipif(not os.environ.get("OPENFISCA_MALI_TAXINEQ_DO"), reason="do-files TaxIneq absents")
def test_lignes_des_do_files():
    assert LIGNAGE.check_references(os.environ["OPENFISCA_MALI_TAXINEQ_DO"]) == []


def test_cibles_conformes_a_la_correspondance_du_modele():
    correspondance = pytest.importorskip("openfisca_ceq_afrique_ouest.data_ceq_correspondence")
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


def test_graphe_des_revenus():
    """Chaque colonne produite est une variable du graphe, et toute variable calculée sert une colonne produite."""
    from openfisca_ceq_afrique_ouest.data.emop_2011.revenus import COLONNES, GRAPHE

    assert set(COLONNES) <= set(GRAPHE.nodes)
    assert set(GRAPHE.nodes) - GRAPHE.upstream(COLONNES) == set()
    assert set(LIGNAGE.file(REVENUS)) == set(COLONNES)
    assert {"consommation", "depenses", "graine", "individus_p1", "transferts"} <= set(GRAPHE.inputs())


def test_graphe_de_la_consommation():
    """Toute table calculée sert la consommation, qui est l'entrée du même nom du graphe des revenus."""
    from openfisca_ceq_afrique_ouest.data.emop_2011 import revenus
    from openfisca_ceq_afrique_ouest.data.emop_2011.consommation import GRAPHE

    assert set(GRAPHE.nodes) - GRAPHE.upstream(["consommation"]) == set()
    assert "consommation" in revenus.GRAPHE.inputs()
    assert set(GRAPHE.inputs()) == {"depenses", "menages", "idmenage"}
