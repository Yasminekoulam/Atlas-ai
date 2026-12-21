import sqlite3
import pytest
from db import seed
from db.database import get_connexion
from securite import *

def test_masquer_carte():
    assert masquer_carte("4000123412341234") == "**** **** **** 1234"
    assert masquer_carte("4000 1234 1234 1234") == "**** **** **** 1234"


def test_masquer_rib():
    assert masquer_rib("190780000123456789012345") == "********************2345"


def test_masquer_texte_cache_carte_et_rib():
    texte = "Ma carte 4000 1234 1234 1234 est perdue, mon RIB est 190780000123456789012345."
    resultat = masquer_texte(texte)
    assert "4000" not in resultat
    assert "1907" not in resultat
    assert resultat == "Ma carte ************1234 est perdue, mon RIB est ********************2345."


def test_masquer_texte_ne_touche_pas_aux_montants():
    texte = "Crédit de 120 000 MAD sur 60 mois, appelez le 0522000000."
    assert masquer_texte(texte) == texte

@pytest.fixture
def base_neuve():
    """Recrée la base. Seuls les tests qui la demandent en paramètre l'utilisent."""
    seed.main()


def test_connexion_reussie(base_neuve):
    utilisateur = verifier_identifiants("client.salma", "atlas2026")
    assert utilisateur["id"] == 4
    assert utilisateur["role"] == "client"


def test_le_hash_ne_sort_jamais(base_neuve):
    utilisateur = verifier_identifiants("client.salma", "atlas2026")
    assert "mot_de_passe_hash" not in utilisateur


def test_mauvais_mot_de_passe(base_neuve):
    assert verifier_identifiants("client.salma", "faux") is None


def test_identifiant_inconnu(base_neuve):
    assert verifier_identifiants("personne", "atlas2026") is None

# --- Autorisations ---

def connecter(identifiant):
    """Raccourci : connecte un compte de test (mot de passe commun du seed)."""
    return verifier_identifiants(identifiant, "atlas2026")


def test_client_ne_voit_que_lui_meme(base_neuve):
    salma = connecter("client.salma")                                # id 4
    assert verifier_acces(salma, "consulter_solde", client_id=4) is True
    assert verifier_acces(salma, "consulter_solde", client_id=5) is False   # Karim


def test_conseiller_ne_voit_que_son_portefeuille(base_neuve):
    nadia = connecter("conseiller.nadia")                            # conseillère de Salma
    assert verifier_acces(nadia, "bloquer_carte", client_id=4) is True
    assert verifier_acces(nadia, "bloquer_carte", client_id=5) is False     # Karim est chez Youssef


def test_conformite_voit_tout_mais_ne_cree_pas_de_reclamation(base_neuve):
    omar = connecter("conformite.omar")
    assert verifier_acces(omar, "consulter_solde", client_id=4) is True
    assert verifier_acces(omar, "consulter_solde", client_id=5) is True
    assert verifier_acces(omar, "ouvrir_reclamation", client_id=4) is False


def test_journal_audit_reserve_a_la_conformite(base_neuve):
    assert verifier_acces(connecter("client.salma"), "consulter_audit") is False
    assert verifier_acces(connecter("conseiller.nadia"), "consulter_audit") is False
    assert verifier_acces(connecter("conformite.omar"), "consulter_audit") is True


def test_action_inconnue_refusee(base_neuve):
    assert verifier_acces(connecter("conformite.omar"), "supprimer_compte") is False


def test_simulation_sans_client(base_neuve):
    assert verifier_acces(connecter("client.salma"), "simuler_credit") is True

# --- Journal d'audit ---

def test_connexions_journalisees(base_neuve):
    connecter("client.salma")
    verifier_identifiants("client.salma", "faux")
    journal = lire_journal(connecter("conformite.omar"))
    decisions = [(ligne["action"], ligne["decision"]) for ligne in journal]
    assert ("connexion", "autorise") in decisions
    assert ("connexion", "refuse") in decisions


def test_mot_de_passe_jamais_dans_le_journal(base_neuve):
    verifier_identifiants("client.salma", "monSecret123")
    journal = lire_journal(connecter("conformite.omar"))
    assert all("monSecret123" not in (ligne["details"] or "") for ligne in journal)


def test_details_masques_dans_le_journal(base_neuve):
    journaliser(connecter("client.salma"), "bloquer_carte", "confirme", {"carte": "4000123412341234"})
    journal = lire_journal(connecter("conformite.omar"))
    ligne = next(l for l in journal if l["action"] == "bloquer_carte")
    assert "4000123412341234" not in ligne["details"]
    assert "1234" in ligne["details"]


def test_journal_reserve_a_la_conformite(base_neuve):
    assert lire_journal(connecter("client.salma")) is None


def test_journal_ne_peut_pas_etre_efface(base_neuve):
    connecter("client.salma")
    connexion = get_connexion()
    with pytest.raises(sqlite3.IntegrityError):
        connexion.execute("DELETE FROM audit")
    connexion.close()