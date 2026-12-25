"""Production des fichiers de données de l'ENV 2015 au format attendu par openfisca-ceq-afrique-ouest.

Usage : ``python -m openfisca_ceq_afrique_ouest.data.env_2015 produire --wb <dossier WB> --afd <dossier AFD> --sortie <dossier>
[--alimentation-du-run <dossier wip>]``

Écrit ``TaxeIneq_prdt_CIV.dta`` (consommation par produit) et ``TaxeIneq_inc_harm_CIV.dta`` (revenus harmonisés) et
une fiche ``fiche.json`` (empreintes des entrées et des sorties, version du paquet, effectifs) et le lignage des
colonnes ``lignage.json`` (voir :mod:`.lignage`, format d'openfisca_data_manager.lineage). Le dossier de sortie
ne doit pas exister : une production ne réécrit jamais une autre. La commande s'arrête si un fichier manque, y compris
celui de l'alimentation (``aliment_apureT.dta``).

Mode conditionnel (``--alimentation-du-run``, :func:`alimentation_du_run`) : sans ``aliment_apureT.dta``, les
dépenses alimentaires (déjà corrigées) sont reprises du fichier intermédiaire du run ``all_consowide_hhdata.dta`` et
l'autoconsommation (``rev_autocons_hh``, ``rev_i_autocons``) de ``indinc2015.dta`` (dossier ``data/micro/CIV/wip`` de
TaxIneq). Tout le reste est recalculé des fichiers bruts. Les colonnes qui dépendent de l'alimentation (statut
``conditional`` du lignage) ne sont alors pas un contrôle du code qui lit l'alimentation ; la fiche porte
``"mode": "conditionnel"`` et les empreintes des deux fichiers repris.

Lecture du code : ``lignage [--format md|json]`` (lignage des colonnes produites), ``graphe [--etape 1a|1b|1c|1d]
[cibles…] [--sans X] [--contracter] [--complet]`` (graphe Mermaid d'une étape, réduit transitivement) et ``fiche
VARIABLE [--etape …]`` (étape, dépendances, entrées brutes d'une variable).
"""

import argparse
import datetime
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

from openfisca_data_manager.lineage import MARKDOWN_LABELS_FR

from openfisca_ceq_afrique_ouest.data._stata import etiquettes, lire
from openfisca_ceq_afrique_ouest.data.env_2015 import (
    ceq,
    consommation,
    menages,
    revenus,
)
from openfisca_ceq_afrique_ouest.data.env_2015 import enquete as env_2015
from openfisca_ceq_afrique_ouest.data.env_2015.lignage import LIGNAGE, MODULES, TITRE

FICHIER_CONSOMMATION = "TaxeIneq_prdt_CIV.dta"
FICHIER_REVENUS = "TaxeIneq_inc_harm_CIV.dta"


SORTIES = {  # colonnes produites par étape (gardées visibles quand le graphe est contracté)
    "1a": menages.COLONNES_MENAGES + menages.COLONNES_EMPLOI + menages.COLONNES_INDIVIDUS
    + menages.COLONNES_EDUCATION + ["clid"],
    "1b": revenus.cibles(True),
    "1c": ["consommation"],
    "1d": ceq.COLONNES_REVENUS,
}


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def etapes(wb, afd, alimentation=True):
    """Tables des quatre étapes (1a à 1d) : ménages, individus, revenus, consommation large."""
    env_2015.verifier(wb, afd, alimentation)
    hh, individus = menages.construire(wb, afd)
    indinc = revenus.construire(afd, hh, alimentation)
    conso = consommation.construire(wb, afd, hh, individus, alimentation)
    return hh, individus, indinc, conso


FICHIERS_RUN = ("all_consowide_hhdata.dta", "indinc2015.dta")


def alimentation_du_run(wip, indinc, conso):
    """Complète ``indinc`` et ``conso``, calculés sans l'alimentation, par l'alimentation du run (dossier ``wip``) :
    autoconsommation de ``indinc2015``, dépenses alimentaires de ``all_consowide_hhdata`` ; puis totaux recalculés."""
    wip = Path(wip)
    absents = [str(wip / f) for f in FICHIERS_RUN if not (wip / f).is_file()]
    if absents:
        raise env_2015.FichiersAbsents("Fichiers du run TaxIneq absents :\n  " + "\n  ".join(absents))
    run = lire(wip / "indinc2015.dta", ["hhid", "pid"] + revenus.COLONNES_ALIMENTATION)
    indinc = indinc.merge(run, on=["hhid", "pid"], how="left", validate="1:1")
    run = lire(wip / "all_consowide_hhdata.dta")
    alimentaires = run[["hhid"] + [c for c in run.columns if c.startswith(consommation.PREFIXES_ALIMENTATION)]]
    conso = conso.merge(alimentaires, on="hhid", how="left", validate="1:1")
    return indinc, consommation.totaliser(conso)


def construire(wb, afd, alimentation=True, alimentation_run=None):
    """Rend ``(revenus harmonisés, consommation par produit)``. Sans ``alimentation`` : réservé aux tests. Avec
    ``alimentation_run`` (dossier ``wip`` du run) : mode conditionnel, voir :func:`alimentation_du_run`."""
    if alimentation_run is not None:
        _, individus, indinc, conso = etapes(wb, afd, alimentation=False)
        indinc, conso = alimentation_du_run(alimentation_run, indinc, conso)
        return ceq.construire(indinc, individus, conso)
    _, individus, indinc, conso = etapes(wb, afd, alimentation)
    return ceq.construire(indinc, individus, conso)


ENTIERS = {  # types de stockage entiers du fichier livré (int : 2 octets, byte : 1)
    "pond_i": "int16", "cov_i_age": "int16", "cov_i_sexe": "int8", "cov_i_lien_cm": "int8", "cov_i_cadre": "int8",
    "cov_m_taille": "int8", "cov_m_region": "int8", "cov_m_urbain_rural": "int8", "cov_m_proprietaire": "int8",
}


def etiquettes_revenus(afd):
    """Étiquettes de valeur des revenus harmonisés (:data:`.ceq.ETIQUETTES`, et celles de ``baseindividu.vf.dta``
    pour les numéros des parents)."""
    sortie = dict(ceq.ETIQUETTES)
    for colonne, source in ceq.ETIQUETTES_AFD.items():
        sortie[colonne] = etiquettes(Path(afd) / "baseindividu.vf.dta", source)
    return sortie


def ecrire(inc_harm, prdt, sortie, afd):
    """Écrit les deux .dta ; montants en ``float`` comme dans les fichiers livrés, étiquettes de valeur des
    variables catégorielles (``build_ceq_data`` les lit)."""
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=False)
    prdt = prdt.astype({"prod_id": "int16", "depense": "float32", "bien_durable": "float32"})
    prdt.to_stata(sortie / FICHIER_CONSOMMATION, write_index=False, version=118)
    inc_harm = inc_harm.copy()
    simple = [c for c in inc_harm.columns if c.startswith("rev_i_")]
    simple += ["cov_m_conso_incl_equipement", "cov_m_conso", "cov_i_conso"]
    inc_harm[simple] = inc_harm[simple].astype("float32")
    for colonne, type_ in ENTIERS.items():
        valeurs = inc_harm[colonne]
        if valeurs.isna().any() or (valeurs != valeurs.round()).any():
            raise ValueError(f"{colonne} : valeurs non entières, pas de stockage en {type_}")
        inc_harm[colonne] = valeurs.astype(type_)
    etiquettes_ = etiquettes_revenus(afd)
    inc_harm.to_stata(sortie / FICHIER_REVENUS, write_index=False, version=118, value_labels=etiquettes_)


def produire(wb, afd, sortie, alimentation_run=None):
    wb, afd, sortie = Path(wb), Path(afd), Path(sortie)
    inc_harm, prdt = construire(wb, afd, alimentation_run=alimentation_run)
    orphelines = LIGNAGE.orphans(FICHIER_CONSOMMATION, prdt.columns) + LIGNAGE.orphans(
        FICHIER_REVENUS, inc_harm.columns
    )
    if orphelines:
        raise ValueError("lignage incomplet : " + " ; ".join(orphelines))
    ecrire(inc_harm, prdt, sortie, afd)
    (sortie / "lignage.json").write_text(LIGNAGE.to_json())
    entrees = {f"WB/{f}": empreinte(wb / f) for f in env_2015.FICHIERS_WB}
    if alimentation_run is None:
        entrees.update({f"AFD/{f}": empreinte(afd / f) for f in env_2015.FICHIERS_AFD})
        section_m = env_2015.fichier_alimentation(wb, afd)
        entrees[f"{section_m.parent.name}/{section_m.name}"] = empreinte(section_m)
    else:
        entrees.update({f"AFD/{f}": empreinte(afd / f) for f in env_2015.FICHIERS_AFD if f != env_2015.ALIMENTATION_AFD})
        entrees.update({f"wip/{f}": empreinte(Path(alimentation_run) / f) for f in FICHIERS_RUN})
    fiche = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "mode": "complet" if alimentation_run is None else "conditionnel",
        "openfisca_ceq_afrique_ouest": version("openfisca-ceq-afrique-ouest"),
        "entrees": entrees,
        "sorties": {f: empreinte(sortie / f) for f in (FICHIER_CONSOMMATION, FICHIER_REVENUS, "lignage.json")},
        "effectifs": {
            "consommation_lignes": len(prdt),
            "menages": int(inc_harm.hh_id.nunique()),
            "individus": len(inc_harm),
        },
    }
    (sortie / "fiche.json").write_text(json.dumps(fiche, indent=2, ensure_ascii=False))
    return fiche


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m openfisca_ceq_afrique_ouest.data.env_2015")
    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("produire", help="Produit la consommation et les revenus harmonisés de l'ENV 2015")
    p.add_argument("--wb", required=True, type=Path, help="Dossier des sections de l'ENV 2015 (Section 0.dta, ...)")
    p.add_argument("--afd", required=True, type=Path, help="Dossier des fichiers apurés (baseindividu.vf.dta, ...)")
    p.add_argument("--sortie", required=True, type=Path, help="Dossier à créer")
    p.add_argument("--alimentation-du-run", type=Path, metavar="WIP",
                   help="Mode conditionnel : alimentation reprise du run TaxIneq (dossier data/micro/CIV/wip, "
                   "all_consowide_hhdata.dta et indinc2015.dta) ; aliment_apureT.dta n'est pas lu")
    p = sous.add_parser("lignage", help="Affiche le lignage des colonnes produites")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p = sous.add_parser("graphe", help="Graphe des variables d'une étape (Mermaid), réduit transitivement")
    p.add_argument("cibles", nargs="*", help="Tranche de ces variables (toutes par défaut)")
    p.add_argument("--etape", choices=sorted(MODULES), default="1d", help="Étape du do-file (défaut : 1d, fichiers CEQ)")
    p.add_argument("--complet", action="store_true", help="Sans réduction transitive")
    p.add_argument("--contracter", action="store_true", help="Chaînes linéaires repliées dans le libellé des arêtes")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue")
    p = sous.add_parser("fiche", help="Fiche d'une variable (étape, dépendances, entrées brutes)")
    p.add_argument("variable")
    p.add_argument("--etape", choices=sorted(MODULES), default="1d")
    p.add_argument("--sans", action="append", default=[], help="Variable écartée de la vue")
    args = parser.parse_args(argv)
    if args.commande == "lignage":
        rendu = LIGNAGE.to_markdown(TITRE, labels=MARKDOWN_LABELS_FR) if args.format == "md" else LIGNAGE.to_json()
        print(rendu, end="")
        return
    if args.commande == "graphe":
        graphe = MODULES[args.etape].GRAPHE
        print(graphe.to_mermaid(args.cibles or None, compact=not args.complet, without=args.sans,
                                contract=args.contracter, keep=SORTIES[args.etape]), end="")
        return
    if args.commande == "fiche":
        print(MODULES[args.etape].GRAPHE.describe(args.variable, args.sans))
        return
    try:
        fiche = produire(args.wb, args.afd, args.sortie, args.alimentation_du_run)
    except env_2015.FichiersAbsents as erreur:
        parser.exit(1, f"{erreur}\n")
    print(json.dumps({"mode": fiche["mode"], **fiche["effectifs"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
