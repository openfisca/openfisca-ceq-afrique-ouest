"""Relevé ex post des vagues EHCVM (Q338 b) : une vague à la fois, hors critère de fusion.

Pour chaque vague du registre au régime ``ex_post`` qui a un builder et n'est pas gelée (ou celles passées par
``--vague``) : les tests à données de la vague (``pytest -m enquete_<pays>_<enquete>_<année>``), puis, avec
``--production``, la production provisoire des fichiers TaxeIneq dans un dossier temporaire. Chaque étape tourne dans
un processus séparé, l'une après l'autre. Le relevé s'écrit HORS du dépôt (``--sortie``, par défaut
``~/.cache/openfisca-ceq-afrique-ouest/releves-ex-post/<date>``) : ``releve.md`` (tableau vague × étape) et un
journal par étape. Un écart n'y bloque aucune fusion : il ouvre une issue.

Calcul long : lancer sous ``ppg-long --`` sur le poste partagé, par exemple ::

    ppg-long -- uv run python -m openfisca_ceq_afrique_ouest.releve_ex_post --production

``--vague`` accepte aussi une vague au régime reproduction ou gelée (relevé à la demande).
"""

import argparse
import datetime
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from openfisca_ceq_afrique_ouest import registre_enquetes

DOSSIER_TESTS = Path(__file__).parent / "tests"
SORTIE_PAR_DEFAUT = Path.home() / ".cache" / "openfisca-ceq-afrique-ouest" / "releves-ex-post"


def _executer(commande: list[str], journal: Path) -> tuple[int, float, str]:
    debut = time.monotonic()
    with open(journal, "w", encoding="utf-8") as sortie:
        code = subprocess.call(commande, stdout=sortie, stderr=subprocess.STDOUT)
    lignes = [ligne for ligne in journal.read_text(encoding="utf-8").splitlines() if ligne.strip()]
    return code, time.monotonic() - debut, lignes[-1] if lignes else ""


def relever(vagues: list[registre_enquetes.Enquete], sortie: Path, production: bool) -> list[dict]:
    sortie.mkdir(parents=True, exist_ok=True)
    lignes = []
    for enquete in vagues:
        commande = [sys.executable, "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
                    "-m", enquete.marqueur, str(DOSSIER_TESTS)]
        code, duree, resume = _executer(commande, sortie / f"{enquete.cle}-tests.log")
        lignes.append({"vague": enquete.cle, "etape": "tests", "code": code, "duree": duree, "resume": resume})
        if production and enquete.enquete == "ehcvm":
            with tempfile.TemporaryDirectory(prefix=f"releve-{enquete.cle}-") as temporaire:
                commande = [sys.executable, "-m", "openfisca_ceq_afrique_ouest.data.ehcvm", "produire",
                            "--pays", enquete.pays, "--millesime", str(enquete.annee),
                            "--sortie", str(Path(temporaire) / "sortie"), "--provisoire"]
                code, duree, resume = _executer(commande, sortie / f"{enquete.cle}-production.log")
            lignes.append({"vague": enquete.cle, "etape": "production", "code": code, "duree": duree,
                           "resume": resume})
    return lignes


def ecrire_releve(lignes: list[dict], sortie: Path) -> Path:
    texte = [f"# Relevé ex post du {datetime.date.today().isoformat()}", "",
             "| Vague | Étape | Code | Durée (s) | Résumé |", "|---|---|---|---|---|"]
    texte += [f"| {ligne['vague']} | {ligne['etape']} | {ligne['code']} | {ligne['duree']:.0f} | "
              f"{ligne['resume'].replace('|', '/')} |" for ligne in lignes]
    texte += ["", "Code 0 : rien à signaler ; 5 : aucun test sélectionné (données absentes ou vague sans test) ; "
              "autre : écart à expliquer (issue), sans effet sur les fusions."]
    chemin = sortie / "releve.md"
    chemin.write_text("\n".join(texte) + "\n", encoding="utf-8")
    return chemin


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m openfisca_ceq_afrique_ouest.releve_ex_post",
                                     description=__doc__.split("\n\n")[0])
    parser.add_argument("--vague", action="append", default=[],
                        help="clé du registre (sen-ehcvm-2018) ; répétable ; défaut : vagues ex post non gelées")
    parser.add_argument("--sortie", type=Path, default=None, help="dossier du relevé, hors du dépôt")
    parser.add_argument("--production", action="store_true",
                        help="produire aussi les fichiers TaxeIneq provisoires (dossier temporaire effacé)")
    parser.add_argument("--liste", action="store_true", help="lister les vagues et sortir")
    args = parser.parse_args(argv)
    enquetes = registre_enquetes.charger()
    inconnues = [cle for cle in args.vague if cle not in enquetes]
    if inconnues:
        parser.error(f"vagues inconnues du registre : {inconnues}")
    vagues = [enquetes[cle] for cle in args.vague] or registre_enquetes.a_relever()
    if args.liste:
        for enquete in vagues:
            print(enquete.cle, enquete.regime, enquete.marqueur)
        return 0
    sortie = args.sortie or SORTIE_PAR_DEFAUT / datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    lignes = relever(vagues, sortie, args.production)
    print(ecrire_releve(lignes, sortie))
    return 0


if __name__ == "__main__":
    sys.exit(main())
