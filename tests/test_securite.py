import pytest
from db import seed
from securite import masquer_carte, masquer_rib, masquer_texte, verifier_identifiants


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