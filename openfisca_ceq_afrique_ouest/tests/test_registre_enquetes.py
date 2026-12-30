"""Registre des enquêtes et rattachement des tests à données (Q338 b), sans données."""

import ast
from pathlib import Path

import pytest

from openfisca_ceq_afrique_ouest import registre_enquetes
from openfisca_ceq_afrique_ouest.tests.conftest import (
    ENQUETE_DE_REFERENCE,
    TESTS_A_DONNEES,
)

DOSSIER_TESTS = Path(__file__).parent


def test_registre_lisible_et_complet():
    enquetes = registre_enquetes.charger()
    assert {e.regime for e in enquetes.values()} <= set(registre_enquetes.REGIMES)
    # les trois enquêtes de référence (oracles TaxIneq) sont au régime reproduction
    for cle in ENQUETE_DE_REFERENCE.values():
        assert enquetes[cle].regime == "reproduction", cle
    for enquete in enquetes.values():
        assert enquete.cible, f"{enquete.cle} : cible vide (écrire « aucune »)"


def test_releve_ex_post_sans_vague_gelee_ni_sans_builder():
    for enquete in registre_enquetes.a_relever():
        assert enquete.regime == "ex_post" and enquete.builder and not enquete.gelee


def test_registre_refuse_un_regime_inconnu(tmp_path):
    chemin = tmp_path / "registre.csv"
    chemin.write_text(
        "pays,enquete,annee,regime,cible,servie_lab,gelee,builder,note\nsen,ehcvm,2021,bloquant,aucune,non,non,oui,\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="régime inconnu"):
        registre_enquetes.charger(chemin)


def _tests_definis(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    return {noeud.name for noeud in ast.walk(arbre) if isinstance(noeud, ast.FunctionDef)}


@pytest.mark.parametrize("cle", sorted(TESTS_A_DONNEES))
def test_rattachement_designe_un_test_existant(cle):
    """Un test renommé ou supprimé ne doit pas sortir en silence de la garde de fusion."""
    module, _, test = cle.partition("::")
    fichier = DOSSIER_TESTS / module
    assert fichier.is_file(), f"{module} introuvable"
    if test:
        assert test.split("[")[0] in _tests_definis(fichier), f"{cle} : test introuvable"
    assert TESTS_A_DONNEES[cle] in registre_enquetes.charger(), f"{cle} : enquête absente du registre"
