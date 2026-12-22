"""Conventions de Stata reproduites par les préparations des données TaxIneq (AFD, 2020) : ENV 2015 (CIV),
EMOP 2011 (MLI), ESPS 2011 (SEN).

Module commun, réunion des trois modules ``_stata.py`` des branches d'enquête des modèles pays (openfisca-senegal
``data-enquete-2011``, openfisca-mali ``data-enquete-2011``, openfisca-cote-d-ivoire ``data-enquete-2015``). Celui du
Mali reprenait celui du Sénégal en lui ajoutant le type de stockage (``type_``, défaut ``float`` : mêmes résultats) ;
celui de la Côte d'Ivoire y ajoutait ``missing`` à :func:`rowtotal` et les gestes propres à ses do-files. Aucune
fonction n'a changé de résultat à la fusion (empreintes des sorties identiques avant et après, pour les trois
enquêtes).

- une valeur manquante est plus grande que tout nombre : ``x <= k`` est faux et ``x >= k`` vrai quand ``x`` manque ;
  voir :func:`le`, :func:`lt` et :func:`ge` ;
- ``gen`` crée une variable du type par défaut (``set type``) : ``float`` (simple précision, :func:`f32`) sauf si le
  run a fixé ``set type double``. Les do-files TaxIneq du Mali ont été exécutés ainsi : 2a en ``double`` (constaté sur
  le fichier livré, la commande n'est pas dans le do-file), 2b en ``float`` ; ceux du Sénégal et de la Côte d'Ivoire
  avec le type par défaut. D'où le paramètre ``type_`` de :func:`stocker` ;
- ``egen rowtotal`` ignore les manquants (somme nulle si tout manque, sauf option ``missing``) et accumule terme à
  terme dans la nouvelle variable, arrondie à chaque pas quand elle est ``float`` : :func:`rowtotal` ;
- ``egen sum()`` / ``egen total()`` additionnent en double précision et stockent le total en ``float``, manquants
  comptés 0 : :func:`total_par` ;
- ``collapse (sum)`` additionne dans l'ordre des lignes, sans compensation (pandas compense) : :func:`somme_collapse` ;
- ``recode`` applique la première règle qui convient et laisse la valeur sans règle : :func:`recode` ;
- ``summarize [aw=w]`` normalise les poids à l'effectif ; sa médiane (``detail``) est le premier ``x`` dont le poids
  cumulé dépasse la moitié du total, la moyenne avec le suivant à l'égalité exacte : :func:`moyenne_ecart_type_aw`,
  :func:`mediane_aw`.
"""

import warnings

import numpy as np
import pandas as pd

FLOAT = "float"
DOUBLE = "double"


def f32(x):
    """Arrondi en simple précision (stockage d'un ``gen`` Stata en ``float``), rendu en float64."""
    if np.isscalar(x):
        return float(np.float32(x))
    return pd.Series(x).astype("float32").astype("float64")


def stocker(x, type_):
    """Stockage dans une variable Stata de type ``type_`` (``"float"`` ou ``"double"``), rendu en float64."""
    if type_ == FLOAT:
        return f32(x)
    if type_ == DOUBLE:
        return float(x) if np.isscalar(x) else pd.Series(x).astype("float64")
    raise ValueError(type_)


def le(x, k):
    """``x <= k`` au sens de Stata (faux si ``x`` manque)."""
    return x.notna() & (x <= k)


def lt(x, k):
    """``x < k`` au sens de Stata (faux si ``x`` manque)."""
    return x.notna() & (x < k)


def ge(x, k):
    """``x >= k`` au sens de Stata (vrai si ``x`` manque)."""
    return x.isna() | (x >= k)


def rowtotal(*colonnes, type_=FLOAT, missing=False):
    """``egen ... = rowtotal(...)`` : somme ligne à ligne en ignorant les manquants.

    Comme ``egen``, l'accumulation se fait dans la variable créée, de gauche à droite, avec un arrondi au type de la
    variable à chaque terme (et non une seule fois sur la somme exacte). ``missing`` : manquant si tous les termes
    manquent.
    """
    total = pd.Series(0.0, index=pd.Series(colonnes[0]).index)
    for colonne in colonnes:
        total = stocker(total + pd.Series(colonne, index=total.index).fillna(0), type_)
    if missing:
        total[pd.concat(colonnes, axis=1).isna().all(axis=1)] = np.nan
    return total


def somme_collapse(table, cles, colonne):
    """``collapse (sum) colonne, by(cles)`` : somme séquentielle dans l'ordre des lignes, manquants comptés 0."""
    return table.groupby(cles, sort=True)[colonne].agg(
        lambda s: float(np.add.accumulate(s.fillna(0).to_numpy())[-1]) if len(s) else 0.0
    )


def chaine(x):
    """``string(x)`` de Stata sur un identifiant entier."""
    return x.astype("int64").astype(str)


def corriger_aberrants(serie, seuil, type_log=FLOAT, stockage=DOUBLE):
    """Bloc de correction des valeurs aberrantes des do-files TaxIneq.

    Sur le logarithme des valeurs non nulles (variable créée par ``gen``, de type ``type_log``), chaque valeur reçoit
    le nombre k (1 à 10) d'écarts-types qui la séparent de la moyenne ; celles à ``seuil`` écarts-types ou plus prennent
    la médiane des autres (``summarize, detail``), stockée dans le type de la variable corrigée (``stockage``). Les
    zéros et les manquants sortent à 0.
    """
    v = serie.where(serie != 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        ln_v = stocker(np.log(v), type_log)
    moyenne, ecart_type = ln_v.mean(), ln_v.std(ddof=1)
    sortie = v.copy()
    if ln_v.notna().any():
        niveau = pd.Series(0, index=v.index)
        if not np.isnan(ecart_type):
            for k in range(1, 11):
                hors = ln_v.notna() & ((ln_v >= moyenne + k * ecart_type) | (ln_v <= moyenne - k * ecart_type))
                niveau[hors] = k
        base = v[(niveau < seuil) & v.notna()]
        if len(base) > 0:
            sortie[niveau >= seuil] = stocker(base.median(), stockage)
    return sortie.fillna(0)


def lire(chemin, colonnes=None):
    """Lit un .dta sans convertir les étiquettes (codes numériques, comme Stata)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.read_stata(chemin, convert_categoricals=False, columns=colonnes)


def etiquettes(chemin, variable):
    """Étiquettes de valeur d'une variable (``decode``)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pd.io.stata.StataReader(chemin) as lecteur:
            lecteur.read(nrows=1)
            nom = lecteur._lbllist[lecteur._varlist.index(variable)]
            return lecteur.value_labels().get(nom, {})


def recode(x, regles):
    """``recode x (a b = v) (lo/hi = v) (nonmiss = v) ..., gen()``.

    ``regles`` : liste de (condition, valeur) ; condition = liste de valeurs, tuple (lo, hi), ``"nonmiss"`` ou
    ``"else"``. La première règle qui s'applique l'emporte ; sans règle, la valeur reste.
    """
    x = pd.Series(x, dtype="float64")
    sortie = x.copy()
    fait = pd.Series(False, index=x.index)
    for condition, valeur in regles:
        if condition == "nonmiss":
            masque = x.notna()
        elif condition == "else":
            masque = pd.Series(True, index=x.index)
        elif isinstance(condition, tuple):
            masque = (x >= condition[0]) & (x <= condition[1])
        else:
            masque = x.isin(condition)
        masque &= ~fait
        sortie[masque] = valeur
        fait |= masque
    return sortie


def total_par(table, cles, colonne):
    """``bysort cles: egen x = total(colonne)`` : somme en double, manquants comptés 0, stockée en ``float``."""
    return f32(table.groupby(cles)[colonne].transform(lambda s: s.fillna(0).sum()))


def moyenne_ecart_type_aw(x, w):
    """Moyenne et écart-type de ``summarize x [aw=w]``."""
    ok = x.notna() & w.notna()
    x, w = x[ok].to_numpy(float), w[ok].to_numpy(float)
    n = len(x)
    moyenne = np.sum(w * x) / np.sum(w)
    normalises = w * n / np.sum(w)
    return moyenne, np.sqrt(np.sum(normalises * (x - moyenne) ** 2) / (n - 1))


def mediane_aw(x, w):
    """Médiane de ``summarize x [aw=w], detail``."""
    ok = x.notna() & w.notna()
    ordre = np.argsort(x[ok].to_numpy(float), kind="stable")
    xs = x[ok].to_numpy(float)[ordre]
    cumul = np.cumsum(w[ok].to_numpy(float)[ordre])
    moitie = cumul[-1] / 2
    i = int(np.searchsorted(cumul, moitie, side="left"))
    if cumul[i] == moitie and i + 1 < len(xs):
        return (xs[i] + xs[i + 1]) / 2
    return xs[i]


def niveaux(ln, moyenne, ecart_type, defaut=np.nan):
    """Nombre k (1 à 10) d'écarts-types qui séparent ``ln`` de la moyenne (``sd_ln_*`` des do-files)."""
    niveau = pd.Series(defaut, index=ln.index)
    for k in range(1, 11):
        hors = ln.notna() & ((ln >= moyenne + k * ecart_type) | (ln <= moyenne - k * ecart_type))
        niveau[hors] = k
    return niveau


def log_positif(x):
    """``gen ln_x = ln(x)`` : manquant si x <= 0, stocké en ``float``."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return f32(np.log(x.where(x > 0)))
