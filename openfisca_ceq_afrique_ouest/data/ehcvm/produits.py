"""Fichier produits ``TaxeIneq_prdt_<PAYS>`` depuis l'EHCVM, générique par pays et par millésime (étape A4, lot 3).

Porté des builders ivoiriens ``openfisca_cote_d_ivoire.data.ehcvm_2021``/``ehcvm_2018`` (correspondance, produits,
retraits, ``construire_produits``) : mêmes calculs, même ordre d'opérations (garde de non-régression CIV 2018 et
2021 reproduite à l'identique par ``tests/test_ehcvm_produits.py``). Ce qui dépend du pays et du millésime est
dans une :class:`ConfigProduits` : enquête, fichier de correspondance ``(source, codpr, modep) -> prod_id`` ENV
2015 (fourni par le pays, copié dans ``parametres/``), et la valeur de ``s12q02`` indiquant la possession (``"oui"``
en 2021, ``"Oui"`` en 2018, casse vérifiée sur la collection).

``DURABLES`` (bornes ``prod_id`` 75-119, biens durables ``exp_equip_K1..K45`` de l'ENV 2015, do-file 1d l. 716) est
commun aux deux millésimes : nomenclature ENV fixe, indépendante du pays source.

Le périmètre des ménages (``_perimetre``) est l'intersection ``ehcvm_individu`` ∩ ``ehcvm_welfare`` (``hhid``,
jointure ``inner``), identique à celui utilisé par le tableau individuel (:mod:`.revenus_2021`/:mod:`.revenus_2018`,
fonction ``demographie``) : nécessaire pour reproduire EXACTEMENT le même ensemble de ménages des deux côtés (CIV
2021 : ``ehcvm_menage``/``ehcvm_welfare`` diffèrent de 898 lignes, non expliqué ; CIV 2018 : aucun écart).
``compter`` (comptage des retraits) est réutilisé tel quel de :mod:`.socle`.
"""

import logging
from dataclasses import dataclass
from importlib.resources import files

import pandas as pd

from .socle import EnqueteEhcvm, compter, table, verifier

LOG = logging.getLogger(__name__)

DOSSIER_PARAMETRES = files("openfisca_ceq_afrique_ouest.data.ehcvm") / "parametres"

DURABLES = (75, 119)
"""``prod_id`` ENV 2015 des biens durables (``exp_equip_K1..K45``, do-file 1d l. 716) ; CIV seulement (plage
continue propre à cette nomenclature). Valeur par défaut de :attr:`ConfigProduits.durables`."""
SOURCES_ACHATS_DURABLES = ("s12", "conso")
MODEP_DON = "Don"
"""Modalité ``modep`` d'``ehcvm_conso`` des dons reçus (SEN, MLI 2021 ; vérifiée dans les correspondances)."""


def _est_durable(prod_id, durables):
    """``prod_id`` est-il un bien durable selon ``durables`` : un couple ``(min, max)`` (plage continue, CIV/ENV
    2015) ou un ensemble explicite de ``prod_id`` (SEN/oracle TaxeIneq, nomenclature non contiguë : ``108``,
    ``125``, ``1001``-``1056``)."""
    if isinstance(durables, tuple) and len(durables) == 2 and all(isinstance(x, int) for x in durables):
        return prod_id.between(*durables)
    return prod_id.isin(set(durables))


@dataclass(frozen=True)
class ConfigProduits:
    """Ce qui distingue un pays/millésime pour le fichier produits."""

    enquete: EnqueteEhcvm
    fichier_correspondance: str
    s12_possede: str = "oui"
    """Valeur de ``s12q02`` indiquant la possession (CIV 2021 : ``"oui"`` ; CIV 2018 : ``"Oui"``, casse
    différente, vérifiée sur la collection)."""
    durables: tuple = DURABLES
    """``prod_id`` des biens durables dans la nomenclature cible de ce pays : un couple ``(min, max)`` (plage
    continue, CIV/ENV 2015) ou un ensemble/tuple explicite de valeurs (SEN/oracle TaxeIneq, non contigu)."""
    dons_exclus: bool = False
    """Dons reçus (``modep`` = :data:`MODEP_DON`) exclus du fichier produits (``prod_id`` vide dans la
    correspondance) : le retrait est journalisé sous le motif ``don_exclu`` et non plus ``sans_equivalent``
    (25/12/2026). SEN et MLI ; la CIV verse les dons aux postes « don » de l'ENV 2015."""
    fichier_rattachement: str | None = None
    """Fichier ``(source, codpr, modep) -> prod_id`` de ``parametres/`` qui complète la correspondance : il donne un
    poste aux lignes qu'elle laisse sans ``prod_id`` (#105, Mali 2021 : aliments hors des 20 postes et restauration,
    ``rattachement_ehcvm2021_mli.csv``, écrit par ``docs/notes/i105_rattachement.py``). ``None`` : inactif (défaut,
    défaut). Mali 2021 : actif (Q498 a). Une ligne du fichier qui n'est pas vide dans la correspondance arrête le
    calcul."""

    def t(self, racine):
        return self.enquete.nom_table(racine)


CIV_2021_PRODUITS = ConfigProduits(enquete=EnqueteEhcvm("civ", 2021),
                                   fichier_correspondance="correspondance_ehcvm2021_env2015.csv", s12_possede="oui")
CIV_2018_PRODUITS = ConfigProduits(enquete=EnqueteEhcvm("civ", 2018),
                                   fichier_correspondance="correspondance_ehcvm2018_env2015.csv", s12_possede="Oui")

SEN_DURABLES = (108, 125, *range(1001, 1057))
"""``prod_id`` durables de l'oracle ``TaxeIneq_prdt_SEN`` (ESPS 2011) : 108 ``Petit equip. de maison``, 125
``Biens durables`` (postes catch-all) et 1001-1056 (actifs détaillés) -- nomenclature NON contiguë, distincte de
ENV 2015/CIV (voir ``docstring`` de :func:`_est_durable`). Vérifié ligne à ligne sur la colonne ``durable`` du
fichier oracle (``~/Dropbox/Projet_Micro_Sim/resultats/TaxeIneq_prdt_SEN.dta``, lecture seule) : 1057 n'est PAS
durable (``transferts versés par le ménage``) ; 1054 (``Autres a preciser``) non plus."""
SEN_2021_PRODUITS = ConfigProduits(enquete=EnqueteEhcvm("sen", 2021),
                                   fichier_correspondance="correspondance_ehcvm2021_sen.csv", s12_possede="Oui",
                                   durables=SEN_DURABLES, dons_exclus=True)
"""Correspondance (lot 7, plan ``docs/notes/plan-ehcvm-taxineq.md``) vers la nomenclature de l'oracle
``TaxeIneq_prdt_SEN`` (ESPS 2011 : 168 ``prod_id``, pas ENV 2015/CIV). ``s12_possede`` vérifié sur la collection
(``s12q02`` SEN 2021 : valeurs 'Oui'/'Non', casse comme CIV 2018). Dons reçus (modep ``Don``) EXCLUS depuis le
24/12/2026 (décision de l'utilisateur, même mécanisme que le Mali : ``prod_id`` vide dans la correspondance,
retrait compté sous ``don_exclu`` depuis le 25/12/2026, ``sans_equivalent`` avant) : 16 292 lignes, 449,1 Md FCFA pondérés."""


SEN_2018_PRODUITS = ConfigProduits(enquete=EnqueteEhcvm("sen", 2018),
                                   fichier_correspondance="correspondance_ehcvm2018_sen.csv", s12_possede="Oui",
                                   durables=SEN_DURABLES, dons_exclus=True)
"""Même nomenclature cible que SEN 2021 (``TaxeIneq_prdt_SEN``, ESPS 2011) et mêmes règles (dons exclus, durables
``SEN_DURABLES``). Correspondance 2018 (599 couples) reprise de tbs-explorer
(``docs/notes/reproduction/senegal/correspondance-ehcvm2018-sen.csv``, 3ff7973 : libellés 2018 → 2021 → ``prod_id``,
23 lignes relues à la main ; les codes ``codpr`` ne sont pas stables entre vagues), colonne ``label_env`` ajoutée
depuis la correspondance et la nomenclature SEN 2021. ``s12q02`` 2018 : 'Oui'/'Non' (vérifié)."""


MLI_DURABLES = (*range(51, 71), *range(72, 78), 79, 80, 81)
"""``prod_id`` durables de l'oracle ``TaxeIneq_prdt_MLI`` (ELIM/EMOP 2011, do-file ``2a-gen-cons-data.do`` : 51-82
dépenses annuelles d'équipement) : colonne ``durable`` = 1 pour 51-70, 72-77, 79-81 ; 71 (« Voyages
internationaux »), 78 (« Instruments optiques ») et 82 (« Loisir et la culture ») valent 0 dans l'oracle (lecture
seule de ``~/Dropbox/Projet_Micro_Sim/resultats/TaxeIneq_prdt_MLI.dta``, 24/12/2026)."""
MLI_2021_PRODUITS = ConfigProduits(enquete=EnqueteEhcvm("mli", 2021),
                                   fichier_correspondance="correspondance_ehcvm2021_mli.csv", s12_possede="Oui",
                                   durables=MLI_DURABLES, dons_exclus=True,
                                   fichier_rattachement="rattachement_ehcvm2021_mli.csv")
"""Correspondance (lot 8b) vers la nomenclature de l'oracle ``TaxeIneq_prdt_MLI`` (103 ``prod_id`` : 2-50 services
et biens non alimentaires, 51-82 équipement, 83 loyer imputé, 101-120 les 20 SEULS produits alimentaires de
l'oracle, 200 autoconsommation). Choix propres au Mali, tirés du do-file de l'oracle : autoconsommation -> 200,
loyer imputé -> 83, dons reçus EXCLUS (l'oracle les met à part), aliments hors des 20 postes sans équivalent.
``s12_possede`` vérifié sur la collection (``s12q02`` : 'Oui'/'Non').

#105 : ces aliments (708,9 Md pondérés) et la restauration (379,8 Md) manquent à l'assiette de la TVA. L'option
``fichier_rattachement="rattachement_ehcvm2021_mli.csv"`` les verse aux postes de l'oracle de même classe COICOP
(restauration : poste 36) ; active depuis Q498 a et Q499 a (02/01/2027, fruits et légumes frais exonérés ; mesure :
``docs/notes/i105_mesure.py``)."""


def correspondance(config):
    """Table ``(source, codpr, modep) -> prod_id`` ENV 2015 fournie par le pays (copie du fichier CIV, méthode et
    justification par ligne dans ``justification`` ; voir ``openfisca_cote_d_ivoire.data.ehcvm_2021.correspondance``
    et ``ehcvm_2018.correspondance_2018`` pour la méthode de construction, non reproduite ici)."""
    c = pd.read_csv(DOSSIER_PARAMETRES / config.fichier_correspondance,
                    dtype={"codpr": "string", "modep": "string"}, keep_default_na=False, na_values={"prod_id": [""]})
    c["modep"] = c["modep"].replace("", pd.NA)
    if config.fichier_rattachement is None:
        return c
    r = pd.read_csv(DOSSIER_PARAMETRES / config.fichier_rattachement,
                    dtype={"codpr": "string", "modep": "string"}, keep_default_na=False)
    r["modep"] = r["modep"].replace("", pd.NA)
    cle = ["source", "codpr", "modep"]
    m = c.reset_index().merge(r[[*cle, "prod_id", "methode", "justification"]], on=cle, how="inner",
                              suffixes=("", "_rattache"), validate="1:1")
    if len(m) != len(r):
        raise ValueError(f"{config.fichier_rattachement} : {len(r) - len(m)} lignes absentes de la correspondance")
    if m["prod_id"].notna().any():
        raise ValueError(f"{config.fichier_rattachement} : lignes déjà pourvues d'un prod_id dans la correspondance : "
                         f"{m.loc[m['prod_id'].notna(), 'codpr'].tolist()}")
    c.loc[m["index"], "prod_id"] = m["prod_id_rattache"].astype(float).to_numpy()
    c.loc[m["index"], "methode"] = m["methode_rattache"].to_numpy()
    c.loc[m["index"], "justification"] = m["justification_rattache"].to_numpy()
    return c


def _perimetre(config, dossier):
    """Ménages ``(hhid, hh_id)`` du périmètre : ``ehcvm_individu`` ∩ ``ehcvm_welfare`` (jointure ``inner``), le
    MÊME périmètre que ``demographie`` du tableau individuel (voir docstring du module)."""
    ind = table(dossier, config.t("ehcvm_individu"), ["hhid"])
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid"])
    base = ind.merge(wel, on="hhid", how="inner", validate="m:1")
    menages = base.drop_duplicates("hhid")[["hhid"]].copy()
    menages["hh_id"] = menages["hhid"].astype("int64").astype(str)
    return menages


def _produits_et_retraits(config, dossier, menages, achats_durables):
    if achats_durables not in SOURCES_ACHATS_DURABLES:
        raise ValueError(f"achats_durables doit valoir {SOURCES_ACHATS_DURABLES}, pas {achats_durables!r}")
    corr = correspondance(config)
    retraits = []

    conso = table(dossier, config.t("ehcvm_conso"), ["hhid", "codpr", "modep", "depan", "hhweight"])
    conso = conso.assign(codpr=conso["codpr"].astype("string"), modep=conso["modep"].astype("string"))
    dedans = conso["hhid"].isin(menages["hhid"])
    retraits.append(compter(conso[~dedans], "hors_perimetre", "depan", "ehcvm_conso"))
    conso = conso[dedans].merge(corr.loc[corr["source"] == "ehcvm_conso", ["codpr", "modep", "prod_id"]],
                                on=["codpr", "modep"], how="left", validate="m:1", indicator=True)
    if (conso["_merge"] != "both").any():
        raise ValueError("couples (codpr, modep) absents de la correspondance : "
                         f"{conso.loc[conso['_merge'] != 'both', ['codpr', 'modep']].drop_duplicates().head()}")
    sans = conso["prod_id"].isna()
    don = sans & (conso["modep"] == MODEP_DON).fillna(False) & config.dons_exclus
    retraits.append(compter(conso[don], "don_exclu", "depan", "ehcvm_conso"))
    retraits.append(compter(conso[sans & ~don], "sans_equivalent", "depan", "ehcvm_conso"))
    conso = conso[~sans]
    durable = _est_durable(conso["prod_id"], config.durables)
    if achats_durables == "s12":
        retraits.append(compter(conso[durable], "durables_autre_source", "depan", "ehcvm_conso"))
        conso = conso[~durable]
    lignes = [conso[["hhid", "prod_id", "depan", "hhweight"]].rename(columns={"depan": "depense"})]

    s12 = table(dossier, config.t("s12_me"), ["grappe", "menage", "vague", "s12q01", "s12q02", "s12q07", "s12q08"])
    s12 = s12.assign(codpr=s12["s12q01"].astype("string"))
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid", "grappe", "menage", "vague", "hhweight"])
    s12 = s12.merge(wel, on=["grappe", "menage", "vague"], how="left", validate="m:1")
    hors = s12["hhid"].isna() | ~s12["hhid"].isin(menages["hhid"])
    retraits.append(compter(s12[hors].assign(hhweight=s12.loc[hors, "hhweight"].fillna(0.0)), "hors_perimetre",
                            "s12q08", "s12"))
    s12 = s12[~hors]
    possede = s12["s12q02"].astype("string") == config.s12_possede
    retraits.append(compter(s12[~possede], "s12_non_possede", "s12q08", "s12"))
    s12 = s12[possede]
    for motif, masque in [("s12_age_manquant", s12["s12q07"].isna()),
                          ("s12_possede_un_an_ou_plus", s12["s12q07"] >= 1),
                          ("s12_valeur_manquante", (s12["s12q07"] == 0) & s12["s12q08"].isna())]:
        retraits.append(compter(s12[masque], motif, "s12q08", "s12"))
    s12 = s12[(s12["s12q07"] == 0) & s12["s12q08"].notna()]
    s12 = s12.merge(corr.loc[corr["source"] == "s12", ["codpr", "prod_id"]], on="codpr", how="left", validate="m:1")
    sans = s12["prod_id"].isna()
    retraits.append(compter(s12[sans], "sans_equivalent", "s12q08", "s12"))
    s12 = s12[~sans]
    if achats_durables == "s12":
        lignes.append(s12[["hhid", "prod_id", "s12q08", "hhweight"]].rename(columns={"s12q08": "depense"}))
    else:
        retraits.append(compter(s12, "durables_autre_source", "s12q08", "s12"))

    p = pd.concat(lignes, ignore_index=True)
    p = p.groupby(["hhid", "prod_id"], as_index=False).agg(depense=("depense", "sum"), hhweight=("hhweight", "first"))
    nulle = p["depense"] == 0
    if nulle.any():
        retraits.append(pd.DataFrame({"source": ["agrege"], "codpr": pd.array([pd.NA], dtype="string"),
                                      "modep": pd.array([pd.NA], dtype="string"),
                                      "motif": ["depense_nulle"], "lignes": [int(nulle.sum())], "montant": [0.0],
                                      "montant_pondere": [0.0]}))
    p = p[~nulle].merge(menages, on="hhid", how="inner", validate="m:1")
    p["prod_id"] = p["prod_id"].astype("int64")
    p["bien_durable"] = _est_durable(p["prod_id"], config.durables).astype(float)
    prdt = p.sort_values(["hh_id", "prod_id"])[["hh_id", "prod_id", "depense", "bien_durable"]].reset_index(drop=True)
    colonnes = ["source", "codpr", "modep", "motif", "lignes", "montant", "montant_pondere"]
    retraits = pd.concat([r[colonnes] for r in retraits if r is not None], ignore_index=True)
    return prdt, retraits


def produits(config, dossier, menages, achats_durables="s12"):
    """``TaxeIneq_prdt_<PAYS>`` : une ligne par ménage × ``prod_id`` ENV 2015 (``hh_id``, ``prod_id``, ``depense``,
    ``bien_durable``). Voir ``openfisca_cote_d_ivoire.data.ehcvm_2021.produits`` pour la justification détaillée
    (``achats_durables`` : ``"s12"`` par défaut, ``"conso"`` en variante)."""
    prdt, retraits = _produits_et_retraits(config, dossier, menages, achats_durables)
    LOG.info("TaxeIneq_prdt (%s %s, achats_durables=%s) : %d lignes gardées ; retraits : %s",
             config.enquete.pays, config.enquete.millesime, achats_durables, len(prdt),
             ", ".join(f"{r.motif} {r.lignes} lignes / {r.montant:,.0f} FCFA"
                       for r in retraits.groupby("motif", as_index=False)[["lignes", "montant"]].sum().itertuples()))
    return prdt


def retraits_produits(config, dossier, menages, achats_durables="s12"):
    """Lignes sources écartées du fichier produits, par motif et par produit source (voir
    ``openfisca_cote_d_ivoire.data.ehcvm_2021.retraits_produits`` pour les motifs)."""
    return _produits_et_retraits(config, dossier, menages, achats_durables)[1]


def construire_produits(config, achats_durables="s12"):
    """Fichier produits seul depuis la collection."""
    dossier = verifier(config.enquete)
    return produits(config, dossier, _perimetre(config, dossier), achats_durables)


__all__ = [
    "CIV_2018_PRODUITS",
    "CIV_2021_PRODUITS",
    "DURABLES",
    "MLI_2021_PRODUITS",
    "MLI_DURABLES",
    "SEN_2018_PRODUITS",
    "SEN_2021_PRODUITS",
    "SEN_DURABLES",
    "SOURCES_ACHATS_DURABLES",
    "ConfigProduits",
    "construire_produits",
    "correspondance",
    "produits",
    "retraits_produits",
]
