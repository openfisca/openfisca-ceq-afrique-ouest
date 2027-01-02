"""Lots de relecture TaxIneQ : du registre des choix (``data/<enquete>/choix.yaml``) au lot de cartes du socle.

Le lot suit le format ``ppg-review-pack`` du socle (public-policy-guides/core, ``docs/conventions/review-pack.md``) :
une page autonome, fr et en, qu'un coauteur de l'étude TaxIneQ (2020) ouvre dans son navigateur. Ce module ne
fabrique que le YAML du lot ; le contrôle (``ppg-review-pack check``) et la page (``build``) restent au socle.

Ce qui vient d'où :

- les cartes : la clé ``cartes`` du registre (textes fr et en rédigés à partir des choix ; la clé est ignorée par le
  validateur de tbs-explorer, qui ne lit que ``choix``). Chaque carte renvoie (``ref``) à un choix ou à une pièce
  manquante du registre ; la pièce probante (``source``) est reprise du registre : do-file et lignes de la version
  reproduite pour un choix, programme qui lit le fichier pour une pièce manquante ;
- « ce qui est reproduit à l'identique » : compté par le code dans les ``LIGNAGE.md`` (statuts du fichier de revenus) ;
- l'accueil : commun aux trois pays (ci-dessous).

Le lot et sa page s'écrivent HORS git (``~/rendus-brouillons/cartes-taxineq/<pays>/``) ; rien n'est envoyé : tout envoi
à un coauteur demande l'accord de l'auteur.

    python -m openfisca_ceq_afrique_ouest.data.cartes_taxineq esps_2011 -o ~/rendus-brouillons/cartes-taxineq/senegal/lot.yml
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

DONNEES = Path(__file__).parent

ENQUETES = {
    # enquête : (code pays du lot, dossier de rendu, nom de l'enquête, pays en fr, pays en en, fichier de revenus)
    "esps_2011": ("SN", "senegal", "ESPS 2011", "le Sénégal", "Senegal", "TaxeIneq_inc_harm_SEN.dta"),
    "emop_2011": ("ML", "mali", "EMOP 2011", "le Mali", "Mali", "TaxeIneq_inc_harm_MLI.dta"),
    "env_2015": ("CI", "cote-d-ivoire", "ENV 2015", "la Côte d'Ivoire", "Côte d'Ivoire", "TaxeIneq_inc_harm_CIV.dta"),
}

MAX_CARTES = 10
LANGUES = ("fr", "en")
CHAMPS_CARTE = ("title", "yours", "text", "question", "detail")

ACCUEIL = {
    "who": {"fr": "Un petit projet ouvert qui documente les systèmes fiscaux et sociaux.",
            "en": "A small open project that documents tax and benefit systems."},
    "why_you": {"fr": "Vous avez écrit les programmes que nous reproduisons ; vous seuls savez ce qui était voulu.",
                "en": "You wrote the programs we reproduce; only you know what was intended."},
    "time": {"fr": "Environ 20 minutes ; vous pouvez vous arrêter et revenir.",
             "en": "About 20 minutes; you can stop and come back."},
    "what_happens": {"fr": "Chaque réponse devient une hypothèse documentée ou une correction déclarée.",
                     "en": "Each answer becomes a documented assumption or a declared correction."},
    "credit": {"fr": "Vous êtes cité par votre qualité seulement ; par votre nom seulement avec votre accord écrit.",
               "en": "You are cited by your role only; by name only with your written consent."},
}
QUALITE = {"fr": "un coauteur de l'étude TaxIneQ", "en": "a co-author of the TaxIneQ study"}


class RegistreIncomplet(ValueError):
    pass


def lire_registre(enquete: str, dossier: Path = DONNEES) -> dict:
    return yaml.safe_load((dossier / enquete / "choix.yaml").read_text(encoding="utf-8"))


def statuts_revenus(enquete: str, dossier: Path = DONNEES) -> dict[str, int]:
    """Statuts des colonnes du fichier de revenus, lus dans la ligne de résumé de ``LIGNAGE.md``
    (« verified : 34, rounded : 2. »)."""
    fichier = ENQUETES[enquete][5]
    texte = (dossier / enquete / "LIGNAGE.md").read_text(encoding="utf-8")
    section = texte.split(f"## {fichier}", 1)[1]
    resume = next(ligne for ligne in section.splitlines() if re.match(r"^(verified|rounded|conditional|unverified) :",
                                                                        ligne))
    return {statut: int(n) for statut, n in re.findall(r"(\w+) : (\d+)", resume)}


def reproduit(statuts: dict[str, int]) -> dict[str, str]:
    """Phrase d'accueil « ce qui est reproduit à l'identique », écrite par le code depuis les statuts."""
    total = sum(statuts.values())
    identiques = statuts.get("verified", 0)
    arrondi = statuts.get("rounded", 0)
    condition = statuts.get("conditional", 0)
    fr = [f"Nous avons refait vos fichiers : sur les {total} colonnes du fichier de revenus, {identiques} sont "
          "identiques aux vôtres"]
    en = [f"We rebuilt your files: of the {total} columns of the income file, {identiques} are identical to yours"]
    if arrondi:
        fr.append(f", {arrondi} le sont à l'arrondi près")
        en.append(f", {arrondi} up to rounding")
    if condition:
        fr.append(f", {condition} seulement en reprenant des valeurs de votre fichier final")
        en.append(f", {condition} only by reusing values from your final file")
    return {"fr": "".join(fr) + ".", "en": "".join(en) + "."}


def _bilingue(valeur, ou: str) -> dict[str, str]:
    if not (isinstance(valeur, dict) and all(isinstance(valeur.get(lg), str) and valeur[lg].strip() for lg in LANGUES)):
        raise RegistreIncomplet(f"{ou} : texte fr et en requis")
    return {lg: valeur[lg] for lg in LANGUES}


def _source_choix(choix: dict) -> str:
    reproduites = [v for v in choix.get("versions") or [] if v.get("nature") == "reproduite"]
    if not reproduites or not reproduites[0].get("source"):
        raise RegistreIncomplet(f"choix {choix.get('id')!r} : pas de version reproduite avec sa source")
    return reproduites[0]["source"]


def lot(enquete: str, dossier: Path = DONNEES, numero: int = 1) -> dict:
    """Lot ``ppg-review-pack`` de l'enquête : cartes de la clé ``cartes`` du registre, dans leur ordre."""
    code, _, nom, pays_fr, pays_en, _ = ENQUETES[enquete]
    registre = lire_registre(enquete, dossier)
    choix = {c["id"]: c for c in registre.get("choix") or []}
    pieces = {p["id"]: p for p in registre.get("pieces_manquantes") or []}
    cartes_registre = registre.get("cartes") or []
    if not 1 <= len(cartes_registre) <= MAX_CARTES:
        raise RegistreIncomplet(f"{enquete} : {len(cartes_registre)} carte(s), de 1 à {MAX_CARTES} attendues")
    cartes = []
    for i, entree in enumerate(cartes_registre, start=1):
        ref = entree.get("ref")
        if ref in pieces:
            genre, source = "missing_piece", pieces[ref]["programme"]
        elif ref in choix:
            genre, source = "choice", _source_choix(choix[ref])
            if i == 1 and choix[ref].get("raison") != "convention":
                raise RegistreIncomplet(f"{enquete} : la première carte doit être neutre (convention ou pièce "
                                        f"manquante), pas {ref!r} ({choix[ref].get('raison')})")
        else:
            raise RegistreIncomplet(f"{enquete} : carte {ref!r} sans choix ni pièce manquante du registre")
        carte = {"id": f"{code}{i}", "kind": genre}
        for champ in CHAMPS_CARTE:
            if champ in entree:
                carte[champ] = _bilingue(entree[champ], f"carte {ref!r}, {champ}")
            elif champ in ("title", "yours"):
                raise RegistreIncomplet(f"carte {ref!r} : champ {champ!r} requis")
        carte["source"] = source
        cartes.append(carte)
    n = len(cartes)
    return {
        "pack": {
            "id": f"TAXINEQ-{code}-{nom.replace(' ', '')}-{numero:02d}",
            "languages": list(LANGUES),
            "default_language": "fr",
            "title": {"fr": f"Votre étude TaxIneQ pour {pays_fr} ({nom}) : {n} questions",
                      "en": f"Your TaxIneQ study for {pays_en} ({nom}): {n} questions"},
            "reproduced": reproduit(statuts_revenus(enquete, dossier)),
            "welcome": ACCUEIL,
            "reviewer": {"quality": QUALITE, "id": f"R-{code}-{numero:02d}"},
            "reply_to": "",
            "forbidden": [],
        },
        "cards": cartes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("enquete", choices=sorted(ENQUETES))
    parser.add_argument("-o", "--sortie", type=Path, help="fichier YAML du lot (hors git) ; défaut : sortie standard")
    args = parser.parse_args(argv)
    texte = yaml.safe_dump(lot(args.enquete), allow_unicode=True, sort_keys=False, width=120)
    if args.sortie is None:
        sys.stdout.write(texte)
    else:
        args.sortie.parent.mkdir(parents=True, exist_ok=True)
        args.sortie.write_text(texte, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
