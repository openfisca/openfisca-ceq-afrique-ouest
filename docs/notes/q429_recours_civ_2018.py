"""Recours aux soins publics, EHCVM 2018 Côte d'Ivoire (Q429 a) : consultations (x 12) et hospitalisations pondérées."""
from openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2018 import CIV_2018
from openfisca_ceq_afrique_ouest.data.ehcvm.revenus_2021 import recours_soins
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import table, verifier
d = verifier(CIV_2018.enquete)
cle = ["grappe", "menage", "vague"]
s03 = table(d, CIV_2018.t("s03_me"), cle + ["s03q05", "s03q07", "s03q19", "s03q20", "s03q23"])
print("modalites s03q07:", sorted(s03["s03q07"].dropna().astype(str).unique())[:20])
print("modalites s03q23:", sorted(s03["s03q23"].dropna().astype(str).unique())[:20])
print("oui:", CIV_2018.oui, sorted(s03["s03q05"].dropna().astype(str).unique()))
r = recours_soins(CIV_2018, s03)
w = table(d, f"ehcvm_welfare_civ2018", cle + ["hhweight"])
m = s03[cle].join(r).merge(w, on=cle, how="left", validate="m:1")
print("poids manquants:", int(m.hhweight.isna().sum()), "individus:", len(m))
for c in r.columns:
    print(c, round((m[c] * m.hhweight).sum() / 1e6, 4), "M")
