"""Tests (outils métier). Lancer depuis la racine :  python -m pytest"""
import pytest

from db import seed
from outils import consulter_solde, simuler_credit
from securite import lire_journal, verifier_identifiants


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