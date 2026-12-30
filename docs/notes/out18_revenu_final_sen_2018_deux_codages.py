"""OUT-18 : Gini final SEN 2018, sous les DEUX codages du niveau scolaire pour l'éducation en nature (mail aux
coauteurs TaxIneQ, question 5, avant le 02/01/2027). Rejoue ``out18_revenu_final_sen_2018.py`` (qui donnait Gini
final 37,40 avant le correctif de numérotation des postes, ceq-ao#78/#127, § 5.2 de
``docs/notes/out18-sen-2018-papier-338.md``) avec openfisca-ceq 3.2.1 (correctif fusionné, master après #82,
Q350 b), scénario ``dtot`` (Q347 a), sous les deux lectures du niveau scolaire pour l'éducation en nature :

- **s02q14** (``niveau suivi en 2017/18``) : la lecture du script original, cycle lu directement dans le libellé
  (``Maternelle``, ``Primaire``, ``Secondaire 1/2 (…)``, ``Supérieur``, ``Post-secondaire``) ;
- **s02q16** (``année dans le cycle``, la lecture que le builder générique utilise ailleurs pour
  ``cov_i_classe_frequente``, flagée ``A_DECIDER`` pour l'EHCVM dans ``production.py`` et dans
  ``docs/notes/out18-sen-2018-papier-338.md`` § 5.4) : rang dans la table de modalités ``SEN_2018.codes["s02q16"]``
  (même convention que ``code("s02q16")`` dans ``revenus_2021.demographie``), puis mappé au cycle comme les autres
  pays EHCVM-adjacents du dépôt (``env_2015``/``emop_2011``, rang 1→Maternelle, 2→Primaire, 3→Secondaire, ≥4→Supérieur).

**Avertissement (vérifié sur la collection 2018, croisement s02q14 × s02q16, 16 465 et 16 602 réponses non
manquantes respectivement)** : s02q16 est posée à TOUS les cycles (y compris Maternelle et Supérieur) — c'est
littéralement l'année DANS le cycle déclaré par s02q14, pas une mesure alternative et indépendante du cycle
lui-même. Le codage « s02q16 seul » ci-dessous n'est donc PAS une mesure alternative plausible du niveau scolaire :
c'est la reproduction mécanique de ce que ferait le générique du dépôt (``code("s02q16")`` suivi du mapping rang→
cycle à 4 catégories, comme ``env_2015``/``emop_2011``) s'il était appliqué tel quel à l'EHCVM, exactement la
confusion que le statut ``A_DECIDER`` signale. Les très rares rangs ≥4 (5 personnes sur 16 602, rangs 8e/9e/10e
année) sont alors classés à tort « Supérieur » (coût unitaire 1 956,3 kFCFA, le plus élevé), et les cycles réels
(Maternelle, Secondaire 2, Supérieur réel) sont presque tous reclassés par leur rang plutôt que par leur nature.

Usage : identique au script original, ``INC`` = ``TaxeIneq_inc_harm_SEN.dta`` (sortie out18-sortie/sen2018),
``COLLECTION`` = collection EHCVM 2018 (lecture seule, ``/home/benjello/data/senegal/ehcvm/2018/collection``).
"""

import logging
import sys

import numpy as np
import pandas as pd
from openfisca_policy.statshelpers import gini

from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2018 as r18
from openfisca_ceq_afrique_ouest.data.ehcvm import revenus_2021 as r21
from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

logging.basicConfig(level=logging.WARNING)
ANNEE = 2018
INC = sys.argv[1]
COLLECTION = sys.argv[2] if len(sys.argv) > 2 else "/home/benjello/data/senegal/ehcvm/2018/collection"
GHED_2018 = {"out": 34095.474833e6, "in": 36280.658308e6}  # FCFA, Sénégal 2018, hc13_gghed et hc11_gghed
COUT_EDUCATION = {"Maternelle": 34.9e3, "Primaire": 133.2e3, "Secondaire": 168.0e3, "Superieur": 1956.3e3}
CYCLE_S02Q14 = {"Maternelle": "Maternelle", "Primaire": "Primaire", "Secondaire": "Secondaire",
                "Supérieur": "Superieur", "Post-secondaire": "Superieur"}
CYCLE_PAR_RANG_S02Q16 = {1: "Maternelle", 2: "Primaire", 3: "Secondaire"}  # rang >= 4 : Superieur (voir docstring)

sc = build_ceq_survey_scenario("senegal", year=ANNEE, survey_year=2018, revenus_depuis_depense=True)


def v(nom):
    return sc.calculate_variable(nom, period=ANNEE)


n, w = v("number_of_people_per_household"), v("household_weight")
wp = w * n
hid = v("hh_id")
poids = pd.Series(w, index=hid)


def lire(racine, colonnes):
    return pd.read_stata(f"{COLLECTION}/{racine}_sen2018.dta", columns=colonnes)


cle = ["grappe", "menage", "vague"]

# --- Éducation, deux codages du niveau scolaire ---------------------------------------------------------------
s02 = lire("s02_me", cle + ["s01q00a", "s02q09", "s02q12", "s02q14", "s02q16"])
s02["hh_id"] = s02["grappe"].astype("int64") * 1000 + s02["menage"].astype("int64")
public = (s02["s02q12"] == "Oui") & (s02["s02q09"] == "Gouvernement")

# s02q14 (script original, § 5.2 de la note)
niveau14 = s02["s02q14"].astype("string").fillna("")
cycle14 = pd.Series(pd.NA, index=s02.index, dtype="object")
for debut, c in CYCLE_S02Q14.items():
    cycle14[niveau14.str.startswith(debut)] = c
s02["educ_s02q14"] = np.where(public & cycle14.notna(), cycle14.map(COUT_EDUCATION).astype("float64"), 0.0)

# s02q16 (rang dans la table de modalités du dépôt, mappé comme env_2015/emop_2011 ; voir avertissement du docstring)
modalites16 = r18.SEN_2018.codes["s02q16"]
rang16 = s02["s02q16"].map({m: i + 1 for i, m in enumerate(modalites16)})
cycle16 = rang16.map(CYCLE_PAR_RANG_S02Q16)
cycle16 = cycle16.where(cycle16.notna() | rang16.isna(), "Superieur")  # rang >= 4 sans correspondance -> Supérieur
s02["educ_s02q16"] = np.where(public & cycle16.notna(), cycle16.map(COUT_EDUCATION).astype("float64"), 0.0)

educ14 = s02.groupby("hh_id")["educ_s02q14"].sum()
educ16 = s02.groupby("hh_id")["educ_s02q16"].sum()

# --- Santé (méthode Q221 a / Q249 a, identique aux deux codages) -------------------------------------------------
config = dataclasses_replace = __import__("dataclasses").replace(
    r18.SEN_2018, etablissements_sante_publics=r21.SEN_2021.etablissements_sante_publics + (
        "Autre public (y compris maternité rurale)",))
s03 = lire("s03_me", cle + ["s01q00a", "s03q05", "s03q07", "s03q19", "s03q20", "s03q23"])
rec = r21.recours_soins(config, s03)
s03["hh_id"] = s03["grappe"].astype("int64") * 1000 + s03["menage"].astype("int64")
s03["w"] = s03["hh_id"].map(poids).to_numpy()
users_out = (rec["cov_i_sante_consult_publiques"] * s03["w"]).sum()
users_in = (rec["cov_i_sante_hospit_publiques"] * s03["w"]).sum()
cout_out, cout_in = GHED_2018["out"] / users_out, GHED_2018["in"] / users_in
print(f"santé 2018 : recours pondérés ambulatoires {users_out / 1e6:.2f} M, coût {cout_out:.0f} FCFA ; "
      f"hospitalisations {users_in / 1e6:.3f} M, coût {cout_in:.0f} FCFA")
s03["sante"] = rec["cov_i_sante_consult_publiques"] * cout_out + rec["cov_i_sante_hospit_publiques"] * cout_in
sante = s03.groupby("hh_id")["sante"].sum()

e14 = educ14.reindex(hid).fillna(0.0).to_numpy()
e16 = educ16.reindex(hid).fillna(0.0).to_numpy()
s = sante.reindex(hid).fillna(0.0).to_numpy()
print(f"éducation en nature, codage s02q14 : {(e14 * w).sum() / 1e9:.1f} Md ; "
      f"codage s02q16 : {(e16 * w).sum() / 1e9:.1f} Md ; santé en nature : {(s * w).sum() / 1e9:.1f} Md")

print(f"agrégat du scénario : {sc.agregat_disponible} ; disponible {(v('disposable_income') * w).sum() / 1e9:.1f} Md ; "
      f"TVA {(v('value_added_tax') * w).sum() / 1e9:.1f} Md")

concepts = ["market_income_plus_pensions", "net_market_income", "disposable_income", "consumable_income"]
cons = v("consumable_income")
res = {c: 100 * gini(v(c) / n, wp) for c in concepts}
res["final (s02q14)"] = 100 * gini((cons + e14 + s) / n, wp)
res["final (s02q16)"] = 100 * gini((cons + e16 + s) / n, wp)
res["final, éduc. seule (s02q14)"] = 100 * gini((cons + e14) / n, wp)
res["final, éduc. seule (s02q16)"] = 100 * gini((cons + e16) / n, wp)
res["final, santé seule"] = 100 * gini((cons + s) / n, wp)
tab = pd.Series(res)
print(tab.round(4).to_string())
