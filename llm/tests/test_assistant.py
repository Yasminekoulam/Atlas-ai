"""Tests de l'assistant avec un faux modèle : ni Ollama ni embeddings nécessaires."""
import pytest

import assistant

CLIENT = {"id": 4, "role": "client", "nom_complet": "Salma Idrissi"}


@pytest.fixture
def faux(monkeypatch):
    """Remplace le modèle, le RAG et le journal. Renvoie (réponses à jouer, messages reçus)."""
    reponses, recus = [], []

    def discuter(messages, outils=None):
        recus.append([dict(m) for m in messages])
        return reponses.pop(0)

    monkeypatch.setattr(assistant.llm, "discuter", discuter)
    monkeypatch.setattr(assistant.rag, "rechercher", lambda q: [])
    monkeypatch.setattr(assistant, "journaliser", lambda *a, **k: None)
    return reponses, recus


def appel(nom, **arguments):
    return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": nom, "arguments": arguments}}]}


def texte(contenu):
    return {"role": "assistant", "content": contenu}


def test_hors_contexte_refuse(faux):
    faux[0].append(texte("Paris."))
    assert assistant.repondre(CLIENT, "Capitale de la France ?")["reponse"] == assistant.JE_NE_SAIS_PAS


def test_le_modele_ne_choisit_pas_l_utilisateur(faux, monkeypatch):
    vus = []
    monkeypatch.setattr(assistant.outils, "consulter_solde", lambda u, **k: vus.append((u, k)) or {"ok": True})
    faux[0].extend([appel("consulter_solde", utilisateur={"id": 5}, client_id="5"), texte("ok")])
    assistant.repondre(CLIENT, "solde")
    assert vus == [(CLIENT, {"client_id": 5})]   # le contrôle d'accès reste fait par outils.py


def test_confirmation_interdite_au_modele(faux):
    faux[0].extend([appel("confirmer_blocage_carte", action_id="x"), texte("Impossible ?")])
    assistant.repondre(CLIENT, "confirme")
    assert "Outil inconnu" in faux[1][1][-1]["content"]


def test_action_id_cache_au_modele(faux, monkeypatch):
    demande = {"ok": True, "confirmation_requise": True, "action_id": "secret", "message": "Confirmez."}
    monkeypatch.setattr(assistant.outils, "demander_blocage_carte", lambda u, **k: dict(demande))
    faux[0].append(appel("demander_blocage_carte", carte_id=1, motif="vol"))
    r = assistant.repondre(CLIENT, "bloque ma carte")
    assert r["confirmation"]["action_id"] == "secret"
    assert "secret" not in str(faux[1])


def test_numero_de_carte_masque(faux):
    faux[0].append(texte("Que voulez-vous faire ?"))
    assistant.repondre(CLIENT, "ma carte 4000 1234 1234 1234")
    assert "4000 1234" not in str(faux[1])
