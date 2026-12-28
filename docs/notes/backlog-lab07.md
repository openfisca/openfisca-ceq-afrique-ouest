# LAB-07 : détail par produit des marches imputées des cas types — reports

État (branche `lab-07-decomposition-produits`) : TVA et droits de douane se déplient par division COICOP 1999
(`typical_households.DIVISIONS`), imputées avec les mêmes voisins que la marche ; testé sans données
(table synthétique, générateur d'openfisca-ceq sur le système du Sénégal, cascade avec table synthétique).

## Reste à faire

1. **Essai sur enquête** (non lancé : calcul lourd interdit pendant la vérification en cours). Commande, à lancer
   seule, avec `ppg-long`, sur chaque pays dont les données sont présentes :

   ```sh
   # environnement d'un lab (openfisca-policy-app et paquet pays installés), code de la branche en tête
   PYTHONPATH=<checkout de la branche> ppg-long -- ~/projets/public-policy-labs/senegal/.venv/bin/python -m pytest -q \
     openfisca_ceq_afrique_ouest/tests/test_typical_households.py -k "senegal_grid or senegal_disposable" \
     -W error::UserWarning
   ```

   Idem avec les environnements `mali` (`-k "mali_grid or mali_disposable"`) et `cote-divoire`
   (`-k "cote_d_ivoire_grid or cote_d_ivoire_disposable"`), un pays à la fois.

   `-W error::UserWarning` fait échouer l'essai si `detail_columns` écarte une marche (variables par poste
   incomplètes ou somme des divisions hors tolérance) : vérifier alors l'écart signalé.
2. **Marche accises** après openfisca-ceq#125 et openfisca-ceq-afrique-ouest#65 : ajouter `"excises":
   "excise_taxes"` à `IMPUTED`, sa taxe par poste à `POSTE_TAXES` (selon les variables par poste que #125
   génère), ses libellés `typical.step.excises[_<division>]` (fr, en).
3. Libellés des divisions : courts, à relire par l'auteur ; division `00` (« autres postes ») si un code de la
   nomenclature ne commence pas par 1 à 12.
4. Tolérance du contrôle (`DETAIL_RTOL = 1e-4`, `DETAIL_ATOL = 1 FCFA`) fixée d'après le float32 d'OpenFisca, à
   confirmer sur enquête (écart maximal observé à noter ici).
