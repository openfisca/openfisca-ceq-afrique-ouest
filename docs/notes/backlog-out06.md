# Backlog : OUT-06, reprise du TODO 2020 (issue #3)

État au 26/12/2026. Fait dans cette session : la partie de l'issue #3 qui ne demande aucune décision.

## Requalification du 31/12/2026 (ce qui reste)

L'issue #3 est fermée depuis le 27/12. Ses reliquats sont dans #59, #61, #62 et dans deux issues des paquets pays.
Le goulot « attend l'auteur : relire #72, openfisca-ceq#125/#126 » est périmé : tout est fusionné, et le découplage
est tranché (Q338 b, Q339 a, Q340 b, Q341 b). Toutes les questions CEQ Afrique de l'Ouest de `decisions.yml` sont
tranchées (Q217 à Q221, Q249 à Q259, Q271, Q272, Q347, Q350, Q373). Fermées le 31/12 : #71 (pêche, faite par #72 et
#81) et #78 (postes `_item_k`, faite par openfisca-ceq#127, #82 et #83).

### Faisable maintenant

| Point | Source | Nature |
|---|---|---|
| Parts du revenu qui reviennent au ménage (s17q12, s17q20, s10q22) | #91 | PR #92 (SEN 2021 et 2018), assignée à l'auteur ; questions Q-a à Q-d à roadmap |
| Mêmes parts pour la CIV et le Mali (2018 et 2021) | #91, Q-d | après la réponse : mettre à jour la garde CIV #104 |
| Nouvelle production SEN 2021 pour le lab protégé après #92 | #91 | production, puis relock par deploy |
| Code du lab protégé au plancher df77823 (ceq 3.3.0, senegal 0.30.0) | deploy, Q-e (gel Q23) | décision de roadmap |
| Mali : construire revenus fonciers et revenus de capitaux dans le builder EHCVM (IRF et IRVM valent 0) | mali#101 | builder |
| Dénominateur des coûts santé : `ehcvm_individu` ou champ `ehcvm_welfare` (écart à mesurer) | #62, point 4 | contrôle |
| Sénégal : `abattement_forfaitaire` nul depuis 2013 (législation 2014 sur données CIV) | signalé à la session senegal | paquet pays |

Avancement du 31/12 (suite) : PR assignées à l'auteur, CI verte, sans fusion : openfisca/openfisca-ceq#128
(douane hors accise, 3.3.0), #85 (accises dans l'app, Q431 b : surcharges sur les deux rails), #86 (coût santé de
l'année de l'enquête, Q429 a ; Côte d'Ivoire 2018 « à sourcer »). Calculs en attente des seuils de `ppg-long`
(`/tmp/ceq-out06-ctl/run.sh`) : contrôles 2021 avec et sans #128, exports #57, Sénégal 2018 avec santé. Non
commencés : openfisca-mali#98, openfisca-senegal#161. Lacune : marche accises des cas types (LAB-07).

Avancement du 31/12 (fin de matinée) :
- openfisca/openfisca-mali#101 (ferme #98, 3.4.0 ; assignée, CI verte) : IRF (15 et 10 % dès 1998, loi n° 99-011 ;
  12 et 8 % dès 2012, date d'après la DGI) et IRVM (taux de 1999 : 10, 13, 9, 15 et 18 %), dans `impot_revenu`, donc
  dans `personal_income_tax` de l'étude ; inversion brut = net / (1 − t). Taux appliqués à l'enquête : Q432 (reco b :
  IRVM 10 %, IRF dur ; défaut de la PR : 18 % et dur). À suivre ici : la docstring de `impot_synthetique.py` dit
  que `personal_income_tax` est le seul ITS, ce qui sera faux après fusion ; Mali 2018 et 2021, totaux à recalculer.
- openfisca/openfisca-senegal#169 (ferme #161, 0.30.0 ; assignée, CI verte) : CGF sourcée sur les J.O. natifs
  (2013 : 8 à 14 % de tout le revenu, plafond 3 M ; 2018 : 1 à 2 mois de loyer, plafond 30 M), dans `impot_revenu`.
  La formule de la branche `ceq` était fausse (tarif traité en barème marginal). Qui la paie, et dans quelle
  catégorie : Q433 (reco a). Régime du revenu net foncier au-delà du plafond : non modélisé.
- #86 : ligne Côte d'Ivoire 2018 sourcée (GHED 2018 : 126,5 et 29,1 Md ; recours EHCVM 2018 : 33,80 M consultations
  et 1,018 M hospitalisations ; 3 743 et 28 580 FCFA ; `docs/notes/q429_recours_civ_2018.py`).
- Lot de contrôle : toujours refusé par les seuils de `ppg-long` (10,7 Gio disponibles, swap à 89 %).

Midi du 31/12 : #85, #86, openfisca-ceq#128, openfisca-mali#101 et openfisca-senegal#169 fusionnés ; Q432 b et Q433 a
appliquées ; openfisca-senegal 0.30.0 publiée sur PyPI (release). PR #89 (assignée à l'auteur, CI verte) :
- planchers openfisca-ceq 3.3.0, openfisca-mali 3.4.0, openfisca-senegal 0.30.0 ;
- régression des cas types corrigée : avec le cœur 3.3.0, la douane par poste de l'app (HT − HT hors douane)
  contenait l'accise ; `test_senegal_grid` échouait ; master l'aurait vu à sa prochaine CI (`uv.lock` non versionné) ;
- chemin enquête : `excise_rate_by_code_coicop` passé au cœur, donc #128 s'applique enfin à l'étude (avant, seule
  l'app l'appliquait).
Lot de contrôle refait sur la branche de #89 (`/tmp/ceq-out06-ctl/run.sh`, `controles.py`) : production 2021 (trois
pays), SEN et CIV 2018 ; agrégats avec les anciennes versions (ceq 3.2.1, mali 3.3.0, senegal 0.29.30) et les
nouvelles ; exports #57. Toujours en attente des seuils de `ppg-long`. Chiffres à verser dans #89, #61, #62, #85
et #86.

Soir du 31/12 : lot de contrôle passé à 12:37 (jeux EHCVM produits depuis master df77823) ; #89 fusionnée. Chiffres
versés dans #89, #85, #86, #61, #62, openfisca-ceq#128, openfisca-mali#101 et openfisca-senegal#169 (Md FCFA,
pondérés) :
- douane hors accise : SEN21 161,33 → 159,80 ; MLI21 34,30 → 34,08 ; CIV21 324,22 → 323,38 ; SEN18 113,64 → 112,50 ;
  CIV18 250,01 → 249,27 ;
- CGF : 14,26 (SEN21), 7,30 (SEN18) ; IRF et IRVM Mali : 0 (aucun revenu foncier ou de capital dans le jeu) ;
- accises : SEN21 26,56 ; MLI21 7,54 ; CIV21 27,21 ; SEN18 18,79 ; CIV18 24,23 ;
- santé : SEN21 89,34 ; SEN18 70,38 ; CIV18 155,62 ; exports #57 : les six sortent.
Jeux : la production SEN 2021 de la machine et du lab protégé (f18aedf) précédait le correctif pêche #72.
Régénérée (`~/.local/share/public-policy-labs/ehcvm/senegal-2021/20261231-2155_df77823`, `rev_i_agricoles`
−29,80 → +73,26 Md), `raw_data.ini` repointé, lab redéployé par deploy à 22:05.

1er janvier 2027 : PR en attente de l'auteur, empilées et à fusionner dans cet ordre.
- #92 : parts du ménage au SEN (Q474 a à Q476 a, conformes).
- #95 : parts du ménage étendues à la CIV et au Mali (Q477 a). Effets : CIV21 −98,87, MLI21 −52,52, CIV18 −21,21 Md.
- #97 : ferme #96, composantes du questionnaire non lues au SEN 2021. Ce sont des oublis des builders, pas des choix TaxIneQ. Effet total : −164,7 Md.
  - salaires versés s10q62d : −249,8 ;
  - frais administratifs s10q57 : −5,8 ;
  - nourriture s04q49 : +54,7 ;
  - emploi secondaire : +55,1 ;
  - main-d'œuvre des parcelles : −18,9.

Après la fusion :
- régénérer le SEN 2021 ;
- faire refaire le relock du lab protégé par deploy (Q478 a).

Questions envoyées à roadmap, en attente :
- part du ménage sur les pertes des indépendants ;
- Q-96a : déduction des salaires versés ;
- Q-96b : destination de l'emploi secondaire ;
- Q-96c : non-résidents, option `individus_residents` prête mais inactive, consommation −229,1 Md ;
- Q-96d : extension au Mali, à la CIV et à 2018.

Numéros dans `decisions.yml` : Q479 (pertes), Q481 à Q484 (Q-96a à Q-96d), toutes ouvertes le 1er janvier à 14 h 30.

1er janvier 2027, après-midi : PR #100 (ferme #99, tbs-explorer#31, Q494 a), assignée à l'auteur, CI verte.
- Le calage lit désormais les cibles de l'année des données. Sans cible de cette année : `CibleAbsente`.
- L'ancien calage sur le SEN 2021 appliquait les cibles 2011 : consommation × 0,746, revenus × 0,968.
- Aucune sortie publiée ni aucun lab ne l'utilisait.

Reste à décider :
- les cibles 2021 du classeur des coauteurs (accord requis) ;
- ~~l'affichage des coefficients de passage par instrument (Q494 a)~~ : fait le 1er janvier 2027.
  - #103 (ferme #102) : exports et contrat de cibles, avec les recettes SEN 2021 dans `data/recettes_publiees.yaml`. Assignée à l'auteur, empilée sur #100.
  - openfisca-policy-app 0.25.0 (PR #50, fusionnée) : tableau de la page « Données ». Relock fait par deploy le
    1er janvier (deploy#201, 0 écart sur les cas types des 9 labs publics) ; labs protégés plus tard (gel Q23 ; le
    Sénégal avec le relock groupé de Q478 a).

1er janvier 2027, fin d'après-midi : #105 (pilote de plausibilité, tbs-explorer#34) instruite, PR #106 (assignée,
« À relire »).
- Mali 2021 : 1 088,7 Md d'achats comptés dans `dtot` sont sans poste (aliments hors des 20 postes 708,9 ;
  restauration 379,8).
- Option `fichier_rattachement`, inactive : ces achats vont aux postes de l'oracle de même classe COICOP.
  Effet : TVA 357,8 → 452,4 Md (+94,6) ; douane +8,8 Md.
- Deux questions à roadmap : activer le rattachement (reco a) ; statut des fruits et légumes frais (reco a, exonérés ;
  +36,5 Md au taux normal).
- Autres constats du pilote : `s02q16` au Mali (LAB-24) ; salaires versés au Mali, 602 Md (Q484, extension de #96).

2 janvier 2027 : décisions de l'auteur Q479 a, Q481 a, Q482 a, Q483 a, Q484 a, Q498 a, Q499 a, Q500 a, Q501 d, Q502 a.
- Fusionnées par roadmap : #92, #95, #97 (non-résidents retirés au SEN 2021, Q483 a), #100, #103, #106 (rattachement
  Mali 2021 actif : TVA 357,8 → 452,4 Md).
- SEN 2021 regénéré (20270102-1131_2aea52f) ; relock du lab protégé fait par deploy (deploy#206 ; IR 2021 +8,72 %,
  revenu disponible −4,31 %).
- Ouvertes, assignées à l'auteur :
  - #111 (médicaments CIV exonérés, Q502 a ; ouverte par tbs-explorer) ;
  - #112 (avertissement « non publiable seul » dans les exports, Q500 a) ;
  - #113 (composantes de #96 au Mali 2021, à la CIV et au SEN 2018, Q484 a).
- Conflit à régler : avec #113, `rev_i_autres` CIV 2021 passe de 48,1 à 192,0 Md et le ménage de #108 ne pèse plus
  que 14,6 %. L'avertissement de #112 est alors à retirer ou à réécrire.
- Questions envoyées à roadmap :
  - non-résidents en CIV (ils ont des revenus propres ; reco a : les retirer) ;
  - forme de la variante d'informalité, Q501 d (reco b : paquet Zenodo de Bachas et al., à télécharger dans un
    navigateur ; sinon pente moyenne −10,2).
- Après la fusion de #113 : productions MLI 2021, CIV 2021 et 2018, SEN 2018, si un lab les lit.

Côte d'Ivoire 2021 (pilote, tbs-explorer#35) :
- C17, issue #108 : un ménage (poids 4 661) porte 58 % de `rev_i_autres` (6 M FCFA en `s05q14`, cohérents avec sa
  consommation). Question à roadmap : garder et signaler (reco a), étendre le bornage à `s05`, ou plafonner au p99.
- `Produits_CIV.xlsx` : 256 produits sur 501 sans code COICOP (9,9 % de la dépense). Sans effet sur la simulation (TVA
  lue dans la colonne `tva`) ; fausse les contrôles alimentaires C18 à C20. À compléter avec l'accord de l'auteur
  (fichier du Dropbox).
- Taille des ménages : `hhsize` inférieur au nombre de membres sur 322 ménages (commentaire sur #96) ; à traiter
  avec Q483 (non-résidents). Fait : Q503 a (02/01/2027), non-résidents retirés en CIV 2021 (567 lignes) et 2018
  (732), #113.

### Attend les coauteurs TaxIneq (questions du 11/01, `questions-coauteurs-2027-01-11.md`)

- Q0 à Q11 : accès 2011-2015, bornes par la consommation, élevage, indépendants, produits, transferts publics
  (s15), douane avant 2015.
- Mali 2021 : revenu de marché inférieur à la consommation (lié aux bornes, Q1 et Q2).
- ENV 2015 : nomenclature de `f3b_codentreprise` (commerce = 50000 à 52999) et classement fiscal des réparations.
- Colonnes `A_DECIDER` des EHCVM (`cov_i_cadre`, `cov_i_categorie_CGU`, secteurs ; LAB-24, réunion du 07/01).

### Attend une donnée

- CIV 2014 : `AFD/aliment_apureT.dta` et la section M (demandés aux coauteurs).
- Accises spécifiques (produits pétroliers, TIPP au Mali, RUTEL) : `taux_implicite.xlsx` introuvable, ou des quantités
  (#61, lacune 2).
- Sénégal avant 2013 : texte de la loi n° 2009-19 (taux d'accise de l'ESPS 2011 ; #61, lacune 3).
- Coût ambulatoire du Mali (410 FCFA) : comptes de la santé du Mali pour recouper la GHED (#62, point 3).
- `adherent_cga` : non observé dans les enquêtes, laissé à faux (borne haute ; PR #69).

## #59, impôt des petits contribuables CI (PR #69) : Q271 a et Q272 b appliquées le 29/12

Reports :
- La nomenclature de `f3b_codentreprise` (ENV 2015) est déduite des libellés : codes 50000 à 52999 pris comme branche
  commerce. Aucune documentation de l'enquête ne la confirme.
- Les réparations (50200, 50420, 52500) sont classées en commerce, comme dans la modalité 6 de `s10q17a` de l'EHCVM.
  Leur classement fiscal reste à vérifier.
- La clé `[env_2015] afd` : configurée le 29/12 (`docs/pipeline.md`, `other_taxes` CIV 2014 = 18,76 Mds).
- Effet du taux commerce : -6,1 % sur l'EHCVM 2021, contre -10 % attendu. L'IME ne distingue pas le commerce.

## Fait

- Point 9 : le bug NaN de `inflate_variables_sum_to_target` était déjà corrigé sur `master`. Liste des impôts
  indirects modifiée en place, et `fillna` non défini : corrigés dans openfisca-ceq 3.0.1 (openfisca/openfisca-ceq#121).
  Lien mort vers `documentation/backlog.md` : `docs/pipeline.md` réécrit (état vérifié le 25/12).
- Point 7 : test `test_simulation_croisee` (législation du Sénégal sur les données du Mali). Les postes perdus sont
  listés dans `scenario.postes_ignores`, avec un avertissement. Tableau des combinaisons dans `docs/pipeline.md`.
- Point 8 : `results.inequality.means_by_decile`, moyenne par habitant des revenus et de la consommation, par décile.
- Point 5 : `social_security_contributions` = agrégats du cœur (santé, retraite, autres) ; valeurs inchangées
  (SEN 88,33, MLI 19,27, CIV 275,67 Md FCFA).

## Décisions de l'auteur (25/12, relayées par roadmap, wt_gr8nuyrkz9bv) : appliquées le 26/12

1. **Douane des « biens spécifiques » avant 2015 : option A.** Avant 2015, les produits que la nomenclature TaxIneq
   place dans la bande à 35 % du TEC de la CEDEAO (Mali : 3, Côte d'Ivoire : 13) paient la bande
   `consommation_finale` (20 %) du TEC de l'UEMOA. Codé dans l'étude comme repli conventionnel
   (`openfisca_ceq_afrique_ouest/replis.py`, appliqué par `build_ceq_survey_scenario`), nomenclature intacte.
   Mali 2011 : douane 21,2 Md FCFA ; Côte d'Ivoire 2014 : 168,5. Question du classement UEMOA posée aux coauteurs
   (Q11 de `questions-coauteurs-2027-01-11.md`). Les labs (Mali 2.6.0, Côte d'Ivoire 1.8.0) peuvent reprendre le
   même repli (`TaxeIneqCountry.conventional_fallbacks`) : à deploy de décider, pas de montée du cœur avant le 07/01
   sans le lui dire.
2. **`nontaxable_income`** : autoconsommation, loyer imputé et dons ajoutés ; `other_income` laissé dehors tant que
   son contenu n'est pas documenté. Sans effet sur les résultats.
3. **Simulations croisées sans perte de consommation** : non, tant qu'aucune étude ne le demande.

## Reports (issue #3, points à décision ou à source)

- Points 1 à 4 et 6 : branche `ceq` du Sénégal, impôts directs du Mali et de la Côte d'Ivoire, accises et taxes
  spécifiques (fichier `taux_implicite.xlsx` à retrouver), dépenses publiques hors éducation. Ce sont des choix de
  modélisation ; ils restent ouverts dans l'issue #3.
- Point 8 : exports reproductibles : commande `python -m openfisca_ceq_afrique_ouest.results.exports` (issue #57,
  voir `docs/pipeline.md`) ; `notebooks/export.ipynb` retiré. Reste : la lancer sur les enquêtes locales.
- Sénégal sur données de la Côte d'Ivoire 2014 : `abattement_proportionnel[abattement_forfaitaire]` vaut `null`
  depuis 2013 dans openfisca-senegal ; la législation de 2014 ne s'applique donc pas avec le code actuel.

## Hors OUT-06 : EHCVM au format TaxeIneq (LAB-24, session deploy)

Sonde de deploy (25/12) : le builder EHCVM produit des codes bruts que `build_ceq_data` ne lit pas. Partage convenu :
deploy fait la partie mécanique (recodages et étiquettes) en PR ici ; relecture par la session de ce dépôt. Choix de
méthode soumis à l'auteur :
- `cov_i_cadre` à partir de la csp EHCVM (10 modalités → cadre / non-cadre) ;
- `cov_i_categorie_CGU`, `cov_i_secteur_calage`, `cov_i_secteur_activite` (vides en 2021) ;
- `rev_i_transferts_publics` du Sénégal 2021 (vide ; `income_loader` refuse une colonne vide).
Échéance indicative : réunion TaxIneq du 07/01/2027.

PR #42 (année d'enquête paramétrable) : fusionnée le 25/12, CI verte ; `build_ceq_survey_scenario` accepte
`survey_year`.

PR #45 (`ehcvm-production`, produire EHCVM au format TaxeIneq) : relue le 26/12, d'accord sur le fond (recodages
conformes à l'ESPS). Bloquée par un conflit avec #42 dans `income_loader.py`, résolution indiquée dans la PR et
testée en local (144 réussis, 29 sautés ; test CIV 2021 sur données réelles réussi). À deploy de résoudre et de
fusionner. Reports issus de la PR :
- niveau d'enseignement : le builder lit `s02q16` (année dans le cycle), pas le cycle ;
- SEN 2021 : `ParameterNotFoundError abattement_proportionnel[abattement_forfaitaire]` au 2021-01-01
  (openfisca-senegal ; signalé à la session senegal le 26/12) ;
- MLI 2021 : revenu de marché (3 558,7 Md) inférieur à la consommation (4 415,9 Md), à regarder côté données ;
- fichiers provisoires : transferts publics SEN et MLI mis à zéro, à dire dans tout tableau qui en sortira.

## Suivi du 26/12

- Comparaisons du Mali et de la Côte d'Ivoire rejouées après la PR #40 : inchangées (PR #43).
- Décisions de l'auteur appliquées (douane avant 2015, `nontaxable_income`) ; PR #45 relue.
