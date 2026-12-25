"""Compare les données finales de ``build_ceq_data`` construites sur deux jeux de fichiers d'enquête.

Usage type : vérifier que les fichiers ``TaxeIneq_prdt_*.dta`` et ``TaxeIneq_inc_harm_*.dta`` produits en Python
par le paquet pays donnent, après ``build_ceq_data``, les mêmes tables ``person`` et ``household`` que les fichiers
livrés par les do-files Stata TaxIneq (référence).

    python -m openfisca_ceq_afrique_ouest.tools.comparer_donnees_finales \
        --pays senegal --reference ~/Dropbox/Projet_Micro_Sim/resultats --candidat ~/data/.../senegal

Chaque dossier contient ``TaxeIneq_prdt_<ISO>.dta`` et ``TaxeIneq_inc_harm_<ISO>.dta``. Les lignes sont appariées
sur ``pers_id`` (individus) ou ``hh_id`` (ménages), jamais sur leur rang : l'ordre des individus dans un ménage
dépend d'un tri non stable de Stata. Une colonne est « strictement égale » si toutes ses valeurs le sont (manquants
des deux côtés comptés égaux) ; sinon l'écart maximal, absolu et relatif, est rapporté. Aucune tolérance n'est
appliquée : c'est au lecteur de juger si un écart relève du bruit d'arrondi.
"""

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

CODE_ISO_PAR_PAYS = {"cote_d_ivoire": "CIV", "mali": "MLI", "senegal": "SEN"}
CLES_PAR_ENTITE = {"person": "pers_id", "household": "hh_id"}


@dataclass
class EcartColonne:
    colonne: str
    nature: str  # "type", "valeurs" ou "montants"
    lignes: int = 0
    ecart_max: float = float("nan")
    ecart_relatif_max: float = float("nan")
    detail: str = ""


@dataclass
class ComparaisonEntite:
    entite: str
    lignes: tuple
    colonnes: tuple
    colonnes_seulement_reference: list = field(default_factory=list)
    colonnes_seulement_candidat: list = field(default_factory=list)
    cles_seulement_reference: int = 0
    cles_seulement_candidat: int = 0
    ecarts: list = field(default_factory=list)

    @property
    def colonnes_communes(self):
        return self.colonnes[0] - len(self.colonnes_seulement_reference)

    @property
    def colonnes_strictement_egales(self):
        return self.colonnes_communes - len({e.colonne for e in self.ecarts if e.nature != "type"})

    @property
    def identique(self):
        return (
            self.lignes[0] == self.lignes[1]
            and not self.colonnes_seulement_reference
            and not self.colonnes_seulement_candidat
            and not self.cles_seulement_reference
            and not self.cles_seulement_candidat
            and not self.ecarts
        )


def _est_qualitative(serie):
    return serie.dtype == object or isinstance(serie.dtype, pd.CategoricalDtype)


def comparer_tables(reference, candidat, entite, cle=None):
    """Compare deux tables d'une même entité, appariées sur ``cle`` (sinon sur l'index)."""
    resultat = ComparaisonEntite(
        entite=entite,
        lignes=(len(reference), len(candidat)),
        colonnes=(reference.shape[1], candidat.shape[1]),
        colonnes_seulement_reference=sorted(set(reference.columns) - set(candidat.columns)),
        colonnes_seulement_candidat=sorted(set(candidat.columns) - set(reference.columns)),
    )
    if cle is not None and cle in reference.columns and cle in candidat.columns:
        for nom, table in (("référence", reference), ("candidat", candidat)):
            if table[cle].duplicated().any():
                raise ValueError(f"{entite} : clé {cle} non unique dans {nom}")
        reference = reference.set_index(cle, drop=False)
        candidat = candidat.set_index(cle, drop=False)
    resultat.cles_seulement_reference = int((~reference.index.isin(candidat.index)).sum())
    resultat.cles_seulement_candidat = int((~candidat.index.isin(reference.index)).sum())
    communes = reference.index.intersection(candidat.index).sort_values()
    colonnes = [c for c in reference.columns if c in candidat.columns]
    x = reference.loc[communes, colonnes]
    y = candidat.loc[communes, colonnes]
    for colonne in colonnes:
        u, v = x[colonne], y[colonne]
        if u.dtype != v.dtype:
            resultat.ecarts.append(EcartColonne(colonne, "type", detail=f"{u.dtype} / {v.dtype}"))
        if _est_qualitative(u) or _est_qualitative(v):
            n = int((u.astype(str).to_numpy() != v.astype(str).to_numpy()).sum())
            if n:
                resultat.ecarts.append(EcartColonne(colonne, "valeurs", lignes=n))
            continue
        a = u.astype(float).to_numpy()
        b = v.astype(float).to_numpy()
        egales = (a == b) | (np.isnan(a) & np.isnan(b))
        n = int((~egales).sum())
        if n:
            d = np.abs(a - b)[~egales]
            with np.errstate(divide="ignore", invalid="ignore"):
                r = d / np.abs(a[~egales])
            resultat.ecarts.append(
                EcartColonne(
                    colonne,
                    "montants",
                    lignes=n,
                    ecart_max=float(np.nanmax(d)) if np.isfinite(d).any() else float("nan"),
                    ecart_relatif_max=float(np.nanmax(r)) if np.isfinite(r).any() else float("nan"),
                    detail="manquant d'un seul côté" if not np.isfinite(d).any() else "",
                )
            )
    return resultat


def construire_donnees_finales(pays, dossier):
    """Lance ``build_ceq_data`` sur les fichiers ``TaxeIneq_*`` du dossier ; renvoie {entité: table}."""
    from openfisca_ceq_afrique_ouest import survey_scenario
    from openfisca_ceq_afrique_ouest.data import config_parser, year_by_country

    annee = year_by_country[pays]
    iso = CODE_ISO_PAR_PAYS[pays]
    dossier = Path(dossier).expanduser()
    chemins = {
        f"consommation_{annee}": dossier / f"TaxeIneq_prdt_{iso}.dta",
        f"revenus_harmonises_{annee}": dossier / f"TaxeIneq_inc_harm_{iso}.dta",
    }
    for chemin in chemins.values():
        if not chemin.exists():
            raise FileNotFoundError(chemin)
    if not config_parser.has_section(pays):
        config_parser.add_section(pays)
    anciens = {cle: config_parser.get(pays, cle, fallback=None) for cle in chemins}
    try:
        for cle, chemin in chemins.items():
            config_parser.set(pays, cle, str(chemin))
        donnees = survey_scenario.build_ceq_data(pays, annee, survey_year=annee)
    finally:
        for cle, valeur in anciens.items():
            if valeur is None:
                config_parser.remove_option(pays, cle)
            else:
                config_parser.set(pays, cle, valeur)
    return next(iter(donnees["input_data_frame_by_entity_by_period"].values()))


def comparer_pays(pays, dossier_reference, dossier_candidat):
    reference = construire_donnees_finales(pays, dossier_reference)
    candidat = construire_donnees_finales(pays, dossier_candidat)
    return [
        comparer_tables(reference[entite], candidat[entite], entite, cle=CLES_PAR_ENTITE.get(entite))
        for entite in reference
        if entite in candidat
    ]


def rapport(comparaisons):
    lignes = []
    for c in comparaisons:
        lignes.append(
            f"== {c.entite} : lignes {c.lignes[0]} / {c.lignes[1]}, colonnes {c.colonnes[0]} / {c.colonnes[1]}"
        )
        if c.colonnes_seulement_reference or c.colonnes_seulement_candidat:
            lignes.append(
                f"   colonnes seulement en référence {c.colonnes_seulement_reference}, "
                f"seulement en candidat {c.colonnes_seulement_candidat}"
            )
        if c.cles_seulement_reference or c.cles_seulement_candidat:
            lignes.append(
                f"   clés seulement en référence {c.cles_seulement_reference}, "
                f"seulement en candidat {c.cles_seulement_candidat}"
            )
        for e in c.ecarts:
            texte = f"   {e.colonne} : {e.nature}"
            if e.lignes:
                texte += f", {e.lignes} lignes"
            if e.nature == "montants" and np.isfinite(e.ecart_max):
                texte += f", écart max {e.ecart_max:.6g} (relatif {e.ecart_relatif_max:.3g})"
            if e.detail:
                texte += f", {e.detail}"
            lignes.append(texte)
        lignes.append(
            f"   colonnes strictement égales {c.colonnes_strictement_egales} / {c.colonnes_communes} "
            "(sur les clés communes)"
        )
    return "\n".join(lignes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pays", required=True, choices=sorted(CODE_ISO_PAR_PAYS))
    parser.add_argument("--reference", required=True, help="dossier des fichiers TaxeIneq de référence (Stata)")
    parser.add_argument("--candidat", required=True, help="dossier des fichiers TaxeIneq à comparer (Python)")
    arguments = parser.parse_args(argv)
    comparaisons = comparer_pays(arguments.pays, arguments.reference, arguments.candidat)
    print(rapport(comparaisons))
    return 0 if all(c.identique for c in comparaisons) else 1


if __name__ == "__main__":
    sys.exit(main())
