# Backlog : comparaison Stata / Python des fichiers CEQ finaux (OUT-05)

État au 25/12/2026 : outil fusionné (PR #36), résultats dans `docs/donnees/comparaison-stata-python.md`.

## Décisions attendues

- **Côte d'Ivoire 2014 : pas de comparaison possible**, car `AFD/aliment_apureT.dta` est absent et
  `env_2015 produire` s'arrête.
  - A. Demander le fichier aux coauteurs TaxIneq (envoi à un tiers : accord requis). Avantage : comparaison complète,
    au même niveau que le Sénégal et le Mali. Inconvénient : délai, dépend d'un tiers.
  - B. Mode conditionnel : reprendre les dépenses alimentaires du fichier intermédiaire du run
    (`CIV/wip/all_consowide_hhdata.dta`, présent), comme le fait déjà `test_env_2015_reproduction_taxineq`, et produire
    des fichiers finaux à comparer. Avantage : faisable tout de suite, sans tiers. Inconvénient : contrôle partiel
    (l'alimentation n'est pas reproduite) ; il faut ajouter une option à `env_2015 produire`, qui touche aussi les
    revenus (autoconsommation), soit environ une session.
  - Recommandation : A, et B en attendant si la démo du 04/01 doit montrer la Côte d'Ivoire. Elle changerait si le
    fichier est définitivement perdu (alors B seul).

## Reports

- Sénégal : `direct_transfers` diffère sur 2 ménages, de 0,03125 FCFA (relatif 7,9e-8). Probablement un arrondi en
  simple précision ; non diagnostiqué.
- Mali : loyer imputé (produit 83) à 8,7e-14 en relatif (LAPACK, voir `emop-2011-mli.md`). Connu, non corrigeable
  sans tolérance.
- L'outil ne compare que les tables `build_ceq_data` (person, household). Il ne compare pas les sorties simulées
  (revenus CEQ), qui ne servent pas à contrôler les builders.
