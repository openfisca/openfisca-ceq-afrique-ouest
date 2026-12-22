"""Production des fichiers de données de l'ESPS 2011 au format attendu par openfisca-ceq-afrique-ouest.

Usage : ``python -m openfisca_ceq_afrique_ouest.data.esps_2011 produire --enquete <dossier DONNEES de l'ESPS 2011>
--sortie <dossier>``

Écrit ``TaxeIneq_prdt_SEN.dta`` (consommation) et ``TaxeIneq_inc_harm_SEN.dta`` (revenus), avec les étiquettes de
valeurs, une fiche ``fiche.json`` (empreintes des entrées et des sorties, version du paquet) et le lignage des
colonnes ``lignage.json`` (étape, variables brutes, ligne du do-file, statut de vérification : voir :mod:`.lignage`,
format d'openfisca_data_manager.lineage). Le dossier de sortie ne doit pas exister : une production ne réécrit jamais
une autre.

``python -m openfisca_ceq_afrique_ouest.data.esps_2011 lignage [--format md|json]`` affiche le lignage ; ``graphe``,
``fiche`` et ``expliquer`` lisent le graphe des variables.
"""

import argparse
import datetime
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data.esps_2011.consommation import (
    GRAPHE as GRAPHE_CONSOMMATION,
)
from openfisca_ceq_afrique_ouest.data.esps_2011.consommation import (
    construire_consommation,
)
from openfisca_ceq_afrique_ouest.data.esps_2011.enquete import (
    FICHIER_EQUIPEMENTS,
    FICHIER_INDIVIDUS,
    FICHIER_MENAGES,
)
from openfisca_ceq_afrique_ouest.data.esps_2011.lignage import (
    CONSOMMATION,
    LIGNAGE,
    REVENUS,
    TITRE,
)
from openfisca_ceq_afrique_ouest.data.esps_2011.revenus import (
    COLONNES,
    ETIQUETTES,
    GRAPHE,
    calculer,
    construire_revenus,
)

FICHIER_CONSOMMATION = "TaxeIneq_prdt_SEN.dta"
FICHIER_REVENUS = "TaxeIneq_inc_harm_SEN.dta"


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def etiquettes_age(enquete):
    """Étiquettes de l'âge (b3) dans l'enquête : 98 « 98 ans et plus », 99 « NSP »."""
    with pd.read_stata(enquete / FICHIER_INDIVIDUS, iterator=True) as lecteur:
        return lecteur.value_labels().get("b3", {})


def construire(enquete):
    enquete = Path(enquete)
    consommation = construire_consommation(enquete)
    revenus = construire_revenus(enquete, consommation)
    return consommation, revenus


def ecrire(consommation, revenus, enquete, sortie):
    """Écrit les deux .dta avec les types de stockage des fichiers Stata d'origine (float pour les montants calculés
    par ``gen``, double pour les sommes de ``collapse``), triés par ménage comme le fait le ``merge`` de Stata."""
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=False)
    consommation = consommation.astype({"prod_id": "float32", "durable": "float32"})
    consommation.to_stata(sortie / FICHIER_CONSOMMATION, write_index=False, version=118)
    etiquettes = dict(ETIQUETTES, cov_i_age=etiquettes_age(Path(enquete)))
    revenus_dta = revenus.sort_values(["hh_id", "pers_id"], kind="stable").copy()
    simple_precision = [c for c in revenus_dta.columns if c.startswith("rev_i_")]
    simple_precision += ["pond_i", "cov_m_conso_inclu_equipement"]
    revenus_dta[simple_precision] = revenus_dta[simple_precision].astype("float32")
    for colonne in etiquettes:
        # Les étiquettes de valeurs Stata exigent des entiers ; les manquants restent manquants.
        revenus_dta[colonne] = revenus_dta[colonne].astype("Int32").astype(float)
    revenus_dta.to_stata(sortie / FICHIER_REVENUS, write_index=False, version=118, value_labels=etiquettes)


def produire(enquete, sortie):
    enquete = Path(enquete)
    consommation, revenus = construire(enquete)
    orphelines = LIGNAGE.orphans(CONSOMMATION, consommation.columns) + LIGNAGE.orphans(REVENUS, revenus.columns)
    if orphelines:
        raise ValueError("lignage incomplet : " + " ; ".join(orphelines))
    ecrire(consommation, revenus, enquete, sortie)
    sortie = Path(sortie)
    (sortie / "lignage.json").write_text(LIGNAGE.to_json())
    fiche = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "openfisca_ceq_afrique_ouest": version("openfisca-ceq-afrique-ouest"),
        "entrees": {f: empreinte(enquete / f) for f in (FICHIER_INDIVIDUS, FICHIER_MENAGES, FICHIER_EQUIPEMENTS)},
        "sorties": {f: empreinte(sortie / f) for f in (FICHIER_CONSOMMATION, FICHIER_REVENUS, "lignage.json")},
        "effectifs": {
            "consommation_lignes": len(consommation),
            "menages": int(revenus.hh_id.nunique()),
            "individus": len(revenus),
        },
    }
    (sortie / "fiche.json").write_text(json.dumps(fiche, indent=2, ensure_ascii=False))
    return fiche


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m openfisca_ceq_afrique_ouest.data.esps_2011")
    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("produire", help="Produit la consommation et les revenus harmonisés de l'ESPS 2011")
    p.add_argument("--enquete", required=True, type=Path, help="Dossier DONNEES de l'ESPS 2011")
    p.add_argument("--sortie", required=True, type=Path, help="Dossier à créer")
    p = sous.add_parser("lignage", help="Affiche le lignage des colonnes produites")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p = sous.add_parser("graphe", help="Graphe des variables des revenus (Mermaid), réduit transitivement")
    p.add_argument("cibles", nargs="*", help="Tranche de ces variables (toutes par défaut)")
    p.add_argument("--complet", action="store_true", help="Sans réduction transitive")
    p.add_argument("--contracter", action="store_true", help="Chaînes linéaires repliées dans le libellé des arêtes")
    p.add_argument("--consommation", action="store_true", help="Graphe des tables de la consommation")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue (ex. ordre_lignes)")
    p = sous.add_parser("fiche", help="Fiche d'une variable des revenus (étape, dépendances, entrées brutes)")
    p.add_argument("variable")
    p.add_argument("--consommation", action="store_true", help="Table du graphe de la consommation")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue (ex. ordre_lignes)")
    p = sous.add_parser("expliquer", help="Valeurs de la tranche d'une variable des revenus pour un individu")
    p.add_argument("variable")
    p.add_argument("pers_id")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue (ex. ordre_lignes)")
    p.add_argument("--enquete", required=True, type=Path, help="Dossier DONNEES de l'ESPS 2011")
    args = parser.parse_args(argv)
    if args.commande == "lignage":
        rendu = LIGNAGE.to_markdown(TITRE, labels=MARKDOWN_LABELS_FR) if args.format == "md" else LIGNAGE.to_json()
        print(rendu, end="")
        return
    if args.commande in ("graphe", "fiche"):
        graphe = GRAPHE_CONSOMMATION if args.consommation else GRAPHE
        if args.commande == "fiche":
            print(graphe.describe(args.variable, args.sans))
            return
        garder = ["consommation"] if args.consommation else COLONNES
        mermaid = graphe.to_mermaid(
            args.cibles or None, compact=not args.complet, without=args.sans, contract=args.contracter, keep=garder
        )
        print(mermaid, end="")
        return
    if args.commande == "expliquer":
        valeurs = calculer(args.enquete, construire_consommation(args.enquete), [args.variable, "pers_id"])
        lignes = valeurs["pers_id"].index[valeurs["pers_id"] == args.pers_id]
        if len(lignes) != 1:
            raise SystemExit(f"pers_id {args.pers_id} : {len(lignes)} individu(s)")
        print(GRAPHE.explain(valeurs, args.variable, lignes[0], args.sans))
        return
    fiche = produire(args.enquete, args.sortie)
    print(json.dumps(fiche["effectifs"], ensure_ascii=False))


if __name__ == "__main__":
    main()
