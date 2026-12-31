"""Contrôles chiffrés OUT-06 sur les EHCVM 2021 (accises #61 point 6, santé #62 points 4 et 7).

Usage (production faite avant, dans /tmp, par ``python -m openfisca_ceq_afrique_ouest.data.ehcvm produire
--pays <code> --millesime 2021 --provisoire --sortie /tmp/ceq-out06-ctl/<code>``) :

    OPENFISCA_DATA_MANAGER_CONFIG_DIR=/tmp/ceq-out06-ctl/cfg python docs/notes/out06_controles_2021.py [pays ...]

Sans calage, fichiers provisoires (colonnes à décider manquantes, transferts publics à zéro) : chiffres de contrôle,
non citables.
"""
import sys

from openfisca_ceq_afrique_ouest.survey_scenario import build_ceq_survey_scenario

YEAR = 2021
PAYS = sys.argv[1:] or ["senegal", "mali", "cote_d_ivoire"]


def controler(pays):
    scenario = build_ceq_survey_scenario(pays, year=YEAR, survey_year=YEAR)
    sim = scenario.simulations["baseline"] if hasattr(scenario, "simulations") else scenario.simulation
    tbs = sim.tax_benefit_system
    poids = sim.calculate("household_weight", YEAR)
    print(f"== {pays} {YEAR} : {len(poids)} ménages, {poids.sum():,.0f} ménages pondérés", flush=True)

    def agg(variable):
        return (sim.calculate(variable, YEAR) * poids).sum() / 1e9

    for variable in ("consumption", "value_added_tax", "customs_duties", "excise_taxes", "indirect_taxes",
                     "other_taxes", "health_out_patient", "health_in_patient", "health_net_transfers",
                     "education_net_transfers"):
        if variable in tbs.variables:
            print(f"{variable}: {agg(variable):.2f} Md FCFA", flush=True)
    for variable in sorted(n for n in tbs.variables if n.startswith("droits_accises_poste_")):
        montant = agg(variable)
        if montant:
            poste = variable.replace("droits_accises_poste_", "poste_")
            print(f"  {variable}: {montant:.2f} Md (dépense TTC {agg(poste):.2f} Md) - {tbs.variables[variable].label}")


for pays in PAYS:
    try:
        controler(pays)
    except Exception as erreur:  # noqa: BLE001 (un pays en échec n'empêche pas les autres)
        print(f"== {pays} {YEAR} : ÉCHEC {type(erreur).__name__}: {erreur}", flush=True)
