"""Graphe des variables d'une préparation, dérivé du code (décorateur :func:`variable`, :class:`Graphe`).

Partie « graphe » de socle-socio-fiscal/src/socle/lignage.py (copie conforme de la branche data-enquete-2015
d'openfisca-cote-d-ivoire, commit 04dccad), gardée ici parce qu'openfisca_data_manager.lineage (7.4) ne déclare que
les colonnes (Column, Lineage, build_graph) : il n'a ni décorateur de variable, ni calcul en ordre topologique avec
cache. La partie « colonnes » du lignage est prise dans openfisca_data_manager.lineage (voir :mod:`.lignage`).
Commun aux préparations d'enquête du paquet (ENV 2015 CIV, EMOP 2011 MLI : la copie ``_lignage.py`` de la branche
``data-enquete-2011`` d'openfisca-mali est identique à celle de la CIV ; ESPS 2011 SEN, branche ``lignage-pilote``
d'openfisca-senegal). À retirer quand openfisca-data-manager
fournira ce graphe de variables.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass


def variable(fonction):
    """Décorateur : la fonction calcule la variable qui porte son nom, à partir des variables nommées par ses
    paramètres (style Hamilton / OpenFisca). Les paramètres munis d'une valeur par défaut sont des constantes, pas des
    dépendances. Une dépendance qu'aucune fonction ne calcule est une ENTRÉE du graphe (variable brute fournie au
    calcul)."""
    fonction.__variable_lignage__ = True
    return fonction


@dataclass(frozen=True)
class Noeud:
    nom: str
    dependances: tuple[str, ...]
    etape: str  # "module:fonction"
    ligne: int  # première ligne de la fonction dans son module


class Graphe:
    """Graphe des variables d'une préparation, construit depuis les signatures des fonctions marquées
    :func:`variable` dans les modules (ou fonctions) donnés.

    Le graphe est la vérité sur les dépendances : on n'en déclare aucune à la main. Il sert à calculer
    (:meth:`calculer`, ordre topologique avec cache), à élaguer (:meth:`amont`, :meth:`aval`), à lire
    (:meth:`couches`, :meth:`reduction_transitive`, :meth:`mermaid`, :meth:`fiche`) et à déboguer contre un oracle
    (:meth:`premieres_divergences`). Il ne réordonne aucun calcul : chaque fonction garde son propre ordre
    d'opérations (important en simple précision, où l'addition n'est pas associative).
    """

    def __init__(self, *sources):
        self.noeuds = {}
        self.fonctions = {}
        for source in sources:
            if inspect.ismodule(source):
                membres = [
                    f
                    for f in vars(source).values()
                    if getattr(f, "__variable_lignage__", False) and f.__module__ == source.__name__
                ]
            else:
                membres = [source]
            for f in membres:
                nom = f.__name__
                if nom in self.noeuds:
                    raise ValueError(f"variable {nom} définie deux fois")
                dependances = tuple(
                    p.name
                    for p in inspect.signature(f).parameters.values()
                    if p.default is inspect.Parameter.empty
                    and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
                )
                ligne = inspect.getsourcelines(f)[1]
                self.noeuds[nom] = Noeud(
                    nom, dependances, f"{f.__module__}:{f.__qualname__}", ligne
                )
                self.fonctions[nom] = f
        self.ordre()  # refuse les cycles dès la construction

    def entrees(self):
        """Variables lues mais calculées par aucune fonction (dans l'ordre de première lecture)."""
        vues = {}
        for n in self.noeuds.values():
            for d in n.dependances:
                if d not in self.noeuds:
                    vues.setdefault(d, None)
        return list(vues)

    def entrees_de(self, nom, sans=()):
        """Entrées du graphe dont dépend ``nom`` (sa tranche amont), dans l'ordre de :meth:`entrees`. ``sans`` : voir
        :meth:`amont`."""
        amont = self.amont([nom], sans)
        return [e for e in self.entrees() if e in amont]

    def dependants(self, nom):
        return [n.nom for n in self.noeuds.values() if nom in n.dependances]

    def ordre(self, cibles=None):
        """Variables calculées nécessaires aux ``cibles`` (toutes par défaut), dans un ordre où chacune suit ses
        dépendances. Ordre déterministe : profondeur d'abord, dans l'ordre des paramètres puis des définitions."""
        cibles = list(self.noeuds) if cibles is None else list(cibles)
        etat, sortie = {}, []

        def visiter(nom, chemin):
            if nom not in self.noeuds or etat.get(nom) == "fait":
                return
            if etat.get(nom) == "en_cours":
                raise ValueError("cycle : " + " -> ".join(chemin + [nom]))
            etat[nom] = "en_cours"
            for d in self.noeuds[nom].dependances:
                visiter(d, chemin + [nom])
            etat[nom] = "fait"
            sortie.append(nom)

        for c in cibles:
            if c not in self.noeuds and c not in self.entrees():
                raise KeyError(f"variable inconnue : {c}")
            visiter(c, [])
        return sortie

    def calculer(self, cibles, entrees, cache=None):
        """Calcule les ``cibles``. ``entrees`` : objet indexable par nom (dict, DataFrame…) qui fournit les entrées
        du graphe. ``cache`` : valeurs déjà connues, calculées ou imposées (ex. une valeur reprise de l'oracle pour
        isoler une étape) ; il est complété en place et rendu : il contient toutes les variables intermédiaires."""
        cache = {} if cache is None else cache
        for nom in self.ordre(cibles):
            if nom in cache:
                continue
            arguments = []
            for d in self.noeuds[nom].dependances:
                if d in cache:
                    arguments.append(cache[d])
                elif d in self.noeuds:  # pragma: no cover - garanti par l'ordre
                    raise RuntimeError(f"{d} non calculée avant {nom}")
                else:
                    try:
                        cache[d] = entrees[d]
                    except KeyError:
                        raise KeyError(f"entrée {d} (lue par {nom}) non fournie") from None
                    arguments.append(cache[d])
            cache[nom] = self.fonctions[nom](*arguments)
        for c in cibles:
            if c not in cache:
                cache[c] = entrees[c]
        return cache

    def amont(self, cibles, sans=()):
        """Tout ce dont dépendent les ``cibles`` (elles comprises), entrées comprises : la tranche à relire pour
        comprendre une cible. ``sans`` : variables écartées de la VUE avec tout ce qu'elles seules apportent (ex. un
        nœud technique qui fixe l'ordre des lignes) ; le calcul et le lignage déclaré, eux, gardent tout."""
        vues, pile = set(), list(cibles)
        while pile:
            nom = pile.pop()
            if nom in vues or nom in sans:
                continue
            vues.add(nom)
            if nom in self.noeuds:
                pile.extend(self.noeuds[nom].dependances)
        return vues

    def aval(self, noms):
        """Tout ce qui dépend des ``noms`` (eux compris) : ce qu'un changement peut toucher."""
        vues, pile = set(), list(noms)
        while pile:
            nom = pile.pop()
            if nom not in vues:
                vues.add(nom)
                pile.extend(self.dependants(nom))
        return vues

    def couches(self):
        """``{variable: rang}`` : 0 pour une entrée, sinon 1 + le rang maximal de ses dépendances."""
        rang = {e: 0 for e in self.entrees()}
        for nom in self.ordre():
            rang[nom] = 1 + max((rang[d] for d in self.noeuds[nom].dependances), default=-1)
        return rang

    def aretes(self, cibles=None, sans=()):
        garder = self.amont(cibles if cibles is not None else list(self.noeuds), sans)
        return [(d, n.nom) for n in self.noeuds.values() if n.nom in garder for d in n.dependances if d in garder]

    def reduction_transitive(self, cibles=None, sans=()):
        """Arêtes sans celles qu'un autre chemin implique (``a -> c`` retirée si ``a -> b -> c``) : vue compacte. Les
        lectures d'une entrée sont toutes gardées (ce qu'une fonction lit dans les données brutes ne se cache pas)."""
        garder = []
        for d, nom in self.aretes(cibles, sans):
            if d not in self.noeuds:
                garder.append((d, nom))
                continue
            autres = [e for e in self.noeuds[nom].dependances if e != d]
            if not any(d in self.amont([e], sans) for e in autres):
                garder.append((d, nom))
        return garder

    def contracter_chaines(self, aretes, garder=()):
        """Arêtes ``(source, intermediaires, destination)`` où chaque chaîne de variables calculées à une seule arête
        entrante et une seule sortante est repliée (``a -> b -> c -> d`` devient ``(a, (b, c), d)``). Les entrées et
        les variables ``garder`` (ex. les cibles) ne sont jamais repliées."""
        sortantes, entrantes = {}, {}
        for d, n in aretes:
            sortantes.setdefault(d, []).append(n)
            entrantes.setdefault(n, []).append(d)

        def repliable(n):
            return (
                n in self.noeuds
                and n not in garder
                and len(entrantes.get(n, [])) == 1
                and len(sortantes.get(n, [])) == 1
            )

        sortie = []
        for d, n in aretes:
            if repliable(d):
                continue  # arête interne d'une chaîne : émise depuis le début de la chaîne
            milieu = []
            while repliable(n):
                milieu.append(n)
                n = sortantes[n][0]
            sortie.append((d, tuple(milieu), n))
        return sortie

    def mermaid(self, cibles=None, compact=True, sans=(), contracter=False, garder=()):
        """Diagramme Mermaid du graphe (de la tranche des ``cibles``), réduit transitivement si ``compact``, sans les
        variables ``sans`` (voir :meth:`amont`) ; chaînes repliées dans le libellé des arêtes si ``contracter`` (voir
        :meth:`contracter_chaines` ; les ``cibles`` et les variables ``garder``, ex. les colonnes produites, restent
        visibles)."""
        aretes = self.reduction_transitive(cibles, sans) if compact else self.aretes(cibles, sans)
        lignes = ["flowchart LR"]
        for e in sorted({d for d, _ in aretes} - set(self.noeuds)):
            lignes.append(f"  {e}[/{e}/]")
        if contracter:
            chaines = self.contracter_chaines(aretes, garder=set(cibles or ()) | set(garder))
            lignes += [
                f"  {d} -->|{', '.join(milieu)}| {n}" if milieu else f"  {d} --> {n}" for d, milieu, n in chaines
            ]
        else:
            lignes += [f"  {d} --> {n}" for d, n in aretes]
        return "\n".join(lignes) + "\n"

    def fiche(self, nom, sans=()):
        """Texte court sur une variable : étape, dépendances, dépendants, entrées brutes de sa tranche (hors
        ``sans``, signalées : voir :meth:`amont`)."""
        if nom not in self.noeuds:
            return f"{nom} : entrée ; lue par {', '.join(self.dependants(nom))}"
        n = self.noeuds[nom]
        brutes = sorted(self.amont([nom], sans) - set(self.noeuds))
        ecartees = [s for s in sans if s in self.amont([nom]) and s != nom]
        return (
            f"{nom} ({n.etape}, ligne {n.ligne})\n"
            f"  dépend de : {', '.join(n.dependances) or '-'}\n"
            f"  lue par : {', '.join(self.dependants(nom)) or '-'}\n"
            f"  entrées brutes : {', '.join(brutes) or '-'}"
            + (f"\n  hors vue : {', '.join(ecartees)} (et ce qu'elles seules apportent)" if ecartees else "")
        )

    def expliquer(self, valeurs, nom, ligne, sans=()):
        """Provenance de ``nom`` pour une ligne : chaque variable de sa tranche (entrées puis calculées, dans l'ordre
        de calcul) avec sa valeur à l'étiquette ``ligne``. ``valeurs`` : cache rendu par :meth:`calculer`. Les
        valeurs non indexées par ligne (tables entières, scalaires) sont signalées sans être affichées. ``sans`` :
        voir :meth:`amont`."""
        tranche = self.amont([nom], sans)
        noms = [e for e in self.entrees() if e in tranche] + [n for n in self.ordre([nom]) if n in tranche]
        rang = self.couches()
        lignes = []
        for n in noms:
            valeur = valeurs.get(n, "(non calculée)")
            index = getattr(valeur, "index", None)
            if index is not None and getattr(valeur, "ndim", 2) == 1 and ligne in index:
                valeur = valeur[ligne]
                valeur = valeur.item() if hasattr(valeur, "item") else valeur  # scalaire numpy
            elif index is not None:
                valeur = f"(table {type(valeur).__name__})"
            sorte = (
                "entrée" if n not in self.noeuds else f"<- {', '.join(self.noeuds[n].dependances)}"
            )
            lignes.append(f"{'  ' * rang[n]}{n} = {valeur!r}  [{sorte}]")
        return "\n".join(lignes)

    def premieres_divergences(self, valeurs, oracle, egal):
        """Variables qui diffèrent de l'``oracle`` alors qu'aucune variable comparée de leur amont ne diffère : c'est
        là que naît l'écart. ``valeurs`` et ``oracle`` : ``{nom: valeur}`` ; seules les variables présentes des deux
        côtés sont comparées ; ``egal(a, b)`` dit si deux valeurs concordent."""
        comparees = [n for n in list(self.entrees()) + self.ordre() if n in valeurs and n in oracle]
        divergentes = {n for n in comparees if not egal(valeurs[n], oracle[n])}
        return [
            n for n in comparees if n in divergentes and not (self.amont([n]) - {n}) & divergentes
        ]

