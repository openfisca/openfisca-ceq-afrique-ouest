# Côte d'Ivoire — questions sur les données TaxIneq refaites depuis les EHCVM (pour Zulaika)

Note préparée le 24/12/2026, extraite de la note générale `questions-coauteurs-2027-01-11.md` (même dossier) et
limitée à la Côte d'Ivoire, avec en plus les points propres à la CIV. Source des chiffres : `plan-ehcvm-taxineq.md`
(entrées du 21 au 24/12, hors dépôt) ; code : `openfisca_ceq_afrique_ouest/data/ehcvm/` (master 39a080c).

Conventions : montants en milliards de FCFA (Md) pondérés par `hhweight`, EHCVM 2021 sauf mention ; « vérifié » =
recalculé sur la collection par notre code ; « non vérifié » = lu ou déduit, pas recalculé. Chaque question donne une
recommandation ; ce qui est déjà appliqué est dit.

## Ce qui est fait (pour information)

- Builders EHCVM CIV 2018 et 2021 dans le module générique d'openfisca-ceq-afrique-ouest (le modèle
  openfisca-cote-d-ivoire ne charge plus d'enquête) ; ENV 2015 porté au même endroit, reproduction des fichiers de
  2020 identique (empreintes, 14 tables).
- Contrôle : Σ pondérée `cov_m_conso` = Σ pondérée `dtot` d'`ehcvm_welfare`, exacte en 2018 et 2021 (vérifié).
- Effectifs : 2021, 12 965 ménages, 64 491 individus ; 2018, 12 992 ménages (= welfare), 61 116 individus.
- Fichier produits `TaxeIneq_prdt_CIV` depuis l'EHCVM, vers les 501 postes de l'ENV 2015 (produit × mode :
  achat, don, autoconsommation). Chaque ligne écartée est journalisée par motif.
- Correctif de notre code (I) : en 2018, `activ7j` « TF ne cherchant pas » (5 383 individus) n'était pas classé
  inactif ; corrigé, gardes mises à jour.

## Q1. Fichiers et accès ENV 2015
- Faits : fichiers manquants pour compléter l'ENV 2015 : `aliment_apureT` et la section M ; accès officiel ENV 2015
  (ANStat) non obtenu (catalogue IHSN : « data not available »).
- Demande : pouvez-vous transmettre ces fichiers, ou indiquer le contact qui les a fournis en 2020 ?

## Q2. Bornes par la consommation : plancher −2 × dtot, plafond 10 × dtot
- Faits (vérifiés) : règle écrite AVANT calcul le 22/12, appliquée par ligne source aux marges nettes annuelles des
  entreprises (s10) et aux transferts privés reçus annualisés (s13), 2018 et 2021. 2021 : 1 665 marges négatives,
  122 plafonnées à −2 × dtot (ex. 28,3 M de charges pour 4 M de CA) ; indépendants « taxés » −351,7 → +461,7 Md.
  2018 : une ligne de transfert à 250 M FCFA/mois (ménage 157/7, poids 676) pèse 2 028 Md sur 2 633 ; une entreprise
  (52/3) à 350 M FCFA/mois pèse ≈ 94 % de 4 957,7 Md. Aucune règle d'aberrants trouvée dans les do-files TaxIneq.
- Options : (a) garder [−2, 10] × dtot ; (b) autres coefficients ; (c) aucune borne, aberrants signalés ;
  (d) corrections de saisie au cas par cas (÷ 1000…), journalisées.
- + / − : (a) simple, symétrique, journalisée, coefficients sans source ; (c) fidèle aux données, mais une ligne peut
  porter les trois quarts d'un agrégat ; (d) plus juste ligne à ligne, invérifiable sans l'enquêteur.
- Reco : (a). Changerait la reco : une règle d'aberrants dans vos programmes ou dans ceux de la Banque mondiale.

## Q3. Revenus agricoles : pas de bornage en CIV
- Faits (vérifiés) : le Sénégal et le Mali bornent cultures / élevage / pêche à [−2, 10] × dtot (anomalies
  constatées) ; la CIV non (aucune anomalie de cet ordre). 2021 : cultures 1 310,3, élevage 32,3, pêche 10,0 Md.
- Options : (a) pas de bornage en CIV (état actuel) ; (b) même règle que SEN/MLI.
- Reco : (a). Demande : objection ?

## Q4. Élevage : achats d'animaux (s17q09) en charge ou en investissement ?
- Faits : la règle CIV de l'ENV 2015 (`1b-gen-inc-data.do` l. 140-159) prend les ventes nettes g10 + g12 SANS
  charges ; le builder EHCVM fait « ventes − charges » et compte s17q09 en charge. Au Sénégal, s17q09 est sorti des
  charges depuis le 24/12. Le lait transformé (s17q40) n'existe pas dans la collection CIV 2021. Impact mesuré en
  CIV (vérifié, non appliqué) : élevage 32,3 → 86,3 Md, `rev_i_agricoles` 1 352,6 → 1 406,6.
- Options : (a) s17q09 hors charges (comme le SEN) ; (b) en charge (état actuel) ; (c) règle de l'ENV 2015 (ventes
  sans charges).
- Reco : (a), l'achat d'animaux étant un investissement en cheptel. Changerait la reco : la priorité donnée à la
  comparabilité avec 2015 (c).

## Q5. Indépendants (s10) : propriétaire hors registre, matières premières comptées deux fois
- Faits (vérifiés, NON appliqués en CIV) :
  - A : 49 lignes s10 dont le propriétaire n'est pas dans le registre publié (membre parti) sont écartées par le
    code d'origine ; les rattacher au chef de ménage : taxé 455,51 → 412,08 Md, non taxé 1 828,84 → 1 839,26,
    agricoles 1 352,64 → 1 359,92. Les 7 700 autres lignes « non appariées » sont des créneaux vides (propriétaire
    NaN), dont une seule non nulle (+0,61 Md taxé).
  - B : s10q49 = s10q47 avec s10q48 = 0 (matières premières sans produit transformé vendu : achat compté deux fois) :
    91 lignes ; les neutraliser : taxé → 468,88 Md.
  - Appliqués au Mali (A et B) et au Sénégal (A).
- Options : (a) A et B en CIV ; (b) état actuel (rien en CIV).
- Reco : (a). Changerait la reco : une lecture différente de s10q47/s10q49 dans le questionnaire.

## Q5 bis. Marges agricoles non attribuées à un individu
- Faits (vérifiés le 25/12, 2021, I, notre code) : l'attribution individuelle des marges perd la part des ménages à
  ventes nettes négatives et des propriétaires hors registre : cultures 37 ménages, 3,85 Md ; élevage 4 ménages,
  5,37 Md (pondérés). Les rattacher au chef de ménage : `rev_i_agricoles` 1 352,64 → 1 361,85 Md (+0,7 %), total
  ménage conservé. Même mesure au SEN (−1,14 Md) et au MLI (+0,02 Md).
- Options : (a) résidu au chef de ménage ; (b) résidu hors revenu individuel (état actuel, journalisé).
- Reco : (a), même règle que Q5-A. Changerait la reco : une règle de partage du ménage préférée par les coauteurs.

## Q6. Transferts publics (s15)
- Faits (vérifiés) : 2021 : barèmes × bénéficiaires déclarés, sans calage, 7,67 Md, ≈ 18 % des 43,6 Md exécutés.
  Couverture (ménages déclarés / effectif administratif ; montant / dépense) : PFSP 0,130 et 0,057 ; COVID 0,555 et
  0,555 ; HIMO 0,089 et 0,178. Barème HIMO 2021 non lu sur pièce. Céréales (01-02) exclues : ration PAM 2021 non
  établie. 2018 : PFSP 36 000 FCFA/trimestre et HIMO 2 500 FCFA/jour sur 6 mois, sources de rang 3 (presse, note de
  projet) ; 2,70 Md ; nourriture contre travail (109 ménages) exclue faute de barème.
- Options : (a) sans calage, couverture publiée (état actuel) ; (b) enveloppe répartie sur les déclarés (×7,7 par
  ménage PFSP : déforme le barème) ; (c) imputation de bénéficiaires par une règle d'éligibilité (lourd).
- Reco : (a). Demande : avez-vous les barèmes 2018 et 2021 sur pièce (PFSP, HIMO, rations céréales) ?
- Pour mémoire : codes s15 12, 13, 14 de 2021 (163, 141, 59 ménages) sans libellé dans le fichier, le DDI 6273 et le
  questionnaire → exclus ; question pour l'ANStat.

## Q7. Fichier produits 2021 : achats de durables
- Faits (vérifiés) : par défaut, achats de durables depuis s12 (possédés depuis moins d'un an × valeur d'acquisition,
  comme l'inventaire K de l'ENV 2015) : 220,2 Md ; variante « achats 12 mois d'`ehcvm_conso` » : 338,1 Md.
  Retraits journalisés : conso sans équivalent 968,1 Md (dont valeurs d'usage) ; s12 sans équivalent 189,9 (surtout
  immeubles et terrains).
- Reco : garder s12 (réplique le do-file). Demande : objection ?

## Points ouverts propres à la CIV (pour information)
- 2021 : 898 ménages d'`ehcvm_menage` absents d'`ehcvm_welfare` (non expliqué ; 0 en 2018).
- 2021 : 322 ménages où le nombre de lignes individu dépasse `hhsize` (écart ≈ 2 % sur les colonnes par tête),
  documentés, non corrigés.
- 2018 : correspondance produits vers l'ENV 2015 à 95,1 % de la valeur ; rattachements incertains (poissons frais →
  Appolo, « Riz importé 2 » → riz de luxe, postes agrégés comme les repas hors ménage).
