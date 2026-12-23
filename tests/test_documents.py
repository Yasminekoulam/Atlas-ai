"""
Tests de cohérence entre tarifs.py et les documents de data/documents/.

Lancer : python -m pytest tests/test_documents.py
"""
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import generer_documents as G  # noqa: E402
import tarifs as T  # noqa: E402

DOCUMENTS = RACINE / "data" / "documents"


def lire(nom):
    return (DOCUMENTS / nom).read_text(encoding="utf-8").replace("\r\n", "\n")


def test_documents_generes_a_jour():
    """Si tarifs.py change sans relancer generer_documents.py (ou si un .md généré est modifié
    à la main), ce test échoue et affiche les lignes différentes."""
    ecarts = G.verifier(DOCUMENTS)
    assert not ecarts, "Documents pas à jour. Lancer : python generer_documents.py\n\n" + "\n\n".join(ecarts)


def test_conditions_generales_citent_les_chiffres_de_tarifs():
    """conditions_generales.md est rédigé à la main : on vérifie qu'il cite les valeurs actuelles."""
    texte = lire("conditions_generales.md")
    o, r = T.OPPOSITION_CARTE, T.RECLAMATIONS
    attendus = [
        G.mad(o["frais_remplacement"]),
        f"{o['delai_remplacement_jours_ouvrables']} jours ouvrables",
        o["disponible"],
        f"{r['delai_accuse_reception_jours']} jours",
        f"{r['delai_reponse_jours']} jours",
        f"{r['delai_reponse_fraude_jours']} jours",
        f"{T.COMPTES['jeunes']['age_maximum']} ans",
    ]
    manquants = [a for a in attendus if a not in texte]
    assert not manquants, f"conditions_generales.md ne cite plus : {manquants}"


def test_ajouter_une_carte_met_a_jour_tous_les_documents(monkeypatch):
    """Le scénario demandé : une seule modification dans tarifs.py suffit."""
    monkeypatch.setitem(T.CARTES, "Business", {
        "cotisation_annuelle": 800,
        "plafond_paiement_mensuel": 80_000,
        "plafond_retrait_hebdomadaire": 20_000,
        "paiement_international": True,
        "assurance_voyage": False,
    })
    docs = G.generer()
    cartes, grille, courant = docs["cartes_bancaires.md"], docs["grille_tarifaire.md"], docs["compte_courant.md"]
    assert "propose quatre cartes bancaires" in cartes
    assert "la carte Classic, la carte Gold, la carte Platinum et la carte Business" in cartes
    assert "## Carte Business" in cartes
    assert "| Business | 800 MAD | 80 000 MAD | 20 000 MAD | oui | non |" in cartes
    assert "| Business | 800 MAD | 80 000 MAD | 20 000 MAD | oui | non |" in grille
    assert "Classic, Gold, Platinum ou Business" in courant


def test_modifier_un_taux_met_a_jour_fiche_et_grille(monkeypatch):
    monkeypatch.setitem(T.CREDITS["auto"], "taux_annuel", 6.2)
    docs = G.generer()
    assert "est de 6,2 %." in docs["credit_auto.md"]
    assert "6,2 % par an" in docs["credit_auto.md"]
    assert "| 6,2 % |" in docs["grille_tarifaire.md"]
    assert "5,9" not in docs["credit_auto.md"]


def test_ajouter_un_credit_cree_un_nouveau_document(monkeypatch):
    monkeypatch.setitem(T.CREDITS, "etudiant", {
        "nom": "Atlas Campus", "taux_annuel": 3.0, "montant_min": 5_000, "montant_max": 100_000,
        "duree_min_mois": 12, "duree_max_mois": 60, "frais_dossier": 0,
    })
    docs = G.generer()
    assert "credit_etudiant.md" in docs
    assert "# Crédit etudiant Atlas Campus" in docs["credit_etudiant.md"]
    assert "Atlas Campus (etudiant)" in docs["grille_tarifaire.md"]


def test_modifier_un_frais_met_a_jour_operations_courantes(monkeypatch):
    monkeypatch.setitem(T.FRAIS, "virement_autre_banque", 7)
    docs = G.generer()
    assert "coûte 7 MAD" in docs["operations_courantes.md"]
    assert "| Virement vers une autre banque | 7 MAD |" in docs["grille_tarifaire.md"]
    assert "5 MAD" not in docs["operations_courantes.md"].split("## Retraits")[0]


def test_modifier_un_delai_met_a_jour_reclamation_et_fraude(monkeypatch):
    monkeypatch.setitem(T.RECLAMATIONS, "delai_reponse_fraude_jours", 3)
    docs = G.generer()
    assert "sous 3 jours" in docs["procedure_reclamation.md"]
    assert "sous 3 jours" in docs["protection_fraude.md"]
    assert "sous 5 jours" not in docs["protection_fraude.md"]


def test_documents_ecrits_a_la_main_sans_chiffre():
    """banque_en_ligne.md et glossaire_bancaire.md ne doivent contenir aucun chiffre :
    sinon ils risqueraient de contredire tarifs.py sans que personne ne s'en aperçoive."""
    for nom in ("banque_en_ligne.md", "glossaire_bancaire.md"):
        chiffres = [c for c in lire(nom) if c.isdigit()]
        assert not chiffres, f"{nom} contient des chiffres : mettre les valeurs dans tarifs.py"


def test_au_moins_quinze_documents():
    """Le sujet demande au moins 15 documents fictifs."""
    assert len(list(DOCUMENTS.glob("*.md"))) >= 15
