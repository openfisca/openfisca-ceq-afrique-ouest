"""Production des fichiers de données de l'EMOP 2011 au format attendu par openfisca-ceq-afrique-ouest.

Usage : ``python -m openfisca_ceq_afrique_ouest.data.emop_2011 produire --enquete <dossier DONNEES de l'EMOP 2011> --sortie <dossier>``

Écrit ``TaxeIneq_prdt_MLI.dta`` (consommation) et ``TaxeIneq_inc_harm_MLI.dta`` (revenus), avec les étiquettes de
valeurs, et une fiche ``fiche.json`` (empreintes des entrées et des sorties, version du paquet, graine des tirages).
Le dossier de sortie ne doit pas exister : une production ne réécrit jamais une autre.

Les revenus d'activité imputés sont tirés avec le générateur de numpy (voir :mod:`.revenus`) : ils suivent la loi du
do-file mais diffèrent des valeurs du fichier Stata livré. ``--tirages-de <TaxeIneq_inc_harm_MLI.dta>`` les reprend
du fichier livré (voir :func:`.revenus.tirages_repris`), pour comparer au run Stata sans l'effet du générateur.
"""

import argparse
import datetime
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data.emop_2011 import enquete as emop_2011
from openfisca_ceq_afrique_ouest.data.emop_2011.consommation import (
    GRAPHE as GRAPHE_CONSOMMATION,
)
from openfisca_ceq_afrique_ouest.data.emop_2011.consommation import (
    construire_consommation,
)
from openfisca_ceq_afrique_ouest.data.emop_2011.lignage import LIGNAGE, TITRE
from openfisca_ceq_afrique_ouest.data.emop_2011.revenus import (
    COLONNES,
    ETIQUETTES,
    GRAINE,
    GRAPHE,
    construire_revenus,
    tirages_repris,
)

FICHIER_CONSOMMATION = "TaxeIneq_prdt_MLI.dta"
FICHIER_REVENUS = "TaxeIneq_inc_harm_MLI.dta"


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def etiquettes_region(enquete):
    """Étiquettes de la région dans l'enquête (fichier P3), reprises telles quelles par le do-file."""
    with pd.read_stata(enquete / emop_2011.FICHIER_INDIVIDUS_P3, iterator=True) as lecteur:
        return lecteur.value_labels().get("region", {})


def construire(enquete, tirages=None, graine=GRAINE):
    enquete = Path(enquete)
    depenses = emop_2011.lire_depenses(enquete)
    consommation = construire_consommation(enquete, depenses)
    revenus = construire_revenus(enquete, consommation, depenses, tirages=tirages, graine=graine)
    return consommation, revenus


def ecrire(consommation, revenus, enquete, sortie):
    """Écrit les deux .dta avec les types de stockage des fichiers Stata d'origine (float pour les montants calculés
    par ``gen`` dans le run en simple précision, double sinon), triés par ménage comme le fait le ``merge`` de Stata."""
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=False)
    consommation = consommation.astype({"prod_id": "int16"})
    consommation.to_stata(sortie / FICHIER_CONSOMMATION, write_index=False, version=118)
    etiquettes = dict(ETIQUETTES, cov_m_region=etiquettes_region(Path(enquete)))
    revenus_dta = revenus.sort_values(["hh_id", "pers_id"], kind="stable").copy()
    simple_precision = [c for c in revenus_dta.columns if c.startswith("rev_i_")]
    simple_precision += ["pond_i", "cov_m_conso_inclu_equipement"]
    revenus_dta[simple_precision] = revenus_dta[simple_precision].astype("float32")
    for colonne in etiquettes:
        # Les étiquettes de valeurs Stata exigent des entiers ; les manquants restent manquants.
        revenus_dta[colonne] = revenus_dta[colonne].astype("Int32").astype(float)
    revenus_dta.to_stata(sortie / FICHIER_REVENUS, write_index=False, version=118, value_labels=etiquettes)


def produire(enquete, sortie, graine=GRAINE, tirages_de=None):
    """``tirages_de`` : fichier ``TaxeIneq_inc_harm_MLI.dta`` livré dont reprendre les revenus imputés (voir
    :func:`.revenus.tirages_repris`) ; sinon tirages de numpy avec ``graine``."""
    enquete = Path(enquete)
    tirages = tirages_repris(tirages_de) if tirages_de is not None else None
    consommation, revenus = construire(enquete, tirages=tirages, graine=graine)
    orphelines = LIGNAGE.orphans(FICHIER_CONSOMMATION, consommation.columns) + LIGNAGE.orphans(
        FICHIER_REVENUS, revenus.columns
    )
    if orphelines:
        raise ValueError("lignage incomplet : " + " ; ".join(orphelines))
    ecrire(consommation, revenus, enquete, sortie)
    sortie = Path(sortie)
    fiche = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "openfisca_ceq_afrique_ouest": version("openfisca-ceq-afrique-ouest"),
        "graine": graine,
        "tirages_de": empreinte(tirages_de) if tirages_de is not None else None,
        "entrees": {f: empreinte(enquete / f) for f in emop_2011.FICHIERS},
        "sorties": {f: empreinte(sortie / f) for f in (FICHIER_CONSOMMATION, FICHIER_REVENUS)},
        "effectifs": {
            "consommation_lignes": len(consommation),
            "menages": int(revenus.hh_id.nunique()),
            "individus": len(revenus),
        },
    }
    (sortie / "fiche.json").write_text(json.dumps(fiche, indent=2, ensure_ascii=False))
    return fiche


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m openfisca_ceq_afrique_ouest.data.emop_2011")
    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("produire", help="Produit la consommation et les revenus harmonisés de l'EMOP 2011")
    p.add_argument("--enquete", required=True, type=Path, help="Dossier DONNEES de l'EMOP 2011")
    p.add_argument("--sortie", required=True, type=Path, help="Dossier à créer")
    p.add_argument("--graine", type=int, default=GRAINE, help="Graine des tirages des revenus imputés")
    p.add_argument(
        "--tirages-de", type=Path, help="TaxeIneq_inc_harm_MLI.dta livré : revenus imputés repris de ce fichier"
    )
    p = sous.add_parser("lignage", help="Affiche le lignage des colonnes produites")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p = sous.add_parser("graphe", help="Graphe des variables des revenus (Mermaid), réduit transitivement")
    p.add_argument("cibles", nargs="*", help="Tranche de ces variables (toutes par défaut)")
    p.add_argument("--complet", action="store_true", help="Sans réduction transitive")
    p.add_argument("--consommation", action="store_true", help="Graphe des tables de la consommation")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue (ex. idmenage)")
    p.add_argument("--contracter", action="store_true", help="Chaînes linéaires repliées dans le libellé des arêtes")
    p = sous.add_parser("fiche", help="Fiche d'une variable des revenus (étape, dépendances, entrées brutes)")
    p.add_argument("variable")
    p.add_argument("--consommation", action="store_true", help="Table du graphe de la consommation")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue")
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
    fiche = produire(args.enquete, args.sortie, args.graine, args.tirages_de)
    print(json.dumps(fiche["effectifs"], ensure_ascii=False))


if __name__ == "__main__":
    main()
