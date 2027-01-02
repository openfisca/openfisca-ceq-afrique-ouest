"""Tableau individuel ``TaxeIneq_inc_harm_<PAYS>`` depuis l'EHCVM 2021, générique par pays (étape A4, lot 2).

Porté du builder ivoirien ``openfisca_cote_d_ivoire.data.ehcvm_2021`` (worktree ``wt-civ-ehcvm-2018``, commit
e0a63ef, PR #104) : mêmes calculs, mêmes ordres d'opérations (la garde de non-régression CIV 2021 du lot 0 est
reproduite à l'identique par ``tests/test_ehcvm_revenus_2021.py``). Les justifications détaillées des règles
(hypothèse « net », plafonds, attribution des marges, barèmes s15) restent dans la docstring du module ivoirien,
non recopiées ici.

Ce qui dépend du pays est dans une :class:`ConfigPays` :

- les **codes des modalités** catégorielles (``region``, ``milieu``, ``sexe``, ``lien``, ``mstat``, ``csp``,
  ``s02q16``) sont des tables EXPLICITES (code = rang dans la liste + 1) ; une modalité observée absente de la
  table arrête le calcul (:class:`ModaliteInconnue`). On ne s'appuie jamais sur l'ordre des catégories du parquet,
  qui diffère d'un pays à l'autre (``s15q02`` : Non/Oui en CIV, Oui/Non au SEN et au MLI) ;
- les **libellés** testés (``"Oui"``, secteurs publics, statuts d'occupation, modes d'acquisition…) ;
- les **tables** de pêche (charges, ventes) : une table absente de la collection est DÉCLARÉE dans la config et
  JOURNALISÉE (:data:`JOURNAL_ABSENCES`), jamais inventée ; si une table de ventes manque, le volet pêche entier
  est omis (des charges sans ventes donneraient un déficit fictif) ;
- les **codes s15** propres au pays (libellés attendus, règle d'unités par programme) et le fichier des barèmes.
"""

import dataclasses
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .socle import (
    COLONNES_INC,
    FREQUENCE_PAR_AN,
    EnqueteEhcvm,
    annualiser,
    borner_par_conso,
    marge_attribuee,
    repertoire_collection,
    table,
    verifier,
)

LOG = logging.getLogger(__name__)

DOSSIER_PARAMETRES = Path(__file__).parent / "parametres"

JOURNAL_ABSENCES = {}
"""Tables déclarées absentes et volets omis : ``{(pays, millesime): {volet: message}}``."""

JOURNAL_S15 = {}
"""Programmes s15 DÉCLARÉS SANS BARÈME sourcé (``config.fichier_baremes is None``) : bénéficiaires seulement,
aucun montant imposé (``rev_i_transferts_publics`` reste NaN). ``{(pays, millesime): DataFrame(code, libelle,
menages, menages_pond)}`` — ``menages`` = nombre de ménages ayant répondu « Oui » (non pondéré), ``menages_pond``
= somme de ``hhweight`` sur ces ménages."""


JOURNAL_CORRECTIONS = {}
"""Corrections optionnelles appliquées (options de :class:`ConfigPays`), par volet : ``{(pays, millesime): {nom:
{"lignes": n, "montant": ..., "montant_pondere": ...}}}`` — noms ``hors_registre_<volet>`` (propriétaires absents
du registre rattachés au chef), ``doublon_s10q49`` (matières premières neutralisées), ``lait_annuel``. Rien
n'est corrigé en silence."""


class ModaliteInconnue(ValueError):
    pass


@dataclass(frozen=True)
class TablePeche:
    """Une table de pêche : ``montants`` sommés ligne à ligne ; ``proprietaire`` (ventes seulement) ; ``mois``
    (ventes seulement) : préfixe des douze indicatrices Oui/Non des mois de la saison (``s18q06_1`` pour la saison
    haute, ``s18q06_2`` pour la saison basse), lues dans ``ConfigPays.peche_table_mois`` (issue #71)."""

    racine: str
    montants: tuple
    proprietaire: str | None = None
    mois: str | None = None


@dataclass(frozen=True)
class ConfigPays:
    """Ce qui distingue un pays dans le builder 2021 (voir la docstring du module)."""

    enquete: EnqueteEhcvm
    codes: dict
    """Variable -> tuple ordonné des modalités (code = rang + 1)."""
    oui: str = "Oui"
    sectins_public: tuple = ()
    activ7j_chomage: tuple = ()
    activ7j_inactif: tuple = ()
    activ7j_hors_champ: str = "Moins de 5 ans"
    ecole_publique: str = "Gouvernement"
    etablissements_sante_publics: tuple = ()
    """Libellés des établissements de santé publics dans ``s03q07`` (consultation) et ``s03q23`` (hospitalisation),
    lus dans la collection le 28/12/2026 (les six premières modalités, publiques, dans les trois pays)."""
    proprietaire: tuple = ()
    modep_autoconso: str = "Autoconso"
    coicop_autoconso: str = "food/bev"
    modep_loyer_impute: str = "Loyer imputee"
    chef_de_menage: str = "Chef de ménage"
    facteur_hhid: int = 100
    """``hhid`` = ``grappe × facteur_hhid + menage`` (vérifié pour CIV 2021 ; à vérifier pour chaque pays)."""
    tables_absentes: frozenset = frozenset()
    """Racines de tables déclarées absentes de la collection (``"s18_4_me"``…)."""
    peche_charges: tuple = ()
    peche_ventes: tuple = ()
    peche_table_mois: str | None = None
    """Racine de la table des mois de saison (``s18_1_me``, question 18.06, une ligne par ménage). Si renseignée,
    chaque vente de pêche dont la table porte ``mois`` est lue comme une vente MENSUELLE (« combien avez-vous reçu
    de la vente de [ESPÈCES] DANS UN MOIS ? », questionnaire EHCVM-2 2021, feuille ``S18_Peche``) et multipliée
    par le nombre de mois « Oui » de sa saison, pour la mettre sur la même période que les charges (12 derniers
    mois). Ménage sans ligne ou sans mois renseigné : 0 mois, donc vente nulle (aucun mois inventé), journalisé
    (``peche_ventes_sans_mois`` de :data:`JOURNAL_CORRECTIONS`). ``None`` : ventes lues telles quelles (règle
    antérieure à l'issue #71). CIV et SEN 2021 : ``"s18_1_me"``. Millésimes antérieurs à 2021 : ignoré (2018 à traiter
    à part, voir :func:`peche`)."""
    s15_libelles: dict = field(default_factory=dict)
    """Code s15 du pays -> début du libellé attendu dans la collection."""
    s15_beneficie: str = "s15q05"
    s15_individu: str = "Individu"
    s15_unite_jour: str = "Jour"
    s15_regles: dict = field(default_factory=dict)
    """Code s15 imputé -> règle d'unités : ``receptions`` (``s15q09``), ``forfait`` (1), ``duree`` (mois)."""
    s15_montant_plein: frozenset = frozenset()
    """Codes dont chaque participant listé reçoit le montant plein (HIMO), au lieu d'une part."""
    fichier_baremes: str | None = None
    bornage_agricole: bool = False
    """Borne la marge de chaque volet agricole (cultures, élevage, pêche) du ménage à ``[−2, 10] × dtot``, comme les
    indépendants (choix PAR PAYS, journalisé). CIV : non (aucune anomalie constatée, garde inchangée) ; SEN 2021 :
    oui (élevage −154,5 Md pondérés, cause non établie, décision du 24/12/2026)."""
    elevage_lait_transforme: bool = False
    """Ajoute aux ventes d'élevage le revenu annuel de la vente de lait caillé/beurre/fromage ``s17q40`` (propriétaire
    ``s17q41__0``), absent de la règle CIV (la collection CIV 2021 n'a pas ``s17q38``-``s17q41``). Choix PAR PAYS :
    SEN 2021 oui (décision du 24/12/2026) ; CIV/MLI non (garde inchangée, impact MLI calculé, non appliqué)."""
    elevage_achats_animaux_en_charge: bool = True
    """Compte les achats d'animaux ``s17q09`` dans les charges d'élevage (règle CIV). ``False`` : sortis des charges
    (investissement en cheptel, la variation de cheptel n'étant pas mesurable en 2021). SEN 2021 : ``False``
    (décision du 24/12/2026) ; CIV/MLI : ``True`` (garde inchangée)."""
    proprietaire_hors_registre: str | None = None
    """Lignes d'indépendants (s10, ``s10q15__0``) et de ventes agricoles dont le propriétaire déclaré n'est PAS dans le
    registre des membres (``ehcvm_individu``) : ``None`` (règle CIV) = écartées à la jointure ; ``"chef"`` = montant
    rattaché au chef de ménage, journalisé par volet (:data:`JOURNAL_CORRECTIONS`). Propriétaire NON renseigné
    (NaN) : inchangé dans les deux cas. MLI/SEN 2021 : ``"chef"`` ; CIV : ``None`` (décision du 24/12/2026)."""
    s10_doublon_matieres_neutralise: bool = False
    """Neutralise ``s10q49`` (matières premières) quand ``s10q49 = s10q47 > 0`` et ``s10q48 = 0`` (aucun produit
    transformé vendu : achat compté deux fois, analyse MLI du 24/12/2026). MLI 2021 seul ; journalisé."""
    elevage_lait_seuil_annuel: float | None = None
    """Au-delà de ce nombre de litres par animal et par jour (``s17q31a``), la vente de lait ``s17q35`` est lue comme
    un montant ANNUEL (non multiplié par ``s17q30 × 30``). ``None`` : règle CIV. MLI 2021 : 50 (décision du
    24/12/2026, ménages 478/8 et 118/5 ; journalisé)."""
    elevage_aliments_seuil: float | None = None
    """Au-delà de ce rapport R = aliments annuels (``s17q51 × s17q50``) / (effectif servi × prix unitaire médian de
    vente sur pied de l'espèce), avec effectif servi = ``s17q05`` + ``s17q10`` + abattus ``s17q18a``-``i`` et prix =
    médiane de ``s17q13 / s17q10`` par espèce (``s17q01``), la dépense mensuelle ``s17q51`` est lue comme un TOTAL
    de la période (non multipliée par ``s17q50``), si ``s17q50 > 1``. Lignes sans prix ou sans effectif : inchangées.
    ``None`` : règle CIV, TOUS PAYS au 25/12/2026. Option préparée, NON activée : saisie annuelle non prouvée
    (diagnostic SEN du 25/12/2026, plan-ehcvm-taxineq.md, suite 132 ; question aux coauteurs). Journalisée
    (``aliments_total_periode``)."""
    marge_residuelle: str = "perdu"
    """Marge agricole du ménage qu'aucun membre ne reçoit (ventes totales ≤ 0 alors que des ventes existent ;
    ventes à propriétaire inconnu ou hors registre non rattaché) : ``"perdu"`` (règle CIV, défaut, tous pays au
    25/12/2026) ou ``"tete"`` (répartie à parts égales entre les membres). Journalisée dans les deux cas
    (``residu_marge_<volet>`` de :data:`JOURNAL_CORRECTIONS`) ; question Q6 aux coauteurs."""
    dons_en_nature_dans_revenus: bool = False
    """Ajoute à ``rev_i_autres`` (et non aux salaires) les dons en nature reçus par le ménage (lignes ``modep_don``
    d'``ehcvm_conso``, ``depan``), par tête, comme le do-file Mali 2011 (``2b-gen-inc-data.do`` l. 617-709 :
    ``cadeau/taille`` dans ``rev_i_autres``). Journalisé (``dons_en_nature`` de :data:`JOURNAL_CORRECTIONS`).
    SEN et MLI 2021 : oui (décision du 25/12/2026 ; dons déjà exclus du fichier produits) ; CIV : non (les dons y
    restent des dépenses par produit, comme dans ``1d-gen-ceq-data.do``, garde inchangée)."""
    pension_alimentaire_en_transfert_prive: bool = False
    """Verse la pension alimentaire (``s05q07``/``s05q08`` : « en cas de divorce ou de séparation ») dans
    ``rev_i_autres_transferts`` (transferts privés reçus) et non dans ``rev_i_pensions`` (pensions de sécurité
    sociale : retraite, veuvage/orphelinat, invalidité). SEN 2021 : oui (Q329 a, décision de l'auteur du 29/12/2026,
    instruction des désaccords E5) ; CIV et MLI : non (inchangés)."""
    parts_du_menage: bool = False
    """Applique la part du revenu qui revient au ménage, demandée par le questionnaire (issue #91) : élevage, ventes
    sur pied ``s17q13 − s17q14`` × ``s17q12`` / 100 et ventes de viande ``s17q21`` × ``s17q20`` (modalités « 75% »,
    « 75% (3/4) »… lues par le nombre en tête) ; indépendants, bénéfice annuel × ``s10q22`` (4 tranches, centre de
    tranche : 12,5, 37,5, 62,5 et 87,5 %), avant le bornage par la consommation. Part manquante : 100 %. Charges
    d'élevage inchangées (agrégées au ménage). Journalisé (``part_menage_<volet>`` de :data:`JOURNAL_CORRECTIONS`).
    ``False`` : règle antérieure à #91. Tous les pays et millésimes : oui (SEN le 31/12/2026, mesure tbs-explorer ;
    CIV et MLI le 01/01/2027, Q477 a : la garde CIV #104 porte cet écart documenté, comme pour #71)."""
    # --- Composantes du questionnaire lues sur option (issue #96, matrice de couverture tbs-explorer) -----------
    # Aucune n'a d'équivalent dans les do-files TaxIneQ (ESPS 2011, EMOP 2011, ENV 2015), qui prennent un revenu
    # déclaré sans charges : ce sont des composantes que le builder EHCVM, qui calcule la marge ventes − charges,
    # n'avait pas lues. Défaut : règle antérieure à #96 (CIV, MLI et SEN 2018 inchangés).
    independants_salaires_verses: bool = False
    """Déduit du bénéfice mensuel des indépendants les salaires versés à la main-d'œuvre de l'entreprise
    ``s10q62d_1`` à ``s10q62d_4`` (10.62d, « salaire versé au cours de cette période » : dernier mois où
    l'entreprise a fonctionné, comme 10.46-10.54), avant × mois d'activité ``s10q59``. Journalisé
    (``salaires_verses_independants``). SEN 2021 : oui (#96)."""
    independants_frais_administratifs: bool = False
    """Déduit du bénéfice annuel les frais administratifs non réglementaires ``s10q57`` (12 derniers mois), comme
    la patente ``s10q55`` et les autres taxes ``s10q56``. Journalisé (``frais_administratifs_independants``).
    SEN 2021 : oui (#96)."""
    salaires_nourriture: bool = False
    """Ajoute au salaire de l'emploi principal la nourriture reçue dans le cadre de l'emploi ``s04q49`` (+ unité ;
    4.46-4.47 excluent la nourriture des « autres avantages »), comme la variable ``salaire`` d'``ehcvm_individu``.
    Journalisé (``salaires_nourriture``). SEN 2021 : oui (#96)."""
    emploi_secondaire: bool = False
    """Ajoute à ``rev_i_autres`` le revenu de l'emploi secondaire salarié (section 4C, table ``racine_s04c``) :
    ``s04q58`` + primes ``s04q60`` + avantages ``s04q62`` + nourriture ``s04q64``, chacun annualisé par son unité
    (somme égale à ``salaire_sec`` d'``ehcvm_individu`` pour les 249 salariés secondaires du SEN 2021). 4.58 n'est
    posée qu'aux salariés (aucun indépendant ne la renseigne) : pas de double compte avec la section 10.
    ``rev_i_autres`` comme les trois do-files TaxIneQ (ESPS 2011 ``e14b``, EMOP 2011 ``w35``, ENV 2015 ``i3a``).
    Journalisé (``emploi_secondaire``). SEN 2021 : oui (#96)."""
    racine_s04c: str = "s04c_me"
    cultures_main_oeuvre: bool = False
    """Ajoute aux charges de cultures du ménage la main-d'œuvre non familiale payée ``s16aq39c_*`` (préparation du
    sol et semis), ``s16aq41c_*`` (entretien) et ``s16aq43c_*`` (récolte), par parcelle, sommée au ménage comme
    les intrants ``s16bq09c``. Journalisé (``cultures_main_oeuvre``). SEN 2021 : oui (#96)."""
    individus_residents: bool = False
    """Ne garde dans le tableau individuel que les résidents (``resid`` = « Oui » d'``ehcvm_individu``) :
    ``hhsize`` d'``ehcvm_welfare`` est le nombre de résidents (vérifié : égalité dans les 7 120 ménages du SEN
    2021), alors que la table porte aussi 1 253 non-résidents (830 ménages). Sans cette option, les grandeurs
    partagées par tête (``dtot / hhsize``, loyer imputé, autoconsommation, dons) sont comptées pour les
    non-résidents en plus. Journalisé (``non_residents_exclus``). SEN 2021 : oui (#96, Q483 a du 02/01/2027) ; autres enquêtes : non
    (extension Q484 a, PR suivante)."""
    modep_don: str = "Don"
    deflateur: str | None = None
    """Colonne de déflateur de ``ehcvm_welfare`` (informatif : ``dtot`` est pris nominal, non déflaté)."""

    # --- Champs ajoutés au lot 3 (millésime 2018, rétrocompatibles : défauts = valeurs 2021 déjà en vigueur) -------
    colonne_membre: str = "membres__id"
    """Colonne « numéro d'individu dans le ménage » des modules ``s01``/``s02``/``s04*``/``s05`` (2018 : ``s01q00a``)."""
    racine_s04: str = "s04b_me"
    """Table des salaires (2018 : module unique ``s04_me``, pas de split ``s04a/b/c``)."""
    racine_s10: str = "s10b_me"
    """Table des indépendants (2018 : ``s10_2_me``, mêmes numéros de question)."""
    racine_s13: str = "s13_2_me"
    """Table des versements de transferts privés reçus (2018 : ``s13a_2_me``)."""
    col_s13_beneficiaire: str = "s13q11"
    col_s13_montant: str = "s13q22a"
    col_s13_frequence: str = "s13q22b"
    """Noms des colonnes bénéficiaire/montant/fréquence de ``racine_s13`` (2018 : ``s13aq06``/``s13aq17a``/``s13aq17b``)."""
    s15_col_individu: str = "s15q07"
    s15_col_benef_prefix: str = "s15q08"
    s15_col_receptions: str = "s15q09"
    s15_col_duree_valeur: str = "s15q10a"
    s15_col_duree_unite: str = "s15q10b"
    """Noms des colonnes s15 renumérotées par pays/millésime (2018 CIV : ``s15q03``/``s15q04``/``s15q05``/``s15q06a``/
    ``s15q06b``) ; renommées en interne aux noms canoniques 2021 (``s15q07``...) dès :func:`s15_beneficiaires`."""
    numeros_membre_negatifs_manquants: bool = False
    """Lit comme MANQUANT un numéro de membre négatif (valeur manquante de Survey Solutions ``-999999999``) dans
    ``s01q23`` (père), ``s01q30`` (mère) et ``s10q15__0`` (propriétaire de l'entreprise). Sans cela, un parent
    porte un numéro faux et un propriétaire inconnu est rattaché au chef (``proprietaire_hors_registre``). SEN 2018 :
    oui (8 valeurs, aucune en SEN 2021, recette tbs-explorer ``ehcvm-2018.yaml``) ; autres : non (inchangés)."""

    def t(self, racine):
        return self.enquete.nom_table(racine)


# --- Configuration Côte d'Ivoire 2021 (modalités lues dans la collection le 23/12/2026) -------------------------

CIV_2021 = ConfigPays(
    enquete=EnqueteEhcvm("civ", 2021),
    codes={
        "region": ("AUTONOME D'ABIDJAN", "HAUT-SASSANDRA", "poro", "gbeke", "INDENIE-DJUABLIN", "tonkpi",
                   "yamoussoukro", "gontougo", "SAN-PEDRO", "kabadougou", "N'ZI", "marahoue", "SUD-COMOE",
                   "worodougou", "LÔH-DJIBOUA", "AGNEBY-TIASSA", "gÔh", "cavally", "bafing", "bagoue", "belier",
                   "bere", "bounkani", "folon", "gbÔkle", "GRANDS-PONTS", "guemon", "hambol", "iffou", "LA ME",
                   "nawa", "tchologo", "moronou"),
        "milieu": ("Urbain", "Rural"),
        "sexe": ("Masculin", "Féminin"),
        "lien": ("Chef de ménage", "Conjoint ( e )", "Fils, Fille", "Père, Mère", "Petit fils, petite fille",
                 "Grand-parents", "Frère, sœur", "Neveu/Nièce", "Autres Parents du CM/Conjoint",
                 "Personne non apparentée au CM/Conjoint", "Domestique ou parent du domestique"),
        "mstat": ("Célibataire", "Marié(e) monogame", "Marié(e) polygame", "Union libre", "Veuf(ve)", "Divorcé(e)",
                  "Séparé"),
        "csp": ("Cadre supérieur", "Cadre moyen/agent de maîtrise", "Ouvrier ou employé qualifié",
                "Ouvrier ou employé non qualifié", "Manœuvre, aide ménagère", "Stagiaire ou Apprenti rénuméré",
                "Stagiaire ou Apprenti non rénuméré",
                "Travailleur Familial contribuant pour une entreprise familial", "Travailleur pour compte propre",
                "Patron/Employeur"),
        "s02q16": ("1ére année", "2ème année", "3ème année", "4ème année", "5ème année", "6ème année", "7ème année",
                   "8ème année", "9ème année"),
    },
    sectins_public=("Etat/Collectivités locales", "Entreprise publique/ parapublique",
                    "Organisme international /Ambassade"),
    activ7j_chomage=("Chomeur", "TF cherchant emploi"),
    activ7j_inactif=("Inactif", "TF cherchant pas"),
    proprietaire=("Propriétaire avec titre ou acte de propriété", "Propriétaire sans titre ou acte de propriété",
                  "Copropriétaire avec titre ou acte", "Copropriétaire sans titre ni acte"),
    peche_charges=(TablePeche("s18_2_me", ("s18q08",)),
                   TablePeche("s18_3_me", ("s18q10", "s18q11", "s18q12", "s18q13"))),
    peche_ventes=(TablePeche("s18_4_me", ("s18q19",), "s18q19a__0", "s18q06_1"),
                  TablePeche("s18_5_me", ("s18q25",), "s18q25a__0", "s18q06_2")),
    # Issue #71 : ventes mensuelles × mois de saison (18.06), voir ConfigPays.peche_table_mois.
    peche_table_mois="s18_1_me",
    # Issue #91, Q477 a (01/01/2027) : parts du revenu qui reviennent au ménage ; hérité par SEN, MLI et CIV 2018.
    parts_du_menage=True,
    s15_libelles={
        1: "Don de céréales", 2: "Don de farines", 3: "Don de nourriture pour les élèves",
        4: "Nourriture contre travail", 5: "Supplément alimentaire", 6: "Travaux publics à haute intensité",
        7: "Transferts en cash", 8: "Programme de prise en charge des femmes", 9: "Soins pour les enfants",
        10: "Soutien à cause de la COVID", 11: "Don de moustiquaire", 12: "12", 13: "13", 14: "14",
    },
    s15_regles={7: "receptions", 10: "forfait", 6: "duree"},
    s15_montant_plein=frozenset({6}),
    fichier_baremes="baremes_transferts_publics_civ_2021.csv",
    deflateur="def_spa",
    # 02/01/2027 (#96, Q484 a) : composantes présentes dans le questionnaire CIV 2021 (même libellé qu'au SEN 2021).
    # Absentes du questionnaire CIV 2021 : les salaires versés s10q62d (les s10q62_b_* y décrivent l'effet de la
    # COVID-19 sur la main-d'œuvre : « Inchangé », « Dimuné », « Augmenté », pas des montants) et la main-d'œuvre
    # payée des parcelles (s16aq39c/41c/43c).
    # 02/01/2027 (Q503 a, décision de l'auteur) : non-résidents retirés comme au Sénégal (Q483 a), malgré leurs revenus
    # propres ; c'est le champ de TaxIneQ (ENV 2015 : résidents présents ou absents seulement). Hérité par CIV_2018.
    individus_residents=True,
    independants_frais_administratifs=True,
    salaires_nourriture=True,
    emploi_secondaire=True,
)



# --- Configuration Sénégal 2021 (modalités lues dans la collection ehcvm_senegal_2021 le 23/12/2026, A4 lot 5) ----
#
# hhid = grappe × 100 + menage (vérifié : identique à ``facteur_hhid`` par défaut, 7 120 ménages, hhid unique, un
# seul (grappe, menage) par vague — pas de panel). Toutes les tables lues par le builder CIV 2021 existent sous le
# même nom et avec les mêmes colonnes au Sénégal (s04b_me, s10b_me, s13_2_me, s11_me, s16b/s16d_me, s17_me,
# ehcvm_conso avec modep/coicop identiques).
# Pêche (lot 6, vérifié sur les 3 fichiers de métadonnées DDI + la collection) : le découpage en modules diffère
# de la CIV (5 modules s18_1..s18_5) mais la structure des questions est IDENTIQUE (mêmes numéros de question) :
# s18_1_me (7 120 lignes, 1 ligne/ménage) regroupe permis (s18q08__1..5), main d'œuvre (s18q10), glace (s18q11),
# carburant (s18q12), entretien pirogue (s18q13) — l'équivalent des s18_2_me/s18_3_me de la CIV ; s18_2_me
# (7 233 lignes, 1 ligne/espèce) porte les ventes de la SAISON HAUTE (s18q19/s18q19a__0, mêmes numéros que le
# s18q19/s18q19a__0 de s18_4_me en CIV) ; s18_3_me (7 197 lignes) porte les ventes de la SAISON BASSE
# (s18q25/s18q25a__0, comme s18_5_me en CIV). Donc PAS d'absence réelle de données de ventes — seulement une
# numérotation de fichiers différente, déjà implémentée ci-dessous.
SEN_PECHE_CHARGES = (
    TablePeche("s18_1_me", ("s18q08__1", "s18q08__2", "s18q08__3", "s18q08__4", "s18q08__5",
                            "s18q10", "s18q11", "s18q12", "s18q13")),
)
SEN_PECHE_VENTES = (
    TablePeche("s18_2_me", ("s18q19",), "s18q19a__0", "s18q06_1"),
    TablePeche("s18_3_me", ("s18q25",), "s18q25a__0", "s18q06_2"),
)
SEN_2021 = dataclasses.replace(
    CIV_2021,
    enquete=EnqueteEhcvm("sen", 2021),
    bornage_agricole=True,  # 24/12 : élevage −154,5 Md pondérés, cause non établie (voir le champ ConfigPays)
    # 24/12 (analyse SEN dons/élevage, décision de l'utilisateur) : lait transformé vendu s17q40 ajouté aux ventes,
    # achats d'animaux s17q09 sortis des charges (investissement en cheptel). Propre au SEN : CIV/MLI inchangés.
    elevage_lait_transforme=True,
    elevage_achats_animaux_en_charge=False,
    # 24/12 (décision A, analyse MLI) : propriétaires absents du registre rattachés au chef (journalisé). Effet SEN :
    # 0 ligne s10 (les 2 805 lignes s10b sans propriétaire sont vides : s10q15__0 NaN, marge nulle), 23 ventes
    # d'élevage (rev_i_agricoles −32,01 → −29,80 Md pondérés).
    proprietaire_hors_registre="chef",
    # 25/12 (décision de l'utilisateur) : dons en nature reçus dans rev_i_autres, par tête (séparés des salaires).
    # rev_i_autres 61,41 → 519,70 Md pondérés (4 481 ménages ; 449,06 Md au niveau ménage, 458,29 après partage
    # par hhsize sur les membres du registre : 830 ménages où registre ≠ hhsize, comme l'autoconsommation).
    dons_en_nature_dans_revenus=True,
    # 29/12 (Q329 a, décision de l'auteur) : pension alimentaire s05q08 = transfert privé, hors pensions.
    pension_alimentaire_en_transfert_prive=True,
    # 01/01/2027 (#96, matrice de couverture tbs-explorer) : composantes du questionnaire non lues jusque-là.
    independants_salaires_verses=True,
    independants_frais_administratifs=True,
    salaires_nourriture=True,
    emploi_secondaire=True,
    cultures_main_oeuvre=True,
    # 02/01/2027 (Q483 a, décision de l'auteur) : non-résidents retirés du tableau individuel (1 253 individus).
    individus_residents=True,
    codes={
        "region": ("dakar", "ziguinchor", "diourbel", "SAINT-LOUIS", "tambacounda", "kaolack", "thies", "louga",
                   "fatick", "kolda", "matam", "kaffrine", "kedougou", "sedhiou"),
        "milieu": ("Urbain", "Rural"),
        "sexe": ("Masculin", "Féminin"),
        "lien": ("Chef de ménage", "Conjoint ( e )", "Fils, Fille", "Père, Mère", "Petit fils, petite fille",
                 "Grand-parents", "Frère, sœur", "Neveu/Nièce", "Autres Parents du CM/Conjoint",
                 "Personne non apparentée au CM/Conjoint", "Domestique ou parent du domestique"),
        "mstat": ("Célibataire", "Marié(e) monogame", "Marié(e) polygame", "Union libre", "Veuf(ve)",
                  "Divorcé(e)", "Séparé(e)"),
        "csp": ("Cadre supérieur", "Cadre moyen/agent de maîtrise", "Ouvrier ou employé qualifié",
                "Ouvrier ou employé non qualifié", "Manœuvre, aide ménagère", "Stagiaire ou Apprenti rénuméré",
                "Stagiaire ou Apprenti non rénuméré",
                "Travailleur Familial contribuant pour une entreprise familial", "Travailleur pour compte propre",
                "Patron"),
        "s02q16": ("1ére année", "2ème année", "3ème année", "4ème année", "5ème année", "6ème année",
                   "7ème année", "8ème année", "9ème année", "10ème année"),
    },
    sectins_public=("Etat/Collectivités locales", "Entreprise publique/ parapublique",
                    "Organisme international /Ambassade"),
    activ7j_chomage=("Chomeur", "TF cherchant emploi"),
    activ7j_inactif=("Inactif", "TF cherchant pas"),
    proprietaire=("Propriétaire avec titre ou acte de propriété", "Propriétaire sans titre ou acte de propriété",
                  "Copropriétaire avec titre ou acte", "Copropriétaire sans titre ni acte"),
    # Lot 6 (structure vérifiée, voir le commentaire ci-dessus) : pêche calculée via s18_1/2/3_me, pas de table
    # déclarée absente.
    tables_absentes=frozenset(),
    peche_charges=SEN_PECHE_CHARGES,
    peche_ventes=SEN_PECHE_VENTES,
    s15_libelles={
        1: "Bourses de Sécurité Familiales", 2: "Cesarienne Gratuite", 3: "Dialyse Gratuite",
        4: "Don de céréales (mil, sorgho, maïs, blé)", 5: "Don de farines de céréales (semoule)",
        6: "Don de moustiquaire imprégnée", 7: "Don de nourriture pour les élèves à l'école",
        8: "Nourriture contre travail", 9: "Plan Sesame", 10: "Soins gratuits pour la VIH",
        11: "Soins gratuits pour la tuberculose", 12: "Soins gratuits pour le paludisme",
        13: "Soins gratuits pour les enfants de moins de 5 ans", 14: "Soutien à cause de la COVID-19",
        15: "Supplément alimentaire pour les enfants malnutrits",
        16: "Transferts en cash du gouvernement/ONG etc",
        17: "Travaux publics à haute intensité de main-d'oeuvre (Cash for work)",
    },
    s15_regles={},
    s15_montant_plein=frozenset(),
    fichier_baremes=None,
    deflateur="def_spa",
)

# --- Configuration Mali 2021 (modalités lues dans la collection ehcvm_mali_2021 le 24/12/2026, A4 lot 8a) ---------
#
# Ce qui DIFFÈRE de la CIV et du SEN (vérifié sur la collection, parquets lus par colonnes) :
# - hhid = grappe × 1000 + menage (et non × 100) : vérifié sur les 6 143 ménages d'ehcvm_welfare (100 % des lignes ;
#   0 % avec le facteur 100), hhid unique, un seul (grappe, menage) par ménage ; ehcvm_menage = ehcvm_welfare =
#   6 143 ménages, ehcvm_individu = 43 472 individus.
# - Pêche : la collection n'a AUCUNE table s18 (49 tables, aucune ``s18_*``). Les quatre tables du schéma CIV sont
#   déclarées absentes et le volet pêche est OMIS (0), journalisé dans :data:`JOURNAL_ABSENCES` — pas inventé.
# - Modalités codées par pays (décision du 24/12) : ``csp`` n'a que 9 modalités (pas d'« Ouvrier ou employé
#   qualifié »), donc code 3 = « Ouvrier ou employé non qualifié » au Mali (≠ CIV/SEN) ; ``mstat`` « séparé(e) » en
#   minuscule ; 9 régions ; ``s02q16`` 1re à 9e année. Ordre des tables = ordre des catégories du parquet MLI
#   (questionnaire), non recopié du SEN.
# - s15 : 16 programmes (libellés propres au Mali, dont 5 programmes d'aide humanitaire/État absents du SEN), codés
#   par ordre alphabétique des libellés comme le SEN ; AUCUN barème sourcé trouvé pour le Mali (ni dans ce dépôt,
#   ni dans openfisca-mali) : bénéficiaires journalisés, montants NaN (:data:`JOURNAL_S15`).
# - Déflateur : la colonne ``m10`` de l'esquisse du lot 6 N'EXISTE PAS ; ehcvm_welfare MLI porte ``def_spa`` et
#   ``def_temp_prix2021m10`` (informatif seulement : dtot est pris nominal).
MLI_2021 = dataclasses.replace(
    CIV_2021,
    enquete=EnqueteEhcvm("mli", 2021),
    facteur_hhid=1000,
    # 24/12 : bornage ACTIVÉ, décidé sur les données MLI (motif différent du SEN) : avant bornage, l'élevage vaut
    # +536,3 Md pondérés, dont +455,6 Md (85 %) pour UN ménage (grappe 478, ménage 8 : ventes de lait s17q35 =
    # 1 050 000 FCFA × s17q30 × 30 → marge 377,7 M FCFA, 217 × sa consommation annuelle dtot = 1,74 M) et +31,2 Md
    # pour un autre (grappe 1247, ménage 9 : 100 M FCFA pour 30 bovins vendus, 85 × dtot) — montants implausibles
    # (erreur d'unité probable, non prouvée). Voir test_mli_2021_agricoles_ordres_de_grandeur.
    bornage_agricole=True,
    # 24/12 (décisions A-D de l'utilisateur, analyse MLI ; un changement à la fois, effets en Md FCFA pondérés) :
    # A. 130 lignes s10 et 194 ventes agricoles à propriétaire absent du registre rattachées au chef : indépendants
    #    taxés −7,45 → −75,93, non taxés 420,56 → 403,39 ; cultures 40,25 → 49,77 ; élevage brut 536,32 → 539,13,
    #    borné 89,77 → 92,58.
    # B. s10q49 neutralisé quand = s10q47 > 0 et s10q48 = 0 (114 lignes) : taxés −75,93 → −30,97, non taxés → 451,62.
    # C. lait > 2000 l/animal/jour (s17q31a) lu en annuel : 2 lignes (478/8, 118/5 : montants annuels saisis « par
    #    jour », multiples exacts de 365). Seuil d'abord fixé à 50 (15 lignes) puis porté à 2000 le 24/12 : 13 des 15
    #    lignes au-delà de 50 l ont un prix implicite journalier plausible (≈ 400-500 FCFA/l).
    # D. lait transformé s17q40 (+0,19 Md). Après A-D : élevage brut 68,11, borné 56,20 ; rev_i_agricoles 105,97.
    # Bornage MAINTENU (décision ultérieure) : il ne retire plus que 11,9 Md.
    proprietaire_hors_registre="chef",
    s10_doublon_matieres_neutralise=True,
    elevage_lait_seuil_annuel=2000.0,
    elevage_lait_transforme=True,
    # 25/12 (décision de l'utilisateur ; règle du do-file 2011 2b-gen-inc-data.do l. 617-709) : dons en nature
    # reçus dans rev_i_autres, par tête. rev_i_autres 33,11 → 551,37 Md pondérés (4 725 ménages).
    dons_en_nature_dans_revenus=True,
    # 02/01/2027 (#96, Q484 a) : les cinq composantes, toutes présentes (libellés identiques au SEN 2021) ; les trois
    # premières viennent de CIV_2021. Non-résidents (Q483 a) : aucun au Mali 2021 (option sans effet, posée pour
    # la règle commune).
    independants_salaires_verses=True,
    cultures_main_oeuvre=True,
    individus_residents=True,
    codes={
        "region": ("Kayes", "Koulikoro", "Sikasso", "Segou", "Mopti", "Tombouctou", "Gao", "Kidal", "Bamako"),
        "milieu": ("Urbain", "Rural"),
        "sexe": ("Masculin", "Féminin"),
        "lien": ("Chef de ménage", "Conjoint ( e )", "Fils, Fille", "Père, Mère", "Petit fils, petite fille",
                 "Grand-parents", "Frère, sœur", "Neveu/Nièce", "Autres Parents du CM/Conjoint",
                 "Personne non apparentée au CM/Conjoint", "Domestique ou parent du domestique"),
        "mstat": ("Célibataire", "Marié(e) monogame", "Marié(e) polygame", "Union libre", "Veuf(ve)",
                  "Divorcé(e)", "séparé(e)"),
        "csp": ("Cadre supérieur", "Cadre moyen/agent de maîtrise", "Ouvrier ou employé non qualifié",
                "Manœuvre, aide ménagère", "Stagiaire ou Apprenti rénuméré", "Stagiaire ou Apprenti non rénuméré",
                "Travailleur Familial contribuant pour une entreprise familial", "Travailleur pour compte propre",
                "Patron"),
        "s02q16": ("1ére année", "2ème année", "3ème année", "4ème année", "5ème année", "6ème année",
                   "7ème année", "8ème année", "9ème année"),
    },
    sectins_public=("Etat/Collectivités locales", "Entreprise publique/ parapublique",
                    "Organisme international /Ambassade"),
    activ7j_chomage=("Chomeur", "TF cherchant emploi"),
    activ7j_inactif=("Inactif", "TF cherchant pas"),
    proprietaire=("Propriétaire avec titre ou acte de propriété", "Propriétaire sans titre ou acte de propriété",
                  "Copropriétaire avec titre ou acte", "Copropriétaire sans titre ni acte"),
    tables_absentes=frozenset({"s18_2_me", "s18_3_me", "s18_4_me", "s18_5_me"}),
    s15_libelles={
        1: "Don (achat) des instruments de musique", 2: "Don de céréales", 3: "Don de farines de céréales",
        4: "Don de moustiquaire imprégnée", 5: "Don de nourriture pour les élèves",
        6: "Don des couvertures, des tentes", 7: "Nourriture contre travail",
        8: "Prise en charge des rencontres tripartites", 9: "Prises en charge des dépenses du mois de solidarité",
        10: "Programme de prise en charge des femmes enceintes", 11: "Provisions pour la restauration",
        12: "Soins pour les enfants de moins de 5 ans", 13: "Soutien à cause de la COVID-19",
        14: "Supplément alimentaire pour les enfants malnutrits", 15: "Transferts en cash du gouvernement/ONG",
        16: "Travaux publics à haute intensité de main-d'oeuvre",
    },
    s15_regles={},
    s15_montant_plein=frozenset(),
    fichier_baremes=None,
    deflateur="def_spa",
)

CIV_2021 = dataclasses.replace(CIV_2021, etablissements_sante_publics=(
    "chu", "CHR(y compris hôpital de police, militaire)", "Hôpital Général", "Centre de santé urbain",
    "centre de santé rural/dispensaire rural", "Autre public"))
SEN_2021 = dataclasses.replace(SEN_2021, etablissements_sante_publics=(
    "Hôpital national", "Hôpital régional (y compris hôpital de police, militaire)", "Centre de santé",
    "Poste de santé", "Case de santé", "Autre public (y compris maternite rurale)",
    "Autre public( Y compris maternite rural)"))
MLI_2021 = dataclasses.replace(MLI_2021, etablissements_sante_publics=(
    "Hôpital national (CHU)", "Hôpital régional (y compris hôpital de police, militaire)",
    "Centre de Santé de Référence (CSRéf)", "Centre de Santé Communautaire (CSCOM)",
    "Dispensaire/Maternité/infirmerie", "Autre public"))

CONFIGS = {("civ", 2021): CIV_2021, ("sen", 2021): SEN_2021, ("mli", 2021): MLI_2021}

CONSULTATIONS_PAR_AN_PAR_EPISODE_30_JOURS = 12
"""Annualisation des consultations publiques (``s03q05``/``s03q07`` portent sur les 30 derniers jours) : × 12.
Décision de l'auteur Q249 a, 28/12 : pratique courante pour un rappel de 30 jours (méthode Q221, issue #62).
L'enquête ne compte qu'un épisode (la première consultation) sur 30 jours ; × 12 suppose ce rythme constant sur
l'année."""

COLONNES_SANTE = ["cov_i_sante_consult_publiques", "cov_i_sante_hospit_publiques"]
"""Colonnes facultatives de recours aux soins publics, ajoutées après :data:`~.socle.COLONNES_INC`.

Noms de 32 caractères au plus (limite Stata) : ``to_stata`` tronquerait un nom plus long, que le chargeur ne
retrouverait plus (la santé vaudrait alors 0 sans erreur)."""


# --- Outils -------------------------------------------------------------------------------------------------------

def coder(serie, modalites, nom=""):
    """Code 1-indexé par table EXPLICITE (rang dans ``modalites`` + 1), NaN conservé, float64.

    Arrête si une modalité observée n'est pas dans la table (rien n'est codé en silence)."""
    valeurs = serie.astype("object")
    inconnues = set(valeurs.dropna().unique()) - set(modalites)
    if inconnues:
        raise ModaliteInconnue(f"{nom} : modalités absentes de la table explicite : {sorted(map(str, inconnues))}")
    carte = {m: float(i + 1) for i, m in enumerate(modalites)}
    return valeurs.map(carte).astype("float64")


def _journaliser_absence(config, volet, message):
    JOURNAL_ABSENCES.setdefault((config.enquete.pays, config.enquete.millesime), {})[volet] = message
    LOG.warning("%s : %s", volet, message)


# --- Démographie, consommation, logement, autoconsommation --------------------------------------------------------

def numero_membre(config, serie):
    """Numéro de membre ; négatif (``-999999999``) mis à manquant si ``config.numeros_membre_negatifs_manquants``."""
    if not config.numeros_membre_negatifs_manquants:
        return serie
    return serie.where(~(serie.astype("float64") < 0))


def demographie(config, dossier):
    """Identifiants, poids, démographie et ménage, restreints au périmètre ``ehcvm_welfare``."""
    cle = ["grappe", "menage", "vague"]
    ind = table(dossier, config.t("ehcvm_individu"),
                ["hhid", "grappe", "menage", "vague", "numind", "hhweight", "age", "sexe", "lien", "mstat",
                 "region", "milieu", "csp", "sectins", "activ7j"]
                + (["resid"] if config.individus_residents else []))
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid", "hhsize", "dtot"])
    base = ind.merge(wel, on="hhid", how="inner", validate="m:1")
    if config.individus_residents:
        resident = base["resid"].astype("string") == config.oui
        _journaliser_correction(config, "non_residents_exclus", int((~resident).sum()), float((~resident).sum()),
                                float(base.loc[~resident, "hhweight"].astype("float64").sum()))
        base = base[resident.to_numpy()].reset_index(drop=True)

    col_m = config.colonne_membre
    s01 = table(dossier, config.t("s01_me"), cle + [col_m, "s01q22", "s01q23", "s01q29", "s01q30"]) \
        .rename(columns={col_m: "membres__id"})
    s02 = table(dossier, config.t("s02_me"), cle + [col_m, "s02q09", "s02q16"]).rename(columns={col_m: "membres__id"})
    s04b = table(dossier, config.t(config.racine_s04),
                 cle + [col_m, "s04q38", "s04q43", "s04q43_unite", "s04q45", "s04q45_unite", "s04q47",
                        "s04q47_unite"] + (["s04q49", "s04q49_unite"] if config.salaires_nourriture else [])
                 ).rename(columns={col_m: "membres__id"})
    modules = s01.merge(s02, on=cle + ["membres__id"], how="outer", validate="1:1")
    modules = modules.merge(s04b, on=cle + ["membres__id"], how="outer", validate="1:1")
    base = base.merge(modules, left_on=cle + ["numind"], right_on=cle + ["membres__id"], how="left",
                      validate="1:1")

    def code(variable):
        return coder(base[variable], config.codes[variable], variable)

    out = pd.DataFrame(index=base.index)
    for c in ["hhid", "grappe", "menage", "vague", "numind"]:
        out[c] = base[c]
    out["hh_id"] = base["hhid"].astype("int64").astype(str)
    out["pers_id"] = out["hh_id"] + base["numind"].astype("int64").astype(str).str.zfill(2)
    out["pond_i"] = base["hhweight"].astype("float64")
    out["cov_m_taille"] = base["hhsize"].astype("float64")
    out["cov_m_region"] = code("region")
    out["cov_m_urbain_rural"] = code("milieu")
    out["cov_i_age"] = base["age"].astype("float64")
    out["cov_i_sexe"] = code("sexe")
    out["cov_i_lien_cm"] = code("lien")
    out["cov_i_statut_matrimonial"] = code("mstat")
    out["cov_i_cadre"] = code("csp")

    out["cov_i_no_pere"] = numero_membre(config, base["s01q23"]).where(base["s01q22"] == config.oui)
    out["cov_i_no_mere"] = numero_membre(config, base["s01q30"]).where(base["s01q29"] == config.oui)
    out["cov_i_classe_frequente"] = code("s02q16")
    out["cov_i_type_ecole"] = np.where(
        base["s02q09"].isna(), np.nan, np.where(base["s02q09"] == config.ecole_publique, 1.0, 0.0)
    )

    public = base["sectins"].isin(list(config.sectins_public))
    out["cov_i_secteur_publique_prive"] = np.where(base["sectins"].isna(), np.nan, np.where(public, 1.0, 0.0))
    cotise = base["s04q38"] == config.oui
    formel = public | cotise.fillna(False)
    a_un_emploi = base["sectins"].notna()
    out["cov_i_secteur_formel_informel"] = np.where(a_un_emploi, np.where(formel, 1.0, 0.0), np.nan)

    activ7j = base["activ7j"]
    hors_champ = activ7j.isna() | (activ7j == config.activ7j_hors_champ)
    out["cov_i_chomage"] = np.where(hors_champ, np.nan,
                                     np.where(activ7j.isin(list(config.activ7j_chomage)), 1.0, 0.0))
    out["cov_i_inactif"] = np.where(hors_champ, np.nan,
                                     np.where(activ7j.isin(list(config.activ7j_inactif)), 1.0, 0.0))

    for colonne in ["cov_i_categorie_CGU", "cov_i_secteur_calage", "cov_i_secteur_activite"]:
        out[colonne] = np.nan

    out["_salaire_total"] = annualiser(base["s04q43"], base["s04q43_unite"]) \
        + annualiser(base["s04q45"], base["s04q45_unite"]) \
        + annualiser(base["s04q47"], base["s04q47_unite"])
    if config.salaires_nourriture:
        nourriture = annualiser(base["s04q49"], base["s04q49_unite"])
        salarie = base["s04q43"].notna()  # seuls les salariés passent dans les colonnes de salaires
        _journaliser_correction(config, "salaires_nourriture", int(((nourriture > 0) & salarie).sum()),
                                float(nourriture[salarie].sum()),
                                float((nourriture * out["pond_i"])[salarie].sum()))
        out["_salaire_total"] = out["_salaire_total"] + nourriture
    out["_salaire_formel"] = formel
    out["_a_un_salaire"] = base["s04q43"].notna()
    return out


def consommation(config, dossier, demo):
    """``cov_m_conso`` = ``dtot`` d'``ehcvm_welfare``, tel quel, annuel ; ``cov_i_conso`` = ``dtot / hhsize``.

    Aucun déflateur appliqué ici (ni spatial ni temporel). Le ``dtot`` publié en tient déjà compte selon la vague :
    EHCVM 2018 du Sénégal, ``dtot`` = Σ ``depan`` d'``ehcvm_conso`` hors code 152 (repas de fêtes et cérémonies)
    / ``def_temp`` (déflateur temporel du producteur), loyer imputé et valeur d'usage des durables compris
    (8 427,7 Md FCFA pondérés ; composition : ``revenus_depuis_depense.consommation_agregat_enquete``). C'est le
    revenu disponible du scénario SEN 2018 (Q347 a)."""
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid", "hhsize", "dtot"])
    m = demo[["hhid"]].merge(wel, on="hhid", how="left", validate="m:1")
    cov_m_conso = m["dtot"].astype("float64")
    return cov_m_conso, cov_m_conso / m["hhsize"].astype("float64")


def _agreger_conso_par_menage(config, dossier, modep, coicop=None):
    """``coicop`` absente de ``ehcvm_conso`` en 2018 (voir docstring du module) : colonne lue seulement si un
    filtre ``coicop`` est demandé (``coicop is not None``), jamais en 2018 où toutes les lignes ``Autoconso`` sont
    déjà alimentaires."""
    colonnes = ["hhid", "modep", "depan"] + (["coicop"] if coicop is not None else [])
    c = table(dossier, config.t("ehcvm_conso"), colonnes)
    c = c[c["modep"].astype("string") == modep]
    if coicop is not None:
        c = c[c["coicop"].astype("string") == coicop]
    return c.groupby("hhid")["depan"].sum()


def _par_tete(config, dossier, demo, par_menage):
    wel = table(dossier, config.t("ehcvm_welfare"), ["hhid", "hhsize"])
    mw = demo[["hhid"]].merge(wel, on="hhid", how="left", validate="m:1")
    total = mw["hhid"].map(par_menage).fillna(0.0)
    return (total / mw["hhsize"].astype("float64")).to_numpy()


def logement(config, dossier, demo):
    """``cov_m_proprietaire`` (s11q04) et ``rev_i_loyers_imputes`` (loyer imputé d'``ehcvm_conso``, par tête)."""
    s11 = table(dossier, config.t("s11_me"), ["grappe", "menage", "vague", "s11q04"])
    s11["hhid"] = s11["grappe"].astype("int64") * config.facteur_hhid + s11["menage"].astype("int64")
    proprietaire = s11["s11q04"].astype("string").isin(list(config.proprietaire))
    occupation = s11[["hhid"]].copy()
    occupation["cov_m_proprietaire"] = np.where(s11["s11q04"].isna(), np.nan, np.where(proprietaire, 1.0, 0.0))
    m = demo[["hhid"]].merge(occupation, on="hhid", how="left", validate="m:1")
    loyer = _agreger_conso_par_menage(config, dossier, config.modep_loyer_impute)
    return m["cov_m_proprietaire"].to_numpy(), _par_tete(config, dossier, demo, loyer)


def dons_en_nature(config, dossier, demo):
    """Dons en nature reçus (``modep_don`` d'``ehcvm_conso``), par tête ; journalisés si l'option est active."""
    dons = _agreger_conso_par_menage(config, dossier, config.modep_don)
    par_tete = _par_tete(config, dossier, demo, dons)
    if config.dons_en_nature_dans_revenus:
        poids = demo["pond_i"].astype("float64").to_numpy()
        _journaliser_correction(config, "dons_en_nature", int((dons != 0).sum()), float(par_tete.sum()),
                                float(np.nansum(par_tete * poids)))
    return par_tete


COLONNES_EMPLOI_SECONDAIRE = ("s04q58", "s04q60", "s04q62", "s04q64")
"""Revenu, primes, avantages et nourriture de l'emploi secondaire salarié (section 4C), chacun avec son unité."""


def emploi_secondaire(config, dossier, demo):
    """Revenu annuel de l'emploi secondaire (:data:`COLONNES_EMPLOI_SECONDAIRE`) aligné sur ``demo`` ; journalisé."""
    cle = ["grappe", "menage", "vague"]
    col_m = config.colonne_membre
    c = table(dossier, config.t(config.racine_s04c),
              cle + [col_m] + [x for q in COLONNES_EMPLOI_SECONDAIRE for x in (q, f"{q}_unite")])
    c = c.rename(columns={col_m: "numind"})
    c["montant"] = sum(annualiser(c[q], c[f"{q}_unite"]) for q in COLONNES_EMPLOI_SECONDAIRE)
    m = demo[cle + ["numind", "pond_i"]].merge(c[cle + ["numind", "montant"]], on=cle + ["numind"], how="left",
                                                validate="1:1")
    montant = m["montant"].fillna(0.0)
    _journaliser_correction(config, "emploi_secondaire", int((montant > 0).sum()), float(montant.sum()),
                            float((montant * m["pond_i"]).sum()))
    return montant.to_numpy()


def autoconsommation(config, dossier, demo):
    """``rev_i_autoconsommation`` : autoconsommation alimentaire d'``ehcvm_conso``, par tête."""
    auto = _agreger_conso_par_menage(config, dossier, config.modep_autoconso, coicop=config.coicop_autoconso)
    return _par_tete(config, dossier, demo, auto)


# --- Corrections optionnelles (journalisées) -----------------------------------------------------------------------

def _journaliser_correction(config, nom, lignes, montant, montant_pondere, cumuler=False, **autres):
    """Inscrit une correction dans :data:`JOURNAL_CORRECTIONS` (remplace l'entrée, ou l'augmente si ``cumuler``)."""
    journal = JOURNAL_CORRECTIONS.setdefault((config.enquete.pays, config.enquete.millesime), {})
    if not cumuler:
        journal.pop(nom, None)
    entree = journal.setdefault(nom, {"lignes": 0, "montant": 0.0, "montant_pondere": 0.0})
    entree["lignes"] += int(lignes)
    entree["montant"] += float(montant)
    entree["montant_pondere"] += float(montant_pondere)
    for cle, valeur in autres.items():
        entree[cle] = entree.get(cle, 0) + valeur
    LOG.info("%s : %s", nom, entree)


def _marge(config, demo, volet, ids, ventes_items, charges_menage, borne):
    """:func:`socle.marge_attribuee` avec l'option ``marge_residuelle`` du pays ; journalise le résidu (ménages,
    montant, montant pondéré par le poids du ménage) sous ``residu_marge_<volet>``, qu'il soit perdu ou réparti."""
    journal = {}
    resultat = marge_attribuee(ids, ventes_items, charges_menage, demo, borne, _rattacheur(config, demo, volet),
                               residu=config.marge_residuelle, journal=journal)
    reste = journal["residu_par_menage"]
    poids = demo.drop_duplicates(subset=ids).set_index(ids)["pond_i"].astype("float64")
    _journaliser_correction(config, f"residu_marge_{volet}", journal["menages"], journal["residu"],
                            float((reste * poids.reindex(reste.index)).sum()),
                            reparti=int(config.marge_residuelle == "tete"))
    return resultat


def _rattacheur(config, demo, volet):
    """Fonction ``(lignes, colonnes) -> lignes`` qui remplace le ``numind`` des propriétaires absents du registre
    (``demo``) par celui du chef de ménage, et journalise lignes et montants (``colonnes`` sommées) sous
    ``hors_registre_<volet>`` ; ``None`` si le pays garde la règle CIV (``proprietaire_hors_registre is None``)."""
    if config.proprietaire_hors_registre is None:
        return None
    if config.proprietaire_hors_registre != "chef":
        raise ValueError(f"proprietaire_hors_registre inconnu : {config.proprietaire_hors_registre!r}")
    JOURNAL_CORRECTIONS.setdefault((config.enquete.pays, config.enquete.millesime), {}).pop(
        f"hors_registre_{volet}", None)
    cle = ["grappe", "menage", "vague"]
    code_chef = float(config.codes["lien"].index(config.chef_de_menage) + 1)
    chefs = demo.loc[demo["cov_i_lien_cm"] == code_chef, cle + ["numind"]].rename(columns={"numind": "_chef"})
    membres = demo[cle + ["numind"]].drop_duplicates().assign(_ok=1)
    poids = demo[cle + ["pond_i"]].drop_duplicates(subset=cle)

    def rattacher(lignes, colonnes):
        lignes = lignes.reset_index(drop=True)
        hors = lignes[cle + ["numind"]].merge(membres, on=cle + ["numind"], how="left")["_ok"].isna().to_numpy()
        if not hors.any():
            _journaliser_correction(config, f"hors_registre_{volet}", 0, 0.0, 0.0, cumuler=True, sans_chef=0)
            return lignes
        cibles = lignes.loc[hors, cle].merge(chefs, on=cle, how="left", validate="m:1")
        cibles = cibles.merge(poids, on=cle, how="left")
        chef = cibles["_chef"].to_numpy(dtype="float64")
        montant = lignes.loc[hors, colonnes].astype("float64").sum(axis=1).to_numpy()
        avec_chef = ~np.isnan(chef)
        index_hors = np.flatnonzero(hors)
        lignes.loc[index_hors[avec_chef], "numind"] = chef[avec_chef].astype("int64")
        _journaliser_correction(
            config, f"hors_registre_{volet}", int(avec_chef.sum()), montant[avec_chef].sum(),
            (montant * cibles["pond_i"].to_numpy(dtype="float64"))[avec_chef].sum(),
            cumuler=True, sans_chef=int((~avec_chef).sum()))
        return lignes
    return rattacher


# --- Part du revenu qui revient au ménage (issue #91) ------------------------------------------------------------

def part_en_pourcentage(serie):
    """Part (0 à 1) lue d'une modalité « 75% », « 75% (3/4) », « 0% » (``s17q20``) ; manquante ou illisible : 1."""
    nombre = serie.astype("object").astype("string").str.extract(r"^\s*(\d+(?:[.,]\d+)?)\s*%", expand=False)
    return (pd.to_numeric(nombre.str.replace(",", "."), errors="coerce") / 100.0).fillna(1.0).astype("float64")


def part_par_tranche(serie):
    """Part (0 à 1) au centre de la tranche de ``s10q22`` : « Moins de 25% » 0,125, « Entre 25 & 50% » 0,375,
    « Entre 50 & 75% » 0,625, « Plus de 75% » 0,875 (« &amp; » de la collection accepté) ; manquante : 1."""
    texte = serie.astype("object").astype("string").str.replace("&amp;", "&", regex=False).str.strip()
    nombres = texte.str.extractall(r"(\d+)")[0].astype("float64").groupby(level=0).agg(list)
    part = pd.Series(np.nan, index=serie.index, dtype="float64")
    for i, valeurs in nombres.items():
        libelle = texte.loc[i].lower()
        if libelle.startswith("moins") and len(valeurs) == 1:
            part.loc[i] = valeurs[0] / 200.0
        elif libelle.startswith("plus") and len(valeurs) == 1:
            part.loc[i] = (valeurs[0] + 100.0) / 200.0
        elif libelle.startswith("entre") and len(valeurs) == 2:
            part.loc[i] = (valeurs[0] + valeurs[1]) / 200.0
        else:
            raise ValueError(f"modalité de part par tranche inconnue : {serie.loc[i]!r}")
    return part.fillna(1.0)


def _journaliser_part(config, volet, avant, apres, poids):
    """Journalise sous ``part_menage_<volet>`` les lignes dont la part retire un montant, et le montant retiré."""
    retire = np.asarray(avant, dtype="float64") - np.asarray(apres, dtype="float64")
    touche = retire != 0
    _journaliser_correction(config, f"part_menage_{volet}", int(touche.sum()), float(retire[touche].sum()),
                            float((retire * np.asarray(poids, dtype="float64"))[touche].sum()))


def _poids_lignes(config, dossier, lignes, cle):
    return lignes[cle].merge(table(dossier, config.t("ehcvm_welfare"), cle + ["hhweight"]), on=cle,
                             how="left")["hhweight"].astype("float64").fillna(0.0).to_numpy()


# --- Indépendants (s10) -------------------------------------------------------------------------------------------

def independants(config, dossier, demo, journal=None):
    """``rev_i_independants_taxe``/``_Ntaxe`` (s10b) : marge du mois × mois d'activité − patente − taxes, bornée
    par la consommation, attribuée au propriétaire 1 ; taxe si NIF, RC ou patente > 0."""
    cle = ["grappe", "menage", "vague"]
    b = table(dossier, config.t(config.racine_s10),
              cle + ["s10q15__0", "s10q46", "s10q47", "s10q48", "s10q49", "s10q50", "s10q51", "s10q52", "s10q53",
                     "s10q54", "s10q55", "s10q56", "s10q58", "s10q59", "s10q30", "s10q31"]
              + (["s10q22"] if config.parts_du_menage else [])
              + ([f"s10q62d_{i}" for i in range(1, 5)] if config.independants_salaires_verses else [])
              + (["s10q57"] if config.independants_frais_administratifs else []))
    wel = table(dossier, config.t("ehcvm_welfare"), cle + ["dtot"])

    def z(colonne):
        return b[colonne].astype("float64").fillna(0.0)

    matieres = z("s10q49")
    if config.s10_doublon_matieres_neutralise:
        doublon = (matieres == z("s10q47")) & (matieres > 0) & (z("s10q48") == 0)
        poids_l = b[cle].merge(table(dossier, config.t("ehcvm_welfare"), cle + ["hhweight"]), on=cle,
                               how="left")["hhweight"].astype("float64").fillna(0.0).to_numpy()
        _journaliser_correction(config, "doublon_s10q49", int(doublon.sum()), matieres[doublon].sum(),
                                (matieres * poids_l)[doublon.to_numpy()].sum())
        matieres = matieres.where(~doublon, 0.0)
    revenu_mensuel = z("s10q46") + z("s10q48") + z("s10q50") \
        - z("s10q47") - matieres - z("s10q51") - z("s10q52") - z("s10q53") - z("s10q54")
    actif = b["s10q58"] == config.oui
    nb_mois = b["s10q59"].astype("float64")
    nb_mois = nb_mois.where(nb_mois.notna(), np.where(actif, 12.0, 0.0))
    if config.independants_salaires_verses:
        salaires = sum(z(f"s10q62d_{i}") for i in range(1, 5))
        retire = (salaires * nb_mois).to_numpy()
        _journaliser_correction(config, "salaires_verses_independants", int((retire > 0).sum()), retire.sum(),
                                (retire * _poids_lignes(config, dossier, b, cle)).sum())
        revenu_mensuel = revenu_mensuel - salaires
    net_annuel = revenu_mensuel * nb_mois - z("s10q55") - z("s10q56")
    if config.independants_frais_administratifs:
        frais = z("s10q57").to_numpy()
        _journaliser_correction(config, "frais_administratifs_independants", int((frais > 0).sum()), frais.sum(),
                                (frais * _poids_lignes(config, dossier, b, cle)).sum())
        net_annuel = net_annuel - frais
    if config.parts_du_menage:
        part = part_par_tranche(b["s10q22"])
        avant = net_annuel
        net_annuel = net_annuel * part.to_numpy()
        _journaliser_part(config, "independants", avant, net_annuel, _poids_lignes(config, dossier, b, cle))

    dtot = b[cle].merge(wel, on=cle, how="left")["dtot"].astype("float64").to_numpy()
    net_annuel = borner_par_conso(net_annuel.to_numpy(), dtot, f"independants_{config.enquete.millesime}",
                                  journal=journal)
    taxe = (b["s10q30"] == config.oui) | (b["s10q31"] == config.oui) | (z("s10q55") > 0)

    b = b.copy()
    b["numind"] = numero_membre(config, b["s10q15__0"])
    b["net_taxe"] = np.where(taxe, net_annuel, 0.0)
    b["net_ntaxe"] = np.where(taxe, 0.0, net_annuel)
    avec_proprietaire = b.dropna(subset=["numind"]).copy()
    avec_proprietaire["numind"] = avec_proprietaire["numind"].astype("int64")
    rattacher = _rattacheur(config, demo, "independants")
    if rattacher is not None:
        avec_proprietaire = rattacher(avec_proprietaire, ["net_taxe", "net_ntaxe"])
    non_apparies = int(b["numind"].isna().sum())

    cles = demo[cle + ["numind"]].drop_duplicates()
    jointes = avec_proprietaire.merge(cles.assign(_ok=1), on=cle + ["numind"], how="left")
    non_apparies += int(jointes["_ok"].isna().sum())
    agg = jointes[jointes["_ok"] == 1].groupby(cle + ["numind"])[["net_taxe", "net_ntaxe"]].sum().reset_index()
    jointure = demo[cle + ["numind"]].merge(agg, on=cle + ["numind"], how="left", validate="1:1")
    return (jointure["net_taxe"].fillna(0.0).to_numpy(), jointure["net_ntaxe"].fillna(0.0).to_numpy(), len(b),
            non_apparies)


COLONNE_CHIFFRE_AFFAIRES = "cov_i_chiffre_affaires"
"""Colonne facultative : chiffre d'affaires annuel des non-salariés formels (assiette de l'impôt synthétique, #59)."""


COLONNE_ACTIVITE_COMMERCIALE = "cov_i_activite_commerciale"
"""Colonne facultative (0/1) : activité principale de commerce des non-salariés formels (taux « commerce » de la TCE et
de la TEE ivoiriennes, #59, Q271 a)."""

BRANCHE_COMMERCE = "Commerce de gros"
"""Début du libellé de la modalité 6 de ``s10q17a`` (« Commerce de gros, détail et réparation de vehicules et
d'autres moyens de locomotion ») ; hôtellerie-restauration (modalité 7) reste en « autres activités » (Q271 a)."""


def est_commerce(branche):
    """Branche ``s10q17a`` (libellé, ou code 6 si les étiquettes ne sont pas converties) = commerce."""
    libelle = branche.astype("object").astype(str)
    return libelle.str.startswith(BRANCHE_COMMERCE) | (pd.to_numeric(branche.astype("object"), errors="coerce") == 6)


def _entreprises_formelles(config, dossier, demo):
    """Entreprises de la section 10 : clé, ``numind`` du propriétaire 1 (rattaché), ``ca`` (0 hors formelles) et
    ``commerce`` (branche ``s10q17a``)."""
    cle = ["grappe", "menage", "vague"]
    b = table(dossier, config.t(config.racine_s10),
              cle + ["s10q15__0", "s10q17a", "s10q46", "s10q48", "s10q50", "s10q55", "s10q58", "s10q59", "s10q30",
                     "s10q31"])

    def z(colonne):
        return b[colonne].astype("float64").fillna(0.0)

    actif = b["s10q58"] == config.oui
    nb_mois = b["s10q59"].astype("float64")
    nb_mois = nb_mois.where(nb_mois.notna(), np.where(actif, 12.0, 0.0))
    taxe = (b["s10q30"] == config.oui) | (b["s10q31"] == config.oui) | (z("s10q55") > 0)
    b = b.copy()
    b["ca"] = np.where(taxe, ((z("s10q46") + z("s10q48") + z("s10q50")) * nb_mois).clip(lower=0.0), 0.0)
    b["formelle"] = taxe.astype(bool)
    b["commerce"] = est_commerce(b["s10q17a"]).to_numpy()
    b["numind"] = numero_membre(config, b["s10q15__0"])
    lignes = b.dropna(subset=["numind"]).copy()
    lignes["numind"] = lignes["numind"].astype("int64")
    rattacher = _rattacheur(config, demo, "chiffre_affaires")
    if rattacher is not None:
        lignes = rattacher(lignes, ["ca"])
    return lignes


def chiffre_affaires_independants(config, dossier, demo):
    """``cov_i_chiffre_affaires`` aligné sur ``demo`` (issue #59, Q254 b) : ventes du dernier mois (``s10q46`` +
    ``s10q48`` + ``s10q50``) x mois d'activité (``s10q59`` ; 12 si manquant et entreprise active, comme
    :func:`independants`), sommées sur les seules entreprises formelles (même règle que ``rev_i_independants_taxe`` :
    NIF ``s10q30``, RC ``s10q31`` ou patente ``s10q55`` > 0), attribuées au propriétaire 1 (rattachement au chef du
    pays si configuré) ; 0 ailleurs. Non borné par la consommation (le bornage porte sur le revenu net)."""
    cle = ["grappe", "menage", "vague"]
    lignes = _entreprises_formelles(config, dossier, demo)
    agg = lignes.groupby(cle + ["numind"])["ca"].sum().reset_index()
    jointure = demo[cle + ["numind"]].merge(agg, on=cle + ["numind"], how="left", validate="1:1")
    return jointure["ca"].fillna(0.0).to_numpy()


def activite_commerciale_independants(config, dossier, demo):
    """``cov_i_activite_commerciale`` (0/1) aligné sur ``demo`` (#59, Q271 a) : 1 si la personne possède une
    entreprise formelle de la branche commerce (``s10q17a`` modalité 6, :data:`BRANCHE_COMMERCE`) et que ses
    entreprises formelles de commerce font au moins la moitié de son chiffre d'affaires formel (activité principale ;
    à chiffre d'affaires nul, la présence d'une entreprise de commerce suffit) ; 0 ailleurs."""
    cle = ["grappe", "menage", "vague"]
    lignes = _entreprises_formelles(config, dossier, demo)
    lignes = lignes[lignes["formelle"]].copy()
    lignes["ca_commerce"] = lignes["ca"].where(lignes["commerce"], 0.0)
    agg = lignes.groupby(cle + ["numind"]).agg(
        ca=("ca", "sum"), ca_commerce=("ca_commerce", "sum"), commerce=("commerce", "any")).reset_index()
    agg["activite_commerciale"] = (agg["commerce"] & (2 * agg["ca_commerce"] >= agg["ca"])).astype("float64")
    jointure = demo[cle + ["numind"]].merge(agg, on=cle + ["numind"], how="left", validate="1:1")
    return jointure["activite_commerciale"].fillna(0.0).to_numpy()


# --- Agricoles : cultures (s16), élevage (s17), pêche (s18) ------------------------------------------------------

def cultures(config, dossier, demo, borne=None):
    """Ventes ``s16dq06`` + ``s16dq10`` (propriétaire ``s16dq07``) moins charges ``s16bq09c`` agrégées au ménage."""
    ids = ["grappe", "menage", "vague"]
    d = table(dossier, config.t("s16d_me"), ids + ["s16dq06", "s16dq07", "s16dq10"])
    b = table(dossier, config.t("s16b_me"), ids + ["s16bq09c"])
    vente = d["s16dq06"].astype("float64").fillna(0.0) + d["s16dq10"].astype("float64").fillna(0.0)
    vente.index = pd.MultiIndex.from_frame(d[ids])
    charges_menage = b["s16bq09c"].astype("float64").fillna(0.0).groupby([b["grappe"], b["menage"], b["vague"]]).sum()
    if config.cultures_main_oeuvre:
        charges_menage = charges_menage.add(_main_oeuvre_cultures(config, dossier, demo), fill_value=0.0)
    return _marge(config, demo, "cultures", ids, [(vente, d["s16dq07"].to_numpy())], charges_menage, borne)


COLONNES_MAIN_OEUVRE_CULTURES = tuple(f"s16aq{q}c_{i}" for q in (39, 41, 43) for i in range(1, 5))
"""Montants payés à la main-d'œuvre non familiale (16A.39c, 41c, 43c), quatre catégories de travailleurs chacun."""


def _main_oeuvre_cultures(config, dossier, demo):
    """Main-d'œuvre non familiale payée (:data:`COLONNES_MAIN_OEUVRE_CULTURES`), sommée par ménage ; journalisée."""
    ids = ["grappe", "menage", "vague"]
    a = table(dossier, config.t("s16a_me"), ids + list(COLONNES_MAIN_OEUVRE_CULTURES))
    montant = a[list(COLONNES_MAIN_OEUVRE_CULTURES)].apply(pd.to_numeric, errors="coerce").fillna(0.0).sum(axis=1)
    par_menage = montant.groupby([a["grappe"], a["menage"], a["vague"]]).sum()
    _journaliser_correction(config, "cultures_main_oeuvre", int((montant > 0).sum()), float(montant.sum()),
                            float((montant * _poids_lignes(config, dossier, a, ids)).sum()))
    return par_menage


def elevage(config, dossier, demo, borne=None):
    """Ventes monétaires (animaux, viande, peaux, lait, œufs ; propriétaire de chaque vente) moins charges
    monétaires agrégées au ménage ; charges en nature exclues (voir le module ivoirien). Options du pays :
    ``elevage_lait_transforme`` (ventes + ``s17q40``), ``elevage_achats_animaux_en_charge`` (``s17q09``) et
    ``elevage_aliments_seuil`` (``s17q51`` lu en total de période, désactivée partout)."""
    ids = ["grappe", "menage", "vague"]
    cols = ["s17q13", "s17q14", "s17q15__0", "s17q21", "s17q22__0", "s17q24a", "s17q26", "s17q27__0",
            "s17q30", "s17q35", "s17q36__0", "s17q43", "s17q46", "s17q47__0", "s17q09",
            "s17q50", "s17q51", "s17q54", "s17q55", "s17q57", "s17q59", "s17q61"]
    if config.elevage_lait_transforme:
        cols = cols + ["s17q40", "s17q41__0"]
    if config.parts_du_menage:
        cols = cols + ["s17q12", "s17q20"]
    if config.elevage_lait_seuil_annuel is not None:
        cols = cols + ["s17q31a"]
    if config.elevage_aliments_seuil is not None:
        cols = cols + ["s17q01", "s17q05", "s17q10"] + [f"s17q18{x}" for x in "abcdefghi"]
    s17 = table(dossier, config.t("s17_me"), ids + cols)
    idx = pd.MultiIndex.from_frame(s17[ids])

    def z(colonne):
        return s17[colonne].astype("float64").fillna(0.0)

    lait = z("s17q35") * z("s17q30") * 30.0
    if config.elevage_lait_seuil_annuel is not None:
        annuel = (z("s17q31a") > config.elevage_lait_seuil_annuel) & (z("s17q35") != 0)
        poids_l = s17[ids].merge(table(dossier, config.t("ehcvm_welfare"), ids + ["hhweight"]), on=ids,
                                 how="left")["hhweight"].astype("float64").fillna(0.0).to_numpy()
        retire = (lait - z("s17q35")).where(annuel, 0.0)
        _journaliser_correction(config, "lait_annuel", int(annuel.sum()), retire.sum(), (retire * poids_l).sum())
        lait = lait.where(~annuel, z("s17q35"))

    aliments = z("s17q51") * z("s17q50")
    if config.elevage_aliments_seuil is not None:
        aliments = _aliments_total_periode(config, dossier, s17, z, aliments, ids)

    sur_pied = z("s17q13") - z("s17q14")
    viande = z("s17q21")
    if config.parts_du_menage:
        poids_l = _poids_lignes(config, dossier, s17, ids)
        avant = sur_pied + viande
        part_sur_pied = s17["s17q12"].astype("float64").fillna(100.0) / 100.0
        sur_pied = sur_pied * part_sur_pied
        viande = viande * part_en_pourcentage(s17["s17q20"])
        _journaliser_part(config, "elevage", avant, sur_pied + viande, poids_l)

    ventes_items = []
    for vente, owner in [
        (sur_pied, s17["s17q15__0"]),
        (viande, s17["s17q22__0"]),
        (z("s17q26"), s17["s17q27__0"]),
        (lait, s17["s17q36__0"]),
        (z("s17q46") * z("s17q43"), s17["s17q47__0"]),
    ] + ([(z("s17q40"), s17["s17q41__0"])] if config.elevage_lait_transforme else []):
        vente = vente.copy()
        vente.index = idx
        ventes_items.append((vente, owner.to_numpy()))
    charges_menage = (
        ((z("s17q09") if config.elevage_achats_animaux_en_charge else 0.0) + z("s17q24a") + aliments + z("s17q55") * z("s17q54")
         + z("s17q57") + z("s17q59") + z("s17q61"))
        .groupby([s17["grappe"], s17["menage"], s17["vague"]]).sum()
    )
    return _marge(config, demo, "elevage", ids, ventes_items, charges_menage, borne)


def _aliments_total_periode(config, dossier, s17, z, aliments, ids):
    """Option ``elevage_aliments_seuil`` : ``s17q51`` lu en total de période quand R dépasse le seuil (journalisé)."""
    espece = s17["s17q01"].astype(str)
    vendus = z("s17q10")
    avec_prix = (vendus > 0) & (z("s17q13") > 0)
    prix = (z("s17q13") / vendus.where(avec_prix)).groupby(espece).median()
    effectif = z("s17q05") + vendus + sum(z(f"s17q18{x}") for x in "abcdefghi")
    valeur = effectif * espece.map(prix).astype("float64")
    rapport = aliments / valeur.where(valeur > 0)
    total = (rapport > config.elevage_aliments_seuil) & (z("s17q50") > 1)
    poids = s17[ids].merge(table(dossier, config.t("ehcvm_welfare"), ids + ["hhweight"]), on=ids,
                           how="left")["hhweight"].astype("float64").fillna(0.0).to_numpy()
    retire = (aliments - z("s17q51")).where(total, 0.0)
    _journaliser_correction(config, "aliments_total_periode", int(total.sum()), retire.sum(),
                            (retire * poids).sum())
    return aliments.where(~total, z("s17q51"))


def _somme_lignes(t, colonnes):
    total = t[colonnes[0]].astype("float64").fillna(0.0)
    for c in colonnes[1:]:
        total = total + t[c].astype("float64").fillna(0.0)
    return total


def _mois_de_saison(config, dossier, ids, prefixe):
    """Nombre de mois « Oui » parmi ``<prefixe>__1..12`` de ``config.peche_table_mois``, par ménage (``n_mois``).
    Mois non renseigné (NaN) ou « Non » : non compté."""
    colonnes = [f"{prefixe}__{k}" for k in range(1, 13)]
    t = table(dossier, config.t(config.peche_table_mois), ids + colonnes)
    n_mois = sum((t[c].astype("string") == config.oui).fillna(False).astype("float64") for c in colonnes)
    return t[ids].assign(n_mois=n_mois).groupby(ids, as_index=False)["n_mois"].max()


def peche(config, dossier, demo, borne=None):
    """Ventes de la pêche (tables ``peche_ventes`` de la config) moins charges (``peche_charges``, agrégées au
    ménage). Tables déclarées absentes : journalisées ; si une table de VENTES manque, volet omis (zéros).
    Si ``config.peche_table_mois`` est renseignée, chaque vente mensuelle est multipliée par le nombre de mois de
    sa saison (issue #71 ; vente sans mois renseigné : 0, journalisée sous ``peche_ventes_sans_mois``)."""
    ids = ["grappe", "menage", "vague"]
    ventes_absentes = [v.racine for v in config.peche_ventes if v.racine in config.tables_absentes]
    if not config.peche_ventes or ventes_absentes:
        _journaliser_absence(config, "peche", f"ventes absentes ({ventes_absentes or 'non déclarées'}) : volet "
                                              "pêche omis (0), charges non soustraites")
        return np.zeros(len(demo)), 0, 0
    charges_menage = None
    for spec in config.peche_charges:
        if spec.racine in config.tables_absentes:
            _journaliser_absence(config, f"peche_charges_{spec.racine}", "table absente : charges non soustraites")
            continue
        t = table(dossier, config.t(spec.racine), ids + list(spec.montants))
        charges = _somme_lignes(t, spec.montants).groupby([t[c] for c in ids]).sum()
        charges_menage = charges if charges_menage is None else charges_menage.add(charges, fill_value=0.0)
    if charges_menage is None:
        charges_menage = pd.Series(dtype="float64", index=pd.MultiIndex.from_tuples([], names=ids))
    ventes_items = []
    # 2018 à traiter à part (issue #71) : les configs 2018 héritent de CIV_2021 par dataclasses.replace ; la règle
    # n'y est pas appliquée tant que le portage 2018 de la pêche n'a pas été revu.
    annualiser = config.peche_table_mois is not None and config.enquete.millesime >= 2021
    sans_mois = {"lignes": 0, "montant": 0.0, "montant_pondere": 0.0}
    for spec in config.peche_ventes:
        t = table(dossier, config.t(spec.racine), ids + list(spec.montants) + [spec.proprietaire])
        vente = _somme_lignes(t, spec.montants)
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
        ventes_items.append((vente, t[spec.proprietaire].to_numpy()))
    if annualiser:
        _journaliser_correction(config, "peche_ventes_sans_mois", sans_mois["lignes"], sans_mois["montant"],
                                sans_mois["montant_pondere"])
    return _marge(config, demo, "peche", ids, ventes_items, charges_menage, borne)


def _borne_agricole(config, dossier, famille, journal):
    """Fonction de bornage ``[−2, 10] × dtot`` de la marge d'un volet agricole du ménage (``None`` si le pays ne
    borne pas) ; lignes touchées comptées dans ``journal`` sous ``famille``."""
    if not config.bornage_agricole:
        return None
    ids = ["grappe", "menage", "vague"]
    wel = table(dossier, config.t("ehcvm_welfare"), ids + ["dtot"])

    def borne(menages):
        dtot = menages[ids].merge(wel, on=ids, how="left")["dtot"].astype("float64").to_numpy()
        return borner_par_conso(menages["marge_menage"].to_numpy(), dtot, famille, journal=journal)
    return borne


def agricoles(config, dossier, demo, journal=None):
    """Cultures + élevage + pêche ; rend ``(montants, n_menages_avec_vente_cultures, n_sans_vente_cultures)``.
    Si ``config.bornage_agricole``, chaque volet est borné au ménage (voir :func:`_borne_agricole`)."""
    millesime = config.enquete.millesime
    m_cultures, n_avec, n_sans = cultures(config, dossier, demo,
                                          _borne_agricole(config, dossier, f"cultures_{millesime}", journal))
    m_elevage, _, _ = elevage(config, dossier, demo, _borne_agricole(config, dossier, f"elevage_{millesime}", journal))
    m_peche, _, _ = peche(config, dossier, demo, _borne_agricole(config, dossier, f"peche_{millesime}", journal))
    return m_cultures + m_elevage + m_peche, n_avec, n_sans


# --- Transferts ---------------------------------------------------------------------------------------------------

def transferts_prives_recus(config, dossier, demo, journal=None):
    """``rev_i_autres_transferts`` (s13_2) : montant × versements par an (« Irrégulier » = 1), borné à 10 × dtot,
    attribué au bénéficiaire ``s13q11``. Rend ``(montants, lignes, lignes non appariées)``."""
    cle = ["grappe", "menage", "vague"]
    s13 = table(dossier, config.t(config.racine_s13),
                cle + [config.col_s13_beneficiaire, config.col_s13_montant, config.col_s13_frequence])
    s13 = s13.rename(columns={config.col_s13_beneficiaire: "s13q11", config.col_s13_montant: "s13q22a",
                             config.col_s13_frequence: "s13q22b"})
    s13 = s13.dropna(subset=["s13q11"]).copy()
    s13["numind"] = s13["s13q11"].astype("int64")
    facteur = s13["s13q22b"].astype("string").map(FREQUENCE_PAR_AN)
    s13["montant_annuel"] = s13["s13q22a"].astype("float64").fillna(0.0) * facteur.fillna(1.0)
    wel = table(dossier, config.t("ehcvm_welfare"), cle + ["dtot"])
    dtot = s13[cle].merge(wel, on=cle, how="left")["dtot"]
    s13["montant_annuel"] = borner_par_conso(s13["montant_annuel"].to_numpy(), dtot.astype("float64").to_numpy(),
                                             f"transferts_prives_{config.enquete.millesime}", plancher=False,
                                             journal=journal)
    cles = demo[cle + ["numind"]].drop_duplicates()
    apparies = s13.merge(cles.assign(_ok=1), on=cle + ["numind"], how="left")
    non_apparies = int(apparies["_ok"].isna().sum())
    agg = apparies[apparies["_ok"] == 1].groupby(cle + ["numind"])["montant_annuel"].sum().reset_index()
    jointure = demo[cle + ["numind"]].merge(agg, on=cle + ["numind"], how="left", validate="1:1")
    return jointure["montant_annuel"].fillna(0.0).to_numpy(), len(s13), non_apparies


def baremes_transferts_publics(config):
    """Barèmes des programmes s15 fournis par le pays (``code_s15``, ``traitement``, ``montant_unitaire``,
    ``plafond_unites``…). CIV 2021 : copie de ``openfisca_cote_d_ivoire/data/parametres`` (e0a63ef)."""
    if config.fichier_baremes is None:
        raise ValueError(f"{config.enquete} : aucun fichier de barèmes s15 déclaré")
    return pd.read_csv(DOSSIER_PARAMETRES / config.fichier_baremes)


def s15_beneficiaires(config, dossier, demo):
    """Lignes s15 « bénéficié » du périmètre, avec le code du pays (contrôlé par libellé, pas par rang)."""
    cle = ["grappe", "menage", "vague"]
    pre = config.s15_col_benef_prefix
    s15 = table(dossier, config.t("s15_me"),
                cle + ["s15q01", config.s15_beneficie, config.s15_col_individu, f"{pre}__0", f"{pre}__1",
                       f"{pre}__2", f"{pre}__3", config.s15_col_receptions, config.s15_col_duree_valeur,
                       config.s15_col_duree_unite])
    s15 = s15.rename(columns={
        config.s15_col_individu: "s15q07", config.s15_col_receptions: "s15q09",
        config.s15_col_duree_valeur: "s15q10a", config.s15_col_duree_unite: "s15q10b",
        **{f"{pre}__{i}": f"s15q08__{i}" for i in range(4)},
    })
    carte = {}
    for libelle in s15["s15q01"].astype("object").dropna().unique():
        codes = [c for c, debut in config.s15_libelles.items() if str(libelle).startswith(debut)]
        if len(codes) != 1:
            raise ModaliteInconnue(f"s15q01 : « {libelle} » correspond à {codes or 'aucun'} code(s) du pays")
        carte[libelle] = codes[0]
    s15["code"] = s15["s15q01"].astype("object").map(carte).astype("int64")
    s15 = s15[s15[config.s15_beneficie] == config.oui]
    menages = demo[cle].drop_duplicates()
    return s15.merge(menages, on=cle, how="inner")


def imputer_transferts_publics(config, s15, baremes, demo):
    """Barème × unités (règle par code : ``config.s15_regles``) ; attribution : niveau ménage ou individuel sans
    bénéficiaire -> chef ; individuel -> parts égales, sauf ``s15_montant_plein`` ; orphelins -> chef."""
    baremes = baremes.set_index("code_s15")
    imputes = baremes.index[baremes["traitement"] == "impute"]
    s15 = s15[s15["code"].isin(imputes)].copy()
    sans_regle = set(imputes) - set(config.s15_regles)
    if sans_regle:
        raise ValueError(f"codes s15 imputés sans règle d'unités dans la config : {sorted(sans_regle)}")

    unitaire = s15["code"].map(baremes["montant_unitaire"]).astype("float64")
    plafond = s15["code"].map(baremes["plafond_unites"]).astype("float64")
    receptions = s15["s15q09"].astype("float64").fillna(1.0)
    duree_mois = np.where(s15["s15q10b"].astype("string") == config.s15_unite_jour,
                          s15["s15q10a"].astype("float64") / 30.0, s15["s15q10a"].astype("float64"))
    duree_mois = pd.Series(duree_mois, index=s15.index).fillna(1.0)
    par_regle = {"receptions": receptions, "forfait": pd.Series(1.0, index=s15.index), "duree": duree_mois}
    codes = list(config.s15_regles)
    unites = np.select([s15["code"] == c for c in codes], [par_regle[config.s15_regles[c]] for c in codes],
                       default=np.nan)
    s15["montant"] = unitaire * np.minimum(unites, plafond)

    colonnes_ind = [f"s15q08__{i}" for i in range(4)]
    cle = ["grappe", "menage", "vague"]
    individus = demo[cle + ["numind"]].assign(_ok=1)
    lignes = []
    for _, ligne in s15.iterrows():
        listes = [int(ligne[c]) for c in colonnes_ind if pd.notna(ligne[c])]
        if ligne["s15q07"] == config.s15_individu and listes:
            part = ligne["montant"] if ligne["code"] in config.s15_montant_plein else ligne["montant"] / len(listes)
            lignes += [(ligne["grappe"], ligne["menage"], ligne["vague"], n, part) for n in listes]
        else:
            lignes.append((ligne["grappe"], ligne["menage"], ligne["vague"], None, ligne["montant"]))
    attrib = pd.DataFrame(lignes, columns=cle + ["numind", "montant"])

    code_chef = float(config.codes["lien"].index(config.chef_de_menage) + 1)
    chefs = demo.loc[demo["cov_i_lien_cm"] == code_chef, cle + ["numind"]]
    au_chef = attrib["numind"].isna()
    attrib.loc[au_chef, "numind"] = attrib[au_chef].drop(columns="numind").merge(
        chefs, on=cle, how="left", validate="m:1")["numind"].to_numpy()
    attrib = attrib.merge(individus, on=cle + ["numind"], how="left")
    orphelins = attrib["_ok"].isna()
    if orphelins.any():
        LOG.info("transferts publics : %d bénéficiaires listés hors périmètre, montant rendu au chef",
                 int(orphelins.sum()))
        attrib.loc[orphelins, "numind"] = attrib[orphelins].drop(columns=["numind", "_ok"]).merge(
            chefs, on=cle, how="left", validate="m:1")["numind"].to_numpy()
    agg = attrib.groupby(cle + ["numind"])["montant"].sum().reset_index()
    agg["numind"] = agg["numind"].astype(demo["numind"].dtype)
    jointure = demo[cle + ["numind"]].merge(agg, on=cle + ["numind"], how="left", validate="1:1")
    return jointure["montant"].fillna(0.0).to_numpy(), s15[cle + ["code", "montant"]]


def _journaliser_beneficiaires_sans_bareme(config, s15, demo):
    """Déclare les bénéficiaires de chaque programme s15 SANS imputer de montant (aucun barème sourcé) :
    remplit :data:`JOURNAL_S15`, journalise un avertissement, rend le tableau agrégé par code."""
    cle = ["grappe", "menage", "vague"]
    poids = demo[cle + ["pond_i"]].drop_duplicates(subset=cle)
    j = s15.merge(poids, on=cle, how="left")
    agg = j.groupby("code").agg(menages=("code", "size"), menages_pond=("pond_i", "sum")).reset_index()
    agg["libelle"] = agg["code"].map(config.s15_libelles)
    agg = agg.sort_values("code").reset_index(drop=True)
    JOURNAL_S15[(config.enquete.pays, config.enquete.millesime)] = agg
    LOG.warning("s15 : %d programmes déclarés SANS barème sourcé (bénéficiaires seulement, rev_i_transferts_publics "
               "= NaN) : %s", len(agg), agg["code"].tolist())
    return agg


def transferts_publics(config, dossier, demo):
    """``rev_i_transferts_publics`` : barèmes du pays × bénéficiaires déclarés de s15, sans calage.

    Si le pays n'a AUCUN fichier de barèmes sourcé (``config.fichier_baremes is None``) : aucun montant imposé
    (colonne rendue entièrement NaN), les bénéficiaires de chaque programme sont seulement JOURNALISÉS
    (:data:`JOURNAL_S15`) — jamais de montant inventé."""
    s15 = s15_beneficiaires(config, dossier, demo)
    if config.fichier_baremes is None:
        _journaliser_beneficiaires_sans_bareme(config, s15, demo)
        return np.full(len(demo), np.nan), s15[["grappe", "menage", "vague", "code"]]
    return imputer_transferts_publics(config, s15, baremes_transferts_publics(config), demo)


# --- Recours aux soins publics (décision Q221, issue #62) ---------------------------------------------------------

def recours_soins(config, s03):
    """Recours annuels aux soins publics par individu, à partir des lignes ``s03_me`` (une par individu).

    - consultations : ``s03q05`` = oui et ``s03q07`` public, × :data:`CONSULTATIONS_PAR_AN_PAR_EPISODE_30_JOURS` ;
    - hospitalisations : ``s03q20`` (nombre sur 12 mois) si ``s03q19`` = oui et ``s03q23`` (lieu de la dernière
      hospitalisation) public ; toutes les hospitalisations de l'année sont attribuées à ce lieu.
    """
    publics = list(config.etablissements_sante_publics)
    consulte_public = (s03["s03q05"] == config.oui) & s03["s03q07"].isin(publics)
    hospitalise_public = (s03["s03q19"] == config.oui) & s03["s03q23"].isin(publics)
    return pd.DataFrame({
        "cov_i_sante_consult_publiques": np.where(
            consulte_public, float(CONSULTATIONS_PAR_AN_PAR_EPISODE_30_JOURS), 0.0),
        "cov_i_sante_hospit_publiques": np.where(
            hospitalise_public, s03["s03q20"].astype("float64").fillna(1.0), 0.0),
    }, index=s03.index)


def recours_soins_individus(config, dossier, demo):
    """Colonnes :data:`COLONNES_SANTE` alignées sur ``demo`` (0 pour les individus absents de ``s03_me``)."""
    cle = ["grappe", "menage", "vague"]
    col_m = config.colonne_membre
    s03 = table(dossier, config.t("s03_me"), cle + [col_m, "s03q05", "s03q07", "s03q19", "s03q20", "s03q23"]) \
        .rename(columns={col_m: "numind"})
    recours = pd.concat([s03[cle + ["numind"]], recours_soins(config, s03)], axis=1)
    fusion = demo[cle + ["numind"]].merge(recours, on=cle + ["numind"], how="left", validate="1:1")
    return fusion[COLONNES_SANTE].fillna(0.0).set_axis(demo.index)


# --- Assemblage ---------------------------------------------------------------------------------------------------

def construire(config, dossier=None, journal=None, sante=False, chiffre_affaires=False, volets=None):
    """Tableau individuel ``TaxeIneq_inc_harm`` (39 colonnes :data:`~.socle.COLONNES_INC`).

    ``volets`` (dict optionnel) remplace une fonction de volet par une autre de même signature, pour un millésime
    dont le questionnaire diffère : clés ``"agricoles"`` (:func:`agricoles`) et ``"transferts_publics"``
    (:func:`transferts_publics`). Sert au Sénégal 2018 (:func:`.revenus_2018.agricoles_regles_2021`,
    :func:`.revenus_2018.transferts_publics_sen_2018`) ; défaut : fonctions de ce module, inchangées.

    ``sante=True`` ajoute les colonnes facultatives :data:`COLONNES_SANTE` (recours aux soins publics, Q221) ;
    ``chiffre_affaires=True``, les colonnes :data:`COLONNE_CHIFFRE_AFFAIRES`
    (:func:`chiffre_affaires_independants`, #59) et :data:`COLONNE_ACTIVITE_COMMERCIALE`
    (:func:`activite_commerciale_independants`, Q271 a).
    """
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
    pension_alimentaire = montant("s05q07", "s05q08")
    out["rev_i_pensions"] = montant("s05q01", "s05q02") + montant("s05q03", "s05q04") \
        + montant("s05q05", "s05q06")
    if not config.pension_alimentaire_en_transfert_prive:
        out["rev_i_pensions"] = out["rev_i_pensions"] + pension_alimentaire
    out["rev_i_locatifs"] = montant("s05q09", "s05q10")
    out["rev_i_autres_revenus_capital"] = montant("s05q11", "s05q12")
    out["rev_i_autres"] = montant("s05q13", "s05q14")
    if config.dons_en_nature_dans_revenus:
        out["rev_i_autres"] = out["rev_i_autres"] + dons_en_nature(config, dossier, demo)
    if config.emploi_secondaire:
        out["rev_i_autres"] = out["rev_i_autres"] + emploi_secondaire(config, dossier, demo)
    out["rev_i_autres_transferts"] = transferts_prives_recus(config, dossier, demo, journal)[0]
    if config.pension_alimentaire_en_transfert_prive:
        out["rev_i_autres_transferts"] = out["rev_i_autres_transferts"] + pension_alimentaire
    out["rev_i_loyers_imputes"] = rev_i_loyers_imputes
    out["rev_i_autoconsommation"] = autoconsommation(config, dossier, demo)
    out["rev_i_independants_taxe"] = rev_i_independants_taxe
    out["rev_i_independants_Ntaxe"] = rev_i_independants_Ntaxe
    out["rev_i_agricoles"] = (volets or {}).get("agricoles", agricoles)(config, dossier, demo, journal)[0]
    out["rev_i_transferts_publics"] = (volets or {}).get("transferts_publics", transferts_publics)(
        config, dossier, demo)[0]
    colonnes = list(COLONNES_INC)
    if sante:
        out[COLONNES_SANTE] = recours_soins_individus(config, dossier, demo)
        colonnes += COLONNES_SANTE
    if chiffre_affaires:
        out[COLONNE_CHIFFRE_AFFAIRES] = chiffre_affaires_independants(config, dossier, demo)
        out[COLONNE_ACTIVITE_COMMERCIALE] = activite_commerciale_independants(config, dossier, demo)
        colonnes += [COLONNE_CHIFFRE_AFFAIRES, COLONNE_ACTIVITE_COMMERCIALE]
    return out[colonnes]


__all__ = [
    "CIV_2021",
    "COLONNE_ACTIVITE_COMMERCIALE",
    "COLONNE_CHIFFRE_AFFAIRES",
    "CONFIGS",
    "JOURNAL_S15",
    "MLI_2021",
    "SEN_2021",
    "ConfigPays",
    "ModaliteInconnue",
    "TablePeche",
    "activite_commerciale_independants",
    "chiffre_affaires_independants",
    "coder",
    "construire",
    "repertoire_collection",
]
