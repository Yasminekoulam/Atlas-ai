"""  outils métier

Chaque outil suit les mêmes étapes :
1. vérifier les droits (couche 3) ;
2. appliquer la règle métier ;
3. lire ou écrire les données (couche 2) ;
4. journaliser l'action ;
5. renvoyer un dictionnaire, avec les données sensibles masquées.

Le paramètre `utilisateur` vient TOUJOURS de la session, jamais du LLM.
"""
from decimal import ROUND_HALF_UP, Decimal

import tarifs
from db import repository
from securite import journaliser, verifier_acces

REFUS = {"ok": False, "erreur": "Action non autorisée."}


def _arrondir(montant):
    """Arrondi au centime, comme une banque : 2314.3649 -> 2314.36"""
    return montant.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 1. Simuler un crédit (calcul exact)
# ---------------------------------------------------------------------------

def simuler_credit(utilisateur, type_credit, montant, duree_mois):
    """Calcule la mensualité d'un crédit à partir de la grille tarifaire."""
    if not verifier_acces(utilisateur, "simuler_credit"):
        journaliser(utilisateur, "simuler_credit", "refuse")
        return REFUS

    produit = tarifs.CREDITS.get(type_credit)
    if produit is None:
        return {"ok": False, "erreur": f"Type de crédit inconnu. Choix possibles : {', '.join(tarifs.CREDITS)}."}

    capital = Decimal(str(montant))
    duree_mois = int(duree_mois)
    if not produit["montant_min"] <= capital <= produit["montant_max"]:
        return {"ok": False, "erreur": f"Pour {produit['nom']}, le montant doit être entre "
                                       f"{produit['montant_min']} et {produit['montant_max']} MAD."}
    if not produit["duree_min_mois"] <= duree_mois <= produit["duree_max_mois"]:
        return {"ok": False, "erreur": f"Pour {produit['nom']}, la durée doit être entre "
                                       f"{produit['duree_min_mois']} et {produit['duree_max_mois']} mois."}

    # Formule des mensualités constantes : M = C × t / (1 − (1 + t)^−n)
    taux_mensuel = Decimal(str(produit["taux_annuel"])) / 100 / 12
    mensualite = _arrondir(capital * taux_mensuel / (1 - (1 + taux_mensuel) ** -duree_mois))
    total_rembourse = mensualite * duree_mois

    journaliser(utilisateur, "simuler_credit", "autorise",
                {"type": type_credit, "montant": str(capital), "duree_mois": duree_mois})
    return {
        "ok": True,
        "produit": produit["nom"],
        "taux_annuel_pourcent": produit["taux_annuel"],
        "montant": str(capital),
        "duree_mois": duree_mois,
        "mensualite": str(mensualite),
        "total_rembourse": str(total_rembourse),
        "interets": str(total_rembourse - capital),
        "frais_dossier": produit["frais_dossier"],
    }

# ---------------------------------------------------------------------------
# 2. Consulter un solde
# ---------------------------------------------------------------------------

def consulter_solde(utilisateur, client_id=None):
    """Renvoie les comptes d'un client avec leur solde. RIB toujours masqué."""
    if client_id is None:
        if utilisateur["role"] != "client":
            return {"ok": False, "erreur": "Précisez le numéro du client."}
        client_id = utilisateur["id"]          # « mon solde » : un client parle de lui-même

    if not verifier_acces(utilisateur, "consulter_solde", client_id=client_id):
        journaliser(utilisateur, "consulter_solde", "refuse", {"client_id": client_id})
        return REFUS

    comptes = repository.get_comptes_du_client(client_id)
    journaliser(utilisateur, "consulter_solde", "autorise", {"client_id": client_id})
    return {
        "ok": True,
        "client_id": client_id,
        "comptes": [
            {
                "compte_id": compte["id"],
                "type": compte["type"],
                "rib": masquer_rib(compte["rib"]),
                "solde": str(_arrondir(Decimal(compte["solde_centimes"]) / 100)),
                "devise": tarifs.DEVISE,
            }
            for compte in comptes
        ],
    }