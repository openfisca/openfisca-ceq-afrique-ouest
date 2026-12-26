"""Socle générique du builder TaxIneq depuis l'EHCVM (questionnaire harmonisé UEMOA : Côte d'Ivoire, Sénégal, Mali).

Étape A4, lot 1 (plan ``docs/notes/plan-ehcvm-taxineq.md``). Ce module ne contient que ce qui ne dépend ni du pays
ni du millésime : désignation d'une enquête (:class:`EnqueteEhcvm`), accès à la collection openfisca-data-manager,
lecture par colonnes, annualisation, bornes par la consommation du ménage, attribution des marges agricoles,
comptage des retraits du fichier produits. Les fonctions sont copiées À L'IDENTIQUE du builder ivoirien
(``openfisca_cote_d_ivoire.data.ehcvm_2021``, garde de non-régression ``tests/data/test_ehcvm_garde.py`` de ce
dépôt-là) ; seul changement : la collection est un paramètre, et :func:`borner_par_conso` accepte un journal
explicite. Les paramètres propres au pays (barèmes des transferts, correspondance des produits, codes des
programmes s15, tables de pêche) restent dans les dépôts pays.

Non repris ici : la numérotation des modalités par rang d'apparition (``_code_categorie`` ivoirien) — l'ordre des
modalités diffère d'un pays à l'autre (``s15q02`` : ``['Non', 'Oui']`` en CIV, ``['Oui', 'Non']`` au SEN et au MLI),
les codes doivent venir de tables explicites par pays.
"""

import configparser
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from openfisca_ceq_afrique_ouest.config_directory import config_directory

LOG = logging.getLogger(__name__)

PAYS = {"civ": "cote_d_ivoire", "sen": "senegal", "mli": "mali"}
"""Suffixe des tables EHCVM (``ehcvm_individu_civ2021``) -> nom du pays dans la collection (``ehcvm_cote_d_ivoire``)."""
MILLESIMES = (2018, 2021)

UNITES_PAR_AN = {"semaine": 52, "mois": 12, "trimestre": 4, "an": 1}

# Fréquence des versements reçus (s13) -> nombre de versements par an. « Irrégulier » : convention à 1 versement par an.
FREQUENCE_PAR_AN = {"Mois": 12, "Trimestre": 4, "Semestre": 2, "Année": 1, "Irrégulier": 1}

# Les 39 colonnes des fichiers TaxeIneq_inc_harm_<PAYS> (ordre du builder ivoirien).
COLONNES_INC = [
    "hh_id", "pers_id", "pond_i",
    "cov_m_taille", "cov_m_region", "cov_m_urbain_rural", "cov_m_proprietaire",
    "cov_m_conso", "cov_m_conso_incl_equipement", "cov_i_conso",
    "cov_i_age", "cov_i_sexe", "cov_i_lien_cm", "cov_i_statut_matrimonial",
    "cov_i_chomage", "cov_i_inactif", "cov_i_no_mere", "cov_i_no_pere",
    "cov_i_classe_frequente", "cov_i_type_ecole", "cov_i_cadre", "cov_i_categorie_CGU",
    "cov_i_secteur_formel_informel", "cov_i_secteur_publique_prive", "cov_i_secteur_calage",
    "cov_i_secteur_activite",
    "rev_i_salaires_formels", "rev_i_salaires_informels",
    "rev_i_independants_taxe", "rev_i_independants_Ntaxe",
    "rev_i_agricoles", "rev_i_autres", "rev_i_pensions", "rev_i_locatifs",
    "rev_i_autres_revenus_capital", "rev_i_transferts_publics", "rev_i_autres_transferts",
    "rev_i_autoconsommation", "rev_i_loyers_imputes",
]

PLANCHER_DEFICIT_CONSO = -2.0
"""Déficit annuel d'une entreprise borné à −2 × dtot du ménage (règle du 22/12/2026)."""
PLAFOND_POSITIF_CONSO = 10.0
"""Flux annuel positif d'une ligne source (marge d'entreprise, versement reçu) borné à 10 × dtot du ménage (règle
écrite avant calcul le 22/12/2026 : au-delà, un seul flux impliquerait un taux d'épargne > 90 % ; vise les erreurs
de saisie ou d'unité, pas les hauts revenus ; à soumettre aux coauteurs avec le plancher des déficits)."""
JOURNAL_PLAFONDS = {}
"""Journal par défaut de :func:`borner_par_conso` : ``{famille: {"plafonnees", "planchees", "retire"}}``."""


class CollectionAbsente(FileNotFoundError):
    pass


@dataclass(frozen=True)
class EnqueteEhcvm:
    """Une enquête EHCVM : pays (suffixe ``civ``, ``sen``, ``mli``) et millésime (2018, 2021)."""

    pays: str
    millesime: int

    def __post_init__(self):
        if self.pays not in PAYS:
            raise ValueError(f"pays inconnu : {self.pays!r} (attendu : {sorted(PAYS)})")
        if self.millesime not in MILLESIMES:
            raise ValueError(f"millésime inconnu : {self.millesime!r} (attendu : {MILLESIMES})")

    @property
    def collection(self):
        """Nom de la collection openfisca-data-manager (``ehcvm_cote_d_ivoire``)."""
        return f"ehcvm_{PAYS[self.pays]}"

    @property
    def nom_enquete(self):
        """Nom de l'enquête dans la collection (``ehcvm_cote_d_ivoire_2021``)."""
        return f"{self.collection}_{self.millesime}"

    @property
    def variable_environnement(self):
        """Variable d'environnement de surcharge du dossier (``OPENFISCA_COTE_D_IVOIRE_EHCVM_2021``)."""
        return f"OPENFISCA_{PAYS[self.pays].upper()}_EHCVM_{self.millesime}"

    def nom_table(self, racine):
        """Nom de la table pour ce pays et ce millésime : ``nom_table("s15_me")`` -> ``s15_me_civ2021``."""
        return f"{racine}_{self.pays}{self.millesime}"


def repertoire_collection(enquete):
    """Dossier des parquets de l'enquête, ou ``None`` si introuvable.

    Cherche d'abord la variable d'environnement de l'enquête (surcharge explicite), puis la configuration standard
    ``~/.config/openfisca-survey-manager/config.ini`` (jamais de chemin absolu en dur).
    """
    env = os.environ.get(enquete.variable_environnement)
    if env:
        dossier = Path(env)
        return dossier if dossier.is_dir() else None
    config_path = config_directory() / "config.ini"
    if not config_path.is_file():
        return None
    config = configparser.ConfigParser()
    config.read(config_path)
    chemin_json = config.get("collections", enquete.collection, fallback=None)
    if not chemin_json or not Path(chemin_json).is_file():
        return None
    meta = json.loads(Path(chemin_json).read_text())
    description = meta.get("surveys", {}).get(enquete.nom_enquete)
    if not description or not description.get("parquet_file_path"):
        return None
    dossier = Path(description["parquet_file_path"])
    return dossier if dossier.is_dir() else None


def verifier(enquete):
    """Dossier des parquets, ou arrêt avec la marche à suivre si la collection est introuvable."""
    dossier = repertoire_collection(enquete)
    if dossier is None:
        raise CollectionAbsente(
            f"Enquête {enquete.nom_enquete} introuvable : définissez {enquete.variable_environnement} (dossier des "
            f"parquets) ou configurez ~/.config/openfisca-survey-manager/config.ini ([collections] "
            f"{enquete.collection} = ...)."
        )
    return dossier


def table(dossier, nom, colonnes=None):
    """Lit une table parquet de la collection par colonnes (sobre en mémoire)."""
    return pd.read_parquet(Path(dossier) / f"{nom}.parquet", columns=colonnes)


def annualiser(montant, unite):
    """Montant × nombre de périodes par an (:data:`UNITES_PAR_AN`) ; unité inconnue ou montant manquant -> 0."""
    facteur = unite.astype("string").map(UNITES_PAR_AN)
    return (montant.astype("float64") * facteur).fillna(0.0)


def borner_par_conso(montant, dtot, famille, plancher=True, journal=None):
    """Borne chaque ligne source à ``[−2 × dtot, 10 × dtot]`` (plancher optionnel) et compte les lignes touchées
    dans ``journal`` (par défaut :data:`JOURNAL_PLAFONDS`) : rien n'est modifié en silence."""
    journal = JOURNAL_PLAFONDS if journal is None else journal
    montant = np.asarray(montant, dtype="float64")
    dtot = np.asarray(dtot, dtype="float64")  # NaN (ménage hors périmètre, ligne écartée ensuite) : pas de borne
    haut = np.where(np.isnan(dtot), np.inf, PLAFOND_POSITIF_CONSO * dtot)
    bas = np.where(np.isnan(dtot) | (not plancher), -np.inf, PLANCHER_DEFICIT_CONSO * dtot)
    borne = np.minimum(np.maximum(montant, bas), haut)
    journal[famille] = {
        "plafonnees": int((montant > haut).sum()), "planchees": int((montant < bas).sum()),
        "retire": float((montant - borne).sum()),
    }
    LOG.info("%s : %s", famille, journal[famille])
    return borne


RESIDUS_MARGE = ("perdu", "tete")


def marge_attribuee(ids, ventes_items, charges_menage, demo, borne=None, rattacher=None, residu="perdu",
                    journal=None):
    """Règle commune cultures/élevage/pêche : ``marge_menage`` = somme des ventes monétaires (``ventes_items``,
    liste de ``(vente, numind_proprietaire)`` alignés sur leur table source) moins ``charges_menage`` (série
    indexée par ``ids``, agrégée au niveau ménage faute d'identification individuelle des charges dans tous les
    modules EHCVM). Attribution au prorata de la part de chaque individu dans les ventes du ménage ; à parts
    égales entre les membres (``/hhsize``) pour les ménages à charges positives mais sans vente identifiée.
    ``borne`` (optionnel) : fonction ``menages -> marge bornée`` appliquée à la marge du ménage avant attribution.
    ``rattacher`` (optionnel) : fonction ``(lignes, colonnes) -> lignes`` appliquée aux lignes de vente à
    propriétaire renseigné (``ids + numind + vente``) ; sert à rattacher au chef de ménage les propriétaires absents
    du registre des membres, dont la part serait sinon perdue (choix du pays, journalisé par l'appelant).
    ``residu`` : sort de la marge du ménage qu'aucun membre ne reçoit (ventes totales du ménage ≤ 0 alors que
    des ventes existent, ou ventes dont le propriétaire est inconnu ou absent du registre) : ``"perdu"`` (règle CIV
    d'origine, défaut) ou ``"tete"`` (réparti à parts égales entre les membres, comme les ménages sans vente ;
    25/12/2026, question Q6 aux coauteurs). ``journal`` (dict optionnel) reçoit ``menages`` (nombre de ménages à
    résidu non nul), ``residu`` (somme non pondérée) et ``residu_par_menage`` (série indexée par ``ids``).
    Rend ``(montants alignés sur demo, n_menages_avec_vente, n_menages_sans_vente)``.
    """
    if residu not in RESIDUS_MARGE:
        raise ValueError(f"residu doit valoir {RESIDUS_MARGE}, pas {residu!r}")
    # Total des ventes du ménage : TOUTES les lignes de vente (numérateur de l'attribution exclu si le
    # propriétaire manque, mais le dénominateur/la marge du ménage portent sur la vente entière).
    frames_total = []
    frames_attribuable = []
    for vente, numind in ventes_items:
        t = vente.to_frame("vente").reset_index()
        t.columns = ids + ["vente"]
        frames_total.append(t.groupby(ids)["vente"].sum())
        t2 = t.copy()
        t2["numind"] = numind
        t2 = t2[t2["vente"] != 0].dropna(subset=["numind"]).copy()
        t2["numind"] = t2["numind"].astype("int64")
        if rattacher is not None:
            t2 = rattacher(t2, ["vente"])
        frames_attribuable.append(t2.groupby(ids + ["numind"])["vente"].sum().reset_index())
    ventes_menage_total = pd.concat(frames_total, axis=1).sum(axis=1).rename("ventes_menage").reset_index() \
        if frames_total else pd.DataFrame(columns=ids + ["ventes_menage"])
    ventes_i = pd.concat(frames_attribuable).groupby(ids + ["numind"])["vente"].sum().reset_index() \
        if frames_attribuable else pd.DataFrame(columns=ids + ["numind", "vente"])

    menages = charges_menage.rename("charges_menage").reset_index().merge(
        ventes_menage_total, on=ids, how="outer"
    ).fillna(0.0)
    menages["marge_menage"] = menages["ventes_menage"] - menages["charges_menage"]
    if borne is not None:  # bornage optionnel de la marge du ménage (choix du pays, journalisé par l'appelant)
        menages["marge_menage"] = borne(menages)

    jointe = ventes_i.merge(menages[ids + ["marge_menage", "ventes_menage"]], on=ids, how="left")
    jointe["part"] = np.where(jointe["ventes_menage"] > 0, jointe["vente"] / jointe["ventes_menage"], 0.0)
    jointe["marge_individu"] = jointe["part"] * jointe["marge_menage"]
    par_individu = jointe.groupby(ids + ["numind"])["marge_individu"].sum().reset_index()

    cles = demo[ids + ["numind"]].drop_duplicates()
    jointure = cles.merge(par_individu, on=ids + ["numind"], how="left")
    # ``demo`` porte une ligne par INDIVIDU : la taille du ménage se compte sans dédoublonner.
    hhsize = demo.groupby(ids).size().rename("taille").reset_index()

    sans_vente = menages[(menages["ventes_menage"] == 0) & (menages["charges_menage"] > 0)]
    sans_vente = sans_vente.merge(hhsize, on=ids, how="left")
    sans_vente["marge_par_tete"] = sans_vente["marge_menage"] / sans_vente["taille"]
    jointure = jointure.merge(sans_vente[ids + ["marge_par_tete"]], on=ids, how="left")
    montants = jointure["marge_individu"].fillna(jointure["marge_par_tete"]).fillna(0.0)
    # Résidu : marge du ménage non reçue par ses membres présents dans ``demo`` (hors ménages sans vente, déjà
    # répartis par tête ; hors ménages absents de ``demo``).
    recue = jointure.assign(m=montants).groupby(ids)["m"].sum()
    perim = menages.merge(hhsize, on=ids, how="inner").set_index(ids)
    perim = perim[~perim.index.isin(pd.MultiIndex.from_frame(sans_vente[ids]))] if len(sans_vente) else perim
    reste = (perim["marge_menage"] - recue.reindex(perim.index).fillna(0.0))
    reste = reste[reste.abs() > 1e-6]
    if journal is not None:
        journal.update(menages=len(reste), residu=float(reste.sum()), residu_par_menage=reste)
    if residu == "tete" and len(reste):
        par_tete = (reste / perim.loc[reste.index, "taille"]).rename("_r").reset_index()
        montants = montants + jointure[ids].merge(par_tete, on=ids, how="left")["_r"].fillna(0.0).to_numpy()
    return montants.to_numpy(), int((menages["ventes_menage"] > 0).sum()), len(sans_vente)


def compter(df, motif, montant, source, poids="hhweight"):
    """Comptage des lignes retirées ou non rattachées du fichier produits, par ``(codpr, modep)`` : lignes, montant,
    montant pondéré ; ``None`` si ``df`` est vide."""
    if df.empty:
        return None
    t = df.assign(_m=df[montant].astype("float64").fillna(0.0))
    t["_mp"] = t["_m"] * t[poids].astype("float64")
    cles = ["codpr"] + (["modep"] if "modep" in t.columns else [])
    g = t.groupby(cles, dropna=False, observed=True).agg(lignes=("_m", "size"), montant=("_m", "sum"),
                                                         montant_pondere=("_mp", "sum")).reset_index()
    if "modep" not in g.columns:
        g["modep"] = pd.Series(pd.NA, index=g.index, dtype="string")
    return g.astype({"codpr": "string", "modep": "string"}).assign(source=source, motif=motif)
