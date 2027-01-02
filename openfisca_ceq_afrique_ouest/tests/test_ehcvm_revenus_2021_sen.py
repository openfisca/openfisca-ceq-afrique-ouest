"""A4 lot 5 : Sénégal 2021, volet revenus (``TaxeIneq_inc_harm_SEN``), config :data:`revenus_2021.SEN_2021`.

Pas d'oracle SEN (contrairement à la Côte d'Ivoire). Preuve en quatre temps (lecture de la collection
``ehcvm_senegal`` 2021, parquets lus par colonnes) :

1. test démographique PRÉALABLE (ménages/individus = collection, clés uniques, ``pond_i`` = ``hhweight``) ;
2. ``cov_m_conso`` (= ``dtot``) pondéré = total pondéré du fichier ``ehcvm_welfare`` ;
3. tableau des totaux pondérés par colonne + NaN, journalisé (:data:`revenus_2021.JOURNAL_ABSENCES`,
   :data:`revenus_2021.JOURNAL_S15`, journal des plafonds passé en argument) ;
4. garde de non-régression (lignes, empreinte, totaux) : valeurs figées le 23/12/2026, mutation-testées
   indirectement par le test CIV existant (même code, pas de copie).

Tous les tests sont SAUTÉS si la collection ``ehcvm_senegal_2021`` est introuvable.
"""

import dataclasses
import math

import numpy as np
import pandas as pd
import pytest

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import (
    COLONNES_INC,
    repertoire_collection,
    table,
    verifier,
)

pytestmark = pytest.mark.skipif(
    repertoire_collection(r.SEN_2021.enquete) is None, reason="collection EHCVM Sénégal 2021 introuvable"
)

# Garde SEN 2021 : valeurs figées le 23/12/2026 (A4 lot 5), vérifiées une fois contre la collection. Un écart ici
# est soit un écart de portage du code, soit une évolution de la collection locale : JAMAIS ajusté sans regarder.
GARDE_SEN_2021 = {
    "inc_lignes": 62277,  # 63 530 avant Q483 a (non-résidents retirés)
    # Lot 6 (24/12/2026) : empreinte mise à jour par l'ajout du volet pêche (voir rev_i_agricoles ci-dessous) ;
    # ancienne empreinte (pêche à 0, choix provisoire) : 3657895350480010592.
    # 24/12/2026 : bornage agricole [−2, 10] × dtot activé pour le SEN (ConfigPays.bornage_agricole) ; empreinte
    # avant bornage : 4947281293361359435.
    # 24/12/2026 (décision de l'utilisateur, analyse SEN dons/élevage) : élevage = ventes + lait transformé s17q40,
    # charges sans achats d'animaux s17q09 (ConfigPays.elevage_lait_transforme / elevage_achats_animaux_en_charge) ;
    # empreinte avant ces deux options (bornage seul) : 7334434140217703298.
    # 24/12/2026 (décision A, analyse MLI) : ventes d'élevage à propriétaire absent du registre (23 lignes)
    # rattachées au chef (ConfigPays.proprietaire_hors_registre) ; empreinte avant : 4696030790284877000.
    # 25/12/2026 (décision de l'utilisateur) : dons en nature dans rev_i_autres (ConfigPays.dons_en_nature_dans_revenus) ;
    # empreinte avant : 6295223624699097595.
    # Issue #71 (ventes de pêche mensuelles × mois de saison) : empreinte avant (pêche seule, sans pension
    # alimentaire déplacée) : 2367020767654546053.
    # 29/12/2026 (Q329 a, décision de l'auteur) : pension alimentaire s05q08 sortie de rev_i_pensions vers
    # rev_i_autres_transferts (ConfigPays.pension_alimentaire_en_transfert_prive ; 19 individus, 3,75 Md pondérés) ;
    # empreinte avec pension seule (pêche non annualisée) : 6422082817470638304.
    # Fusion des deux (#72 sur master après #74) : empreinte avec pêche annualisée ET pension déplacée (seul
    # changement : les totaux ci-dessus restent inchangés, l'empreinte recalculée après fusion) : 2742728014577244454.
    # Issue #91 (ConfigPays.parts_du_menage) : empreinte avant : 2742728014577244454.
    # Issue #96 (composantes du questionnaire non lues : s10q62d, s10q57, s04q49, section 4C, s16aq39c/41c/43c) :
    # empreinte avant : 6054209824340177527.
    # 02/01/2027 (Q483 a) : non-résidents retirés (ConfigPays.individus_residents ; 1 253 lignes) ; empreinte
    # avant : 8158831232596841263.
    "inc_hash": 1353176650303120243,
    "inc_nan": {
        "cov_i_cadre": 40123, "cov_i_categorie_CGU": 62277, "cov_i_chomage": 7656, "cov_i_classe_frequente": 46002,
        "cov_i_inactif": 7656, "cov_i_no_mere": 27297, "cov_i_no_pere": 38358, "cov_i_secteur_activite": 62277,
        "cov_i_secteur_calage": 62277, "cov_i_secteur_formel_informel": 40226, "cov_i_secteur_publique_prive": 40226,
        "cov_i_statut_matrimonial": 16, "cov_i_type_ecole": 47752,
        "rev_i_transferts_publics": 62277,  # AUCUN barème sourcé pour le Sénégal (A4 lot 5) : colonne entière NaN.
    },
    "inc_totaux": {
        "cov_i_age": 428045910.81032026, "cov_i_cadre": 47298440.30589907, "cov_i_categorie_CGU": 0.0,
        "cov_i_chomage": 187124.98175732399, "cov_i_classe_frequente": 12374786.200762797,
        "cov_i_conso": 9853597609791.973, "cov_i_inactif": 10480058.871127352,
        "cov_i_lien_cm": 77404587.14256822, "cov_i_no_mere": 58607144.383269146,
        "cov_i_no_pere": 22169247.74035784, "cov_i_secteur_activite": 0.0, "cov_i_secteur_calage": 0.0,
        "cov_i_secteur_formel_informel": 344406.0655906247, "cov_i_secteur_publique_prive": 237852.77131624048,
        "cov_i_sexe": 26928850.73660349, "cov_i_statut_matrimonial": 28860011.371380847,
        "cov_i_type_ecole": 3074096.204008545,
        "cov_m_conso": 93513590656958.7, "cov_m_conso_incl_equipement": 93513590656958.7,
        "cov_m_proprietaire": 15028218.422501355, "cov_m_region": 98464326.5,
        "cov_m_taille": 201229207.97989455, "cov_m_urbain_rural": 26654444.499999996,
        "pond_i": 8408302177.12351,
        # Lot 6 (24/12/2026) : pêche désormais CALCULÉE (s18_1/2/3_me, structure vérifiée — voir le commentaire
        # de SEN_2021 dans revenus_2021.py), charges 50,3 Md > ventes 31,9 Md pondérées -> peche = -18,4 Md.
        # ANOMALIE SIGNALÉE, NON ÉTABLIE (voir test_sen_2021_agricoles_anomalie_signalee) : élevage (s17, -154,5 Md
        # pondérés) toujours négatif ; aucun code de valeur manquante ni erreur d'unité/période trouvé dans la
        # documentation DDI ni dans les .dta (pas de code 99999999, périodes cohérentes avec la CIV) ; le plus gros
        # contributeur (grappe 84/ménage 9 : 47,19 M FCFA de charges d'aliments pour volailles, poids 641,6 ->
        # -27,1 Md à lui seul) déclare des charges ~4x sa propre consommation annuelle (dtot = 12,07 M) : indice
        # fort d'un montant implausible, mais NON prouvé (pourrait être un élevage commercial réel). Aucun plafond
        # ad hoc appliqué : rester à -99,86 Md tant que la cause n'est pas établie.
        # 24/12/2026 : bornage [−2, 10] × dtot de chaque volet du ménage (décision par pays, même règle que les
        # indépendants) : −99,86 → −82,66 Md ; 9 ménages bornés en élevage, 1 en pêche, 0 en cultures. Le solde
        # négatif reste : il n'est PAS porté par quelques extrêmes (voir test_sen_2021_agricoles_anomalie_signalee).
        # 24/12/2026 (options élevage SEN, même motif que inc_hash) : −82,66 → −78,90 Md (+ s17q40) → −32,01 Md
        # (s17q09 hors charges) ; élevage borné −141,5 → −90,9 Md. Ancienne valeur : -82662280265.83597.
        # 24/12/2026 (décision A) : 23 ventes d'élevage à propriétaire hors registre rattachées au chef (4,57 Md de
        # ventes pondérées) : −32,01 → −29,80 Md ; aucune ligne s10/cultures/pêche concernée. Ancienne valeur :
        # -32006287969.3841.
        # Issue #71 : ventes de pêche mensuelles × mois de saison (18.06) : pêche brute −18,38 → +85,18 Md ;
        # rev_i_agricoles −29,80 → +73,26 Md. Ancienne valeur : -29799357973.72729.
        # Issue #91 (ConfigPays.parts_du_menage : s17q12, s17q20 ; s10q22 au centre de tranche ; part manquante
        # 100 %) : rev_i_agricoles +73,26 → +43,70 Md ; indépendants taxés 698,87 → 659,41 et non taxés
        # 1 618,06 → 1 576,35 Md (−110,74 Md au total, mesure tbs-explorer reproduite). Anciennes valeurs :
        # 73264977672.57437, 1618063883434.1003, 698870598384.3735.
        # Issue #96 (main-d'œuvre non familiale des parcelles s16aq39c/41c/43c en charges de cultures, 19,99 Md
        # pondérés) : +43,70 → +24,78 Md. Ancienne valeur : 43697684645.91709.
        "rev_i_agricoles": 24777752672.815502,
        "rev_i_autoconsommation": 219831442974.42352, "rev_i_autres": 565563423683.8091,  # 25/12/2026 : + dons (avant 61411835712.15364) ; #96 : + emploi secondaire 55,09 Md (avant 519704148508.0894)
        "rev_i_autres_revenus_capital": 6274043072.405502, "rev_i_autres_transferts": 990762703248.4629,
        # Issue #96 (salaires versés s10q62d, 308,63 Md bruts pondérés, et frais administratifs s10q57, 6,01 Md,
        # déduits avant part du ménage et bornage) : non taxés 1 576,35 → 1 415,72, taxés 659,41 → 564,50 Md.
        # Anciennes valeurs : 1576350351245.579, 659414172237.0911.
        "rev_i_independants_Ntaxe": 1415717168182.0813, "rev_i_independants_taxe": 564502356643.7816,
        "rev_i_locatifs": 147477418781.551, "rev_i_loyers_imputes": 849448642259.463,
        "rev_i_pensions": 188091138080.87457, "rev_i_salaires_formels": 889833200882.3633,
        "rev_i_salaires_informels": 1254128224469.2183,
        # Issue #96 (nourriture de l'emploi principal s04q49, 54,72 Md) : formels 881,23 → 889,83, informels
        # 1 208,01 → 1 254,13 Md. Anciennes valeurs : 881234531412.0923, 1208011018987.7698. "rev_i_transferts_publics": 0.0,
    },
}


def _empreinte(frame):
    return int(pd.util.hash_pandas_object(frame, index=False).sum() % (2**63))


def test_sen_2021_demographique_prealable():
    """Porte d'entrée : effectifs et clés de ``demographie`` = collection, ``pond_i`` = ``hhweight``."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)

    ind = table(dossier, r.SEN_2021.t("ehcvm_individu"), ["hhid", "grappe", "menage", "vague", "numind", "hhweight"])
    wel = table(dossier, r.SEN_2021.t("ehcvm_welfare"), ["hhid", "hhweight"])

    # Q483 a (02/01/2027) : les 1 253 non-résidents (``resid`` ≠ « Oui ») sont retirés.
    assert len(demo) == len(ind) - 1253, "effectif individus : demographie() = résidents de la collection"
    assert demo["hh_id"].astype("int64").nunique() == wel["hhid"].nunique() == len(wel)
    # clé unique (hh_id, pers_id)
    assert demo[["hh_id", "pers_id"]].drop_duplicates().shape[0] == len(demo)
    # pond_i == hhweight ménage (ehcvm_welfare), vérifié ligne à ligne
    chk = ind.merge(wel.rename(columns={"hhweight": "hhweight_welfare"}), on="hhid", how="left")
    assert (chk["hhweight"].astype("float64") - chk["hhweight_welfare"].astype("float64")).abs().max() == 0.0
    # Pas de population totale publiée trouvée dans les métadonnées de la collection (config.ini / JSON) pour
    # comparaison : la somme des poids (pond_i, 1 ligne/individu) est seulement rapportée, pas comparée à une
    # référence externe.
    assert float(demo["pond_i"].astype("float64").sum()) > 0


def test_sen_2021_dtot_egal_welfare():
    """``cov_m_conso`` (= ``dtot``) pondéré, dédoublonné par ménage, égal au total pondéré d'``ehcvm_welfare``."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    cov_m_conso, _ = r.consommation(r.SEN_2021, dossier, demo)
    m = pd.DataFrame({"hh_id": demo["hh_id"], "cov_m_conso": cov_m_conso.to_numpy(), "pond_i": demo["pond_i"]})
    m = m.drop_duplicates(subset=["hh_id"])
    total_inc = float((m["cov_m_conso"] * m["pond_i"]).sum())

    wel = table(dossier, r.SEN_2021.t("ehcvm_welfare"), ["dtot", "hhweight"])
    total_welfare = float((wel["dtot"].astype("float64") * wel["hhweight"].astype("float64")).sum())
    assert math.isclose(total_inc, total_welfare, rel_tol=1e-12)


def test_sen_2021_peche_calculee():
    """Lot 6 (24/12/2026) : la collection SEN ne regroupe pas la pêche en 5 modules (s18_1..s18_5) comme la CIV
    mais en 3 (s18_1_me : charges ménage ; s18_2_me/s18_3_me : ventes saison haute/basse, par espèce) — mêmes
    numéros de question (s18q19/s18q19a__0, s18q25/s18q25a__0) que la CIV, aucune table absente. Volet calculé,
    pas omis : charges pondérées 50,3 Md > ventes pondérées 31,9 Md -> pêche nette -18,4 Md (sur 87 ménages avec
    vente identifiée, 3 avec charges sans vente).

    Issue #71 : ventes « dans un mois » multipliées par le nombre de mois de leur saison (18.06, s18_1_me) ; charges
    inchangées (12 derniers mois) : −18,38 → +85,18 Md ; aucun ménage vendeur sans mois renseigné."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    r.JOURNAL_ABSENCES.pop(("sen", 2021), None)
    montants, n_avec, n_sans = r.peche(r.SEN_2021, dossier, demo)
    poids = demo["pond_i"].astype("float64")
    total = float((montants * poids).sum())
    assert not (montants == 0.0).all()
    assert n_avec == 87 and n_sans == 3
    assert math.isclose(total, 85176302657.29341, rel_tol=1e-9)  # avant l'issue #71 : -18381020796.473053
    assert "peche" not in r.JOURNAL_ABSENCES.get(("sen", 2021), {})
    assert r.JOURNAL_CORRECTIONS[("sen", 2021)]["peche_ventes_sans_mois"]["lignes"] == 0


def test_sen_2021_s15_beneficiaires_sans_bareme():
    """Aucun barème sourcé pour le Sénégal : bénéficiaires déclarés par programme (:data:`r.JOURNAL_S15`), AUCUN
    montant imputé (``rev_i_transferts_publics`` entièrement NaN)."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    r.JOURNAL_S15.pop(("sen", 2021), None)
    montants, _lignes = r.transferts_publics(r.SEN_2021, dossier, demo)
    assert pd.isna(montants).all()
    agg = r.JOURNAL_S15[("sen", 2021)]
    # 16 des 17 programmes ont au moins un bénéficiaire déclaré (le 17e, VIH, code 10, n'en a aucun : absent de
    # l'agrégat, pas une erreur).
    assert set(agg["code"]) == set(r.SEN_2021.s15_libelles) - {10}
    assert (agg["menages"] > 0).all()
    assert (agg["menages_pond"] > 0).all()


def test_sen_2021_garde_totaux_et_empreinte():
    """Garde de non-régression SEN 2021 (lignes, 39 totaux pondérés à 1e-9, NaN, empreinte exacte)."""
    ref = GARDE_SEN_2021
    journal = {}
    inc = r.construire(r.SEN_2021, journal=journal)
    assert list(inc.columns) == COLONNES_INC
    assert len(inc) == ref["inc_lignes"]
    poids = inc["pond_i"].astype("float64")
    ecarts = {}
    for colonne, total in ref["inc_totaux"].items():
        obtenu = float((inc[colonne].astype("float64") * poids).sum())
        if not math.isclose(obtenu, total, rel_tol=1e-9, abs_tol=1e-3):
            ecarts[colonne] = (obtenu, total)
    assert ecarts == {}
    assert {c: int(n) for c, n in inc.isna().sum().items() if n} == ref["inc_nan"]
    assert _empreinte(inc) == ref["inc_hash"]
    assert set(journal) == {"independants_2021", "transferts_prives_2021", "cultures_2021", "elevage_2021", "peche_2021"}
    # 24/12/2026 : 7 → 6 ménages planchés en élevage après retrait de s17q09 des charges.
    assert (journal["elevage_2021"]["plafonnees"], journal["elevage_2021"]["planchees"]) == (2, 6)


def test_sen_2021_agricoles_anomalie_signalee():
    """ANOMALIE SIGNALÉE, CAUSE NON ÉTABLIE : ``rev_i_agricoles`` total pondéré négatif (−99,9 Md FCFA), porté
    par l'élevage (s17, −154,5 Md) et par la pêche nette (−18,4 Md, lot 6 : volet désormais calculé, voir
    test_sen_2021_peche_calculee ; issue #71 : la pêche devient +85,2 Md une fois ses ventes mensuelles
    annualisées), compensés partiellement par les cultures (s16, +73,0 Md). Lot 6 : vérification
    spécifique à l'élevage AVANT tout bornage (documentation DDI + .dta s17_me_sen2021) — aucun code de valeur
    manquante (type 9999999) trouvé dans les colonnes de charges/ventes, périodes de référence identiques à la CIV
    (12 derniers mois, moyenne mensuelle × nombre de mois), aucune ligne dupliquée par espèce. Le plus gros
    contributeur (grappe 84/ménage 9, espèce « Poules/poulets ») déclare 4 950 000 FCFA/mois pendant 9 mois
    d'aliments (max du fichier, 6,4x le max CIV de 770 000), charges totales 47,19 M FCFA — près de 4x sa propre
    consommation annuelle (dtot = 12,07 M) — pondérées par un poids de 641,6 -> −27,1 Md à lui seul. Indice fort
    d'un montant implausible mais NON PROUVÉ (ferme commerciale réelle non exclue) : cause rendue NON ÉTABLIE,
    PAS DE PLAFOND AD HOC. 10 plus gros contributeurs (grappe, menage, vague, charges, ventes, marge, poids) :
    (84,9,2,47188000,5000000,-42188000,641.58), (57,13,1,15206000,940000,-14266000,753.78),
    (260,2,2,41561250,12000000,-29561250,133.22), (156,8,2,10850000,2919000,-7931000,714.62),
    (244,10,1,14437100,960000,-13477100,272.21), (361,13,2,7705000,750000,-6955000,787.12),
    (64,8,2,9003000,0,-9003000,692.09), (36,6,2,20908000,14500000,-6408000,556.76),
    (258,1,2,25752000,0,-25752000,126.57), (78,5,2,5840000,0,-5840000,563.72).
    24/12/2026 : bornage [−2, 10] × dtot des volets agricoles activé pour le SEN (décision par pays, notée au
    journal) ; il ne retire que 17,2 Md sur −99,9 Md : le solde négatif est diffus (charges > ventes monétaires
    dans de nombreux ménages), pas porté par quelques extrêmes. Piste (non testée) : les ventes comptent seulement
    le monétaire, alors que les charges couvrent aussi les animaux autoconsommés ou gardés (variation du cheptel
    non comptée)."""
    dossier = repertoire_collection(r.SEN_2021.enquete)
    demo = r.demographie(r.SEN_2021, dossier)
    m_cultures, _, _ = r.cultures(r.SEN_2021, dossier, demo)
    m_elevage, _, _ = r.elevage(r.SEN_2021, dossier, demo)
    m_peche, _, _ = r.peche(r.SEN_2021, dossier, demo)
    poids = demo["pond_i"].astype("float64")
    total_cultures = float((m_cultures * poids).sum())
    total_elevage = float((m_elevage * poids).sum())
    total_peche = float((m_peche * poids).sum())
    assert total_cultures > 0
    assert total_elevage < 0  # ANOMALIE CONFIRMÉE : figé pour suivre toute évolution, pas pour la valider
    assert total_peche > 0  # issue #71 : positive une fois les ventes annualisées (négative avant)
    # Volets appelés SANS bornage : total brut figé (avant le bornage du 24/12/2026, voir GARDE_SEN_2021).
    # 24/12/2026 : options élevage SEN (s17q40 en vente, s17q09 hors charges) : −99,86 → −39,50 Md (élevage brut
    # −154,53 → −94,16 Md). Ancienne valeur : -99861445667.09465.
    # 24/12/2026 (décision A, propriétaires hors registre au chef) : −39,50 → −37,29 Md. Ancienne valeur :
    # -39495004424.23865.
    # Issue #71 (pêche annualisée) : −37,29 → +66,27 Md. Ancienne valeur : -37288074428.58186.
    # Issue #91 (parts du ménage : élevage brut −91,96 → −125,69 Md, charges inchangées) : +66,27 → +32,54 Md.
    # Ancienne valeur : 66269249025.1846.
    # Issue #96 (main-d'œuvre non familiale des parcelles en charges de cultures) : +32,54 → +13,62 Md. Ancienne
    # valeur : 32539873269.913696.
    assert math.isclose(total_cultures + total_elevage + total_peche, 13619941296.812119, rel_tol=1e-9)


def _elevage_brut(config):
    dossier = repertoire_collection(config.enquete)
    demo = r.demographie(config, dossier)
    montants, _, _ = r.elevage(config, dossier, demo)
    return float((montants * demo["pond_i"].astype("float64")).sum())


def test_sen_2021_option_lait_transforme_sensible():
    """24/12/2026 : ``elevage_lait_transforme`` (s17q40) activée pour le SEN ; la désactiver retire ~3,8 Md
    pondérés de ventes (−94,16 → −97,93 Md, avant bornage). Échoue si l'option est désactivée dans SEN_2021."""
    assert r.SEN_2021.elevage_lait_transforme
    avec = _elevage_brut(r.SEN_2021)
    sans = _elevage_brut(dataclasses.replace(r.SEN_2021, elevage_lait_transforme=False))
    assert math.isclose(avec, -125686405785.05812, rel_tol=1e-9)  # #91 (avant : −91,96 Md ; avant A : −94,16)
    assert 3.5e9 < avec - sans < 4.0e9


def test_sen_2021_option_achats_animaux_hors_charges_sensible():
    """24/12/2026 : ``elevage_achats_animaux_en_charge=False`` (s17q09, investissement en cheptel) pour le SEN ;
    remettre les achats en charge coûte ~56,6 Md pondérés (−94,16 → −150,76 Md, avant bornage). Échoue si
    l'option est désactivée dans SEN_2021."""
    assert not r.SEN_2021.elevage_achats_animaux_en_charge
    avec = _elevage_brut(r.SEN_2021)
    sans = _elevage_brut(dataclasses.replace(r.SEN_2021, elevage_achats_animaux_en_charge=True))
    assert math.isclose(avec, -125686405785.05812, rel_tol=1e-9)  # #91 (avant : −91,96 Md ; avant A : −94,16)
    assert 55e9 < avec - sans < 58e9


def test_sen_2021_option_proprietaire_hors_registre_sensible():
    """24/12/2026 (décision A) : ventes d'élevage dont le propriétaire est absent du registre (23 lignes) rattachées
    au chef, journalisées ; sans l'option leur part de marge est perdue (élevage brut −91,96 → −94,16 Md). Les
    2 805 lignes s10b sans propriétaire (s10q15__0 NaN) sont vides (marge nulle) et ne sont pas concernées."""
    assert r.SEN_2021.proprietaire_hors_registre == "chef"
    r.JOURNAL_CORRECTIONS.pop(("sen", 2021), None)
    avec = _elevage_brut(r.SEN_2021)
    journal = r.JOURNAL_CORRECTIONS[("sen", 2021)]["hors_registre_elevage"]
    # Q483 a : 5 ventes dont le propriétaire est un non-résident, retiré du registre, vont aussi au chef (23 → 28).
    assert (journal["lignes"], journal["sans_chef"]) == (28, 0)
    sans = _elevage_brut(dataclasses.replace(r.SEN_2021, proprietaire_hors_registre=None))
    assert math.isclose(sans, -127683666247.61472, rel_tol=1e-9)  # Q483 a (avant : −127670262651.47266 ; avant #91 : −94,16 Md)
    assert 1.9e9 < avec - sans < 2.4e9  # #91 : 1,98 Md (avant : ~2,2 Md, ventes sur pied sans part)


def test_sen_2021_dons_en_nature_dans_rev_i_autres():
    """25/12/2026 (décision de l'utilisateur) : dons en nature reçus (``modep`` Don d'``ehcvm_conso``) versés dans
    ``rev_i_autres`` par tête, séparés des salaires ; ils sont exclus du fichier produits (``don_exclu``). Total
    ménage 449,06 Md pondérés, 458,29 Md après partage par ``hhsize`` sur les membres du registre (même règle que
    l'autoconsommation ; 830 ménages où registre ≠ hhsize). Échoue si l'option est désactivée dans SEN_2021."""
    cfg = r.SEN_2021
    assert cfg.dons_en_nature_dans_revenus
    dossier = verifier(cfg.enquete)
    demo = r.demographie(cfg, dossier)
    r.JOURNAL_CORRECTIONS.pop(("sen", 2021), None)
    dons = r.dons_en_nature(cfg, dossier, demo)
    assert r.JOURNAL_CORRECTIONS[("sen", 2021)]["dons_en_nature"]["lignes"] == 4481  # ménages ayant reçu un don
    # Q483 a : partage entre résidents seuls, donc égal au total des ménages (458,29 Md avant, non-résidents compris).
    assert math.isclose(float((dons * demo["pond_i"]).sum()), 449061619169.70154, rel_tol=1e-9)
    par_menage = r._agreger_conso_par_menage(cfg, dossier, cfg.modep_don)
    poids = table(dossier, cfg.t("ehcvm_welfare"), ["hhid", "hhweight"]).set_index("hhid")["hhweight"]
    assert math.isclose(float((par_menage * poids.reindex(par_menage.index)).sum()), 449061619169.70154, rel_tol=1e-9)
    sans = dataclasses.replace(cfg, dons_en_nature_dans_revenus=False)
    assert r.dons_en_nature(sans, dossier, demo).sum() == dons.sum()  # le calcul ne dépend pas de l'option


def test_sen_2021_pension_alimentaire_en_transfert_prive():
    """29/12/2026 (Q329 a, décision de l'auteur) : la pension alimentaire (s05q08) est un transfert privé reçu,
    versé à ``rev_i_autres_transferts`` et sorti de ``rev_i_pensions`` ; SEN seul (CIV, MLI inchangés). Le total
    des deux colonnes est conservé."""
    assert r.SEN_2021.pension_alimentaire_en_transfert_prive
    assert not r.CIV_2021.pension_alimentaire_en_transfert_prive
    assert not r.MLI_2021.pension_alimentaire_en_transfert_prive
    avec = r.construire(r.SEN_2021)
    sans = r.construire(dataclasses.replace(r.SEN_2021, pension_alimentaire_en_transfert_prive=False))
    deplace = (sans["rev_i_pensions"] - avec["rev_i_pensions"]).astype("float64")
    assert (deplace >= 0).all() and deplace.sum() > 0
    assert ((avec["rev_i_autres_transferts"] - sans["rev_i_autres_transferts"]).astype("float64") - deplace
            ).abs().max() == 0.0


def test_option_aliments_total_periode_desactivee_partout():
    """25/12/2026 : ``elevage_aliments_seuil`` préparée mais NON activée (saisie annuelle de s17q51 non prouvée,
    question aux coauteurs) ; l'activer pour un pays exige de mettre à jour ce test et la garde du pays."""
    assert r.CIV_2021.elevage_aliments_seuil is None
    assert r.SEN_2021.elevage_aliments_seuil is None
    assert r.MLI_2021.elevage_aliments_seuil is None


def test_sen_2021_option_aliments_total_periode_sensible():
    """25/12/2026 (diagnostic suite 132) : au seuil R > 5, 144 lignes s17 voient s17q51 lu en total de période ;
    les aliments baissent de ~92,5 Md pondérés et l'élevage brut SEN passe de −91,96 à ~+0,40 Md."""
    sans = _elevage_brut(r.SEN_2021)
    r.JOURNAL_CORRECTIONS.pop(("sen", 2021), None)
    avec = _elevage_brut(dataclasses.replace(r.SEN_2021, elevage_aliments_seuil=5.0))
    entree = r.JOURNAL_CORRECTIONS[("sen", 2021)]["aliments_total_periode"]
    assert entree["lignes"] == 144
    assert math.isclose(entree["montant_pondere"], 92491311145.99843, rel_tol=1e-6)
    assert math.isclose(sans, -125686405785.05812, rel_tol=1e-9)  # #91 (avant : −91,96 Md)
    # écart ~0,14 Md : poids individuel ≠ poids ménage et marge non attribuée (résidu perdu, voir Q6)
    # #91 (parts du ménage, charges inchangées) : ~+0,40 → ~−33,33 Md.
    assert math.isclose(avec, -33.334e9, abs_tol=5e6)
    assert math.isclose(avec - sans, entree["montant_pondere"], rel_tol=5e-3)


OPTIONS_96 = ("independants_salaires_verses", "independants_frais_administratifs", "salaires_nourriture",
              "emploi_secondaire", "cultures_main_oeuvre", "individus_residents")


def test_sen_2021_composantes_96():
    """Issue #96 (matrice de couverture tbs-explorer) : composantes du questionnaire lues pour le SEN 2021 seul,
    montants bruts pondérés égaux à la mesure tbs-explorer (308,6 ; 6,0 ; 55,1 ; 20,0 Md). Nourriture : 54,7 Md
    sur les seuls salariés (``s04q43`` renseigné), contre 61,4 Md sur toutes les lignes. Emploi secondaire = la
    variable ``salaire_sec`` d'``ehcvm_individu``."""
    from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018
    assert all(getattr(r.SEN_2021, o) for o in OPTIONS_96)
    # Q484 a (02/01/2027) : extension. CIV 2021 n'a ni s10q62d ni main-d'œuvre s16a ; les non-résidents de la CIV
    # (qui ont des revenus propres) restent, question à l'auteur.
    for cfg in (r.MLI_2021, revenus_2018.SEN_2018):
        assert all(getattr(cfg, o) for o in OPTIONS_96), cfg.enquete
    assert [o for o in OPTIONS_96 if getattr(revenus_2018.CIV_2018, o)] == list(OPTIONS_96[:-1])
    assert [o for o in OPTIONS_96 if getattr(r.CIV_2021, o)] == [
        "independants_frais_administratifs", "salaires_nourriture", "emploi_secondaire"]
    assert revenus_2018.SEN_2018.racine_s04c == revenus_2018.CIV_2018.racine_s04c == "s04_me"
    cfg = r.SEN_2021
    dossier = verifier(cfg.enquete)
    r.JOURNAL_CORRECTIONS.pop(("sen", 2021), None)
    demo = r.demographie(cfg, dossier)
    secondaire = r.emploi_secondaire(cfg, dossier, demo)
    r.independants(cfg, dossier, demo, {})
    r.cultures(cfg, dossier, demo)
    journal = r.JOURNAL_CORRECTIONS[("sen", 2021)]
    attendu = {"salaires_verses_independants": (750, 308629776898.3029),
               "frais_administratifs_independants": (251, 6005280598.87339),
               "salaires_nourriture": (492, 54715874951.71934),
               "emploi_secondaire": (255, 55089968801.95396),
               "cultures_main_oeuvre": (1037, 19985365722.13627)}
    for nom, (lignes, pondere) in attendu.items():
        assert journal[nom]["lignes"] == lignes, nom
        assert math.isclose(journal[nom]["montant_pondere"], pondere, rel_tol=1e-9), nom
    ind = table(dossier, cfg.t("ehcvm_individu"), ["grappe", "menage", "vague", "numind", "salaire_sec"])
    m = demo[["grappe", "menage", "vague", "numind"]].merge(ind, how="left", validate="1:1")
    publie = m["salaire_sec"].fillna(0.0).to_numpy()
    # Égal là où l'EHCVM publie un salaire secondaire (249 individus) ; 6 lignes de plus ici, que ``salaire_sec``
    # laisse vides (travailleurs familiaux contribuants, qui déclarent pourtant un montant en 4.58).
    assert int((publie > 0).sum()) == 249 and int((secondaire > 0).sum()) == 255
    assert np.allclose(secondaire[publie > 0], publie[publie > 0])


def test_sen_2021_residents_option_96():
    """Issue #96 : ``hhsize`` = nombre de résidents ; les 1 253 non-résidents de 830 ménages font dépasser Σ
    ``cov_i_conso`` de Σ ``dtot`` (10 082,7 contre 9 853,6 Md). L'option ``individus_residents``, active depuis
    Q483 a (02/01/2027), rétablit l'égalité."""
    assert r.SEN_2021.individus_residents
    cfg = r.SEN_2021
    dossier = verifier(cfg.enquete)
    demo = r.demographie(cfg, dossier)
    assert len(demo) == GARDE_SEN_2021["inc_lignes"]
    _, cov_i_conso = r.consommation(cfg, dossier, demo)
    wel = table(dossier, cfg.t("ehcvm_welfare"), ["hhweight", "dtot"])
    assert math.isclose(float((cov_i_conso * demo["pond_i"]).sum()),
                        float((wel["dtot"].astype("float64") * wel["hhweight"]).sum()), rel_tol=1e-9)
