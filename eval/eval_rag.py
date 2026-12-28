"""
eval_rag.py : évaluation du RAG (P@k, MRR, refus hors contexte).

Lancer depuis la racine du dépôt :
    python eval/eval_rag.py
    python eval/eval_rag.py --k 3
    python eval/eval_rag.py --mlflow     (enregistre aussi les résultats dans MLflow)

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
    """Affiche le tableau d'évaluation et renvoie les mesures dans un dictionnaire."""
    questions = json.loads(FICHIER_QUESTIONS.read_text(encoding="utf-8"))
    detail = []  # une ligne par question, pour MLflow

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
            detail.append({"id": q["id"], "question": q["question"], "rang": rang,
                           "p_at_k": p, "score": meilleur_score, "refusee": refuse,
                           "documents": documents})
        else:
            nb_hors_perimetre += 1
            if refuse:
                bons_refus += 1
            etat = "refusée" if refuse else "NON REFUSÉE"
            print(f"{q['id']:>3}  {'-':>4}  {'-':>5}  {meilleur_score:>6.3f}  "
                  f"{q['question']}  [{etat}]")
            detail.append({"id": q["id"], "question": q["question"], "rang": None,
                           "p_at_k": None, "score": meilleur_score, "refusee": refuse,
                           "documents": documents})

    print("-" * 78)
    print(f"Questions dans le périmètre : {nb_dans_perimetre}")
    print(f"  P@{k} moyenne            : {sum(precisions) / len(precisions):.3f}")
    print(f"  MRR                     : {sum(rangs_reciproques) / len(rangs_reciproques):.3f}")
    print(f"  Refusées à tort         : {refus_a_tort}/{nb_dans_perimetre}")
    print(f"Questions hors périmètre    : {nb_hors_perimetre}")
    print(f"  Bien refusées           : {bons_refus}/{nb_hors_perimetre}")
    print(f"Seuil de refus utilisé      : {rag.SEUIL_REFUS}")

    return {
        "k": k,
        "p_at_k": sum(precisions) / len(precisions),
        "mrr": sum(rangs_reciproques) / len(rangs_reciproques),
        "p_at_1": sum(1 for r in rangs_reciproques if r == 1.0) / len(rangs_reciproques),
        "refus_a_tort": refus_a_tort,
        "nb_dans_perimetre": nb_dans_perimetre,
        "bons_refus": bons_refus,
        "nb_hors_perimetre": nb_hors_perimetre,
        "detail": detail,
    }


def enregistrer_mlflow(mesures):
    """Enregistre une exécution d'évaluation dans MLflow (base SQLite mlflow.db à la racine).

    Pour voir les résultats :
        mlflow ui --backend-store-uri sqlite:///mlflow.db
    puis ouvrir http://127.0.0.1:5000
    """
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{(RACINE / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("atlas-ai-rag")
    chunks = rag.charger_chunks()
    with mlflow.start_run(run_name=f"eval-rag-k{mesures['k']}"):
        mlflow.log_params({
            "k": mesures["k"],
            "seuil_refus": rag.SEUIL_REFUS,
            "modele_embeddings": rag.NOM_MODELE,
            "nb_documents": len({c["document"] for c in chunks}),
            "nb_chunks": len(chunks),
            "nb_questions": len(mesures["detail"]),
        })
        mlflow.log_metrics({
            f"p_at_{mesures['k']}": mesures["p_at_k"],
            "mrr": mesures["mrr"],
            "p_at_1": mesures["p_at_1"],
            "refus_a_tort": mesures["refus_a_tort"],
            "bons_refus": mesures["bons_refus"],
        })
        mlflow.log_dict(mesures["detail"], "detail_par_question.json")
        mlflow.log_artifact(str(FICHIER_QUESTIONS))
    print("Résultats enregistrés dans MLflow (experiment « atlas-ai-rag »).")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Évaluation du RAG")
    parser.add_argument("--k", type=int, default=4, help="nombre de résultats (défaut 4)")
    parser.add_argument("--mlflow", action="store_true", help="enregistrer les résultats dans MLflow")
    args = parser.parse_args()
    mesures = evaluer(k=args.k)
    if args.mlflow:
        enregistrer_mlflow(mesures)
