# Registre des choix TaxIneQ (ESPS 2011, EMOP 2011, ENV 2015)

Le portage reproduit les fichiers `TaxeIneq_inc_harm_<PAYS>.dta` de l'étude TaxIneQ (2020). Le `LIGNAGE.md` de chaque
enquête relie chaque colonne à une ligne de do-file. Le registre ajoute ce que le lignage ne dit pas : **ce que les
auteurs ont tranché** là où le questionnaire ou la loi laissait une question ouverte, avec le texte en regard.
Documentation seulement : aucun résultat ne change.

## Fichiers

| Enquête | Registre | Choix | Pièces manquantes | Cartes |
|---|---|---|---|---|
| ESPS 2011 (Sénégal) | `data/esps_2011/choix.yaml` | 12 | aucune | 9 |
| EMOP 2011 (Mali) | `data/emop_2011/choix.yaml` | 12 | 2 | 10 |
| ENV 2015 (Côte d'Ivoire) | `data/env_2015/choix.yaml` | 12 | 2 | 10 |

Chaque registre a trois clés :

- `choix` : le schéma de tbs-explorer (`tbs_explorer/registre_choix.py`, tbs-explorer#17), étendu du champ
  `colonnes`. Chaque choix a une version `taxineq` (nature `reproduite`, source = do-file et lignes relues), une
  variante si elle a un sens (nature `proposee`), une raison (`droit`, `bonne_pratique`, `ecart_execution`,
  `convention`), un statut (`a_trancher`, ou `attend_source` avec la question aux coauteurs), et le texte du
  questionnaire ou de la loi dans `source`. Le choix porte sur les seules colonnes que le modèle lit (colonne
  « cibles » du `LIGNAGE.md`).
- `pieces_manquantes` : un fichier d'entrée absent par entrée, avec le programme qui le lit et les colonnes « sous
  condition » qui en dépendent.
- `cartes` : textes fr et en des cartes de relecture, chacune renvoyant (`ref`) à un choix ou à une pièce.

Contrôle du schéma : `python -m tbs_explorer.registre_choix data/*/choix.yaml` (dans tbs-explorer).

## Lots de relecture

`python -m openfisca_ceq_afrique_ouest.data.cartes_taxineq <enquete> -o <lot.yml>` assemble un lot au format
`ppg-review-pack` du socle (`core/docs/conventions/review-pack.md`) :

- les cartes viennent de la clé `cartes`, dans leur ordre ;
- la pièce probante (`source`) est reprise du registre ;
- la phrase « ce qui est reproduit à l'identique » est comptée par le code dans le `LIGNAGE.md` ;
- la première carte doit être neutre (une convention ou une pièce manquante), sinon le générateur refuse.

Le lot et sa page (`ppg-review-pack build`) s'écrivent **hors git**, dans `~/rendus-brouillons/cartes-taxineq/<pays>/`.
Rien n'est envoyé : tout envoi à un coauteur demande l'accord de l'auteur. Aucun enjeu chiffré (`stake`) n'est encore
écrit : chaque chiffre devra venir d'un calcul du code.

## Ce que la rédaction a établi (31/12/2026)

- **Mali : aucun fichier de données ne manque.** Les cinq entrées du programme 2b sont présentes. Les six colonnes
  « sous condition » le sont à cause des tirages aléatoires de Stata (graine 150, ordre des observations, version de
  Stata non fixée). Les pièces qui manquent sont **la version du programme 2b qui a produit le fichier livré** (celle
  du dossier s'arrête sur `exit`, ligne 766, avant la colonne cadre et le traitement des valeurs extrêmes) et **le
  journal du run Stata**.
- **Côte d'Ivoire :** deux fichiers manquent, `AFD/aliment_apureT.dta` (lu en 1b, ligne 83) et `WB/Section M.dta`
  (lu en 1c, ligne 764). La seconde touche aussi la colonne `depense` du fichier produits : c'est une septième colonne
  sous condition.
- **Questionnaire ivoirien :** celui de 2015 n'est pas dans la documentation locale. Les citations viennent du
  questionnaire pilote de 2014, ou des libellés des fichiers de 2015 quand ils diffèrent.
- **Écarts présumés, à confirmer par les coauteurs** (lignes relues) :
  - Côte d'Ivoire : un montant trimestriel est multiplié par trois (1b, lignes 286-293) ; le coût des cultures
    compte deux fois les engrais et pas les pesticides (1b, ligne 208) ; un fonctionnaire affilié à une caisse de
    retraite est classé dans le privé (1a, lignes 643 et 649) ;
  - Sénégal : les inclassables reçoivent des codes de secteur décalés d'un cran (3b, lignes 177-180) ; les
    transferts reçus de l'État sénégalais ne sont versés dans aucune colonne (3b, ligne 319) ;
  - Mali : la tranche de revenu déclarée ne joue presque pas dans l'imputation (2b, lignes 314-382).

## Limites

- Rédigé par des sessions : aucun choix n'est `etabli` (il faut une réponse humaine), aucun effet n'est mesuré
  (`ecarts: []`).
- Sénégal : la nomenclature des branches (E20) n'a pas été relue ; l'article 77 ter du CGI sur la CGU est cité
  d'après les paramètres d'openfisca-senegal, pas d'après le Journal officiel.
- Mali : aucun texte de loi sur la CGU ni sur les professions libérales n'a été trouvé dans openfisca-mali.
- Côte d'Ivoire : l'origine de la grille de codes de la CGU n'a pas été trouvée ; les notes A-x et D-x citées par le
  code de portage n'ont pas été retrouvées.
