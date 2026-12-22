"""Cohérence du lignage des colonnes produites de l'ESPS 2011 (sans données d'enquête).

Portés depuis la branche ``lignage-pilote`` d'openfisca-senegal (``tests/data/test_lignage.py``). Le test de copie
conforme de ``_lignage.py`` n'a plus d'objet : la copie est remplacée par openfisca_data_manager.lineage (colonnes)
et son graphe des variables (``VariableGraph``, ``variable``, depuis openfisca-data-manager 7.6, commun avec l'ENV 2015 et l'EMOP 2011).
La vérification des lignes du do-file demande les scripts du projet TaxIneq (``OPENFISCA_SENEGAL_TAXINEQ_DO`` :
dossier ``do``) ; elle est sautée sinon. Les statuts sont vérifiés par le test de reproduction.
"""

import os
from pathlib import Path

import pytest
from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data.esps_2011.lignage import (
    CONSOMMATION,
    LIGNAGE,
    REVENUS,
    TITRE,
)

DOSSIER_DATA = Path(__file__).resolve().parents[1] / "data" / "esps_2011"


def test_etapes_et_variables_brutes():
    assert LIGNAGE.check_steps() == []


def test_documentation_a_jour():
    """``data/esps_2011/LIGNAGE.md`` = ``python -m openfisca_ceq_afrique_ouest.data.esps_2011 lignage >
    openfisca_ceq_afrique_ouest/data/esps_2011/LIGNAGE.md``."""
    attendu = LIGNAGE.to_markdown(TITRE, labels=MARKDOWN_LABELS_FR)
    assert (DOSSIER_DATA / "LIGNAGE.md").read_text(encoding="utf-8") == attendu


@pytest.mark.skipif(not os.environ.get("OPENFISCA_SENEGAL_TAXINEQ_DO"), reason="do-files TaxIneq absents")
def test_lignes_des_do_files():
    assert LIGNAGE.check_references(os.environ["OPENFISCA_SENEGAL_TAXINEQ_DO"]) == []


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
    from openfisca_ceq_afrique_ouest.data.esps_2011.revenus import COLONNES, GRAPHE

    assert set(COLONNES) <= set(GRAPHE.nodes)
    assert set(GRAPHE.nodes) - GRAPHE.upstream(COLONNES + ["ordre_lignes"]) == set()
    assert set(LIGNAGE.file(REVENUS)) == set(COLONNES)


def test_graphe_de_la_consommation():
    """Toute table calculée sert la consommation, qui est l'entrée du même nom du graphe des revenus ; chaque colonne
    du fichier de consommation a pour étape ce nœud."""
    from openfisca_ceq_afrique_ouest.data.esps_2011 import revenus
    from openfisca_ceq_afrique_ouest.data.esps_2011.consommation import GRAPHE

    assert set(GRAPHE.nodes) - GRAPHE.upstream(["consommation"]) == set()
    assert "consommation" in revenus.GRAPHE.inputs()
    assert set(GRAPHE.inputs()) == {"menages", "equipements", "a07b", "a08", "ftv2"}
    assert {c.step for c in LIGNAGE.columns if c.file == CONSOMMATION} == {
        "openfisca_ceq_afrique_ouest.data.esps_2011.consommation:consommation"
    }
