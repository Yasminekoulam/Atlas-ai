"""
rag.py : pipeline RAG de l'assistant Atlas Finance.

Étapes :
  1. charger les documents Markdown de data/documents/
  2. découper chaque document par titre (# et ##) : un chunk par section
  3. transformer chaque chunk en vecteur (embedding)
  4. ranger les vecteurs dans un index FAISS
  5. rechercher(question, k) renvoie les k chunks les plus proches

Mise à jour automatique et incrémentale :
  - chaque chunk est identifié par l'empreinte (SHA-256) de son texte ;
  - les embeddings sont gardés dans un cache (data/index/embeddings.npz) ;
  - quand un document change, seuls les chunks nouveaux ou modifiés sont
    recalculés ; les autres sont réutilisés tels quels ;
  - le changement est détecté sur le CONTENU des fichiers (pas sur leur date,
    qui change à chaque « git pull » ou changement de branche).

Fonctions utilisées par le reste du projet (API inchangée) :
    rechercher(question, k=4) -> [{"texte": ..., "document": ..., "score": ...}, ...]
    est_hors_contexte(resultats) -> bool
    mettre_a_jour() -> statistiques de la mise à jour (pour un bouton d'administration)

Utilisation en ligne de commande :
    python rag.py --mettre-a-jour      (incrémental ; --reconstruire est un synonyme)
    python rag.py --tout-recalculer    (ignore le cache, recalcule tous les embeddings)
    python rag.py "Quel est le taux du crédit auto ?"
"""

import hashlib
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
FICHIER_CACHE = DOSSIER_INDEX / "embeddings.npz"
FICHIER_SIGNATURE = DOSSIER_INDEX / "signature.txt"

NOM_MODELE = "paraphrase-multilingual-MiniLM-L12-v2"

# Score minimum (similarité cosinus, entre -1 et 1) pour considérer qu'une
# question est dans le périmètre des documents. À régler avec eval/eval_rag.py.
SEUIL_REFUS = 0.35

# Éléments gardés en mémoire pour ne pas recharger à chaque question
_modele = None
_index = None
_chunks = None
_signature_en_memoire = None

# Résultat de la dernière mise à jour : {"total", "nouveaux", "reutilises", "supprimes"}
DERNIERE_MISE_A_JOUR = None


# --------------------------------------------------------------------------
# 1 et 2 : charger et découper
# --------------------------------------------------------------------------
def decouper_document(texte, nom_fichier):
    """Découpe un document Markdown en chunks, un par section « ## ».

    Chaque chunk commence par « Titre du document : Titre de la section »,
    pour qu'il reste compréhensible une fois séparé du reste du document.
    Le texte placé avant le premier « ## » est ignoré (titre, commentaires).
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
# Empreintes, signature et cache des embeddings
# --------------------------------------------------------------------------
def _empreinte(texte):
    """Empreinte stable d'un texte : sert d'identifiant au chunk."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _signature(chunks):
    """Empreinte de l'ensemble des chunks (contenu, document d'origine, modèle).

    Si elle est identique à celle de l'index sauvegardé, l'index est à jour.
    """
    h = hashlib.sha256(NOM_MODELE.encode("utf-8"))
    for c in chunks:
        h.update(_empreinte(c["texte"]).encode("utf-8"))
        h.update(c["document"].encode("utf-8"))
    return h.hexdigest()


def _lire_cache():
    """Renvoie le cache {empreinte: vecteur}, ou {} s'il manque, est abîmé ou vient d'un autre modèle."""
    if not FICHIER_CACHE.exists():
        return {}
    try:
        donnees = np.load(FICHIER_CACHE, allow_pickle=False)
        if str(donnees["modele"]) != NOM_MODELE:
            return {}
        empreintes = [str(e) for e in donnees["empreintes"]]
        vecteurs = donnees["vecteurs"]
        return {e: vecteurs[i] for i, e in enumerate(empreintes)}
    except Exception:
        return {}


def _ecrire_cache(cache):
    empreintes = list(cache.keys())
    np.savez(
        FICHIER_CACHE,
        modele=np.array(NOM_MODELE),
        empreintes=np.array(empreintes),
        vecteurs=np.vstack([cache[e] for e in empreintes]).astype("float32"),
    )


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


def construire_index(forcer=False):
    """Met l'index à jour à partir des documents et le sauvegarde.

    Seuls les chunks nouveaux ou modifiés passent par le modèle d'embeddings ;
    les autres reprennent leur vecteur dans le cache. Avec forcer=True, le cache
    est ignoré et tout est recalculé.

    Renvoie le nombre de chunks. Le détail (nouveaux, réutilisés, supprimés)
    est dans DERNIERE_MISE_A_JOUR.
    """
    global _index, _chunks, _signature_en_memoire, DERNIERE_MISE_A_JOUR

    chunks = charger_chunks()
    empreintes = [_empreinte(c["texte"]) for c in chunks]
    uniques = list(dict.fromkeys(empreintes))  # sans doublons, dans l'ordre

    cache = {} if forcer else _lire_cache()
    a_calculer = [e for e in uniques if e not in cache]
    if a_calculer:
        texte_de = dict(zip(empreintes, (c["texte"] for c in chunks)))
        nouveaux = _encoder([texte_de[e] for e in a_calculer])
        for e, vecteur in zip(a_calculer, nouveaux):
            cache[e] = vecteur

    ensemble_uniques = set(uniques)
    supprimes = len([e for e in cache if e not in ensemble_uniques])
    cache_utile = {e: cache[e] for e in uniques}  # le cache est nettoyé au passage

    vecteurs = np.vstack([cache_utile[e] for e in empreintes]).astype("float32")
    # Vecteurs normalisés : le produit scalaire est égal à la similarité cosinus
    index = faiss.IndexFlatIP(vecteurs.shape[1])
    index.add(vecteurs)

    DOSSIER_INDEX.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(FICHIER_INDEX))
    FICHIER_CHUNKS.write_text(
        json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _ecrire_cache(cache_utile)
    signature = _signature(chunks)
    FICHIER_SIGNATURE.write_text(signature, encoding="utf-8")

    _index, _chunks, _signature_en_memoire = index, chunks, signature
    DERNIERE_MISE_A_JOUR = {
        "total": len(chunks),
        "nouveaux": len(a_calculer),
        "reutilises": len(uniques) - len(a_calculer),
        "supprimes": supprimes,
    }
    return len(chunks)


def mettre_a_jour(forcer=False):
    """Met l'index à jour et renvoie les statistiques (utilisable par un bouton Streamlit)."""
    construire_index(forcer=forcer)
    return dict(DERNIERE_MISE_A_JOUR)


def _index_sauvegarde_a_jour(signature):
    """Vrai si les fichiers de l'index existent et correspondent aux documents actuels."""
    if not (FICHIER_INDEX.exists() and FICHIER_CHUNKS.exists() and FICHIER_SIGNATURE.exists()):
        return False
    return FICHIER_SIGNATURE.read_text(encoding="utf-8").strip() == signature


def _charger_index():
    """Renvoie (index, chunks) à jour : recharge ou met à jour si les documents ont changé.

    La vérification lit les documents et compare des empreintes (quelques
    millisecondes, sans modèle) : une modification d'un document est donc prise
    en compte à la question suivante, sans redémarrer l'application.
    """
    global _index, _chunks, _signature_en_memoire
    chunks_actuels = charger_chunks()
    signature = _signature(chunks_actuels)

    if _index is not None and _signature_en_memoire == signature:
        return _index, _chunks
    if _index_sauvegarde_a_jour(signature):
        _index = faiss.read_index(str(FICHIER_INDEX))
        _chunks = json.loads(FICHIER_CHUNKS.read_text(encoding="utf-8"))
        _signature_en_memoire = signature
    else:
        construire_index()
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
def _afficher_mise_a_jour():
    s = DERNIERE_MISE_A_JOUR
    print(
        f"Index à jour : {s['total']} chunks "
        f"({s['nouveaux']} calculés, {s['reutilises']} réutilisés, "
        f"{s['supprimes']} supprimés du cache)."
    )


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    if sys.argv[1] in ("--mettre-a-jour", "--reconstruire"):
        construire_index()
        _afficher_mise_a_jour()
        sys.exit(0)

    if sys.argv[1] == "--tout-recalculer":
        construire_index(forcer=True)
        _afficher_mise_a_jour()
        sys.exit(0)

    question = " ".join(sys.argv[1:])
    resultats = rechercher(question)
    for rang, r in enumerate(resultats, start=1):
        premiere_ligne = r["texte"].splitlines()[0]
        print(f"{rang}. [{r['score']:.3f}] {r['document']} | {premiere_ligne}")
    if est_hors_contexte(resultats):
        print(f"\n-> Hors contexte (meilleur score < {SEUIL_REFUS}) : « je ne sais pas ».")
