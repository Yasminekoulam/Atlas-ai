"""
Tests de l'indexation incrémentale de rag.py.

Ils utilisent un faux modèle d'embeddings (rapide, sans téléchargement) :
on vérifie la logique de mise à jour, pas la qualité de la recherche.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rag  # noqa: E402


def faux_encodeur(textes):
    """Vecteur de 16 nombres dérivé du texte, normalisé : même texte, même vecteur."""
    sorties = []
    for t in textes:
        brut = np.frombuffer(hashlib.sha256(t.encode("utf-8")).digest()[:16], dtype=np.uint8)
        v = brut.astype("float32") + 1.0
        sorties.append(v / np.linalg.norm(v))
    return np.asarray(sorties, dtype="float32")


@pytest.fixture
def espace(tmp_path, monkeypatch):
    """Un petit dossier de documents isolé, avec son propre index."""
    docs = tmp_path / "data" / "documents"
    index = tmp_path / "data" / "index"
    docs.mkdir(parents=True)
    (docs / "a.md").write_text(
        "# Produit A\n\n## Taux\n\nLe taux est de 5 %.\n\n## Frais\n\nLes frais sont de 10 MAD.\n",
        encoding="utf-8",
    )
    (docs / "b.md").write_text(
        "# Produit B\n\n## Plafond\n\nLe plafond est de 1 000 MAD.\n", encoding="utf-8"
    )
    monkeypatch.setattr(rag, "DOSSIER_DOCUMENTS", docs)
    monkeypatch.setattr(rag, "DOSSIER_INDEX", index)
    monkeypatch.setattr(rag, "FICHIER_INDEX", index / "faiss.index")
    monkeypatch.setattr(rag, "FICHIER_CHUNKS", index / "chunks.json")
    monkeypatch.setattr(rag, "FICHIER_CACHE", index / "embeddings.npz")
    monkeypatch.setattr(rag, "FICHIER_SIGNATURE", index / "signature.txt")
    monkeypatch.setattr(rag, "_encoder", faux_encodeur)
    monkeypatch.setattr(rag, "_index", None)
    monkeypatch.setattr(rag, "_chunks", None)
    monkeypatch.setattr(rag, "_signature_en_memoire", None)
    return docs


def test_premiere_construction_calcule_tout(espace):
    stats = rag.mettre_a_jour()
    assert stats == {"total": 3, "nouveaux": 3, "reutilises": 0, "supprimes": 0}


def test_sans_changement_rien_n_est_recalcule(espace):
    rag.mettre_a_jour()
    stats = rag.mettre_a_jour()
    assert stats["nouveaux"] == 0 and stats["reutilises"] == 3


def test_modifier_un_chunk_ne_recalcule_que_ce_chunk(espace):
    rag.mettre_a_jour()
    a = espace / "a.md"
    a.write_text(a.read_text(encoding="utf-8").replace("5 %", "6 %"), encoding="utf-8")
    stats = rag.mettre_a_jour()
    assert stats == {"total": 3, "nouveaux": 1, "reutilises": 2, "supprimes": 1}


def test_ajouter_et_supprimer_un_document(espace):
    rag.mettre_a_jour()
    (espace / "c.md").write_text("# Produit C\n\n## Taux\n\nLe taux est de 7 %.\n", encoding="utf-8")
    assert rag.mettre_a_jour()["nouveaux"] == 1
    (espace / "c.md").unlink()
    stats = rag.mettre_a_jour()
    assert stats["total"] == 3 and stats["nouveaux"] == 0 and stats["supprimes"] == 1


def test_changer_la_date_du_fichier_ne_declenche_rien(espace):
    """git pull ou un changement de branche modifient la date des fichiers, pas leur contenu."""
    rag.mettre_a_jour()
    for f in espace.glob("*.md"):
        f.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")  # même contenu, nouvelle date
    assert rag.mettre_a_jour()["nouveaux"] == 0


def test_rechercher_prend_en_compte_un_document_modifie_sans_redemarrer(espace):
    rag.rechercher("taux", k=2)
    ancien = [c["texte"] for c in rag._chunks]
    a = espace / "a.md"
    a.write_text(a.read_text(encoding="utf-8").replace("5 %", "9 %"), encoding="utf-8")
    resultats = rag.rechercher("taux", k=3)
    textes = " ".join(r["texte"] for r in resultats)
    assert "9 %" in textes and "5 %" not in textes
    assert ancien != [c["texte"] for c in rag._chunks]


def test_forcer_recalcule_tout(espace):
    rag.mettre_a_jour()
    assert rag.mettre_a_jour(forcer=True)["nouveaux"] == 3


def test_cache_d_un_autre_modele_est_ignore(espace, monkeypatch):
    rag.mettre_a_jour()
    monkeypatch.setattr(rag, "NOM_MODELE", "un-autre-modele")
    assert rag.mettre_a_jour()["nouveaux"] == 3
