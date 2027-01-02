"""Exports reproductibles d'un scénario CEQ : bases, tableaux CSV et graphes dans un dossier daté.

Remplace ``notebooks/export.ipynb`` (issue #57). Commande :

    python -m openfisca_ceq_afrique_ouest.results.exports --pays mali --annee 2011 --sortie exports

``--pays`` désigne les données (enquête), ``--legislation`` la législation appliquée (par défaut, celle du
pays des données), ``--annee`` l'année de la législation et ``--annee-enquete`` celle de l'enquête (par défaut,
``data.year_by_country``). Les sorties vont dans ``<sortie>/<AAAA-MM-JJ>_<legislation>_<pays>_<annee>/`` :

- ``menages.csv``, ``personnes.csv`` : bases par entité (``--variables`` pour en restreindre la liste ;
  ``--stata`` ajoute les ``.dta`` du notebook) ;
- ``inegalites.csv`` (Gini, parts des 40 % du bas et des 10 % du haut, par habitant),
  ``moyennes_par_decile.csv``, ``incidence_par_decile.csv`` (impôts et transferts rapportés au revenu de
  marché plus pensions, par décile de ce revenu par habitant) ;
- ``moyennes_par_decile.png``, ``incidence_par_decile.png`` si matplotlib est installé (extra ``exports``) ;
- ``coefficients_passage.csv`` : par instrument, recette publiée de l'année, recette simulée et coefficient de
  passage (publiée / simulée), avec source et date (issue #102, Q494 a : affiché, jamais appliqué ; vide et signalé
  dans ``parametres.json`` sans recette publiée de l'année de l'enquête) ;
- ``parametres.json`` : arguments, date, version du paquet, replis appliqués, postes ignorés, avertissements ;
- ``AVERTISSEMENTS.md`` : agrégats non publiables seuls de l'enquête (Q500 a), s'il y en a.
"""

import argparse
import datetime
import json
import logging
import sys
from pathlib import Path

import pandas as pd

from openfisca_ceq_afrique_ouest.results.inequality import (
    DECILE_VARIABLE,
    incidence_table,
    inequality_table,
    means_by_decile,
)

log = logging.getLogger(__name__)

INCOME_VARIABLE = "market_income_plus_pensions"
INCIDENCE_VARIABLES = [
    "direct_taxes",
    "indirect_taxes",
    "direct_transfers",
    "in_kind_transfers",
]


def nom_dossier(legislation, pays, annee, date=None):
    """``AAAA-MM-JJ_<legislation>_<pays>_<annee>`` ; ``date`` : aujourd'hui par défaut."""
    date = date or datetime.date.today()
    return f"{date.isoformat()}_{legislation}_{pays}_{annee}"


def exporter_bases(survey_scenario, dossier, variables=None, stata=False):
    """Écrit une base par entité (CSV, et ``.dta`` si ``stata``) ; renvoie les chemins écrits."""
    if variables is None:
        variables = [
            variable
            for variable in survey_scenario.tax_benefit_system.variables
            if not variable.startswith("poste_")
        ]
    data_frame_by_entity = survey_scenario.create_data_frame_by_entity(variables, index=True)
    chemins = []
    for entite, nom in (("household", "menages"), ("person", "personnes")):
        data_frame = data_frame_by_entity.get(entite)
        if data_frame is None or data_frame.empty:
            continue
        chemin = dossier / f"{nom}.csv"
        data_frame.to_csv(chemin)
        chemins.append(chemin)
        if stata:
            chemin = dossier / f"{nom}.dta"
            data_frame.to_stata(chemin, variable_labels={c: c for c in data_frame.columns}, write_index=True)
            chemins.append(chemin)
    return chemins


def tableaux(survey_scenario, income_variable=INCOME_VARIABLE, incidence_variables=None, decile_variable=DECILE_VARIABLE):
    """Tableaux de résultats : ``{nom: DataFrame}``."""
    if incidence_variables is None:
        incidence_variables = INCIDENCE_VARIABLES
    incidence = incidence_table(
        survey_scenario,
        income_variable=income_variable,
        tax_variables=list(incidence_variables),
        by_variable=decile_variable,
        digits=4,
    )
    if isinstance(incidence, pd.Series):
        incidence = incidence.to_frame()
    return {
        "inegalites": inequality_table(survey_scenario, digits=4),
        "moyennes_par_decile": means_by_decile(survey_scenario, decile_variable=decile_variable),
        "incidence_par_decile": incidence,
    }


def graphes(tables, dossier):
    """Graphes PNG des tableaux par décile ; rien (avertissement) si matplotlib manque."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        log.warning("matplotlib absent (extra « exports ») : graphes non produits")
        return []
    chemins = []
    reglages = {
        "moyennes_par_decile": ("Moyennes par habitant (FCFA)", lambda t: t.drop(columns="population_share_pct")),
        "incidence_par_decile": ("Part du revenu de marché plus pensions", lambda t: t),
    }
    for nom, (ordonnee, selection) in reglages.items():
        table = tables.get(nom)
        if table is None:
            continue
        figure, axe = plt.subplots(figsize=(8, 5))
        selection(table).plot.bar(ax=axe)
        axe.set_xlabel("Décile")
        axe.set_ylabel(ordonnee)
        figure.tight_layout()
        chemin = dossier / f"{nom}.png"
        figure.savefig(chemin, dpi=100)
        plt.close(figure)
        chemins.append(chemin)
    return chemins


def exporter(survey_scenario, dossier, variables=None, stata=False, avec_graphes=True, parametres=None,
             recettes=None, avertissements=()):
    """Écrit bases, tableaux, graphes et ``parametres.json`` dans ``dossier`` (créé) ; renvoie les chemins.

    ``recettes`` (liste de :func:`~openfisca_ceq_afrique_ouest.contrat_donnees.recettes_publiees`) : si elle est
    donnée, même vide, ``coefficients_passage.csv`` est écrit aussi. ``avertissements`` (liste de
    :func:`~openfisca_ceq_afrique_ouest.contrat_donnees.avertissements`) : agrégats non publiables seuls, repris
    dans ``parametres.json`` et, s'il y en a, dans ``AVERTISSEMENTS.md`` (Q500 a)."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = exporter_bases(survey_scenario, dossier, variables=variables, stata=stata)
    tables = tableaux(survey_scenario)
    for nom, table in tables.items():
        chemin = dossier / f"{nom}.csv"
        table.to_csv(chemin)
        chemins.append(chemin)
    if avec_graphes:
        chemins.extend(graphes(tables, dossier))
    metadonnees = dict(parametres or {})
    if recettes is not None:
        from openfisca_ceq_afrique_ouest.results.coefficients_passage import (
            coefficients_de_passage,
        )

        passage = coefficients_de_passage(survey_scenario, recettes)
        chemin = dossier / "coefficients_passage.csv"
        passage.to_csv(chemin, index=False)
        chemins.append(chemin)
        metadonnees["coefficients_passage"] = (
            f"{len(passage)} instruments" if len(passage) else "aucune recette publiée pour l'année de l'enquête")
    lignes = [f"{a['variable']} ({a['colonne']}) : non publiable seul ; {a['motif']} ({a['source']})"
              for a in avertissements]
    metadonnees["avertissements"] = lignes
    if lignes:
        chemin = dossier / "AVERTISSEMENTS.md"
        chemin.write_text("# Agrégats non publiables seuls\n\n" + "".join(f"- {ligne}\n" for ligne in lignes),
                          encoding="utf-8")
        chemins.append(chemin)
    metadonnees.update(
        date=datetime.datetime.now().isoformat(timespec="seconds"),
        version=_version(),
        replis_appliques=[str(repli) for repli in getattr(survey_scenario, "replis_appliques", ())],
        postes_ignores=sorted(getattr(survey_scenario, "postes_ignores", ())),
    )
    chemin = dossier / "parametres.json"
    chemin.write_text(json.dumps(metadonnees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    chemins.append(chemin)
    return chemins


def _version():
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("openfisca-ceq-afrique-ouest")
    except PackageNotFoundError:
        return None


def analyser_arguments(argv=None):
    from openfisca_ceq_afrique_ouest.data import year_by_country

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pays", required=True, choices=sorted(year_by_country), help="pays des données")
    parser.add_argument("--annee", type=int, required=True, help="année de la législation")
    parser.add_argument("--legislation", choices=sorted(year_by_country), help="pays de la législation (défaut : --pays)")
    parser.add_argument("--annee-enquete", type=int, help="année de l'enquête (défaut : year_by_country)")
    parser.add_argument("--sortie", default="exports", help="dossier parent des exports (défaut : exports)")
    parser.add_argument("--inflate", action="store_true", help="caler sur les agrégats (inflate=True)")
    parser.add_argument("--revenus-depuis-depense", action="store_true", help="revenu disponible = consommation")
    parser.add_argument("--variables", nargs="+", help="variables des bases (défaut : toutes sauf poste_*)")
    parser.add_argument("--stata", action="store_true", help="écrire aussi les bases en .dta")
    parser.add_argument("--sans-graphes", action="store_true", help="ne pas produire les graphes")
    arguments = parser.parse_args(argv)
    if arguments.legislation is None:
        arguments.legislation = arguments.pays
    return arguments


def main(argv=None, build_scenario=None, lire_recettes=None, lire_avertissements=None):
    """Point d'entrée ; ``build_scenario``, ``lire_recettes`` et ``lire_avertissements`` (tests) remplacent
    ``build_ceq_survey_scenario``, :func:`~openfisca_ceq_afrique_ouest.contrat_donnees.recettes_publiees` et
    :func:`~openfisca_ceq_afrique_ouest.contrat_donnees.avertissements`."""
    logging.basicConfig(level=logging.INFO)
    arguments = analyser_arguments(argv)
    if build_scenario is None:
        from openfisca_ceq_afrique_ouest.survey_scenario import (
            build_ceq_survey_scenario as build_scenario,
        )
    survey_scenario = build_scenario(
        arguments.legislation,
        year=arguments.annee,
        data_country=arguments.pays,
        inflate=arguments.inflate,
        survey_year=arguments.annee_enquete,
        revenus_depuis_depense=arguments.revenus_depuis_depense,
    )
    if lire_recettes is None:
        from openfisca_ceq_afrique_ouest.contrat_donnees import (
            recettes_publiees as lire_recettes,
        )
    from openfisca_ceq_afrique_ouest.data import survey_year_of

    if lire_avertissements is None:
        from openfisca_ceq_afrique_ouest.contrat_donnees import (
            avertissements as lire_avertissements,
        )
    annee_donnees = survey_year_of(arguments.pays, arguments.annee_enquete)
    recettes = lire_recettes(arguments.pays, annee_donnees)
    dossier = Path(arguments.sortie) / nom_dossier(arguments.legislation, arguments.pays, arguments.annee)
    parametres = dict(vars(arguments).items())
    chemins = exporter(
        survey_scenario,
        dossier,
        variables=arguments.variables,
        stata=arguments.stata,
        avec_graphes=not arguments.sans_graphes,
        parametres=parametres,
        recettes=recettes,
        avertissements=lire_avertissements(arguments.pays, annee_donnees),
    )
    for chemin in chemins:
        print(chemin)
    return dossier


if __name__ == "__main__":
    main(sys.argv[1:])
