"""Registre des enquêtes : un régime par couple (pays, vague), décision Q338 b.

Le registre (``registre_enquetes.csv``, à côté de ce module) est la seule source du régime de chaque enquête :

- ``reproduction`` : la chaîne doit reproduire une cible (fichiers TaxIneq de l'étude de 2020) ou, faute de cible
  externe, tenir sa garde interne à chaque PR. Ces tests forment la garde de fusion (``pytest -m reproduction``).
- ``ex_post`` : vague contrôlée après coup, par le relevé périodique (``python -m
  openfisca_ceq_afrique_ouest.releve_ex_post``), une vague à la fois ; un écart n'y bloque aucune fusion.

Promotion d'une vague ``ex_post`` en ``reproduction`` : quand une cible existe et que la vague est servie par un lab
(ou citée dans un livrable). Elle se fait en changeant sa ligne du registre (voir ``docs/donnees/regimes.md``).
"""

import csv
from dataclasses import dataclass
from pathlib import Path

REGISTRE = Path(__file__).with_name("registre_enquetes.csv")
REGIMES = ("reproduction", "ex_post")
PAYS = {"sen": "senegal", "mli": "mali", "civ": "cote_d_ivoire"}


@dataclass(frozen=True)
class Enquete:
    pays: str
    enquete: str
    annee: int
    regime: str
    cible: str
    servie_lab: bool
    gelee: bool
    builder: bool
    note: str = ""

    @property
    def cle(self) -> str:
        """Identifiant court (``sen-ehcvm-2021``), aussi nom du marqueur pytest ``enquete_sen_ehcvm_2021``."""
        return f"{self.pays}-{self.enquete}-{self.annee}"

    @property
    def marqueur(self) -> str:
        return "enquete_" + self.cle.replace("-", "_")


def _booleen(valeur: str, champ: str) -> bool:
    if valeur not in ("oui", "non"):
        raise ValueError(f"{champ} : « oui » ou « non » attendu, pas {valeur!r}")
    return valeur == "oui"


def charger(chemin: Path = REGISTRE) -> dict[str, Enquete]:
    """Enquêtes du registre, par clé (``sen-ehcvm-2021``) ; contrôle les valeurs."""
    enquetes = {}
    with open(chemin, encoding="utf-8", newline="") as fichier:
        for ligne in csv.DictReader(fichier):
            if ligne["pays"] not in PAYS:
                raise ValueError(f"pays inconnu dans le registre : {ligne['pays']!r}")
            if ligne["regime"] not in REGIMES:
                raise ValueError(f"régime inconnu dans le registre : {ligne['regime']!r} (attendu : {REGIMES})")
            enquete = Enquete(
                pays=ligne["pays"],
                enquete=ligne["enquete"],
                annee=int(ligne["annee"]),
                regime=ligne["regime"],
                cible=ligne["cible"],
                servie_lab=_booleen(ligne["servie_lab"], "servie_lab"),
                gelee=_booleen(ligne["gelee"], "gelee"),
                builder=_booleen(ligne["builder"], "builder"),
                note=ligne.get("note", ""),
            )
            if enquete.cle in enquetes:
                raise ValueError(f"couple en double dans le registre : {enquete.cle}")
            enquetes[enquete.cle] = enquete
    return enquetes


def par_regime(regime: str, chemin: Path = REGISTRE) -> list[Enquete]:
    return [e for e in charger(chemin).values() if e.regime == regime]


def a_relever(chemin: Path = REGISTRE) -> list[Enquete]:
    """Vagues du relevé ex post : régime ``ex_post``, avec un builder, non gelées."""
    return [e for e in par_regime("ex_post", chemin) if e.builder and not e.gelee]
