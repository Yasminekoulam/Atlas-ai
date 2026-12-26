"""Tests (outils métier). Lancer depuis la racine :  python -m pytest"""
import pytest

from db import seed , repository
import outils 
from securite import lire_journal, verifier_identifiants
from outils import (
    confirmer_blocage_carte,
    consulter_solde,
    demander_blocage_carte,
    lister_cartes,
    simuler_credit,
)

@pytest.fixture(autouse=True)
def base_neuve():
    seed.main()


def connecter(identifiant):
    return verifier_identifiants(identifiant, "atlas2026")


# --- Simuler un crédit ---

def test_simulation_exacte():
    resultat = simuler_credit(connecter("client.salma"), "auto", 120000, 60)
    assert resultat["ok"] is True
    assert resultat["mensualite"] == "2314.36"
    assert resultat["total_rembourse"] == "138861.60"
    assert resultat["interets"] == "18861.60"


def test_montant_hors_limites():
    resultat = simuler_credit(connecter("client.salma"), "auto", 1000, 60)   # minimum : 20 000
    assert resultat["ok"] is False


def test_duree_hors_limites():
    resultat = simuler_credit(connecter("client.salma"), "consommation", 10000, 120)   # maximum : 84
    assert resultat["ok"] is False


def test_type_de_credit_inconnu():
    assert simuler_credit(connecter("client.salma"), "bateau", 10000, 12)["ok"] is False

# --- Consulter un solde ---

def test_client_voit_ses_comptes():
    resultat = consulter_solde(connecter("client.salma"))
    assert resultat["ok"] is True
    assert len(resultat["comptes"]) == 2
    assert resultat["comptes"][0]["solde"] == "12540.50"


def test_rib_toujours_masque():
    resultat = consulter_solde(connecter("client.salma"))
    assert resultat["comptes"][0]["rib"] == "********************2345"
    assert "190780000123456789012345" not in str(resultat)


def test_client_ne_voit_pas_un_autre_client():
    resultat = consulter_solde(connecter("client.salma"), client_id=5)   # Karim
    assert resultat["ok"] is False


def test_conseiller_voit_seulement_son_portefeuille():
    nadia = connecter("conseiller.nadia")
    assert consulter_solde(nadia, client_id=4)["ok"] is True     # Salma
    assert consulter_solde(nadia, client_id=5)["ok"] is False    # Karim


def test_conseiller_doit_preciser_le_client():
    assert consulter_solde(connecter("conseiller.nadia"))["ok"] is False


def test_tentative_refusee_journalisee():
    consulter_solde(connecter("client.salma"), client_id=5)
    journal = lire_journal(connecter("conformite.omar"))
    assert any(l["action"] == "consulter_solde" and l["decision"] == "refuse" for l in journal)

# --- Bloquer une carte ---

def test_lister_cartes_masque_les_numeros():
    resultat = lister_cartes(connecter("client.salma"))
    assert len(resultat["cartes"]) == 2
    assert resultat["cartes"][0]["numero"] == "**** **** **** 1234"
    assert "4000123412341234" not in str(resultat)


def test_la_demande_ne_bloque_pas_la_carte():
    resultat = demander_blocage_carte(connecter("client.salma"), 1, "perte")
    assert resultat["confirmation_requise"] is True
    assert repository.get_carte(1)["statut"] == "active"        # rien n'est encore bloqué


def test_double_confirmation_bloque_la_carte():
    salma = connecter("client.salma")
    demande = demander_blocage_carte(salma, 1, "perte")
    resultat = confirmer_blocage_carte(salma, demande["action_id"], "1234")
    assert resultat["ok"] is True
    assert repository.get_carte(1)["statut"] == "bloquee"


def test_mauvais_chiffres_annulent_le_blocage():
    salma = connecter("client.salma")
    demande = demander_blocage_carte(salma, 1, "perte")
    assert confirmer_blocage_carte(salma, demande["action_id"], "9999")["ok"] is False
    assert repository.get_carte(1)["statut"] == "active"


def test_une_demande_ne_se_confirme_qu_une_fois():
    salma = connecter("client.salma")
    demande = demander_blocage_carte(salma, 1, "perte")
    confirmer_blocage_carte(salma, demande["action_id"], "1234")
    assert confirmer_blocage_carte(salma, demande["action_id"], "1234")["ok"] is False


def test_un_autre_utilisateur_ne_peut_pas_confirmer():
    demande = demander_blocage_carte(connecter("client.salma"), 1, "perte")
    resultat = confirmer_blocage_carte(connecter("client.karim"), demande["action_id"], "1234")
    assert resultat["ok"] is False
    assert repository.get_carte(1)["statut"] == "active"


def test_delai_depasse():
    salma = connecter("client.salma")
    demande = demander_blocage_carte(salma, 1, "perte")
    outils._ACTIONS_EN_ATTENTE[demande["action_id"]]["expire_a"] = 0   # on simule 2 minutes écoulées
    assert confirmer_blocage_carte(salma, demande["action_id"], "1234")["ok"] is False
    assert repository.get_carte(1)["statut"] == "active"


def test_client_ne_peut_pas_bloquer_la_carte_d_un_autre():
    assert demander_blocage_carte(connecter("client.salma"), 3, "vol")["ok"] is False   # carte de Karim


def test_conformite_bloque_seulement_pour_fraude():
    omar = connecter("conformite.omar")
    assert demander_blocage_carte(omar, 3, "perte")["ok"] is False
    assert demander_blocage_carte(omar, 3, "fraude")["confirmation_requise"] is True