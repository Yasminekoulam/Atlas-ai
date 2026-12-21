"""
rag.py : pipeline RAG de l'assistant Atlas Finance.

Étapes :
  1. charger les documents Markdown de data/documents/
  2. découper chaque document par titre (# et ##) : un chunk par section
  3. transformer chaque chunk en vecteur (embedding)
  4. ranger les vecteurs dans un index FAISS
  5. rechercher(question, k) renvoie les k chunks les plus proches

Fonction utilisée par le reste du projet :
    rechercher(question, k=4) -> [{"texte": ..., "document": ..., "score": ...}, ...]

Utilisation en ligne de commande :
    python rag.py --reconstruire          (reconstruit l'index)
    python rag.py "Quel est le taux du crédit auto ?"
"""

import json
import sys
from pathlib import Path

import faiss
import numpy as np

# --------------------------------------------------------------------------
# Réglages
# --------------------------------------------------------------------------
RACINE = Path(__file__).resolve().parent
DOSSIER_DOCUMENTS = RACINE / "data" / "documents"
DOSSIER_INDEX = RACINE / "data" / "index"
FICHIER_INDEX = DOSSIER_INDEX / "faiss.index"
FICHIER_CHUNKS = DOSSIER_INDEX / "chunks.json"

NOM_MODELE = "paraphrase-multilingual-MiniLM-L12-v2"

# Score minimum (similarité cosinus, entre -1 et 1) pour considérer qu'une
# question est dans le périmètre des documents. VALEUR PROVISOIRE : à régler
# en testant des questions normales et des questions hors sujet.
SEUIL_REFUS = 0.35

# Éléments gardés en mémoire pour ne pas recharger à chaque question
_modele = None
_index = None
_chunks = None


# --------------------------------------------------------------------------
# 1 et 2 : charger et découper
# --------------------------------------------------------------------------
def decouper_document(texte, nom_fichier):
    """Découpe un document Markdown en chunks, un par section « ## ».

    Chaque chunk commence par « Titre du document : Titre de la section »,
    pour qu'il reste compréhensible une fois séparé du reste du document.
    Le texte placé avant le premier « ## » (la ligne « Document fictif... »)
    est ignoré.
    """
    chunks = []
    titre = ""
    section = None
    lignes = []

    def fermer_section():
        corps = "\n".join(lignes).strip()
        if section and corps:
            chunks.append({
                "document": nom_fichier,
                "texte": f"{titre} : {section}\n{corps}",
            })

    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            fermer_section()
            section = ligne[3:].strip()
            lignes = []
        elif ligne.startswith("# "):
            titre = ligne[2:].strip()
        elif section is not None:
            lignes.append(ligne)
    fermer_section()
    return chunks


def charger_chunks():
    """Lit tous les .md de data/documents/ et renvoie la liste de leurs chunks."""
    if not DOSSIER_DOCUMENTS.exists():
        raise FileNotFoundError(
            f"Dossier introuvable : {DOSSIER_DOCUMENTS}. "
            "Les documents doivent être dans data/documents/."
        )
    chunks = []
    for chemin in sorted(DOSSIER_DOCUMENTS.glob("*.md")):
        texte = chemin.read_text(encoding="utf-8")
        chunks.extend(decouper_document(texte, chemin.name))
    if not chunks:
        raise ValueError(f"Aucun document .md trouvé dans {DOSSIER_DOCUMENTS}")
    return chunks


# --------------------------------------------------------------------------
# 3 et 4 : embeddings et index FAISS
# --------------------------------------------------------------------------
def _get_modele():
    """Charge le modèle d'embeddings une seule fois (le premier appel télécharge le modèle)."""
    global _modele
    if _modele is None:
        from sentence_transformers import SentenceTransformer
        _modele = SentenceTransformer(NOM_MODELE)
    return _modele


def _encoder(textes):
    """Transforme des textes en vecteurs normalisés (longueur 1)."""
    vecteurs = _get_modele().encode(
        textes, normalize_embeddings=True, show_progress_bar=False
    )
    return np.asarray(vecteurs, dtype="float32")


def construire_index():
    """Découpe les documents, calcule les embeddings et sauvegarde l'index FAISS."""
    global _index, _chunks
    chunks = charger_chunks()
    vecteurs = _encoder([c["texte"] for c in chunks])

    # Vecteurs normalisés : le produit scalaire est égal à la similarité cosinus
    index = faiss.IndexFlatIP(vecteurs.shape[1])
    index.add(vecteurs)

    DOSSIER_INDEX.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(FICHIER_INDEX))
    FICHIER_CHUNKS.write_text(
        json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _index, _chunks = index, chunks
    return len(chunks)


def _index_a_jour():
    """Vrai si l'index existe et qu'aucun document n'a été modifié depuis."""
    if not (FICHIER_INDEX.exists() and FICHIER_CHUNKS.exists()):
        return False
    date_index = FICHIER_INDEX.stat().st_mtime
    return all(
        chemin.stat().st_mtime <= date_index
        for chemin in DOSSIER_DOCUMENTS.glob("*.md")
    )


def _charger_index():
    """Charge l'index (et le reconstruit s'il manque ou s'il est périmé)."""
    global _index, _chunks
    if _index is None:
        if not _index_a_jour():
            construire_index()
        else:
            _index = faiss.read_index(str(FICHIER_INDEX))
            _chunks = json.loads(FICHIER_CHUNKS.read_text(encoding="utf-8"))
    return _index, _chunks


# --------------------------------------------------------------------------
# 5 : recherche
# --------------------------------------------------------------------------
def rechercher(question, k=4):
    """Renvoie les k chunks les plus proches de la question.

    Chaque résultat est un dict :
        {"texte": ..., "document": "credit_auto.md", "score": 0.71}
    triés du plus proche au moins proche.
    """
    index, chunks = _charger_index()
    vecteur = _encoder([question])
    scores, positions = index.search(vecteur, min(k, len(chunks)))

    resultats = []
    for score, position in zip(scores[0], positions[0]):
        if position == -1:
            continue
        chunk = chunks[position]
        resultats.append({
            "texte": chunk["texte"],
            "document": chunk["document"],
            "score": float(score),
        })
    return resultats


def est_hors_contexte(resultats, seuil=SEUIL_REFUS):
    """Vrai si la question semble hors du périmètre des documents.

    L'assistant doit alors répondre « je ne sais pas » au lieu d'inventer.
    """
    return not resultats or resultats[0]["score"] < seuil


# --------------------------------------------------------------------------
# Test en ligne de commande
# --------------------------------------------------------------------------
if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    if sys.argv[1] == "--reconstruire":
        nombre = construire_index()
        print(f"Index reconstruit : {nombre} chunks.")
        sys.exit(0)

    question = " ".join(sys.argv[1:])
    resultats = rechercher(question)
    for rang, r in enumerate(resultats, start=1):
        premiere_ligne = r["texte"].splitlines()[0]
        print(f"{rang}. [{r['score']:.3f}] {r['document']} | {premiere_ligne}")
    if est_hors_contexte(resultats):
        print(f"\n-> Hors contexte (meilleur score < {SEUIL_REFUS}) : « je ne sais pas ».")
