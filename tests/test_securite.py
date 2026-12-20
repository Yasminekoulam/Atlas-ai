from securite import masquer_carte, masquer_rib, masquer_texte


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