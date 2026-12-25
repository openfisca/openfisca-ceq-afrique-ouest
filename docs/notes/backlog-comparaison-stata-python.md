# Backlog : comparaison Stata / Python des fichiers CEQ finaux (OUT-05)

État au 25/12/2026 : outil fusionné (PR #36), Côte d'Ivoire en mode conditionnel, résultats dans `docs/donnees/comparaison-stata-python.md`.

## Décisions prises

- **Côte d'Ivoire 2014** (25/12/2026) : A et B. Le fichier `AFD/aliment_apureT.dta` est demandé aux coauteurs (voir
  la roadmap) ; en attendant, mode conditionnel `env_2015 produire --alimentation-du-run <wip>` : tables finales
  identiques (household 487 / 487, person 26 / 26), sous condition de l'alimentation du run.

## Reports

- Côte d'Ivoire : à réception de `aliment_apureT.dta`, produire sans `--alimentation-du-run` et refaire la
  comparaison (contrôle du code qui lit l'alimentation, jamais comparé).
- Côte d'Ivoire : étiquette de `cov_i_sexe` inversée entre le do-file (1 homme) et le fichier livré (1 femme) ; à
  signaler aux coauteurs.

- Sénégal : `direct_transfers` (2 ménages, 0,03 FCFA) : diagnostiqué et corrigé le 25/12/2026 (somme par ménage en
  double précision). Reste à rejouer la comparaison du Mali et de la Côte d'Ivoire après ce correctif.
- Mali : loyer imputé (produit 83) à 8,7e-14 en relatif (LAPACK, voir `emop-2011-mli.md`). Connu, non corrigeable
  sans tolérance.
- L'outil ne compare que les tables `build_ceq_data` (person, household). Il ne compare pas les sorties simulées
  (revenus CEQ), qui ne servent pas à contrôler les builders.
