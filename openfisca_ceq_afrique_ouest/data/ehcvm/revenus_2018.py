"""Tableau individuel ``TaxeIneq_inc_harm_<PAYS>`` depuis l'EHCVM 2018, générique par pays (étape A4, lot 3).

Porté du builder ivoirien ``openfisca_cote_d_ivoire.data.ehcvm_2018`` (worktree ``wt-civ-ehcvm-2018``, commit
e0a63ef, PR #104) : mêmes calculs, même ordre d'opérations (garde de non-régression CIV 2018 du lot 0 reproduite à
l'identique par ``tests/test_ehcvm_produits_2018.py``). Réutilise au maximum le code 2021 générique
(:mod:`.revenus_2021`) : ``demographie``, ``consommation``, ``logement``, ``autoconsommation``, ``independants``,
``transferts_prives_recus``, ``elevage``, ``s15_beneficiaires``/``imputer_transferts_publics`` sont LA MÊME
fonction, paramétrée par les champs ajoutés à :class:`~.revenus_2021.ConfigPays` (noms de table et de colonne
différents en 2018 : module salaires unique ``s04_me``, colonne membre ``s01q00a`` au lieu de ``membres__id``,
``s10_2_me`` au lieu de ``s10b_me``, ``s13a_2_me`` au lieu de ``s13_2_me``, questions s15 renumérotées).

Ce qui N'EST PAS réutilisable tel quel (structure du questionnaire 2018 réellement différente, pas un simple
renommage) :

- **cultures** (:func:`cultures`) : un seul module ``s16c_me`` porte à la fois la vente (``s16cq17``, déjà
  monétaire) et le propriétaire (``s16cq18``), contre deux modules et deux colonnes sommées en 2021 (``s16dq06`` +
  ``s16dq10``) ; charges identiques (``s16b_me``/``s16bq09c``) ;
- **pêche** (:func:`peche`) : structure saison haute/basse (``s18_1``-``s18_4``, pas de ``s18_5``), propriétaire
  PROXY (premier pêcheur cité, pas de question dédiée par vente) ;
- le **plafond [−2, 10] × dtot** (:func:`~.socle.borner_par_conso`) est appliqué ICI au montant déjà ATTRIBUÉ par
  individu pour cultures/élevage/pêche (règle du 22/12/2026) — contrairement à 2021, où ``cultures``/``elevage``/
  ``peche`` génériques ne bornent rien (décision du 22/12/2026 : « ni... agricoles » pour 2021, aucun cas signalé).
  L'élevage réutilise la fonction générique 2021 TELLE QUELLE, seul le bornage est ajouté ici.
"""

import logging
from dataclasses import replace

import numpy as np
import pandas as pd

from .revenus_2021 import (
    CIV_2021,
    COLONNE_ACTIVITE_COMMERCIALE,
    COLONNE_CHIFFRE_AFFAIRES,
    COLONNES_SANTE,
    SEN_2021,
    TablePeche,
    _borne_agricole,
    _journaliser_correction,
    _main_oeuvre_cultures,
    _marge,
    _mois_de_saison,
    activite_commerciale_independants,
    autoconsommation,
    baremes_transferts_publics,
    chiffre_affaires_independants,
    consommation,
    demographie,
    emploi_secondaire,
    imputer_transferts_publics,
    independants,
    logement,
    numero_membre,
    recours_soins_individus,
    s15_beneficiaires,
    transferts_prives_recus,
)
from .revenus_2021 import construire as _construire_2021
from .revenus_2021 import elevage as _elevage_2021
from .socle import (
    COLONNES_INC,
    EnqueteEhcvm,
    borner_par_conso,
    marge_attribuee,
    table,
    verifier,
)

LOG = logging.getLogger(__name__)


# --- Configuration Côte d'Ivoire 2018 (modalités lues dans la collection le 22/12/2026) --------------------------

CIV_2018 = replace(
    CIV_2021,
    enquete=EnqueteEhcvm("civ", 2018),
    codes={
        "region": CIV_2021.codes["region"],  # identique (vérifié sur la collection 2018)
        "milieu": ("Urbain", "Rural"),
        "sexe": ("Masculin", "Féminin"),
        "lien": ("Chef de ménage", "Conjoint ( e )", "Fils, Fille", "Père, Mère", "Petit fils, petite fille",
                 "Grand-parents", "Frère, sœur", "Autres Parents du CM/Conjoint",
                 "Personne non apparentée au CM/Conjoint", "Domestique ou parent du domestique"),
        # Pas de modalité « Neveu/Nièce » en 2018 (10 catégories contre 11 en 2021, vérifié sur la collection).
        "mstat": ("Célibataire", "Marié(e) monogame", "Marié(e) polygame", "Union libre", "Veuf(ve)", "Divorcé(e)",
                  "Séparé(e)"),  # « Séparé(e) », pas « Séparé » comme en 2021 (vérifié)
        "csp": ("Cadre supérieur", "Cadre moyen/agent de maîtrise", "Ouvrier ou employé qualifié",
                "Ouvrier ou employé non qualifié", "Manœuvre, aide ménagère", "Stagiaire ou Apprenti rénuméré",
                "Stagiaire ou Apprenti non rénuméré", "Aide familial", "Travailleur pour compte propre", "Patron"),
        # Nomenclature CSP 2018 différente de 2021 (3 dernières catégories renommées/réduites, vérifié).
        "s02q16": ("1ére année", "2ème année", "3ème année", "4ème année", "5ème année", "6ème année", "7ème année",
                   "8ème année", "10ème année"),
        # 2018 saute directement de la 8ème à la « 10ème année » (pas de 9ème, vérifié sur la collection).
    },
    activ7j_inactif=("Inactif", "TF ne cherchant pas"),
    # Libellé 2018 « TF ne cherchant pas » (2021 : « TF cherchant pas »), vérifié sur la collection ; corrigé le
    # 23/12/2026 en même temps que openfisca-cote-d-ivoire #104 (ab8f4c5) : 5 383 individus passent de 0 à 1.
    activ7j_hors_champ="Moins de 5 ans",  # inchangé (défaut), rappelé pour la lisibilité du diff avec activ7j_inactif
    colonne_membre="s01q00a",
    racine_s04="s04_me",
    racine_s10="s10_2_me",
    racine_s13="s13a_2_me",
    col_s13_beneficiaire="s13aq06", col_s13_montant="s13aq17a", col_s13_frequence="s13aq17b",
    coicop_autoconso=None,  # colonne coicop absente de ehcvm_conso_civ2018 (toutes les lignes Autoconso alimentaires)
    # 02/01/2027 (#96, Q484 a) : les cinq composantes (libellés identiques au SEN 2021) ; les trois autres viennent
    # de CIV_2021. Emploi secondaire : section 4C dans le module unique s04_me en 2018.
    independants_salaires_verses=True,
    cultures_main_oeuvre=True,
    racine_s04c="s04_me",
    s15_beneficie="s15q02",
    s15_col_individu="s15q03", s15_col_benef_prefix="s15q04", s15_col_receptions="s15q05",
    s15_col_duree_valeur="s15q06a", s15_col_duree_unite="s15q06b",
    s15_unite_jour="Jours",  # « Jours », pas « Jour » comme en 2021
    s15_libelles={1: "Don de céréales", 2: "Don de farines", 3: "Don de nourriture pour les élèves",
                  4: "Nourriture contre travail", 5: "Supplément alimentaire",
                  6: "Travaux publics à haute intensité", 7: "Transferts en cash",
                  8: "Programme de prise en charge des femmes", 9: "Soins gratuits pour les enfants",
                  11: "Don de moustiquaire"},
    # 10 programmes en 2018 (pas de code COVID) ; clés = code 2021 de même libellé (voir ehcvm_2018.LIBELLES_S15_2018
    # du dépôt CIV : code 9 "Soins gratuits..." en 2018 vs "Soins pour les enfants" en 2021, code 10 2018 = code 11
    # 2021 pour la moustiquaire).
    fichier_baremes="baremes_transferts_publics_civ_2018.csv",
    # Recours aux soins publics (Q429 a) : modalités de s03q07 et s03q23 lues dans la collection 2018 le 31/12/2026
    # (libellés différents de 2021 : espaces, casse).
    etablissements_sante_publics=(
        "chu", "CHR (y compris hôpital de police, militaire)", "Hôpital général", "Centre de santé urbain",
        "Centre de santé rural / dispensaire rural", "Autre public"),
)


# --- Configuration Sénégal 2018 (modalités lues dans la collection ehcvm_senegal_2018 le 29/12/2026, OUT-18) -----
#
# Le Sénégal 2018 suit les RÈGLES DU SÉNÉGAL 2021 (SEN_2021 : bornage agricole au ménage, lait transformé, achats
# d'animaux hors charges, propriétaires hors registre au chef, dons en nature dans rev_i_autres, pension alimentaire
# en transfert privé, Q334 a), transposées au questionnaire 2018 comme la recette tbs-explorer
# ``docs/notes/reproduction/senegal/ehcvm-2018.yaml`` (bilan ``bilan-u4-2018.md``, choix confirmés par Q312 c) :
# mêmes renommages que la CIV 2018 (``s01q00a``, ``s04_me``, ``s10_2_me``, ``s13a_2_me``, s15 renuméroté),
# cultures dans ``s16c``, pêche restructurée (:func:`peche_regles_2021`), autoconsommation sans ``coicop``. Il NE
# suit PAS le port CIV 2018 de ce module (:func:`construire` CIV : bornage au montant attribué, ventes de pêche ×
# mois de saison, pension alimentaire dans les pensions).
#
# Différences de la collection 2018, vérifiées : hhid = grappe × 1000 + menage (100 % des 7 156 ménages ; la recette
# relie le logement par grappe, menage, vague, ce qui revient au même) ; ``lien`` sans « Neveu/Nièce » ; ``csp`` «
# Travailleur familial contribuant à une entreprise familiale » ; ``s02q16`` sans 7e année ; s15 : 10 programmes,
# unité « Jours » ; numéros de membre ``-999999999`` (s01q23 : 3, s01q30 : 2, s10q15__0 : 2, s18q02__0 : 1) lus
# comme manquants.

SEN_2018_PECHE_CHARGES = (
    TablePeche("s18_1_me", ("s18q10", "s18q11")),  # ouvriers, glace (pas de carburant ni d'entretien en 2018)
    TablePeche("s18_2_me", ("s18q08",)),  # permis, une ligne par licence
)
SEN_2018_PECHE_VENTES = (
    # Saison haute/basse, vente « dans un mois » (questionnaire 2018, comme SEN 2021 avant #72) × nombre de mois
    # « Oui » de la saison (s18q06_1/2 de s18_1_me, lus via ConfigPays.peche_table_mois) : issue #71, portée au
    # Sénégal 2018 après #72 (voir docs/notes/out18-sen-2018-papier-338.md § 3).
    TablePeche("s18_3_me", ("s18q17",), mois="s18q06_1"),
    TablePeche("s18_4_me", ("s18q23",), mois="s18q06_2"),
)
SEN_2018_PECHE_PROPRIETAIRE = ("s18_1_me", "s18q02__0")
"""Pas de propriétaire par vente en 2018 : premier pêcheur principal du ménage (proxy, comme la CIV 2018)."""

SEN_2018 = replace(
    SEN_2021,
    enquete=EnqueteEhcvm("sen", 2018),
    codes={
        "region": SEN_2021.codes["region"],  # identique (vérifié)
        "milieu": ("Urbain", "Rural"),
        "sexe": ("Masculin", "Féminin"),
        "lien": ("Chef de ménage", "Conjoint ( e )", "Fils, Fille", "Père, Mère", "Petit fils, petite fille",
                 "Grand-parents", "Frère, sœur", "Autres Parents du CM/Conjoint",
                 "Personne non apparentée au CM/Conjoint", "Domestique ou parent du domestique"),
        "mstat": SEN_2021.codes["mstat"],  # identique (vérifié)
        "csp": ("Cadre supérieur", "Cadre moyen/agent de maîtrise", "Ouvrier ou employé qualifié",
                "Ouvrier ou employé non qualifié", "Manœuvre, aide ménagère", "Stagiaire ou Apprenti rénuméré",
                "Stagiaire ou Apprenti non rénuméré",
                "Travailleur familial contribuant à une entreprise familiale", "Travailleur pour compte propre",
                "Patron"),
        "s02q16": ("1ére année", "2ème année", "3ème année", "4ème année", "5ème année", "6ème année",
                   "8ème année", "9ème année", "10ème année"),
    },
    facteur_hhid=1000,
    coicop_autoconso=None,  # pas de coicop en 2018 ; toutes les lignes Autoconso sont alimentaires (bilan U4, choix 3)
    colonne_membre="s01q00a",
    racine_s04="s04_me",
    racine_s10="s10_2_me",
    racine_s13="s13a_2_me",
    col_s13_beneficiaire="s13aq06", col_s13_montant="s13aq17a", col_s13_frequence="s13aq17b",
    # 02/01/2027 (#96, Q484 a) : les cinq composantes, héritées de SEN_2021 (libellés 2018 identiques, vérifiés) ;
    # emploi secondaire dans le module unique s04_me. Non-résidents retirés (Q483 a) : 11 lignes.
    racine_s04c="s04_me",
    s15_beneficie="s15q02",
    s15_col_individu="s15q03", s15_col_benef_prefix="s15q04", s15_col_receptions="s15q05",
    s15_col_duree_valeur="s15q06a", s15_col_duree_unite="s15q06b",
    s15_unite_jour="Jours",
    # Codes 2021 pour un libellé identique ou équivalent ; « prise en charge des femmes enceintes », sans équivalent
    # 2021 : code 18 (recette tbs-explorer, codes-ehcvm-sen-2018.yaml). Barème : code 16 seul imputé (PNBSF du
    # papier AFD n° 338), voir baremes_transferts_publics_sen_2018.csv et :func:`transferts_publics_sen_2018`.
    s15_libelles={
        4: "Don de céréales", 5: "Don de farines", 6: "Don de moustiquaire",
        7: "Don de nourriture pour les élèves", 8: "Nourriture contre travail",
        13: "Soins gratuits pour les enfants", 15: "Supplément alimentaire", 16: "Transferts en cash",
        17: "Travaux publics à haute intensité", 18: "Programme de prise en charge des femmes enceintes",
    },
    fichier_baremes="baremes_transferts_publics_sen_2018.csv",
    s15_regles={16: "receptions"},
    s15_montant_plein=frozenset(),
    peche_charges=SEN_2018_PECHE_CHARGES,
    peche_ventes=SEN_2018_PECHE_VENTES,
    peche_table_mois="s18_1_me",  # mois de saison (18.06), issue #71/#72 : ventes annualisées (voir peche_regles_2021)
    numeros_membre_negatifs_manquants=True,
    # Recours aux soins publics (Q429 a) : modalités de s03q07 et s03q23 lues dans la collection 2018 le 31/12/2026.
    etablissements_sante_publics=(
        "Hôpital national", "Hôpital régional (y compris hôpital de police, militaire)", "Centre de santé",
        "Poste de santé", "Case de santé", "Autre public (y compris maternité rurale)"),
)


def _dtot_par_individu(config, dossier, demo):
    """``dtot`` du ménage aligné sur l'ordre des lignes de ``demo`` (un ``dtot`` répété par membre)."""
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid", "dtot"])
    return demo[["hhid"]].merge(wel, on="hhid", how="left", validate="m:1")["dtot"].astype("float64").to_numpy()


def cultures(config, dossier, demo, journal=None):
    """Volet cultures 2018 : un seul module ``s16c_me`` (vente ``s16cq17`` déjà monétaire, propriétaire
    ``s16cq18``), charges ``s16bq09c`` agrégées au ménage (même table et mêmes numéros de question qu'en 2021).
    Plafond [−2, 10] × dtot appliqué ICI, au montant déjà attribué (règle du 22/12/2026, voir docstring du module).
    """
    ids = ["grappe", "menage", "vague"]
    c = table(dossier, config.t("s16c_me"), ids + ["s16cq17", "s16cq18"])
    b = table(dossier, config.t("s16b_me"), ids + ["s16bq09c"])
    vente = c["s16cq17"].astype("float64").fillna(0.0)
    vente.index = pd.MultiIndex.from_frame(c[ids])
    charges_menage = b["s16bq09c"].astype("float64").fillna(0.0).groupby([b["grappe"], b["menage"], b["vague"]]).sum()
    if config.cultures_main_oeuvre:  # #96, Q484 a : mêmes questions 16A.39c/41c/43c qu'en 2021
        charges_menage = charges_menage.add(_main_oeuvre_cultures(config, dossier, demo), fill_value=0.0)
    montants, n_avec, n_sans = marge_attribuee(ids, [(vente, c["s16cq18"].to_numpy())], charges_menage, demo)
    montants = borner_par_conso(montants, _dtot_par_individu(config, dossier, demo),
                               f"cultures_{config.enquete.millesime}", journal=journal)
    return montants, n_avec, n_sans


def elevage(config, dossier, demo, journal=None):
    """Volet élevage 2018 : fonction générique 2021 TELLE QUELLE (même table ``s17_me``, mêmes numéros de
    question, voir :func:`revenus_2021.elevage`), plafond [−2, 10] × dtot ajouté ICI."""
    montants, n_avec, n_sans = _elevage_2021(config, dossier, demo)
    montants = borner_par_conso(montants, _dtot_par_individu(config, dossier, demo),
                               f"elevage_{config.enquete.millesime}", journal=journal)
    return montants, n_avec, n_sans


def peche(config, dossier, demo, journal=None):
    """Volet pêche 2018 : saison haute (``s18_3``) / basse (``s18_4``), charges ``s18_1`` (ouvriers, glace) +
    licences ``s18_2`` ; propriétaire PROXY = premier pêcheur cité (``s18q02__0`` de ``s18_1``, pas de question
    dédiée par vente, limite documentée dans le module CIV). Plafond [−2, 10] × dtot ajouté ICI."""
    ids = ["grappe", "menage", "vague"]
    mois_hautes = [f"s18q06_1__{i}" for i in range(1, 13)]
    mois_basses = [f"s18q06_2__{i}" for i in range(1, 13)]
    s18_1 = table(dossier, config.t("s18_1_me"),
                 ids + ["s18q09", "s18q10", "s18q11", "s18q02__0"] + mois_hautes + mois_basses)
    s18_2 = table(dossier, config.t("s18_2_me"), ids + ["s18q08"])
    s18_3 = table(dossier, config.t("s18_3_me"), ids + ["s18q17"])
    s18_4 = table(dossier, config.t("s18_4_me"), ids + ["s18q23"])

    def z(t, colonne):
        return t[colonne].astype("float64").fillna(0.0)

    nb_mois_haute = s18_1[mois_hautes].apply(lambda col: (col == config.oui).astype("float64")).sum(axis=1)
    nb_mois_basse = s18_1[mois_basses].apply(lambda col: (col == config.oui).astype("float64")).sum(axis=1)
    charges1 = z(s18_1, "s18q10") + z(s18_1, "s18q11")
    charges1.index = pd.MultiIndex.from_frame(s18_1[ids])
    licences = z(s18_2, "s18q08").groupby([s18_2["grappe"], s18_2["menage"], s18_2["vague"]]).sum()
    charges_menage = charges1.groupby(level=[0, 1, 2]).sum().add(licences, fill_value=0.0)

    nb_mois_haute_idx = nb_mois_haute.copy()
    nb_mois_haute_idx.index = pd.MultiIndex.from_frame(s18_1[ids])
    nb_mois_basse_idx = nb_mois_basse.copy()
    nb_mois_basse_idx.index = pd.MultiIndex.from_frame(s18_1[ids])

    idx3 = pd.MultiIndex.from_frame(s18_3[ids])
    vente_haute = z(s18_3, "s18q17") * nb_mois_haute_idx.reindex(idx3).fillna(0.0).to_numpy()
    vente_haute.index = idx3
    owner_haute = s18_1.set_index(pd.MultiIndex.from_frame(s18_1[ids]))["s18q02__0"].reindex(idx3).to_numpy()

    idx4 = pd.MultiIndex.from_frame(s18_4[ids])
    vente_basse = z(s18_4, "s18q23") * nb_mois_basse_idx.reindex(idx4).fillna(0.0).to_numpy()
    vente_basse.index = idx4
    owner_basse = s18_1.set_index(pd.MultiIndex.from_frame(s18_1[ids]))["s18q02__0"].reindex(idx4).to_numpy()

    ventes_items = [(vente_haute, owner_haute), (vente_basse, owner_basse)]
    montants, n_avec, n_sans = marge_attribuee(ids, ventes_items, charges_menage, demo)
    montants = borner_par_conso(montants, _dtot_par_individu(config, dossier, demo),
                               f"peche_{config.enquete.millesime}", journal=journal)
    return montants, n_avec, n_sans


def agricoles(config, dossier, demo, journal=None):
    """Cultures + élevage + pêche 2018, chacun déjà borné par :func:`cultures`/:func:`elevage`/:func:`peche`."""
    m_cultures, n_avec, n_sans = cultures(config, dossier, demo, journal)
    m_elevage, _, _ = elevage(config, dossier, demo, journal)
    m_peche, _, _ = peche(config, dossier, demo, journal)
    return m_cultures + m_elevage + m_peche, n_avec, n_sans


# --- Règles du Sénégal 2021 transposées à 2018 (SEN_2018) -------------------------------------------------------

def cultures_regles_2021(config, dossier, demo, borne=None):
    """Cultures 2018 (``s16c`` : vente ``s16cq17``, propriétaire ``s16cq18`` ; pas de vente des résidus) moins
    charges ``s16bq09c`` du ménage, avec les options du pays (:func:`revenus_2021._marge` : rattachement hors
    registre, résidu, bornage du ménage)."""
    ids = ["grappe", "menage", "vague"]
    c = table(dossier, config.t("s16c_me"), ids + ["s16cq17", "s16cq18"])
    b = table(dossier, config.t("s16b_me"), ids + ["s16bq09c"])
    vente = c["s16cq17"].astype("float64").fillna(0.0)
    vente.index = pd.MultiIndex.from_frame(c[ids])
    charges_menage = b["s16bq09c"].astype("float64").fillna(0.0).groupby([b["grappe"], b["menage"], b["vague"]]).sum()
    if config.cultures_main_oeuvre:  # #96, Q484 a : mêmes questions 16A.39c/41c/43c qu'en 2021
        charges_menage = charges_menage.add(_main_oeuvre_cultures(config, dossier, demo), fill_value=0.0)
    return _marge(config, demo, "cultures", ids, [(vente, numero_membre(config, c["s16cq18"]).to_numpy())],
                  charges_menage, borne)


def peche_regles_2021(config, dossier, demo, borne=None):
    """Pêche 2018 : charges ``peche_charges`` (sommées au ménage), ventes ``peche_ventes`` lues comme MENSUELLES
    (« dans un mois », comme le Sénégal 2021 avant #72 ; défaut commun signalé en #71) et multipliées par le
    nombre de mois « Oui » de leur saison (``config.peche_table_mois``, questions s18q06_1/s18q06_2 de ``s18_1_me``),
    comme le Sénégal 2021 depuis #72 (voir :func:`revenus_2021.peche`) ; vente sans mois renseigné : 0, journalisée
    sous ``peche_ventes_sans_mois``. Propriétaire = premier pêcheur principal du ménage
    (:data:`SEN_2018_PECHE_PROPRIETAIRE`, une ligne par ménage dans ``s18_1``)."""
    ids = ["grappe", "menage", "vague"]
    charges_menage = None
    for spec in config.peche_charges:
        t = table(dossier, config.t(spec.racine), ids + list(spec.montants))
        charges = sum(t[c].astype("float64").fillna(0.0) for c in spec.montants).groupby([t[c] for c in ids]).sum()
        charges_menage = charges if charges_menage is None else charges_menage.add(charges, fill_value=0.0)
    racine, colonne = SEN_2018_PECHE_PROPRIETAIRE
    pecheurs = table(dossier, config.t(racine), ids + [colonne])
    pecheurs[colonne] = numero_membre(config, pecheurs[colonne])
    annualiser = config.peche_table_mois is not None
    sans_mois = {"lignes": 0, "montant": 0.0, "montant_pondere": 0.0}
    ventes_items = []
    for spec in config.peche_ventes:
        t = table(dossier, config.t(spec.racine), ids + list(spec.montants))
        proprietaire = t[ids].merge(pecheurs, on=ids, how="left", validate="m:1")[colonne]
        vente = sum(t[c].astype("float64").fillna(0.0) for c in spec.montants)
        if annualiser and spec.mois is not None:
            mois = _mois_de_saison(config, dossier, ids, spec.mois)
            n_mois = t[ids].merge(mois, on=ids, how="left")["n_mois"].fillna(0.0).to_numpy()
            perdue = (vente != 0) & (n_mois == 0)
            if perdue.any():
                poids = t[ids].merge(table(dossier, config.t("ehcvm_welfare"), ids + ["hhweight"]), on=ids,
                                     how="left")["hhweight"].astype("float64").fillna(0.0).to_numpy()
                sans_mois["lignes"] += int(perdue.sum())
                sans_mois["montant"] += float(vente[perdue].sum())
                sans_mois["montant_pondere"] += float((vente[perdue] * poids[perdue.to_numpy()]).sum())
            vente = vente * n_mois
        vente.index = pd.MultiIndex.from_frame(t[ids])
        ventes_items.append((vente, proprietaire.to_numpy()))
    if annualiser:
        _journaliser_correction(config, "peche_ventes_sans_mois", sans_mois["lignes"], sans_mois["montant"],
                                sans_mois["montant_pondere"])
    return _marge(config, demo, "peche", ids, ventes_items, charges_menage, borne)


def agricoles_regles_2021(config, dossier, demo, journal=None):
    """Cultures (:func:`cultures_regles_2021`) + élevage (fonction 2021 telle quelle) + pêche
    (:func:`peche_regles_2021`), chaque volet borné au ménage si ``config.bornage_agricole`` (règle SEN 2021)."""
    millesime = config.enquete.millesime
    m_cultures, n_avec, n_sans = cultures_regles_2021(
        config, dossier, demo, _borne_agricole(config, dossier, f"cultures_{millesime}", journal))
    m_elevage, _, _ = _elevage_2021(config, dossier, demo,
                                    _borne_agricole(config, dossier, f"elevage_{millesime}", journal))
    m_peche, _, _ = peche_regles_2021(config, dossier, demo,
                                      _borne_agricole(config, dossier, f"peche_{millesime}", journal))
    return m_cultures + m_elevage + m_peche, n_avec, n_sans


PAYS_REGLES_2021 = frozenset({"sen"})
"""Pays dont le millésime 2018 suit les règles 2021 du pays (:func:`revenus_2021.construire`), et non le port
CIV 2018 de ce module."""


def transferts_publics(config, dossier, demo):
    """``rev_i_transferts_publics`` 2018 : barèmes du pays × bénéficiaires déclarés de s15 (même fonction
    générique que 2021, voir :func:`revenus_2021.transferts_publics` — colonnes déjà renommées par
    :func:`revenus_2021.s15_beneficiaires`)."""
    return imputer_transferts_publics(config, s15_beneficiaires(config, dossier, demo),
                                      baremes_transferts_publics(config), demo)


NIVEAUX_BOURSE_UNIVERSITAIRE = ("Supérieur", "Post-secondaire")
"""Débuts de libellé ``s02q14`` (niveau suivi en 2017/18) retenus pour la bourse universitaire du papier AFD
n° 338 (tableau 2) ; les bourses déclarées aux autres niveaux (64 élèves) sont journalisées, pas comptées."""


def bourses_universitaires(config, dossier, demo):
    """Bourse ou allocation déclarée sur 12 mois (``s02q28``) des étudiants du supérieur et du post-secondaire
    (``s02q14``), au bénéficiaire. Le papier n° 338 attribue la bourse universitaire au hasard jusqu'aux effectifs
    administratifs ; ici, montant déclaré (la source, publique ou privée, n'est pas demandée)."""
    cle = ["grappe", "menage", "vague"]
    s02 = table(dossier, config.t("s02_me"), cle + [config.colonne_membre, "s02q14", "s02q28"])
    s02 = s02.rename(columns={config.colonne_membre: "numind"})
    s02["numind"] = s02["numind"].astype(demo["numind"].dtype)
    montant = s02["s02q28"].astype("float64").fillna(0.0)
    niveau = s02["s02q14"].astype("object").astype("string").fillna("")
    universitaire = niveau.str.startswith(NIVEAUX_BOURSE_UNIVERSITAIRE)
    autres = int(((montant > 0) & ~universitaire).sum())
    if autres:
        LOG.info("bourses : %d bourses déclarées hors supérieur non comptées", autres)
    s02["bourse"] = np.where(universitaire, montant, 0.0)
    jointure = demo[cle + ["numind"]].merge(s02[cle + ["numind", "bourse"]], on=cle + ["numind"], how="left",
                                            validate="1:1")
    return jointure["bourse"].fillna(0.0).to_numpy()


def transferts_publics_sen_2018(config, dossier, demo):
    """``rev_i_transferts_publics`` Sénégal 2018 : les deux transferts monétaires directs du papier AFD n° 338
    (tableau 2) qui ont une variable EHCVM : PNBSF (barème × réceptions déclarées en s15, code 16,
    :func:`transferts_publics`) et bourse universitaire (:func:`bourses_universitaires`). CMU, cantines, soins
    gratuits et césarienne sont des transferts en nature (revenu final), hors de ce tableau."""
    pnbsf, s15 = transferts_publics(config, dossier, demo)
    return pnbsf + bourses_universitaires(config, dossier, demo), s15


def construire(config, dossier=None, journal=None, chiffre_affaires=False, sante=False):
    """Tableau individuel ``TaxeIneq_inc_harm`` 2018 (39 colonnes :data:`~.socle.COLONNES_INC`), même structure
    que :func:`revenus_2021.construire` ; ``chiffre_affaires=True`` ajoute ``cov_i_chiffre_affaires``
    (:func:`revenus_2021.chiffre_affaires_independants`, même section 10, #59) et ``cov_i_activite_commerciale``
    (:func:`revenus_2021.activite_commerciale_independants`, Q271 a) ; ``sante=True`` ajoute les colonnes
    :data:`~.revenus_2021.COLONNES_SANTE` (recours aux soins publics, mêmes questions s03 qu'en 2021, Q429 a).

    Pays de :data:`PAYS_REGLES_2021` (Sénégal) : :func:`revenus_2021.construire` avec le volet agricole 2018
    (:func:`agricoles_regles_2021`) ; le reste de cette fonction est le port CIV 2018, inchangé."""
    if config.enquete.pays in PAYS_REGLES_2021:
        return _construire_2021(config, dossier, journal, chiffre_affaires=chiffre_affaires, sante=sante,
                                volets={"agricoles": agricoles_regles_2021,
                                        "transferts_publics": transferts_publics_sen_2018})
    dossier = verifier(config.enquete) if dossier is None else dossier
    demo = demographie(config, dossier)
    cov_m_conso, cov_i_conso = consommation(config, dossier, demo)

    col_m = config.colonne_membre
    s05 = table(dossier, config.t("s05_me"),
                ["grappe", "menage", "vague", col_m, "s05q01", "s05q02", "s05q03", "s05q04", "s05q05",
                 "s05q06", "s05q07", "s05q08", "s05q09", "s05q10", "s05q11", "s05q12", "s05q13", "s05q14"])
    s05 = s05.rename(columns={col_m: "numind"})
    cle = demo[["grappe", "menage", "vague", "numind"]].merge(
        s05, on=["grappe", "menage", "vague", "numind"], how="left", validate="1:1"
    )

    def montant(oui_col, montant_col):
        return np.where(cle[oui_col] == config.oui, cle[montant_col].astype("float64").fillna(0.0), 0.0)

    salaire_total = demo["_salaire_total"]
    formel = demo["_salaire_formel"]
    a_un_salaire = demo["_a_un_salaire"]

    out = demo.drop(
        columns=["hhid", "grappe", "menage", "vague", "numind", "_salaire_total", "_salaire_formel", "_a_un_salaire"]
    ).copy()
    cov_m_proprietaire, rev_i_loyers_imputes = logement(config, dossier, demo)
    rev_i_independants_taxe, rev_i_independants_Ntaxe, _, _ = independants(config, dossier, demo, journal)
    out["cov_m_conso"] = cov_m_conso.to_numpy()
    out["cov_i_conso"] = cov_i_conso.to_numpy()
    out["cov_m_conso_incl_equipement"] = cov_m_conso.to_numpy()
    out["cov_m_proprietaire"] = cov_m_proprietaire
    out["rev_i_salaires_formels"] = np.where(a_un_salaire, np.where(formel, salaire_total, 0.0), 0.0)
    out["rev_i_salaires_informels"] = np.where(a_un_salaire, np.where(~formel, salaire_total, 0.0), 0.0)
    out["rev_i_pensions"] = montant("s05q01", "s05q02") + montant("s05q03", "s05q04") \
        + montant("s05q05", "s05q06") + montant("s05q07", "s05q08")
    out["rev_i_locatifs"] = montant("s05q09", "s05q10")
    out["rev_i_autres_revenus_capital"] = montant("s05q11", "s05q12")
    out["rev_i_autres"] = montant("s05q13", "s05q14")
    if config.emploi_secondaire:  # #96, Q484 a (Q482 a : dans rev_i_autres, comme TaxIneQ)
        out["rev_i_autres"] = out["rev_i_autres"] + emploi_secondaire(config, dossier, demo)
    out["rev_i_autres_transferts"] = transferts_prives_recus(config, dossier, demo, journal)[0]
    out["rev_i_loyers_imputes"] = rev_i_loyers_imputes
    out["rev_i_autoconsommation"] = autoconsommation(config, dossier, demo)
    out["rev_i_independants_taxe"] = rev_i_independants_taxe
    out["rev_i_independants_Ntaxe"] = rev_i_independants_Ntaxe
    out["rev_i_agricoles"] = agricoles(config, dossier, demo, journal)[0]
    out["rev_i_transferts_publics"] = transferts_publics(config, dossier, demo)[0]
    colonnes = list(COLONNES_INC)
    if sante:
        out[COLONNES_SANTE] = recours_soins_individus(config, dossier, demo).to_numpy()
        colonnes += COLONNES_SANTE
    if chiffre_affaires:
        out[COLONNE_CHIFFRE_AFFAIRES] = chiffre_affaires_independants(config, dossier, demo)
        out[COLONNE_ACTIVITE_COMMERCIALE] = activite_commerciale_independants(config, dossier, demo)
        colonnes += [COLONNE_CHIFFRE_AFFAIRES, COLONNE_ACTIVITE_COMMERCIALE]
    return out[colonnes]


__all__ = ["CIV_2018", "SEN_2018", "agricoles", "agricoles_regles_2021", "bourses_universitaires", "construire",
           "cultures", "cultures_regles_2021", "elevage", "peche", "peche_regles_2021", "transferts_publics",
           "transferts_publics_sen_2018"]
