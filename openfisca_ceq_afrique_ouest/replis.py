"""Replis conventionnels : catégorie de la nomenclature sans valeur légale à la date simulée.

Module sans dépendance à openfisca-policy-app, partagé par le scénario d'étude
(:func:`~openfisca_ceq_afrique_ouest.survey_scenario.build_ceq_survey_scenario`) et l'application
(:class:`~openfisca_ceq_afrique_ouest.app.TaxeIneqCountry`, qui le réexporte).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass

TAX_PARAMETERS = "prelevements_obligatoires.impots_indirects"


@dataclass(frozen=True)
class ConventionalFallback:
    """Repli conventionnel : catégorie de la nomenclature absente de la législation à la date simulée.

    Tant que ``parameter`` n'a aucune valeur à la date, il reçoit la valeur de ``fallback`` à cette
    date, jusqu'à la veille de sa première valeur légale. Ce n'est pas du droit : c'est une convention
    de mise au point, tracée dans les métadonnées du paramètre (clé ``repli_conventionnel``) et dans
    ``Scenario.extra``, à remplacer par la valeur légale quand elle sera établie (``source``).
    Limite : la valeur est copiée, une réforme de ``fallback`` ne s'y propage pas.
    """

    parameter: str
    fallback: str
    source: str

    def to_dict(self) -> dict:
        return {"parameter": self.parameter, "fallback": self.fallback, "source": self.source,
                "status": "conventionnel"}


BIENS_SPECIFIQUES_AVANT_2015 = ConventionalFallback(
    parameter=f"{TAX_PARAMETERS}.droits_douane.biens_specifiques",
    fallback=f"{TAX_PARAMETERS}.droits_douane.consommation_finale",
    source=(
        "Décision de l'auteur du 25/12/2026 (docs/notes/backlog-out06.md, option A) : la nomenclature TaxeIneq "
        "classe des produits dans la cinquième bande du TEC de la CEDEAO (35 %), en vigueur au 1er janvier 2015 ; "
        "avant 2015, ces produits relèvent de la dernière bande du TEC de l'UEMOA, consommation finale (20 %, "
        "règlement n°02/97/CM/UEMOA, art. 7). Nomenclature des coauteurs inchangée. Classement à confirmer par "
        "les coauteurs (docs/notes/questions-coauteurs-2027-01-11.md)."
    ),
)
"""Droits de douane des « biens spécifiques » avant 2015 (Mali 2011, Côte d'Ivoire 2014)."""

STUDY_FALLBACKS = (BIENS_SPECIFIQUES_AVANT_2015,)
"""Replis appliqués par le scénario d'étude (:func:`~openfisca_ceq_afrique_ouest.survey_scenario.build_ceq_survey_scenario`)."""


def parameter_node(system, path: str):
    node = system.parameters
    for name in path.split("."):
        node = node.children[name]
    return node


def apply_conventional_fallbacks(system, fallbacks, year: int) -> list[ConventionalFallback]:
    """Applique les replis dont le paramètre n'a pas de valeur au 1er janvier de ``year`` ; renvoie
    ceux qui ont été appliqués (les autres sont sans objet à cette date)."""
    from openfisca_core.periods import instant as to_instant

    instant = f"{year}-01-01"
    applied = []
    for fallback in fallbacks:
        parameter = parameter_node(system, fallback.parameter)
        starts = sorted(value.instant_str for value in parameter.values_list)
        if starts and starts[0] <= instant:
            continue
        value = parameter_node(system, fallback.fallback)(instant)
        stop = None
        if starts:
            stop = (datetime.date.fromisoformat(starts[0]) - datetime.timedelta(days=1)).isoformat()
        parameter.update(start=to_instant(instant), stop=to_instant(stop) if stop else None, value=value)
        parameter.metadata["repli_conventionnel"] = {**fallback.to_dict(), "start": instant,
                                                     "stop": stop, "value": value}
        applied.append(fallback)
    return applied
