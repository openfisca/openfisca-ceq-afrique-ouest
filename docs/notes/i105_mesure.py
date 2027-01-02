"""#105 : effet du rattachement (option ``fichier_rattachement``) sur la TVA simulée du Mali 2021.

Deux étapes, à lancer depuis la racine du dépôt :

1. ``python docs/notes/i105_mesure.py produits <dossier>`` : écrit ``<dossier>/base/TaxeIneq_prdt_MLI.dta`` (sans
   rattachement) et ``<dossier>/rattache/TaxeIneq_prdt_MLI.dta`` (option active, état courant), et imprime la consommation par poste
   d'accueil. La collection EHCVM Mali 2021 doit être configurée (``OPENFISCA_DATA_MANAGER_CONFIG_DIR``).
2. ``python docs/notes/i105_mesure.py simuler <annee>`` : agrégats CEQ (Md FCFA, pondérés, sans calage) avec le
   ``raw_data.ini`` courant ; un processus par variante, ``[mali] consommation_2021`` pointé sur le fichier de la
   variante (la configuration est lue à l'import).
"""

import dataclasses
import sys
from pathlib import Path

VARIABLES = ("consumption", "value_added_tax", "customs_duties", "excise_taxes", "indirect_taxes")


def produits(dossier):
    import pandas as pd

    from openfisca_ceq_afrique_ouest.data.ehcvm import produits as p

    # Q498 a (02/01/2027) : l'option est active dans MLI_2021_PRODUITS ; « base » = état d'avant, sans rattachement.
    variantes = {"base": dataclasses.replace(p.MLI_2021_PRODUITS, fichier_rattachement=None),
                 "rattache": p.MLI_2021_PRODUITS}
    dossier_collection = p.verifier(p.MLI_2021_PRODUITS.enquete)
    menages = p._perimetre(p.MLI_2021_PRODUITS, dossier_collection)
    poids = p.table(dossier_collection, p.MLI_2021_PRODUITS.t("ehcvm_welfare"), ["hhid", "hhweight"])
    poids["hh_id"] = poids["hhid"].astype("int64").astype(str)
    sommes = {}
    for nom, config in variantes.items():
        prdt = p.produits(config, dossier_collection, menages)
        sortie = Path(dossier) / nom
        sortie.mkdir(parents=True, exist_ok=True)
        prdt.to_stata(sortie / "TaxeIneq_prdt_MLI.dta", write_index=False, version=118)
        m = prdt.merge(poids[["hh_id", "hhweight"]], on="hh_id", validate="m:1")
        sommes[nom] = (m["depense"] * m["hhweight"]).groupby(m["prod_id"]).sum() / 1e9
    t = pd.DataFrame(sommes).fillna(0.0)
    t["ecart"] = t["rattache"] - t["base"]
    print(t[t["ecart"].abs() > 1e-6].round(2).to_string())
    print(t[["base", "rattache", "ecart"]].sum().round(2).to_string())


def simuler(annee):
    from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

    scenario = build_ceq_survey_scenario("mali", year=annee, survey_year=annee)
    sim = scenario.simulations["baseline"] if hasattr(scenario, "simulations") else scenario.simulation
    poids = sim.calculate("household_weight", annee)
    for variable in VARIABLES:
        print(f"{variable}: {(sim.calculate(variable, annee) * poids).sum() / 1e9:.3f} Md", flush=True)
    tbs = sim.tax_benefit_system
    for variable in sorted(n for n in tbs.variables if n.startswith("tva_poste_")):
        montant = (sim.calculate(variable, annee) * poids).sum() / 1e9
        if montant:
            print(f"  {variable}: {montant:.3f} Md")


if __name__ == "__main__":
    commande, argument = sys.argv[1], sys.argv[2]
    produits(argument) if commande == "produits" else simuler(int(argument))
