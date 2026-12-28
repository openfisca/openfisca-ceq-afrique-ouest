"""Production des fichiers TaxeIneq (``.dta``) depuis l'EHCVM, au format lu par :func:`~openfisca_ceq_afrique_ouest.survey_scenario.build_ceq_data`.

Usage : ``python -m openfisca_ceq_afrique_ouest.data.ehcvm produire --pays sen --millesime 2021 --sortie <dossier>
[--provisoire] [--sans-sante] [--sans-chiffre-affaires]``

Santé (Q221, issue #62) : pour les EHCVM 2021, la production ajoute par défaut les colonnes facultatives de recours
aux soins publics (:data:`.revenus_2021.COLONNES_SANTE`), lues par ``income_loader`` pour imputer la santé par coût
unitaire ; ``--sans-sante`` les omet (39 colonnes TaxeIneq seules). Les EHCVM 2018 n'ont pas de builder de recours :
la fiche le dit (``colonnes_sante`` vide).

Chiffre d'affaires (issue #59, Q254 b) : pour les EHCVM 2018 et 2021, la production ajoute par défaut la colonne
facultative ``cov_i_chiffre_affaires`` (:func:`.revenus_2021.chiffre_affaires_independants`, section 10, entreprises
formelles), assiette de l'impôt synthétique lue par ``income_loader``, et ``cov_i_activite_commerciale`` (0/1,
:func:`.revenus_2021.activite_commerciale_independants`, branche commerce ``s10q17a`` = 6, Q271 a) ;
``--sans-chiffre-affaires`` les omet.

Les builders (:mod:`.revenus_2021`, :mod:`.revenus_2018`, :mod:`.produits`) codent les modalités de l'EHCVM par leur
rang dans une table explicite par pays et par millésime (``ConfigPays.codes``). Ce module les ramène aux catégories
de la base harmonisée TaxeIneq, celles des fichiers de l'ESPS 2011 (:data:`..esps_2011.revenus.ETIQUETTES`, mêmes
codes et mêmes étiquettes Stata), en passant par les LIBELLÉS de l'EHCVM, jamais par les rangs : l'ordre et le nombre
des modalités changent d'un millésime à l'autre (lien : 11 modalités en 2021, 10 en CIV 2018, sans « Neveu/Nièce »).
Un libellé absent des tables ci-dessous arrête la production (:class:`LibelleInconnu`).

Recodages mécaniques (accord de la session openfisca-ceq-afrique-ouest du 25/12/2026, à relire en PR) :

- ``cov_i_lien_cm`` : 7 catégories TaxeIneq ; petits-enfants, grands-parents, frères et sœurs, neveux et nièces et
  autres parents → « Autre parent du CM/conjoint du CM », comme l'ESPS 2011 (``esps_2011.revenus.cov_i_lien_cm`` :
  frère/sœur à autre parent, petit-enfant compris) ;
- ``cov_i_statut_matrimonial`` : marié(e) monogame ou polygame et union libre → Marie (l'ESPS range le concubinage
  avec les mariés) ; veuf(ve), divorcé(e), séparé(e) → « Veuf, Divorce » (pas de séparé dans l'ESPS) ; manquant →
  « Non concerne », comme l'ESPS (``b4`` manquant) ;
- ``cov_i_sexe``, ``cov_m_urbain_rural`` : mêmes codes (1 homme / urbain, 2 femme / rural), étiquetés ;
- ``cov_i_type_ecole``, ``cov_i_secteur_publique_prive``, ``cov_i_secteur_formel_informel`` : indicatrices 0/1 du
  builder (1 = public, formel) → codes TaxeIneq 1 / 2, étiquetés.

Colonnes NON harmonisées ici (:data:`A_DECIDER`) : leur construction est un choix de méthode soumis à l'auteur et
aux coauteurs (cadre à partir de la CSP, niveau d'enseignement — le builder lit ``s02q16``, l'année dans le cycle et
non le cycle —, catégorie CGU, secteurs de calage et d'activité, transferts publics sans barème). ``produire`` refuse
d'écrire tant qu'il en reste, sauf ``--provisoire`` : elles sont alors écrites MANQUANTES (étiquettes TaxeIneq posées,
pour que les fichiers se lisent), et la fiche le dit (``provisoire``, ``colonnes_a_decider``). Une colonne de revenu
entièrement manquante est mise à zéro dans ce mode, et nommée dans la fiche.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import unicodedata
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from openfisca_ceq_afrique_ouest.data.esps_2011.revenus import (
    CELIBATAIRE,
    ECOLE_PRIVEE,
    ECOLE_PUBLIQUE,
    ETIQUETTES,
    FORMEL,
    INFORMEL,
    MARIE,
    NON_CONCERNE,
    SECTEUR_PRIVE,
    SECTEUR_PUBLIC,
    VEUF_DIVORCE,
)

from . import produits as p
from . import revenus_2018 as r18
from . import revenus_2021 as r21
from .socle import PAYS

ISO = {"civ": "CIV", "sen": "SEN", "mli": "MLI"}

LIEN = {
    "chef de menage": 1,
    "conjoint ( e )": 2,
    "fils, fille": 3,
    "pere, mere": 4,
    "petit fils, petite fille": 5,
    "grand-parents": 5,
    "frere, soeur": 5,
    "neveu/niece": 5,
    "autres parents du cm/conjoint": 5,
    "personne non apparentee au cm/conjoint": 6,
    "domestique ou parent du domestique": 7,
}
"""Libellé EHCVM normalisé (:func:`normaliser`) → code TaxeIneq de ``cov_i_lien_cm`` (étiquettes de l'ESPS)."""

STATUT_MATRIMONIAL = {
    "celibataire": CELIBATAIRE,
    "marie(e) monogame": MARIE,
    "marie(e) polygame": MARIE,
    "union libre": MARIE,
    "veuf(ve)": VEUF_DIVORCE,
    "divorce(e)": VEUF_DIVORCE,
    "separe": VEUF_DIVORCE,
    "separe(e)": VEUF_DIVORCE,
}
"""Libellé EHCVM normalisé → code TaxeIneq de ``cov_i_statut_matrimonial`` (manquant : ``NON_CONCERNE``)."""

INDICATRICES = {
    "cov_i_type_ecole": (ECOLE_PUBLIQUE, ECOLE_PRIVEE),
    "cov_i_secteur_publique_prive": (SECTEUR_PUBLIC, SECTEUR_PRIVE),
    "cov_i_secteur_formel_informel": (FORMEL, INFORMEL),
}
"""Indicatrice 0/1 du builder (1 = première modalité) → (code si 1, code si 0)."""

HARMONISEES = ("cov_i_lien_cm", "cov_i_statut_matrimonial", "cov_i_sexe", "cov_m_urbain_rural", *INDICATRICES)
A_DECIDER = ("cov_i_cadre", "cov_i_classe_frequente", "cov_i_categorie_CGU", "cov_i_secteur_calage",
             "cov_i_secteur_activite")
"""Colonnes étiquetées dans TaxeIneq dont la construction depuis l'EHCVM reste à décider (voir le module)."""


class LibelleInconnu(ValueError):
    pass


def normaliser(libelle: str) -> str:
    """Minuscules, sans accents ni espaces superflus (« Séparé(e) » → ``separe(e)``, « Frère, sœur » → ``frere, soeur``)."""
    texte = unicodedata.normalize("NFKD", str(libelle).replace("œ", "oe").replace("Œ", "oe"))
    return " ".join("".join(c for c in texte if not unicodedata.combining(c)).lower().split())


def _par_libelle(rangs: pd.Series, modalites: tuple[str, ...], table: dict[str, int], nom: str) -> pd.Series:
    """Rang 1-indexé du builder → libellé EHCVM → code TaxeIneq ; NaN conservé ; libellé hors table : arrêt."""
    carte = {}
    for i, libelle in enumerate(modalites):
        cle = normaliser(libelle)
        if cle not in table:
            raise LibelleInconnu(f"{nom} : libellé EHCVM sans correspondance TaxeIneq : {libelle!r}")
        carte[float(i + 1)] = float(table[cle])
    hors = set(rangs.dropna().unique()) - set(carte)
    if hors:
        raise LibelleInconnu(f"{nom} : rangs hors de la table de la configuration : {sorted(hors)}")
    return rangs.map(carte).astype("float64")


def harmoniser(inc: pd.DataFrame, config) -> pd.DataFrame:
    """Recodages mécaniques de :data:`HARMONISEES` (voir le module) ; les autres colonnes sont inchangées."""
    out = inc.copy()
    out["cov_i_lien_cm"] = _par_libelle(inc["cov_i_lien_cm"], config.codes["lien"], LIEN, "lien")
    statut = _par_libelle(inc["cov_i_statut_matrimonial"], config.codes["mstat"], STATUT_MATRIMONIAL, "mstat")
    out["cov_i_statut_matrimonial"] = statut.fillna(float(NON_CONCERNE))
    for modalites, attendu in (("sexe", ("masculin", "feminin")), ("milieu", ("urbain", "rural"))):
        if tuple(normaliser(m) for m in config.codes[modalites]) != attendu:
            raise LibelleInconnu(f"{modalites} : modalités inattendues {config.codes[modalites]!r}")
    for colonne, (si_un, si_zero) in INDICATRICES.items():
        valeurs = inc[colonne]
        hors = set(valeurs.dropna().unique()) - {0.0, 1.0}
        if hors:
            raise LibelleInconnu(f"{colonne} : valeurs hors 0/1 : {sorted(hors)}")
        out[colonne] = np.where(valeurs.isna(), np.nan, np.where(valeurs == 1.0, float(si_un), float(si_zero)))
    return out


def configurations(pays: str, millesime: int):
    """``(ConfigPays, ConfigProduits, module des revenus)`` de l'enquête ; arrêt si un builder manque."""
    module = r21 if millesime == 2021 else r18
    nom = f"{ISO[pays]}_{millesime}"
    config, config_produits = getattr(module, nom, None), getattr(p, f"{nom}_PRODUITS", None)
    if config is None or config_produits is None:
        raise SystemExit(f"pas de builder EHCVM pour {pays} {millesime} (revenus : {config is not None}, "
                         f"produits : {config_produits is not None})")
    return config, config_produits, module


def preparer(inc: pd.DataFrame, provisoire: bool) -> tuple[pd.DataFrame, list[str]]:
    """Colonnes à décider mises à manquant ; en mode provisoire, revenus entièrement manquants mis à zéro."""
    out = inc.copy()
    for colonne in A_DECIDER:
        out[colonne] = np.nan
    revenus_vides = [c for c in out.columns if c.startswith("rev_i_") and out[c].isna().all()]
    if revenus_vides and not provisoire:
        raise SystemExit("revenus entièrement manquants (choix de méthode) : " + ", ".join(revenus_vides)
                         + " ; --provisoire pour écrire quand même (mis à zéro, nommés dans la fiche)")
    for colonne in revenus_vides:
        out[colonne] = 0.0
    return out, revenus_vides


def construire_revenus(module, config, sante: bool = True,
                       chiffre_affaires: bool = True) -> tuple[pd.DataFrame, list[str]]:
    """Tableau individuel du builder ; avec ``sante``, colonnes de recours aux soins si le millésime en a un builder
    (2021 : ``construire(..., sante=True)``). Rend aussi la liste des colonnes santé écrites (vide sinon). Avec
    ``chiffre_affaires`` (2018 et 2021), colonnes ``cov_i_chiffre_affaires`` (assiette de l'impôt synthétique, #59)
    et ``cov_i_activite_commerciale`` (Q271 a)."""
    colonnes_sante = list(getattr(module, "COLONNES_SANTE", [])) if sante else []
    options = {"sante": True} if colonnes_sante else {}
    if chiffre_affaires:
        options["chiffre_affaires"] = True
    return module.construire(config, **options), colonnes_sante


def empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def produire(pays: str, millesime: int, sortie: Path, provisoire: bool = False, sante: bool = True,
             chiffre_affaires: bool = True) -> dict:
    """Écrit ``TaxeIneq_inc_harm_<ISO>.dta``, ``TaxeIneq_prdt_<ISO>.dta`` et ``fiche.json`` dans ``sortie`` (créé ;
    une production ne réécrit jamais une autre)."""
    if not provisoire:
        raise SystemExit("colonnes à décider : " + ", ".join(A_DECIDER)
                         + " ; --provisoire pour écrire quand même (écrites manquantes, nommées dans la fiche)")
    config, config_produits, module = configurations(pays, millesime)
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=False)
    inc, colonnes_sante = construire_revenus(module, config, sante, chiffre_affaires)
    inc, revenus_vides = preparer(harmoniser(inc, config), provisoire)
    prdt = p.construire_produits(config_produits)
    etiquettes = {c: ETIQUETTES[c] for c in (*HARMONISEES, *A_DECIDER)}
    for colonne in etiquettes:
        inc[colonne] = inc[colonne].astype("Int32").astype(float)  # étiquettes Stata : entiers, manquants gardés
    f_inc, f_prdt = f"TaxeIneq_inc_harm_{ISO[pays]}.dta", f"TaxeIneq_prdt_{ISO[pays]}.dta"
    inc.sort_values(["hh_id", "pers_id"], kind="stable").to_stata(
        sortie / f_inc, write_index=False, version=118, value_labels=etiquettes)
    prdt.to_stata(sortie / f_prdt, write_index=False, version=118)
    fiche = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "enquete": {"pays": PAYS[pays], "millesime": millesime},
        "openfisca_ceq_afrique_ouest": version("openfisca-ceq-afrique-ouest"),
        "provisoire": provisoire,
        "colonnes_a_decider": list(A_DECIDER),
        "revenus_mis_a_zero": revenus_vides,
        "colonnes_sante": colonnes_sante,
        "colonne_chiffre_affaires": chiffre_affaires,
        "sorties": {f: empreinte(sortie / f) for f in (f_inc, f_prdt)},
        "effectifs": {"consommation_lignes": len(prdt), "menages": int(inc.hh_id.nunique()), "individus": len(inc)},
        "raw_data_ini": {f"consommation_{millesime}": f_prdt, f"revenus_harmonises_{millesime}": f_inc},
    }
    (sortie / "fiche.json").write_text(json.dumps(fiche, indent=2, ensure_ascii=False))
    return fiche


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m openfisca_ceq_afrique_ouest.data.ehcvm")
    sous = parser.add_subparsers(dest="commande", required=True)
    q = sous.add_parser("produire", help="Fichiers TaxeIneq (.dta) d'une enquête EHCVM")
    q.add_argument("--pays", required=True, choices=sorted(ISO))
    q.add_argument("--millesime", required=True, type=int, choices=[2018, 2021])
    q.add_argument("--sortie", required=True, type=Path, help="Dossier à créer")
    q.add_argument("--provisoire", action="store_true",
                   help="écrire malgré les colonnes à décider (manquantes) et les revenus vides (mis à zéro)")
    q.add_argument("--sans-sante", dest="sante", action="store_false",
                   help="omettre les colonnes de recours aux soins publics (EHCVM 2021, Q221)")
    q.add_argument("--sans-chiffre-affaires", dest="chiffre_affaires", action="store_false",
                   help="omettre cov_i_chiffre_affaires et cov_i_activite_commerciale (assiette de l'impôt synthétique, #59)")
    args = parser.parse_args(argv)
    fiche = produire(args.pays, args.millesime, args.sortie, args.provisoire, args.sante, args.chiffre_affaires)
    print(json.dumps({k: fiche[k] for k in ("enquete", "provisoire", "revenus_mis_a_zero", "colonnes_sante",
                                            "effectifs")},
                     ensure_ascii=False))
