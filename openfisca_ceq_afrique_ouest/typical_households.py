"""Cas types des pays TaxeIneq : contrat « Cas types » d'openfisca-policy-app (>= 0.9).

Les cas canoniques sont ceux du paquet pays (``openfisca_<pays>.cas_types`` : ``definitions()``,
``situation(nom, annee, tax_benefit_system, **modifications)``, ``smig_mensuel``, ``valider``), qui partagent
un schéma : ``salaires_smig`` (personne de référence, conjoint éventuel), ``pension_smig``, ``nombre_enfants``,
``statut`` (hors couple), plus des booléens propres au pays (Sénégal : ``cadre`` ; Mali et Côte d'Ivoire :
aucun). Les valeurs du statut sont propres au pays (Mali : pas de statut ; Côte d'Ivoire : ``celibataire``
ou ``veuf``).

Cascade (montants annuels du ménage, FCFA), calculée en une simulation de N ménages (un par point de la grille)
avec le système de référence de la variante (législation, cadre CEQ, conventions du rail) :

- lecture « ceq » : salaires bruts et pensions − cotisations salariales (retraite, maladie) − impôt sur le
  revenu = revenu disponible ;
- lecture « labour_cost » : coût du travail (salaire super brut) et pensions − cotisations employeur
  (retraite, maladie, famille et accidents du travail) = salaires bruts et pensions, puis comme « ceq ».

Après le revenu disponible, TVA et droits de douane sont IMPUTÉS (marches marquées) : part du revenu disponible
des ménages semblables de l'enquête (voir :func:`impute`), comme en Tunisie. Le revenu disponible calculé ici
est celui du cadre CEQ (``disposable_income``) pour un ménage sans autre revenu.

Détail par produit (LAB-07) : chaque marche imputée se déplie en divisions COICOP (:data:`DIVISIONS`). La taxe
d'un poste se lit sur les variables par poste du générateur d'openfisca-ceq (:data:`POSTE_TAXES`) ; chaque
division est imputée avec les mêmes voisins que la marche (même rapport des sommes pondérées), donc la somme des
divisions imputées est la marche imputée (linéarité). Sans variables par poste, marches non dépliables.
"""

from __future__ import annotations

import importlib
import warnings
from dataclasses import dataclass

import numpy as np

K_NEIGHBOURS = 100
READINGS = ("ceq", "labour_cost")
STATUSES = ("celibataire", "veuf_divorce")

#: Niveaux d'élargissement de la cellule : critères gardés (le dernier : tous les ménages).
LEVELS = (("adults", "children", "male"), ("adults", "children"), ("adults", "children_group"),
          ("children_group",), ())

#: Marches imputées : clé de la marche -> variable agrégée du cadre CEQ. Une marche « accises » (``excise_taxes``,
#: openfisca-ceq#125 et openfisca-ceq-afrique-ouest#65) s'ajoutera ici, avec son libellé et sa taxe par poste.
IMPUTED = {"vat": "value_added_tax", "customs": "customs_duties"}

#: Taxe d'un poste COICOP (``slug`` : code du poste, comme dans ``poste_<slug>``), à partir des variables par poste
#: d'openfisca-ceq (``tools/indirect_taxation/variables_generator.py``) :
#:
#: - TVA = ``poste`` (TTC) − ``depenses_ht_poste`` (hors TVA) : ``depenses_ht = TTC / (1 + taux)`` (taux nul pour
#:   un produit exonéré) ; ``tva`` somme, par taux non nul, ``taux × Σ depenses_ht`` des postes du taux ;
#: - droits de douane = ``depenses_ht_poste`` − ``depenses_ht_hd_poste`` (hors TVA et hors douane) :
#:   ``depenses_ht = depenses_ht_hd × (1 + part importée × tarif)``, soit ``depenses_ht_hd_sd × tarif`` ;
#:   ``droits_douane`` somme, par tarif non nul, ``tarif × Σ depenses_ht_hd_sd`` des postes du tarif.
#:   Quand le cœur retire l'accise avant la douane (openfisca-ceq >= 3.3.0 avec ``excise_rate_by_code_coicop``,
#:   attribut :data:`DOUANE_HORS_ACCISE` du système), ``depenses_ht = depenses_ht_hd × (1 + t) × (1 + s × d)`` :
#:   l'écart contient aussi l'accise du poste (``droits_accises_poste``), que :func:`detail_columns` retire.
POSTE_TAXES = {
    "vat": lambda value, slug: value(f"poste_{slug}") - value(f"depenses_ht_poste_{slug}"),
    "customs": lambda value, slug: value(f"depenses_ht_poste_{slug}") - value(f"depenses_ht_hd_poste_{slug}"),
}
POSTE_PREFIX = "depenses_ht_poste_"
EXCISE_PREFIX = "droits_accises_poste_"
#: Attribut posé sur le système socio-fiscal quand les dépenses hors douane retirent l'accise (openfisca-ceq#128).
DOUANE_HORS_ACCISE = "douane_hors_accise"

#: Divisions de la COICOP 1999 (premier chiffre du code du poste) : clé -> (libellé fr, libellé en). Douze, plus
#: « 00 » (poste au code sans division connue), regroupées par marche.
DIVISIONS = {
    "01": ("alimentation et boissons non alcoolisées", "food and non-alcoholic beverages"),
    "02": ("boissons alcoolisées et tabac", "alcoholic beverages and tobacco"),
    "03": ("habillement et chaussures", "clothing and footwear"),
    "04": ("logement, eau, électricité, gaz et combustibles", "housing, water, electricity, gas and fuels"),
    "05": ("meubles, équipement et entretien du ménage", "furnishings, household equipment and maintenance"),
    "06": ("santé", "health"),
    "07": ("transports", "transport"),
    "08": ("communications", "communication"),
    "09": ("loisirs et culture", "recreation and culture"),
    "10": ("enseignement", "education"),
    "11": ("restaurants et hôtels", "restaurants and hotels"),
    "12": ("biens et services divers", "miscellaneous goods and services"),
    "00": ("autres postes", "other items"),
}

#: Écart toléré entre la somme des divisions et la marche agrégée, par ménage (FCFA/an) : relatif et absolu. Les
#: variables d'OpenFisca sont en float32 (7 chiffres) : la différence TTC − HT d'un poste perd ~1e-7 de la dépense,
#: soit ~1e-6 de la TVA ; un poste oublié ou une formule divergente dépassent de loin 1e-4.
DETAIL_RTOL, DETAIL_ATOL = 1e-4, 1.0


@dataclass(frozen=True)
class CountryCases:
    """Cas types d'un pays : module du paquet pays et booléens propres (clé, libellé fr, libellé en)."""

    module: str
    flags: tuple[tuple[str, str, str], ...] = ()
    statuses: tuple[str, ...] = STATUSES  # valeurs du champ « statut » (vide : champ absent, sans effet)


CASES = {
    "senegal": CountryCases(
        "openfisca_senegal.cas_types",
        (("cadre", "Personne de référence cadre (régime des cadres de l'IPRES)",
          "Reference person is an executive (IPRES executives' scheme)"),),
    ),
    # Mali : ni booléen propre, ni effet du statut (célibataire, veuf et divorcé ont la même réduction).
    "mali": CountryCases("openfisca_mali.cas_types", statuses=()),
    # Côte d'Ivoire : un divorcé a les parts d'un célibataire, un veuf avec enfants celles d'un couple marié.
    "cote_d_ivoire": CountryCases("openfisca_cote_d_ivoire.cas_types", statuses=("celibataire", "veuf")),
}

TEXTS = {
    "fr": {
        "typical.axis": "Salaire brut mensuel de la personne de référence",
        "typical.unit": "FCFA/mois",
        "typical.smig": "SMIG",
        "typical.reading.ceq": "Concepts CEQ (depuis le salaire brut)",
        "typical.reading.labour_cost": "Depuis le coût du travail",
        "typical.custom_case": "Cas personnalisé",
        "typical.field.couple": "Couple marié",
        "typical.field.conjoint_smig": "Salaire brut du conjoint (en SMIG)",
        "typical.field.nombre_enfants": "Nombre d'enfants",
        "typical.field.pension_smig": "Pension brute de la personne de référence (en SMIG)",
        "typical.field.statut": "Statut (hors couple)",
        "typical.status.celibataire": "Célibataire",
        "typical.status.veuf_divorce": "Veuf ou divorcé",
        "typical.status.veuf": "Veuf ou veuve",
        "typical.step.labour_cost": "Coût du travail et pensions",
        "typical.step.employer_contributions": "− Cotisations employeur",
        "typical.step.employer_pensions": "− Retraite (employeur)",
        "typical.step.employer_health": "− Maladie (employeur)",
        "typical.step.employer_other": "− Famille et accidents du travail",
        "typical.step.gross": "Salaires bruts et pensions",
        "typical.step.employee_contributions": "− Cotisations salariales",
        "typical.step.employee_pensions": "− Retraite (salarié)",
        "typical.step.employee_health": "− Maladie (salarié)",
        "typical.step.income_tax": "− Impôt sur le revenu",
        "typical.step.disposable": "Revenu disponible",
        "typical.step.vat": "− TVA",
        "typical.step.customs": "− Droits de douane",
        **{f"typical.step.{tax}_{division}": f"{prefix}{fr}"
           for tax, prefix in (("vat", "− TVA : "), ("customs", "− Douane : "))
           for division, (fr, _) in DIVISIONS.items()},
        "typical.step.consumable": "Revenu consommable",
        "typical.imputed.0": ("Ménages semblables de l'enquête : même nombre d'adultes et d'enfants, même sexe de la "
                              "personne de référence, les 100 plus proches en revenu disponible ; part de leur revenu "
                              "disponible."),
        "typical.imputed.1": ("Ménages semblables de l'enquête : même nombre d'adultes et d'enfants (sexes confondus, "
                              "cellule exacte trop petite), les 100 plus proches en revenu disponible ; part de leur "
                              "revenu disponible."),
        "typical.imputed.2": ("Ménages semblables de l'enquête : même nombre d'adultes, enfants regroupés (0, 1-2, 3 et "
                              "plus), les 100 plus proches en revenu disponible ; part de leur revenu disponible."),
        "typical.imputed.3": ("Ménages semblables de l'enquête : enfants regroupés (0, 1-2, 3 et plus), les 100 plus "
                              "proches en revenu disponible ; part de leur revenu disponible."),
        "typical.imputed.4": ("Ménages de l'enquête les 100 plus proches en revenu disponible ; part de leur revenu "
                              "disponible."),
    },
    "en": {
        "typical.axis": "Monthly gross wage of the reference person",
        "typical.unit": "FCFA/month",
        "typical.smig": "minimum wage",
        "typical.reading.ceq": "CEQ concepts (from the gross wage)",
        "typical.reading.labour_cost": "From the labour cost",
        "typical.custom_case": "Custom case",
        "typical.field.couple": "Married couple",
        "typical.field.conjoint_smig": "Gross wage of the spouse (in minimum wages)",
        "typical.field.nombre_enfants": "Number of children",
        "typical.field.pension_smig": "Gross pension of the reference person (in minimum wages)",
        "typical.field.statut": "Status (single adult)",
        "typical.status.celibataire": "Single",
        "typical.status.veuf_divorce": "Widowed or divorced",
        "typical.status.veuf": "Widowed",
        "typical.step.labour_cost": "Labour cost and pensions",
        "typical.step.employer_contributions": "− Employer contributions",
        "typical.step.employer_pensions": "− Pensions (employer)",
        "typical.step.employer_health": "− Health (employer)",
        "typical.step.employer_other": "− Family and work injury",
        "typical.step.gross": "Gross wages and pensions",
        "typical.step.employee_contributions": "− Employee contributions",
        "typical.step.employee_pensions": "− Pensions (employee)",
        "typical.step.employee_health": "− Health (employee)",
        "typical.step.income_tax": "− Personal income tax",
        "typical.step.disposable": "Disposable income",
        "typical.step.vat": "− VAT",
        "typical.step.customs": "− Customs duties",
        **{f"typical.step.{tax}_{division}": f"{prefix}{en}"
           for tax, prefix in (("vat", "− VAT: "), ("customs", "− Customs: "))
           for division, (_, en) in DIVISIONS.items()},
        "typical.step.consumable": "Consumable income",
        "typical.imputed.0": ("Similar survey households: same number of adults and children, same sex of the reference "
                              "person, the 100 closest in disposable income; share of their disposable income."),
        "typical.imputed.1": ("Similar survey households: same number of adults and children (both sexes, exact cell "
                              "too small), the 100 closest in disposable income; share of their disposable income."),
        "typical.imputed.2": ("Similar survey households: same number of adults, children grouped (0, 1-2, 3 or more), "
                              "the 100 closest in disposable income; share of their disposable income."),
        "typical.imputed.3": ("Similar survey households: children grouped (0, 1-2, 3 or more), the 100 closest in "
                              "disposable income; share of their disposable income."),
        "typical.imputed.4": ("The 100 survey households closest in disposable income; share of their disposable "
                              "income."),
    },
}


def cases_module(legislation_country: str):
    """Module ``cas_types`` du paquet pays, ou ``None`` (pays sans cas types, ou paquet trop ancien)."""
    spec = CASES.get(legislation_country)
    if spec is None:
        return None
    try:
        return importlib.import_module(spec.module)
    except ImportError:
        return None


# --- valeurs des champs <-> définitions canoniques ------------------------------------------------------------


def values_from_definition(definition: dict, flags) -> dict:
    """Valeurs des champs (clés de :func:`fields`) d'une définition canonique (``canoniques.yaml``)."""
    salaries = list(definition["salaires_smig"])
    couple = len(salaries) == 2
    values = {
        "couple": couple,
        "conjoint_smig": float(salaries[1]) if couple else 0.0,
        "nombre_enfants": int(definition.get("nombre_enfants", 0)),
        "pension_smig": float(definition.get("pension_smig", 0)),
        "statut": definition.get("statut", "celibataire"),
    }
    for key, _, _ in flags:
        values[key] = bool(definition.get(key, False))
    return values


def modifications(values: dict, reference_multiple: float, flags) -> dict:
    """Modifications de :func:`situation` du paquet pays pour ``values`` et le salaire de la personne de
    référence (en multiples du SMIG)."""
    couple = bool(values.get("couple"))
    salaries = [float(reference_multiple)] + ([float(values.get("conjoint_smig") or 0.0)] if couple else [])
    out = {
        "salaires_smig": salaries,
        "pension_smig": float(values.get("pension_smig") or 0.0),
        "nombre_enfants": int(values.get("nombre_enfants") or 0),
        "statut": values.get("statut") or "celibataire",
    }
    for key, _, _ in flags:
        out[key] = bool(values.get(key))
    return out


def merged_situation(situations: list[dict]) -> dict:
    """Une situation de N ménages : chaque situation d'un ménage, ses identifiants suffixés par son rang."""
    persons, households = {}, {}
    for i, situation in enumerate(situations):
        rename = {name: f"{name}_{i}" for name in situation["persons"]}
        persons.update({rename[name]: person for name, person in situation["persons"].items()})
        for name, household in situation["households"].items():
            households[f"{name}_{i}"] = {
                key: ([rename[m] for m in value] if isinstance(value, list) else value)
                for key, value in household.items()
            }
    return {"persons": persons, "households": households}


# --- imputation par ménages semblables -----------------------------------------------------------------------


def _children_group(n) -> np.ndarray:
    n = np.asarray(n, dtype=int)
    return np.where(n == 0, 0, np.where(n <= 2, 1, 2))


def cell(table: dict, adults: int, children: int, male: bool, k: int = K_NEIGHBOURS) -> tuple[np.ndarray, int]:
    """Masque des ménages de la cellule du cas et niveau d'élargissement (indice de :data:`LEVELS`) : la cellule
    est élargie tant qu'elle compte moins de ``k`` ménages."""
    a, c = int(np.clip(adults, 1, 3)), int(np.clip(children, 0, 4))
    criteria = {
        "adults": np.clip(table["adults"], 1, 3) == a,
        "children": np.clip(table["children"], 0, 4) == c,
        "children_group": _children_group(table["children"]) == int(_children_group(c)),
        "male": table["male"] == bool(male),
    }
    for level, kept in enumerate(LEVELS):
        mask = np.ones(len(table["weight"]), dtype=bool)
        for criterion in kept:
            mask &= criteria[criterion]
        if mask.sum() >= k or level == len(LEVELS) - 1:
            return mask, level
    raise AssertionError("inaccessible")


def division(slug: str) -> str:
    """Division COICOP (clé de :data:`DIVISIONS`) d'un poste, d'après le premier nombre de son code (``1_1_1_item_2``
    -> ``01``) ; ``00`` si le code ne commence pas par une division connue."""
    head = slug.split("_", 1)[0]
    key = f"{int(head):02d}" if head.isdigit() else "00"
    return key if key in DIVISIONS else "00"


def detail_keys(columns, tax: str) -> list[str]:
    """Colonnes de détail d'une marche (``<marche>_<division>``) parmi ``columns``, dans l'ordre des divisions."""
    return [f"{tax}_{d}" for d in DIVISIONS if f"{tax}_{d}" in columns]


def impute(table: dict, adults: int, children: int, male: bool, disposable, k: int = K_NEIGHBOURS) -> dict:
    """Parts de la TVA et des droits de douane dans le revenu disponible des ``k`` ménages de la cellule les plus
    proches de chaque revenu disponible de ``disposable`` (en logarithme, revenus ramenés à 1 au moins),
    pondérées (rapport des sommes pondérées). Rend ``vat``, ``customs`` (parts, tableaux alignés sur
    ``disposable``), les parts de chaque colonne de détail de la table (``vat_01``, ``customs_07``… : mêmes
    voisins, même formule, donc leur somme est la part de la marche) et ``level`` (niveau de la cellule)."""
    mask, level = cell(table, adults, children, male, k)
    log_income = np.log(np.maximum(table["disposable"][mask], 1.0))
    weight, income = table["weight"][mask], table["disposable"][mask]
    keys = [key for tax in IMPUTED if tax in table for key in (tax, *detail_keys(table, tax))]
    amounts = np.stack([table[key][mask] for key in keys]) if keys else np.zeros((0, int(mask.sum())))
    targets = np.log(np.maximum(np.atleast_1d(np.asarray(disposable, dtype=float)), 1.0))
    n = min(k, int(mask.sum()))
    out = {key: np.zeros(len(targets)) for key in keys}
    out["level"] = level
    for i, target in enumerate(targets):
        nearest = np.argsort(np.abs(log_income - target), kind="stable")[:n]
        base = float((weight[nearest] * income[nearest]).sum())
        if base > 0:
            sums = amounts[:, nearest] @ weight[nearest]
            for key, total in zip(keys, sums):
                out[key][i] = float(total) / base
    return out


def detail_columns(variables, value, aggregates: dict, douane_hors_accise: bool = False) -> dict:
    """Colonnes de détail par division COICOP (``<marche>_<division>``) des marches de :data:`IMPUTED` dont les
    variables par poste existent (``variables`` : noms des variables du système ; ``value(nom)`` : montants par
    ménage). Une marche dont la somme des divisions s'écarte de ``aggregates[marche]`` (montant agrégé par ménage)
    au-delà de :data:`DETAIL_RTOL` / :data:`DETAIL_ATOL` est laissée sans détail, avec un avertissement.
    ``douane_hors_accise`` : la douane d'un poste soumis à accise retire ``droits_accises_poste`` (voir
    :data:`POSTE_TAXES`)."""
    slugs = sorted(name[len(POSTE_PREFIX):] for name in variables if name.startswith(POSTE_PREFIX))
    columns = {}
    for tax, aggregate in aggregates.items():
        if tax not in POSTE_TAXES or not slugs:
            continue
        needed = {name for slug in slugs
                  for name in (f"poste_{slug}", f"{POSTE_PREFIX}{slug}", f"depenses_ht_hd_poste_{slug}")}
        if not needed <= set(variables):
            warnings.warn(f"Cas types : variables par poste incomplètes, marche {tax!r} sans détail.", stacklevel=2)
            continue
        groups = {}
        for slug in slugs:
            key = f"{tax}_{division(slug)}"
            amount = np.asarray(POSTE_TAXES[tax](value, slug), dtype=float)
            if tax == "customs" and douane_hors_accise and f"{EXCISE_PREFIX}{slug}" in variables:
                amount = amount - np.asarray(value(f"{EXCISE_PREFIX}{slug}"), dtype=float)
            groups[key] = groups.get(key, 0.0) + amount
        total = sum(groups.values())
        aggregate = np.asarray(aggregate, dtype=float)
        if not np.allclose(total, aggregate, rtol=DETAIL_RTOL, atol=DETAIL_ATOL):
            gap = float(np.max(np.abs(total - aggregate)))
            warnings.warn(f"Cas types : somme des divisions de {tax!r} différente de la marche (écart maximal "
                          f"{gap:.6g} par ménage), marche sans détail.", stacklevel=2)
            continue
        columns.update({key: np.asarray(groups[key]) for key in detail_keys(groups, tax)})
    return columns


def survey_table(simulation, period) -> dict:
    """Table des ménages de l'enquête pour l'imputation : poids, composition (enfants : rôle d'enfant du chef ou
    du conjoint ; adultes : les autres membres), sexe de la personne de référence, revenu disponible, TVA et
    droits de douane (cadre CEQ), et leur détail par division COICOP (:func:`detail_columns`) quand le système porte
    les variables par poste."""
    households = simulation.populations["household"]
    entity = households.entity
    persons = households.nb_persons()
    children = households.nb_persons(entity.ENFANT)
    male = households.value_from_person(np.asarray(simulation.calculate("homme", period), dtype=bool),
                                        entity.PERSONNE_DE_REFERENCE)

    def value(variable):
        return np.asarray(simulation.calculate(variable, period), dtype=float)

    table = {
        "weight": value("household_weight"),
        "adults": np.asarray(persons - children, dtype=int),
        "children": np.asarray(children, dtype=int),
        "male": np.asarray(male, dtype=bool),
        "disposable": value("disposable_income"),
        **{tax: value(variable) for tax, variable in IMPUTED.items()},
    }
    system = simulation.tax_benefit_system
    table.update(detail_columns(system.variables, value, {tax: table[tax] for tax in IMPUTED},
                                douane_hors_accise=getattr(system, DOUANE_HORS_ACCISE, False)))
    return table


# --- cascade -------------------------------------------------------------------------------------------------


def household_amounts(simulation, period) -> dict[str, np.ndarray]:
    """Montants par ménage de la simulation des cas types (cadre CEQ et variables natives sommées)."""
    households = simulation.populations["household"]

    def household(variable):
        return np.asarray(simulation.calculate(variable, period), dtype=float)

    def summed(variable):
        return np.asarray(households.sum(simulation.calculate(variable, period)), dtype=float)

    return {
        "gross_wages": summed("salaire_brut"),
        "labour_cost": summed("salaire_super_brut"),
        "pensions": household("pensions"),
        "employer_pensions": household("employer_contributions_pensions"),
        "employer_health": household("employer_contributions_health"),
        "employer_other": household("employer_other_contributions"),
        "employee_pensions": household("employee_contributions_pensions"),
        "employee_health": household("employee_contributions_health"),
        "income_tax": household("personal_income_tax"),
        "disposable": household("disposable_income"),
    }
