"""OUT-18 suite : simulation CEQ complète SEN 2018 (législation 2018, EHCVM 2018), confrontée au papier AFD n° 338."""
import logging
import sys

import numpy as np
from openfisca_policy.statshelpers import gini

from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

logging.basicConfig(level=logging.WARNING)
annee = int(sys.argv[1]) if len(sys.argv) > 1 else 2018
sc = build_ceq_survey_scenario("senegal", year=annee, survey_year=2018, revenus_depuis_depense=True)
print("replis", sc.replis_appliques, "remplacés", sc.revenus_depuis_depense)
n = sc.calculate_variable("number_of_people_per_household", period=annee)
w = sc.calculate_variable("household_weight", period=annee)
wp = w * n
print("ménages", len(w), "pop", wp.sum() / 1e6)


def v(nom):
    try:
        return sc.calculate_variable(nom, period=annee)
    except Exception as e:  # noqa: BLE001
        print("ABSENT", nom, type(e).__name__, str(e)[:120])
        return None


concepts = ["market_income", "market_income_plus_pensions", "net_market_income", "gross_income",
            "disposable_income", "consumable_income", "final_income"]
print("\n# Gini par tête")
for c in concepts:
    x = v(c)
    if x is not None:
        print(f"{c:32s} gini {gini(x / n, wp):.4f}  total Md {(x * w).sum() / 1e9:10.1f}")

print("\n# Agrégats (Md FCFA, pondérés ménages)")
for c in ["direct_transfers", "direct_taxes", "personal_income_tax", "contributions_pensions",
          "contributions_health", "pensions", "indirect_taxes", "value_added_tax", "excise_taxes",
          "customs_duties", "consumption", "rev_i_transferts_publics"]:
    x = v(c)
    if x is not None:
        if len(x) != len(w):
            print(f"{c:32s} (individuel) total brut {x.sum() / 1e9:.2f}")
        else:
            print(f"{c:32s} {(x * w).sum() / 1e9:10.1f}")

# Effet marginal des transferts : Gini du disponible sans les transferts directs
d = v("disposable_income")
t = v("direct_transfers")
if d is not None and t is not None:
    print("\nGini disponible sans transferts", round(gini((d - t) / n, wp), 4),
          "effet marginal (pdG)", round(100 * (gini(d / n, wp) - gini((d - t) / n, wp)), 3))
mp = v("market_income_plus_pensions")
if mp is not None:
    print("Gini marché+pensions avec les transferts (contrefactuel #74)", round(gini((mp + t) / n, wp), 4))

# Variante : disponible = dtot (cov_m_conso, agrégat de consommation EHCVM du producteur, loyers imputés et
# services des durables compris), tous les concepts décalés de (dtot - consommation des produits).
import pandas as pd  # noqa: E402

inc = pd.read_stata(sys.argv[2], columns=["hh_id", "cov_m_conso"])
dtot = inc.drop_duplicates("hh_id").set_index("hh_id")["cov_m_conso"]
hid = v("household_id")
conso = v("consumption")
alt = dtot.reindex(hid).to_numpy()
print("\n# Variante dtot ; ménages sans dtot", int(np.isnan(alt).sum()), "dtot Md", (alt * w).sum() / 1e9)
delta = alt - conso
for c in concepts:
    x = v(c)
    if x is not None:
        print(f"{c:32s} gini {gini((x + delta) / n, wp):.4f}")
if t is not None:
    print("effet marginal transferts (pdG)", round(100 * (gini((d + delta) / n, wp) - gini((d + delta - t) / n, wp)), 3))
