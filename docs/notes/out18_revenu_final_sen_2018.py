"""OUT-18 suite 2 : revenu final SEN 2018, variantes exploratoires (éducation et santé en nature) contre le papier AFD
n° 338, sous les deux définitions du revenu disponible de la question Q347 (lignes produits ou ``dtot``).

Depuis Q347 a (30/12/2026), le scénario prend ``dtot`` comme revenu disponible ; la variante « lignes produits »
est l'ancien régime. Rien d'autre ici n'entre dans le builder ni dans le scénario : les deux transferts en nature sont calculés à part, depuis la
collection EHCVM 2018 (lecture seule), puis ajoutés au revenu consommable simulé.

- Éducation : coût unitaire public par cycle de ``assets/unit_cost_of_education_public_service_by_country.csv``
  (lignes Sénégal, méthode CEQ du dépôt) × élèves du public (``s02q12`` = Oui, ``s02q09`` = « Gouvernement »),
  cycle lu dans ``s02q14`` (niveau suivi en 2017/18). Le builder n'écrit pas ce cycle (``cov_i_classe_frequente``
  est dans ``production.A_DECIDER``) : la correspondance ci-dessous est une VARIANTE, pas une décision.
- Santé : méthode Q221 a / Q249 a (recours aux établissements publics × coût unitaire), recours lus par
  ``revenus_2021.recours_soins`` sur le ``s03`` 2018 (mêmes questions qu'en 2021) ; coût unitaire 2018 = dépense GHED
  2018 (hc13_gghed 34 095,5 M FCFA ambulatoire, hc11_gghed 36 280,7 M FCFA hospitalisation ; fichier GHED_data.XLSX
  du 12/12/2025) / recours pondérés EHCVM 2018, calculés ici.

Usage : ``OPENFISCA_DATA_MANAGER_CONFIG_DIR=<config avec consommation_2018, revenus_harmonises_2018> uv run --extra
senegal python docs/notes/out18_revenu_final_sen_2018.py <TaxeIneq_inc_harm_SEN.dta> [<dossier collection 2018>]``
"""

import dataclasses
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
CYCLE = {"Maternelle": "Maternelle", "Primaire": "Primaire", "Secondaire": "Secondaire", "Supérieur": "Superieur",
         "Post-secondaire": "Superieur"}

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

# Éducation (variante de cycle)
s02 = lire("s02_me", cle + ["s01q00a", "s02q09", "s02q12", "s02q14"])
niveau = s02["s02q14"].astype("string").fillna("")
cycle = pd.Series(pd.NA, index=s02.index, dtype="object")
for debut, c in CYCLE.items():
    cycle[niveau.str.startswith(debut)] = c
public = (s02["s02q12"] == "Oui") & (s02["s02q09"] == "Gouvernement") & cycle.notna()
s02["educ"] = np.where(public, cycle.map(COUT_EDUCATION).astype("float64"), 0.0)
s02["hh_id"] = s02["grappe"].astype("int64") * 1000 + s02["menage"].astype("int64")
educ = s02.groupby("hh_id")["educ"].sum()

# Santé (méthode Q221 a, coûts GHED 2018 / recours EHCVM 2018)
config = dataclasses.replace(r18.SEN_2018, etablissements_sante_publics=r21.SEN_2021.etablissements_sante_publics + (
    "Autre public (y compris maternité rurale)",))  # libellé 2018 (accent)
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

e = educ.reindex(hid).fillna(0.0).to_numpy()
s = sante.reindex(hid).fillna(0.0).to_numpy()
print(f"éducation en nature {(e * w).sum() / 1e9:.1f} Md (papier, dépense 2018 : 436,2 Md) ; "
      f"santé en nature {(s * w).sum() / 1e9:.1f} Md")

# Q347 : deux définitions du revenu disponible. Depuis Q347 a, le scénario prend ``dtot`` (scenario.agregat_disponible) ;
# la variante « lignes produits » (ancien régime) décale chaque concept de (somme des postes - dtot).
print(f"agrégat du scénario : {sc.agregat_disponible} ; disponible {(v('disposable_income') * w).sum() / 1e9:.1f} Md ; "
      f"somme des postes {(v('consumption') * w).sum() / 1e9:.1f} Md ; TVA {(v('value_added_tax') * w).sum() / 1e9:.1f} Md")
if sc.agregat_disponible == "dtot":
    variantes = {"lignes produits": v("consumption") - v("disposable_income"), "dtot": 0.0}
else:
    dtot = pd.read_stata(INC, columns=["hh_id", "cov_m_conso"]).drop_duplicates("hh_id").set_index("hh_id")["cov_m_conso"]
    dtot.index = dtot.index.astype("int64")
    variantes = {"lignes produits": 0.0, "dtot": dtot.reindex(hid.astype("int64")).to_numpy() - v("consumption")}
concepts = ["market_income_plus_pensions", "net_market_income", "disposable_income", "consumable_income"]
papier = {"market_income_plus_pensions": 39.2, "net_market_income": 38.2, "disposable_income": 38.0,
          "consumable_income": 37.8, "final (éduc.)": None, "final (santé)": None, "final": 35.8}
res = {}
for nom, delta in variantes.items():
    col = {c: 100 * gini((v(c) + delta) / n, wp) for c in concepts}
    cons = v("consumable_income") + delta
    col["final (éduc.)"] = 100 * gini((cons + e) / n, wp)
    col["final (santé)"] = 100 * gini((cons + s) / n, wp)
    col["final"] = 100 * gini((cons + e + s) / n, wp)
    res[nom] = col
    eff = {k: round(col["consumable_income"] - col[k], 3) for k in ("final (éduc.)", "final (santé)", "final")}
    print(f"{nom} : effet marginal en nature (pdG, consommable - final) {eff} ; papier : éduc. 1,741, santé 0,312, "
          f"ensemble 2,048")
tab = pd.DataFrame(res)
tab.insert(0, "papier 338", pd.Series(papier))
print(tab.round(2).to_string())
