"""Lancer depuis la racine :  python -m pytest"""
import pytest

from db import repository, seed


@pytest.fixture(autouse=True)
def base_neuve():
    """Avant chaque test : on recrée la base, pour que chaque test parte du même état."""
    seed.main()


def test_lire_un_utilisateur():
    salma = repository.get_utilisateur_par_identifiant("client.salma")
    assert salma["role"] == "client"
    assert salma["conseiller_id"] == 1


def test_utilisateur_inconnu():
    assert repository.get_utilisateur_par_identifiant("personne") is None


def test_comptes_du_client():
    comptes = repository.get_comptes_du_client(4)
    assert len(comptes) == 2


def test_bloquer_carte():
    repository.bloquer_carte(1)
    assert repository.get_carte(1)["statut"] == "bloquee"


def test_creer_reclamation():
    numero = repository.creer_reclamation(4, "frais", "Frais prélevés deux fois")
    derniere = repository.get_reclamations_du_client(4)[0]
    assert derniere["id"] == numero
    assert derniere["statut"] == "ouverte"


def test_audit():
    repository.ajouter_audit(4, "connexion", None, "autorise")
    assert repository.get_audit()[0]["action"] == "connexion"