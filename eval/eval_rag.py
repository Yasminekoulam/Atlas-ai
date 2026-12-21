"""
eval_rag.py : évaluation du RAG (P@k, MRR, refus hors contexte).

Lancer depuis la racine du dépôt :
    python eval/eval_rag.py
    python eval/eval_rag.py --k 3

Principe (pertinence au niveau du DOCUMENT) :
  - un résultat est pertinent si son document est dans "documents_attendus" ;
  - P@k  = (nombre de résultats pertinents parmi les k) / k ;
  - rang = position du premier résultat pertinent (1 = en premier) ;
  - MRR  = moyenne de 1/rang sur les questions dans le périmètre
           (1/rang = 0 si aucun résultat pertinent n'est trouvé) ;
  - Refus : pour les questions hors périmètre, la réponse correcte est le
            refus (est_hors_contexte() vrai).
"""

import argparse
import json
import sys
from pathlib import Path

# Permet d'importer rag.py situé à la racine du dépôt
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import rag  # noqa: E402

FICHIER_QUESTIONS = Path(__file__).resolve().parent / "questions.json"


def precision_at_k(documents_resultats, attendus, k):
    """Part des k premiers résultats qui sont pertinents."""
    top = documents_resultats[:k]
    if not top:
        return 0.0
    return sum(1 for d in top if d in attendus) / k


def rang_premier_pertinent(documents_resultats, attendus):
    """Position (à partir de 1) du premier résultat pertinent, ou None."""
    for position, doc in enumerate(documents_resultats, start=1):
        if doc in attendus:
            return position
    return None


def evaluer(k=4):
    questions = json.loads(FICHIER_QUESTIONS.read_text(encoding="utf-8"))

    precisions, rangs_reciproques = [], []
    bons_refus, nb_hors_perimetre = 0, 0
    refus_a_tort = 0  # question dans le périmètre refusée par erreur
    nb_dans_perimetre = 0

    print(f"{'ID':>3}  {'Rang':>4}  {'P@' + str(k):>5}  {'Score':>6}  Question")
    print("-" * 78)

    for q in questions:
        resultats = rag.rechercher(q["question"], k=k)
        documents = [r["document"] for r in resultats]
        meilleur_score = resultats[0]["score"] if resultats else 0.0
        refuse = rag.est_hors_contexte(resultats)

        if q["dans_perimetre"]:
            nb_dans_perimetre += 1
            attendus = set(q["documents_attendus"])
            p = precision_at_k(documents, attendus, k)
            rang = rang_premier_pertinent(documents, attendus)
            precisions.append(p)
            rangs_reciproques.append(1 / rang if rang else 0.0)
            if refuse:
                refus_a_tort += 1
            marque = "  (REFUSÉE À TORT)" if refuse else ""
            print(f"{q['id']:>3}  {rang or '-':>4}  {p:>5.2f}  {meilleur_score:>6.3f}  "
                  f"{q['question']}{marque}")
        else:
            nb_hors_perimetre += 1
            if refuse:
                bons_refus += 1
            etat = "refusée" if refuse else "NON REFUSÉE"
            print(f"{q['id']:>3}  {'-':>4}  {'-':>5}  {meilleur_score:>6.3f}  "
                  f"{q['question']}  [{etat}]")

    print("-" * 78)
    print(f"Questions dans le périmètre : {nb_dans_perimetre}")
    print(f"  P@{k} moyenne            : {sum(precisions) / len(precisions):.3f}")
    print(f"  MRR                     : {sum(rangs_reciproques) / len(rangs_reciproques):.3f}")
    print(f"  Refusées à tort         : {refus_a_tort}/{nb_dans_perimetre}")
    print(f"Questions hors périmètre    : {nb_hors_perimetre}")
    print(f"  Bien refusées           : {bons_refus}/{nb_hors_perimetre}")
    print(f"Seuil de refus utilisé      : {rag.SEUIL_REFUS}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Évaluation du RAG")
    parser.add_argument("--k", type=int, default=4, help="nombre de résultats (défaut 4)")
    args = parser.parse_args()
    evaluer(k=args.k)
