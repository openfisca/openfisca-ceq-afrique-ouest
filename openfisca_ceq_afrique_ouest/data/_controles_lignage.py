"""Contrôles et rendu d'un lignage de colonnes sans équivalent dans openfisca_data_manager.lineage (7.4).

Communs aux préparations d'enquête portées des modèles pays (ENV 2015 CIV, EMOP 2011 MLI, ESPS 2011 SEN) : :func:`verifier_etapes`
(entrées déclarées = tranche amont du graphe de l'étape, :mod:`._graphe`) et :func:`markdown` (rendu de
``LIGNAGE.md``). Repris de socle-socio-fiscal/src/socle/lignage.py (``Lignage.verifier_etapes``,
``Lignage.markdown``) sur le vocabulaire anglais de :class:`openfisca_data_manager.lineage.Lineage`. À retirer quand
openfisca-data-manager les fournira.
"""

import importlib
import inspect

from openfisca_data_manager.lineage import STATUSES

from openfisca_ceq_afrique_ouest.data._graphe import Graphe


def verifier_etapes(lignage):
    """Chaque étape existe, et chaque variable brute déclarée apparaît dans le code de son étape ; si l'étape est
    une variable du graphe (:func:`._graphe.variable`), ses entrées déclarées sont exactement la tranche amont de
    son nœud dans le graphe de son module. Rend la liste des incohérences (vide si tout va bien)."""
    problemes = []
    graphes = {}
    for c in lignage.columns:
        module, _, nom = c.step.partition(":")
        try:
            fonction = getattr(importlib.import_module(module), nom)
        except (ImportError, AttributeError):
            problemes.append(f"{c.name} : étape introuvable {c.step}")
            continue
        if getattr(fonction, "__variable_lignage__", False):
            if module not in graphes:
                graphes[module] = Graphe(importlib.import_module(module))
            attendues = set(graphes[module].entrees_de(nom))
            declarees = {e.split(":", 1)[1] for e in c.inputs if ":" in e}
            if declarees != attendues:
                problemes.append(
                    f"{c.name} : entrées déclarées ≠ tranche amont de {c.step} "
                    f"(en trop : {sorted(declarees - attendues)}, manquantes : {sorted(attendues - declarees)})"
                )
            continue
        code = inspect.getsource(fonction)
        for entree in c.inputs:
            if ":" in entree and entree.split(":", 1)[1] not in code:
                problemes.append(f"{c.name} : {entree.split(':', 1)[1]} absente du code de {c.step}")
    return problemes


def markdown(lignage, titre):
    """Rendu Markdown du lignage (``LIGNAGE.md``)."""
    lignes = [f"# {titre}", "", "Statuts : " + " ; ".join(f"`{k}` = {v}" for k, v in STATUSES.items()) + ".", ""]
    for fichier in lignage.files():
        colonnes = lignage.file(fichier).values()
        compte = {s: sum(c.status == s for c in colonnes) for s in STATUSES}
        lignes += [
            f"## {fichier}",
            "",
            ", ".join(f"{s} : {n}" for s, n in compte.items() if n) + ".",
            "",
            "| colonne | statut | entrées | étape | cibles | script de départ | précision |",
            "|---|---|---|---|---|---|---|",
        ]
        for c in colonnes:
            precision = "; ".join(
                p for p in (f"tolérance relative {c.tolerance:g}" if c.tolerance else "", c.condition, c.note) if p
            )
            lignes.append(
                f"| `{c.name}` | {c.status} | {', '.join(c.inputs)} | `{c.step}` | "
                f"{', '.join(c.targets) or '(non lue)'} | {c.reference} | {precision} |"
            )
        lignes.append("")
    return "\n".join(lignes)
