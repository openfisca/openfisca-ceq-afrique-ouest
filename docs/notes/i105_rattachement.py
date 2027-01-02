"""#105 : rattachement des achats sans poste du Mali 2021 aux postes de l'oracle ``TaxeIneq_prdt_MLI``.

Écrit ``openfisca_ceq_afrique_ouest/data/ehcvm/parametres/rattachement_ehcvm2021_mli.csv`` à partir des lignes de
``correspondance_ehcvm2021_mli.csv`` restées sans ``prod_id`` pour deux motifs : « Aliment hors des 20 produits
alimentaires » et « Repas/boisson hors domicile ». Le fichier n'est lu que si ``ConfigProduits.fichier_rattachement``
est renseigné (inactif par défaut : choix de méthode, question à l'auteur).

Règle : chaque produit va au poste de l'oracle de même classe COICOP et de même nature (brut ou transformé). Le
statut de TVA, la douane et l'accise sont ceux du poste d'accueil (``Produits_MLI.xlsx``, lecture seule). Les
classes sans poste dans l'oracle (fruits 01.1.6, restauration 11.1) vont au poste le plus proche, nommé ci-dessous.

Repères du CGI du Mali (art. 195, version DGI en ligne, lue le 01/01/2027) : sont exonérés les céréales en grains
(I-10), les viandes et abats crus (I-11), les produits de la pêche, de la culture et de l'élevage non transformés
vendus par leurs producteurs (I-3 à I-5) ; les repas ne le sont que dans les hôpitaux et les cantines scolaires
(II-6°). Le taux réduit de 5 % ne vise que des biens d'équipement (informatique, solaire). La restauration est donc
au taux normal.

Usage : ``python docs/notes/i105_rattachement.py`` (depuis la racine du dépôt).
"""

import re
from pathlib import Path

import pandas as pd

PARAMETRES = Path(__file__).resolve().parents[2] / "openfisca_ceq_afrique_ouest" / "data" / "ehcvm" / "parametres"
MOTIFS = ("Aliment hors des 20 produits", "Repas/boisson hors domicile")

# (motif de libellé, sans égard à la casse ; prod_id d'accueil ; justification). Premier motif qui correspond ;
# l'ordre compte.
REGLES = [
    # Restauration (COICOP 11.1) : pas de poste restaurant ; poste 36 « Hôtel et services de logement » (COICOP 11.2.1,
    # taux normal), seul poste de la division 11.
    (r"pour bébé", 119, "Lait et farines pour bébé (01.1.4) : poste 119 Lait en poudre (taux normal)."),
    (r"hors m[ée]nage", 36, "Restauration (11.1) : poste 36, seul poste de la division 11 (taux normal ; CGI art. 195 II-6° n'exonère que cantines et hôpitaux)."),
    # 01.1.1 céréales
    (r"^(Fonio|Blé)$", 102, "Céréale en grains (01.1.1) : poste 102 Mil, exonéré (CGI art. 195 I-10)."),
    (r"farine|semoule|Pâtes alimentaires|Biscuits|Croissants|Gâteaux|Beignets", 112,
     "Produit à base de céréales (01.1.1) : poste 112 Pain, seul poste transformé de la classe (exonéré dans l'oracle)."),
    # 01.1.2 viandes
    (r"Viande|Poulet|Abats|Gibiers|Charcuterie", 105, "Viande (01.1.2) : poste 105 Viande de bœuf, exonéré (CGI art. 195 I-11 pour le cru)."),
    # 01.1.3 poissons
    (r"poisson", 109, "Poisson transformé (01.1.3) : poste 109 Poisson fumé, séché, salé (taux normal)."),
    # 01.1.4 lait, œufs
    (r"Œufs", 115, "Œufs (01.1.4), produit d'élevage non transformé : poste 115 Lait frais local, exonéré."),
    (r"\blait\b|yaourt|Fromage|laitiers", 119, "Produit laitier transformé (01.1.4) : poste 119 Lait en poudre (taux normal)."),
    # 01.1.5 huiles et graisses
    (r"Huile|huiles|Beurre|Noix de karité", 111, "Huile ou graisse (01.1.5) : poste 111 Huile d'arachide (taux normal)."),
    # 01.1.9 condiments, sauces (avant légumes : concentré et tomate séchée sont transformés)
    (r"Concentré de tomate|Tomate séchée|Sel$|Poivre|Piment séché|Soumbala|Moutarde|Mayonnaise|[Vv]inaigre|condiments|Tamarin\)",
     118, "Condiment, sauce ou légume transformé (01.1.9) : poste 118 Cube (taux normal)."),
    # 01.1.8 sucre, confiserie
    (r"Miel|Chocolat à croquer|Caramel|Canne à sucre", 103, "Sucre et confiserie (01.1.8) : poste 103 Sucre (taux normal)."),
    # 01.2 boissons non alcoolisées
    (r"Café|tisanes|Eau minérale|Boissons gazeuses|Jus|Chocolat en poudre|Noix de cola", 106,
     "Boisson non alcoolisée (01.2) : poste 106 Thé (taux normal)."),
    # 01.1.7 légumes secs, oléagineux
    (r"Pâte d'arachide", 113, "Arachide transformée (01.1.7) : poste 113 Arachide décortiquée (exonéré dans l'oracle)."),
    (r"secs|Sésame|Néré|Gombo sec", 120, "Légume sec (01.1.7) : poste 120 Haricots secs, exonéré."),
    # 01.1.7 légumes frais, 01.1.6 fruits : produits non transformés (CGI art. 195 I-4) ; poste 116 exonéré.
    # L'oracle met l'oignon frais (117) au taux normal : exception propre à l'oracle, non étendue.
    (r".", 116, "Légume ou fruit frais (01.1.6-7), non transformé : poste 116 Tubercules et plantain, exonéré (CGI art. 195 I-4 ; l'oracle n'a pas de poste fruits)."),
]


def rattacher(libelle):
    for motif, prod_id, justification in REGLES:
        if re.search(motif, libelle, re.IGNORECASE):
            return prod_id, justification
    raise ValueError(libelle)


def main():
    corr = pd.read_csv(PARAMETRES / "correspondance_ehcvm2021_mli.csv", dtype=str, keep_default_na=False)
    lignes = corr[(corr["prod_id"] == "") & corr["justification"].str.startswith(MOTIFS)].copy()
    lignes[["prod_id", "justification"]] = [rattacher(c) for c in lignes["codpr"]]
    noms = (pd.read_csv(PARAMETRES / "correspondance_ehcvm2021_mli.csv", dtype=str, keep_default_na=False)
            .query("prod_id != ''").drop_duplicates("prod_id").set_index("prod_id")["label_env"])
    lignes["label_env"] = lignes["prod_id"].astype(str).map(noms)
    lignes["methode"] = "rattache"
    sortie = PARAMETRES / "rattachement_ehcvm2021_mli.csv"
    lignes[["source", "codpr", "modep", "prod_id", "label_env", "methode", "justification"]].to_csv(sortie, index=False)
    print(f"{len(lignes)} lignes -> {sortie.name}")
    print(lignes.groupby(["prod_id", "label_env"]).size().to_string())


if __name__ == "__main__":
    main()
