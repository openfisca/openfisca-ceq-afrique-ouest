"""Générateur des lots de relecture TaxIneQ (:mod:`...data.cartes_taxineq`) : synthétique, puis sur les trois registres."""

import importlib.util

import pytest
import yaml

from openfisca_ceq_afrique_ouest.data import cartes_taxineq as g

LIGNAGE = """# Lignage

## TaxeIneq_inc_harm_SEN.dta

verified : 34, rounded : 2.

## TaxeIneq_prdt_SEN.dta

verified : 4, rounded : 1.
"""


def _registre(tmp_path, cartes, choix=None, pieces=None):
    dossier = tmp_path / "esps_2011"
    dossier.mkdir()
    (dossier / "LIGNAGE.md").write_text(LIGNAGE, encoding="utf-8")
    choix = choix if choix is not None else [
        {"id": "sen_a", "raison": "convention",
         "versions": [{"id": "taxineq", "nature": "reproduite", "texte": "t", "source": "3b.do:L1"}]},
        {"id": "sen_b", "raison": "ecart_execution",
         "versions": [{"id": "taxineq", "nature": "reproduite", "texte": "t", "source": "3b.do:L2"}]},
    ]
    registre = {"choix": choix, "pieces_manquantes": pieces or [], "cartes": cartes}
    (dossier / "choix.yaml").write_text(yaml.safe_dump(registre, allow_unicode=True), encoding="utf-8")
    return tmp_path


def _carte(ref, **autres):
    return {"ref": ref, "title": {"fr": "Titre", "en": "Title"}, "yours": {"fr": "Le vôtre", "en": "Yours"}, **autres}


def test_lot_synthetique(tmp_path):
    dossier = _registre(tmp_path, [_carte("sen_a"), _carte("sen_b", text={"fr": "Texte", "en": "Text"})])
    lot = g.lot("esps_2011", dossier)
    assert lot["pack"]["id"] == "TAXINEQ-SN-ESPS2011-01"
    assert lot["pack"]["reviewer"]["id"] == "R-SN-01"
    assert lot["pack"]["reproduced"]["fr"] == ("Nous avons refait vos fichiers : sur les 36 colonnes du fichier de "
                                               "revenus, 34 sont identiques aux vôtres, 2 le sont à l'arrondi près.")
    assert [(c["id"], c["kind"], c["source"]) for c in lot["cards"]] == [
        ("SN1", "choice", "3b.do:L1"), ("SN2", "choice", "3b.do:L2")]
    assert "text" not in lot["cards"][0] and lot["cards"][1]["text"]["en"] == "Text"


def test_premiere_carte_neutre(tmp_path):
    dossier = _registre(tmp_path, [_carte("sen_b"), _carte("sen_a")])
    with pytest.raises(g.RegistreIncomplet, match="neutre"):
        g.lot("esps_2011", dossier)


def test_piece_manquante_et_refus(tmp_path):
    pieces = [{"id": "sen_piece_x", "fichier": "x.dta", "programme": "3b.do:L9"}]
    dossier = _registre(tmp_path, [_carte("sen_piece_x"), _carte("sen_b")], pieces=pieces)
    lot = g.lot("esps_2011", dossier)
    assert lot["cards"][0]["kind"] == "missing_piece" and lot["cards"][0]["source"] == "3b.do:L9"
    for cartes, motif in [([_carte("inconnu")], "sans choix"),
                          ([{"ref": "sen_a", "title": {"fr": "T"}, "yours": {"fr": "Y", "en": "Y"}}], "fr et en"),
                          ([_carte("sen_a")] * (g.MAX_CARTES + 1), "de 1 à")]:
        (dossier / "esps_2011" / "choix.yaml").unlink()
        (dossier / "esps_2011" / "LIGNAGE.md").unlink()
        (dossier / "esps_2011").rmdir()
        _registre(tmp_path, cartes, pieces=pieces)
        with pytest.raises(g.RegistreIncomplet, match=motif):
            g.lot("esps_2011", dossier)


@pytest.mark.parametrize("enquete", sorted(g.ENQUETES))
def test_registres_du_depot(enquete):
    """Chaque registre du dépôt donne un lot de 1 à 10 cartes ; chaque choix a sa source et son texte en regard."""
    registre = g.lire_registre(enquete)
    assert 8 <= len(registre["choix"]) <= 12
    for choix in registre["choix"]:
        assert choix["source"].strip() and g._source_choix(choix)
        assert "bug" not in yaml.safe_dump(choix).lower()
    lot = g.lot(enquete)
    assert 1 <= len(lot["cards"]) <= g.MAX_CARTES
    statuts = g.statuts_revenus(enquete)
    assert sum(statuts.values()) >= 20


@pytest.mark.skipif(importlib.util.find_spec("ppg_core") is None, reason="socle ppg_core absent (contrôle hors CI)")
@pytest.mark.parametrize("enquete", sorted(g.ENQUETES))
def test_lot_passe_le_controle_du_socle(enquete, tmp_path):
    from ppg_core import review_pack
    chemin = tmp_path / "lot.yml"
    chemin.write_text(yaml.safe_dump(g.lot(enquete), allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert review_pack.check(review_pack.load(chemin)) == []
