# Questions aux coauteurs — relance du 11/01/2027 (TaxIneq refait depuis les EHCVM)

Destinataires : Robilliard, Czajka, Akim (noms tels que dans le plan ; adresses à reprendre du mail du 21/12).
Contexte : mail TaxIneq du 21/12/2026 (avis demandé sur le plan « refaire TaxeIneq_inc_harm / TaxeIneq_prdt depuis
les EHCVM 2018 et 2021 »), sans réponse à ce jour ; relance unique prévue le 11/01. Note préparée le 24/12/2026,
NON envoyée, NON commitée. Source de tous les chiffres : `plan-ehcvm-taxineq.md` (même dossier), entrées du 21 au
24/12 ; code : `openfisca_ceq_afrique_ouest/data/ehcvm/` (master 39a080c).

Conventions : montants en milliards de FCFA (Md) pondérés par `hhweight`, EHCVM 2021 sauf mention ; « vérifié » =
recalculé sur la collection par notre code ; « non vérifié » = lu ou déduit, pas recalculé. Classement des écarts :
L (législation), V (variables), I (implémentation). Chaque question donne une recommandation ; ce qui est déjà
appliqué est dit, avec ce que coûte un retour en arrière.

## Ce qui est déjà fait (pour information, pas de réponse attendue)

- Builders EHCVM 2018 (CIV) et 2021 (CIV, SEN, MLI) dans un module générique d'openfisca-ceq-afrique-ouest, codage
  des modalités par pays ; les modèles OpenFisca pays ne chargent plus aucune enquête. Builders 2011-2015 (ENV 2015
  CIV, ESPS 2011 SEN, EMOP 2011 MLI) portés au même endroit, reproduction des fichiers de 2020 identique (empreintes).
- Contrôle démographique et conso : Σ pondérée `cov_m_conso` = Σ pondérée `dtot` d'`ehcvm_welfare`, exacte, dans
  les 3 pays (vérifié).
- Pêche SEN : calculée (ventes dans `s18_2_me`/`s18_3_me`, structure en 3 modules au lieu de 5) ; question close.
- Pêche MLI : section 18 au questionnaire mais NON diffusée (aucun s18 au catalogue 6275 ni au DDI ; vérifié) →
  volet à 0, journalisé.
- Nomenclature cible des produits SEN/MLI : prise dans les oracles `TaxeIneq_prdt_SEN/MLI` (168 et 103 postes).

## Questions en suspens depuis le mail du 21/12

### Q0. Fichiers et accès 2011-2015 (étapes B1, B2)
- Faits : fichiers manquants pour compléter 2011-2015 (CIV `aliment_apureT`, section M ; MLI fichier 2b sans
  `exit`) ; accès officiel ESPS 2011 (ANSD), EMOP 2011 (INSTAT), ENV 2015 (ANStat) non obtenu (catalogues IHSN :
  « data not available »).
- Demande : pouvez-vous transmettre ces fichiers, ou indiquer le contact qui les a fournis en 2020 ?
- Sans réponse : la comparaison 2011-2015 / 2018-2021 (B3) reste limitée aux colonnes que nos portages reproduisent.
  Côte d'Ivoire, en attendant (25/12) : production en mode conditionnel, alimentation reprise du run
  (`CIV/wip`) ; tables finales identiques aux vôtres sous cette condition.
- Au passage (vérifié) : `TaxeIneq_inc_harm_CIV.dta` étiquette `cov_i_sexe` 1 « femme », 2 « homme », à l'inverse
  de `1d-gen-ceq-data.do` (l. 103 : 1 « homme », 2 « femme »). Laquelle est la bonne ?

### Q1. Bornes par la consommation : plancher −2 × dtot, plafond 10 × dtot
- Faits (vérifiés) : règle écrite AVANT calcul le 22/12 ; appliquée par ligne source aux marges nettes annuelles des
  entreprises (s10) et aux transferts privés reçus annualisés (s13). CIV 2021 : 1 665 marges négatives, 122
  plafonnées à −2 × dtot (ex. 28,3 M de charges pour 4 M de CA) ; indépendants « taxés » −351,7 → +461,7 Md. CIV
  2018 : une ligne de transfert à 250 M FCFA/mois (ménage 157/7) pèse 2 028 Md sur 2 633 ; une entreprise (52/3) à
  350 M FCFA/mois pèse ≈ 94 % de 4 957,7 Md. Aucune règle d'aberrants trouvée dans les do-files TaxIneq.
- Options : (a) garder [−2, 10] × dtot ; (b) autres coefficients ; (c) aucune borne, aberrants signalés seulement ;
  (d) corrections de saisie au cas par cas (÷ 1000…), journalisées.
- + / − : (a) simple, symétrique, journalisée, mais coefficients sans source ; (c) fidèle aux données, mais un
  ménage peut porter la moitié d'un agrégat ; (d) plus juste ligne à ligne, invérifiable sans l'enquêteur.
- Reco : (a). Changerait la reco : une règle d'aberrants dans vos programmes ou dans ceux de la Banque mondiale.

### Q2. Bornage des volets agricoles, par pays
- Faits (vérifiés) : la même borne est appliquée aux volets cultures / élevage / pêche au SEN et au MLI, pas en CIV
  (pas d'anomalie). SEN : retire 17,2 Md ; l'élevage reste négatif, de façon CONCENTRÉE et non diffuse (voir Q3 bis : 23
  ménages à achats d'aliments > dtot pèsent −78,8 Md, le bornage n'en retire qu'environ 3 Md). MLI : après les
  correctifs d'unités du lait (Q4), le bornage ne retire plus que 11,9 Md (1 ménage plafonné, probablement 1247/9 :
  30 bovins pour 100 M FCFA, 3,33 M/tête contre une médiane nationale de 200 000 ; identité du ménage non vérifiée).
- Options : (a) garder le choix par pays (SEN, MLI oui ; CIV non) ; (b) borner partout ; (c) ne borner nulle part
  et corriger seulement les aberrants identifiés (MLI 1247/9 : correction indécidable).
- + / − : (a) colle aux anomalies constatées, mais traite les pays différemment ; (b) uniforme, change la garde CIV ;
  (c) aucune règle sans source, mais laisse au MLI 1 ménage à 85 × dtot.
- Reco : (a), et au MLI le garder pour ce seul ménage tant que (c) est indécidable.

## Élevage

### Q3. Achats d'animaux (s17q09) : charge ou investissement ? Lait transformé (s17q40) : vente ?
- Faits : aucun do-file TaxIneq ne fait « ventes − charges » pour l'élevage (SEN 2011 : revenu d'activité déclaré des
  actifs agricoles, `3b` l. 244 ; MLI : `2b` l. 695, idem ; CIV ENV 2015 : ventes nettes g10 + g12 sans charges,
  `1b` l. 140-159). La variation de cheptel n'est pas calculable en 2021 (pas d'effectif de début). SEN 2021 (vérifié) :
  achats d'aliments 332,7 Md > toutes les ventes 261,9 Md (dont ovins 172,9 : embouche de Tabaski ? non vérifié) ;
  23 ménages à aliments > dtot pèsent 101,4 Md d'aliments (détail en Q3 bis).
- APPLIQUÉ au SEN seul (décision du 24/12) : s17q40 ajouté aux ventes, s17q09 sorti des charges : élevage brut
  −154,53 → −94,16 Md ; `rev_i_agricoles` −82,66 → −32,01 (puis −29,80 avec Q5-A).
- NON APPLIQUÉ (vérifié le 24/12 sur master 39a080c, script /tmp/mli_s17q09/mesure.py) : CIV : s17q40 absent de
  la collection ; s17q09 hors charges : élevage 32,3 → 86,3 Md (CIV non bornée), `rev_i_agricoles` 1 352,6 →
  1 406,6. MLI (correctifs A-D inclus, s17q40 déjà compté) : élevage brut 68,1 → 150,7 Md, borné 56,2 → 138,0
  (plafonnés/plancherés 1/4 → 1/3), `rev_i_agricoles` 106,0 → 187,8.
- Options : (a) s17q09 hors charges partout ; (b) au SEN seul (état actuel) ; (c) charges partout (retour arrière
  SEN) ; (d) s'aligner sur la règle oracle (ventes brutes, ou revenu d'activité déclaré).
- + / − : (a) cohérent entre pays, déplace CIV de +54 Md et MLI de +82 Md ; (b) répond à l'anomalie SEN seulement ; (d) comparable
  aux fichiers 2020, mais ignore les charges que l'EHCVM mesure.
- Reco : (a), l'achat d'animaux étant un investissement en cheptel. Changerait la reco : votre préférence pour la
  comparabilité avec 2011-2015 (d).
- Sous-question : autoconsommation animale et abattus (Tabaski), lait autoconsommé ou donné (s17q32) ne sont pas
  valorisés en revenu ; faut-il les compter ?

### Q3 bis. Achats d'aliments (s17q51) : dépense mensuelle saisie en total de période ? (SEN surtout)
- Faits (vérifiés le 25/12, master b8d72f4, élevage SEN brut −91,96 Md avant bornage) : le négatif est concentré.
  Calcul ligne à ligne, sans bornage : 2 249 ménages négatifs portent −250,9 Md, compensés par +157,3 Md de
  positifs ; les 10 premiers pèsent −69,6 Md, les 23 ménages à aliments > dtot −78,8 Md. Par espèce (ventes /
  aliments / net) : ovins 84,7 / 172,9 / −97,0 ; poules 35,3 / 77,7 / −44,2 ; bovins 93,5 / 33,9 / +52,2.
- Le niveau d'ensemble paraît réel : aliments mensuels par tête, médiane ovins SEN 3 750 FCFA (MLI 2 000, CIV 675) ;
  SEN 2018 : 3 000 (260,1 Md d'aliments) ; libellé de s17q51 identique partout (« en moyenne chaque mois »).
- La queue ressemble à une saisie du total de la période : R = aliments annuels / (effectif servi × prix médian de
  vente sur pied de l'espèce) ; médiane SEN 0,40 (CIV 0,13 ; MLI 0,11), p99 14,0. Ex. 57/13 : 7 ovins, 1 248 000
  FCFA/mois × 12 (178 000 FCFA/tête/mois). Indice de saisie annuelle (s17q51 multiple de s17q50) : 42 % des lignes
  à R > 2 contre 19 % ailleurs, sur 24 lignes seulement : FAIBLE, non probant. Certains cas sont plutôt des pertes
  réelles (84/9 : 4 700 poussins achetés, 2 500 vendus).
- Option PRÉPARÉE, NON ACTIVÉE (`ConfigPays.elevage_aliments_seuil`) : s17q51 lu en total de période si R > seuil
  et s17q50 > 1, journalisé. Seuil 5 : SEN 144 lignes, aliments −92,5 Md, élevage brut −91,96 → +0,40 Md ; MLI
  40 lignes, 68,1 → 105,2 ; CIV 16 lignes, 32,3 → 35,3. Seuil 10 : SEN 57 lignes, → −44,5 Md.
- Options : (a) rien (−92 Md assumé et signalé) ; (b) activer l'option (seuil 5, ou autre) ; (c) plafonner les
  seuls aliments (≤ dtot ou ≤ k × valeur du cheptel) ; (d) s'en remettre à une source (ANSD, apurement EHCVM).
- + / − : (a) aucune règle sans preuve, mais un élevage négatif de 92 Md au SEN ; (b) ramène l'élevage SEN à ≈ 0,
  mais règle non prouvée et seuil arbitraire ; (c) simple, mais tronque aussi de vraies pertes ; (d) le plus sûr,
  dépend d'un tiers.
- Reco : (b) au seuil 5 pour SEN et MLI si vous ne connaissez pas de règle d'apurement ; (d) si l'ANSD ou la Banque
  mondiale en a une. Non appliqué en attendant votre avis.
- Ce qui reste non compté en revenu (lié à Q3) : ovins abattus au prix médian 28,5 Md (prix de Tabaski plus élevé,
  non vérifié) ; aliments déclarés à l'identique sur plusieurs espèces : 3,2 Md de copies (83 ménages).

### Q4. Lait saisi en annuel dans des champs journaliers (MLI) — pour information
- Faits (vérifiés) : 478/8 (2 555 l/animal/jour = 7 × 365) et 118/5 (2 250 l/animal/jour) ; lus en annuel au-delà de
  2 000 l/animal/jour (2 lignes). Un seuil à 50 l touchait 13 lignes à prix journalier plausible : écarté.
  Élevage MLI brut 68,11 Md, borné 56,20 ; `rev_i_agricoles` 105,97.
- Demande : objection ? Sinon, gardé.

## Indépendants (s10)

### Q5. A — propriétaire absent du registre ; B — double compte des matières premières
- Faits (vérifiés) :
  - A : lignes s10 dont le propriétaire n'est pas dans le registre publié (membre parti) — écartées en silence par le
    code CIV d'origine. MLI 130 lignes (−68,5 Md de déficits « taxés »), CIV 49 lignes (−43,43 Md). APPLIQUÉ MLI et
    SEN : rattachement au chef de ménage, journalisé (SEN : 0 ligne s10 touchée, 23 ventes d'élevage).
  - B : s10q49 = s10q47 avec s10q48 = 0 (matières premières sans produit transformé vendu : achat compté deux fois,
    I) : MLI 114 lignes, CIV 91, SEN 32. APPLIQUÉ MLI seul (taxé −75,93 → −30,97 Md).
  - NON APPLIQUÉ : CIV A taxé 455,51 → 412,08 Md ; CIV B → 468,88 ; SEN B taxé 698,87 → 705,81.
- Options : (a) A et B partout ; (b) état actuel (MLI A+B, SEN A, CIV rien) ; (c) retour à la règle CIV d'origine.
- + / − : (a) cohérent, déplace les gardes CIV/SEN ; (b) limite les changements aux pays où l'effet est massif.
- Reco : (a). Changerait la reco : une lecture différente de s10q47/s10q49 dans le questionnaire.

### Q6. Ventes nettes négatives et propriétaires inconnus dans l'attribution des marges
- Faits (vérifiés au SEN, I, notre code) : l'attribution individuelle des marges (`marge_attribuee`) perd (a) la marge
  des ménages à ventes totales négatives (s17q13 − s17q14 < 0 : 7 ménages, −2,03 Md non comptés) ; (b) avant le
  correctif A, la part des ventes dont le propriétaire est hors registre (+1,56 Md). Propriétaires NaN : CIV 7 700
  créneaux vides dont 1 seule ligne non nulle (+0,61 Md taxé) ; SEN 2 805 lignes, toutes à marge nulle. Concerne
  cultures, élevage et pêche des 3 pays.
- Résidus mesurés le 25/12 (2021, après bornage, marge non attribuée à un individu ; ménages / Md pondérés) :
  CIV cultures 37 / 3,85, élevage 4 / 5,37 ; SEN cultures 79 / 0,44, élevage 7 / −1,58 ; MLI cultures 27 / 0,01.
  Le −2,03 Md SEN ci-dessus est mesuré avant bornage ; −1,58 après. Une option « attribuer le résidu au chef »
  existe dans notre code (non activée) : `rev_i_agricoles` CIV 1 352,64 → 1 361,85 Md ; SEN −29,80 → −30,94 ;
  MLI 105,97 → 105,99 (total ménage conservé, vérifié). Pêche (3 pays) et élevage MLI : non repris dans cette mesure.
- Options : (a) attribuer la marge négative au chef (ou à parts égales entre déclarants) ; (b) la laisser hors revenu
  (état actuel), journalisée.
- Reco : (a), même règle que Q5-A ; l'enjeu n'est notable qu'en CIV (+9,2 Md, 0,7 % des revenus agricoles). Question aux coauteurs seulement sur la règle d'attribution d'un déficit ; la
  correction est de notre ressort.

## Produits (fichier TaxeIneq_prdt)

### Q7. Dons reçus exclus du fichier produits (SEN et MLI)
- Faits : MLI : l'oracle met les dons à part (`2a-gen-cons-data.do` l. 70-100, 386-394 ; vérifié) → exclus.
  SEN : le do-file 2011 n'a aucun poste « don » ; que les agrégats ANSD `depprod_*` contiennent des dons : indécidable.
  APPLIQUÉ au SEN aussi (24/12) : 449,1 Md exclus (4,3 % de la conso hors valeurs d'usage, dont 227,6 Md de repas
  hors ménage) ; couverture du fichier SEN 94,2 → 90,2 %. CIV : versés aux postes de la nomenclature ENV 2015, qui croise
  produit × mode (achat / don / autoconsommation) ; la question ne se pose donc qu'au SEN et au MLI.
- Options : (a) exclure au SEN et au MLI (dépense non payée, pas de taxe indirecte supportée par le ménage ; état
  actuel) ; (b) rattacher au produit acheté au SEN (état avant le 24/12).
- Reco : (a), journalisé avec un motif « don » distinct (aujourd'hui confondu avec `sans_equivalent`). Changerait la
  reco : si la taxe supportée par le donateur doit être imputée au bénéficiaire dans votre méthode.
- Côté revenus (APPLIQUÉ le 25/12, SEN et MLI) : les dons en nature reçus sont versés dans `rev_i_autres`, par
  tête, séparés des salaires, comme le do-file Mali 2011 (`2b-gen-inc-data.do` l. 617-709 : `cadeau/taille` dans
  `rev_i_autres`). `rev_i_autres` : SEN 61,4 → 519,7 Md pondérés, MLI 33,1 → 551,4 Md. CIV inchangée (dons laissés
  dans les dépenses par produit, comme `1d-gen-ceq-data.do`). Limites : un repas offert par l'employeur pourrait
  figurer à la fois en avantage en nature du salaire (`s04q47`) et en don, sans qu'on puisse le vérifier ; au SEN,
  9,2 Md viennent du partage par `hhsize` sur les membres du registre (830 ménages où les deux diffèrent).

### Q8. Recharge téléphonique MLI : poste 23 ou 24 ?
- Faits : rattachée au 23 « appel portable » par libellé EHCVM ; parts du poste 23 : 6,8 % (EHCVM 2021, pondéré)
  contre 0,1 % (oracle 2011, non pondéré) ; poste 24 « autres services tél. » 0,2 % contre 4,2 % → l'oracle semble
  la coder en 24 (non vérifié dans le do-file).
- Reco : passer en 24 si vous confirmez (ou si `2a-gen-cons-data` l'y range sans ambiguïté).

### Q9. Rattachements « incertains » à relire
- Faits : MLI 42 (toilette → 41, cantine → 38, habits + chaussures → 3, équipement solaire → 65…) ; SEN 27 (valeurs
  d'usage d'électroménager → « Petit équip. de maison », tomate séchée → pâte de tomate, recharge → opérateur
  Orange) + 17 autoconsommations de produits transformés. Liste : colonne `methode = incertain` des CSV
  `correspondance_ehcvm2021_{mli,sen}.csv`.
- Demande : relecture par l'un d'entre vous, ou accord pour les garder tels quels (part pondérée : SEN 6,5 %).

## Transferts publics (s15)

### Q10. Programmes sans barème (MLI, SEN) et calage
- Faits : CIV 2021 : barèmes × bénéficiaires déclarés, sans calage, 7,67 Md, soit ≈ 18 % des 43,6 Md exécutés
  (couverture publiée par programme) ; céréales exclues (ration PAM 2021 non établie). SEN : 17 programmes, aucun
  barème sourcé → montants NaN, bénéficiaires journalisés. MLI : 16 programmes ; seul montant sourcé : Jigisemejiri
  15 000 FCFA/mois/ménage en 2021 (doc. BM P175066, 2023), mais la ligne EHCVM « Transferts en cash du
  gouvernement/ONG » (191 lignes) mêle État et ONG ; PNR 2021 : 43 000 t pour > 1,3 M personnes, ration non sourcée.
- Options : (a) NaN tant qu'aucun barème n'est sourcé (état actuel) ; (b) imputer Jigisemejiri à toute la ligne
  cash MLI, avec réserve ; (c) caler sur les enveloppes exécutées (déforme le barème).
- Reco : (a) ; (b) seulement si vous jugez la part ONG faible. Demande : avez-vous des barèmes 2021 (SEN, MLI) ou
  les montants retenus en 2020 ?

## Droits de douane avant 2015 (base 2011-2015)

### Q11. Produits de la bande à 35 % du TEC de la CEDEAO avant son entrée en vigueur
- Faits : la nomenclature TaxeIneq (`Produits_MLI.xlsx` : 3 produits, `Produits_CIV.xlsx` : 13) classe des
  produits en « biens spécifiques », la cinquième bande du TEC de la CEDEAO (35 %), en vigueur au 1er janvier 2015.
  Les enquêtes de la base (Mali 2011, Côte d'Ivoire 2014) sont antérieures : la bande n'existe pas encore.
- Retenu par l'auteur (25/12, option A) : avant 2015, ces produits paient la dernière bande du TEC de l'UEMOA,
  consommation finale (20 %), et la nomenclature reste telle quelle. Codé dans l'étude comme repli tracé
  (`openfisca_ceq_afrique_ouest/replis.py`). Douane, avec ce repli : Mali 2011 21,2 Md FCFA, Côte d'Ivoire 2014
  168,5 Md FCFA.
- Demande : avant 2015, ces produits relevaient-ils bien de la catégorie 3 (20 %) de l'UEMOA, ou d'une autre
  catégorie ? Si vous les avez classés autrement dans les tableaux de 2020, quel classement avez-vous retenu ?

## Hors questions, pour mémoire
- CIV 2021 : codes s15 12, 13, 14 (163, 141, 59 ménages) sans libellé dans le fichier, le DDI 6273 et le
  questionnaire → exclus ; question pour l'ANStat, pas pour vous.
- CIV 2018 : nourriture contre travail (109 ménages) exclue faute de barème.

## Ordre de lecture proposé pour le mail
Q0, Q1, Q3, Q3 bis, Q5, Q7 (décisions de méthode qui déplacent des agrégats) ; puis Q2, Q6, Q10, Q11 ; puis Q4, Q8, Q9
(vérifications ponctuelles). Un mail court renvoyant à cette note en pièce jointe.
