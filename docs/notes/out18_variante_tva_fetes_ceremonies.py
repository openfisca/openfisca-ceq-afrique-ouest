"""OUT-18 : variante de sensibilité au taux normal de TVA pour « Fêtes » (prod 122) et « Cérémonies »
(prod 121), déclarés exonérés par la décision Q373 a (30/12/2026 ; voir
``openfisca_ceq_afrique_ouest.tva_statuts_manquants``).

Calcul direct (pas de scénario CEQ complet) : dépense TTC pondérée des deux postes, lue dans l'enquête EHCVM
(``construire_produits``, comme ``test_ehcvm_produits_sen.py``), puis TVA = dépense TTC × taux / (1 + taux),
``taux`` = 0 (exonéré) ou le taux normal du paquet pays à l'année simulée (0,18 en 2018 et en 2021). Même
formule que ``depenses_ht_postes_function_creator`` d'openfisca-ceq (pas de douane : produits domestiques).

Commande : ``uv run --extra senegal python docs/notes/out18_variante_tva_fetes_ceremonies.py``
(quelques secondes, données EHCVM Sénégal 2018 et 2021, lecture seule).
"""

from openfisca_ceq_afrique_ouest.ceq_framework import ceq
from openfisca_ceq_afrique_ouest.data.ehcvm import produits as pr
from openfisca_ceq_afrique_ouest.data.ehcvm.socle import repertoire_collection, table
from openfisca_ceq_afrique_ouest.pays import country_tax_benefit_system_class


def depense_ttc_ponderee(config):
    dossier = repertoire_collection(config.enquete)
    if dossier is None:
        return None
    welfare = table(dossier, config.t("ehcvm_welfare"), ["hhid", "hhweight"]).drop_duplicates("hhid")
    welfare["hhid"] = welfare["hhid"].astype(str)
    produits = pr.construire_produits(config).rename(columns={"hh_id": "hhid"})
    produits["hhid"] = produits["hhid"].astype(str)
    fusion = produits.merge(welfare, on="hhid", how="left")
    assert fusion.hhweight.isna().sum() == 0, "poids manquant : jointure hhid à vérifier"
    selection = fusion[fusion.prod_id.isin([121, 122])].copy()
    selection["depense_ponderee"] = selection.depense * selection.hhweight
    return selection.groupby("prod_id").depense_ponderee.sum()


def taux_normal_tva(annee):
    tax_benefit_system = ceq(country_tax_benefit_system_class("senegal")())
    parametres = tax_benefit_system.get_parameters_at_instant(f"{annee}-01-01")
    return parametres.prelevements_obligatoires.impots_indirects.tva.taux_normal


def variante(config, annee, label):
    depense_par_poste = depense_ttc_ponderee(config)
    if depense_par_poste is None:
        print(f"{label} : collection EHCVM introuvable, non calculé")
        return
    taux = taux_normal_tva(annee)
    total_ttc = depense_par_poste.sum()
    tva_exoneree = 0.0
    tva_taux_normal = total_ttc * taux / (1 + taux)
    print(f"\n# {label} (législation {annee}, taux normal {taux:.0%})")
    print("dépense TTC pondérée (Md FCFA) :")
    for prod_id, montant in depense_par_poste.items():
        libelle = {121: "Cérémonies", 122: "Fêtes"}[prod_id]
        print(f"  prod {prod_id} ({libelle}) : {montant / 1e9:.1f}")
    print(f"  total : {total_ttc / 1e9:.1f}")
    print(f"TVA avec exonération (décision Q373 a) : {tva_exoneree:.1f} Md")
    print(f"TVA au taux normal (variante de sensibilité) : {tva_taux_normal / 1e9:.1f} Md")
    print(f"écart (taux normal − exonération) : {tva_taux_normal / 1e9:.1f} Md")


if __name__ == "__main__":
    variante(pr.SEN_2018_PRODUITS, 2018, "Sénégal 2018")
    variante(pr.SEN_2021_PRODUITS, 2021, "Sénégal 2021")
