"""  outils métier

Chaque outil suit les mêmes étapes :
1. vérifier les droits (couche 3) ;
2. appliquer la règle métier ;
3. lire ou écrire les données (couche 2) ;
4. journaliser l'action ;
5. renvoyer un dictionnaire, avec les données sensibles masquées.

Le paramètre `utilisateur` vient TOUJOURS de la session, jamais du LLM.
"""
import secrets
import time
from decimal import ROUND_HALF_UP, Decimal

import tarifs
from db import repository
from securite import journaliser, verifier_acces , masquer_rib , masquer_carte,masquer_texte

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

def echeancier_annuel(simulation):
    """Capital et intérêts remboursés chaque année, à partir d'une simulation réussie."""
    reste = Decimal(simulation["montant"])
    mensualite = Decimal(simulation["mensualite"])
    taux = Decimal(str(simulation["taux_annuel_pourcent"])) / 100 / 12
    annees = []
    for mois in range(simulation["duree_mois"]):
        if mois % 12 == 0:
            annees.append({"annee": len(annees) + 1, "capital": Decimal(0), "interets": Decimal(0)})
        dernier = mois == simulation["duree_mois"] - 1
        capital = reste if dernier else mensualite - _arrondir(reste * taux)   # le dernier mois solde le prêt
        annees[-1]["capital"] += capital
        annees[-1]["interets"] += mensualite - capital
        reste -= capital
    return annees


# ---------------------------------------------------------------------------
# Clients visibles (pour le sélecteur de l'interface)
# ---------------------------------------------------------------------------

def lister_clients(utilisateur):
    """Les clients de son périmètre : portefeuille du conseiller, tous pour la conformité."""
    if not verifier_acces(utilisateur, "lister_clients"):
        journaliser(utilisateur, "lister_clients", "refuse")
        return REFUS
    clients = [{"client_id": c["id"], "nom": c["nom_complet"]} for c in repository.get_clients()
               if verifier_acces(utilisateur, "lister_clients", client_id=c["id"])]
    journaliser(utilisateur, "lister_clients", "autorise")
    return {"ok": True, "clients": clients}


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

# ---------------------------------------------------------------------------
# 3. Bloquer une carte (action irréversible : double confirmation)
# ---------------------------------------------------------------------------

MOTIFS_BLOCAGE = {"perte", "vol", "fraude"}
DELAI_CONFIRMATION_SECONDES = 120

# Demandes de blocage en attente de confirmation : {action_id: {...}}
_ACTIONS_EN_ATTENTE = {}


def lister_cartes(utilisateur, client_id=None):
    """Renvoie les cartes d'un client (numéros masqués), pour savoir laquelle bloquer."""
    if client_id is None:
        if utilisateur["role"] != "client":
            return {"ok": False, "erreur": "Précisez le numéro du client."}
        client_id = utilisateur["id"]

    if not verifier_acces(utilisateur, "lister_cartes", client_id=client_id):
        journaliser(utilisateur, "lister_cartes", "refuse", {"client_id": client_id})
        return REFUS

    cartes = repository.get_cartes_du_client(client_id)
    journaliser(utilisateur, "lister_cartes", "autorise", {"client_id": client_id})
    return {
        "ok": True,
        "client_id": client_id,
        "cartes": [
            {
                "carte_id": carte["id"],
                "type": carte["type"],
                "numero": masquer_carte(carte["numero"]),
                "statut": carte["statut"],
            }
            for carte in cartes
        ],
    }


def demander_blocage_carte(utilisateur, carte_id, motif):
    """Étape 1 (appelée par le LLM) : vérifie tout, mais NE BLOQUE PAS. Prépare une demande à confirmer."""
    carte = repository.get_carte(carte_id)
    if carte is None or not verifier_acces(utilisateur, "bloquer_carte", client_id=carte["client_id"]):
        journaliser(utilisateur, "bloquer_carte", "refuse", {"carte_id": carte_id})
        return REFUS
    if motif not in MOTIFS_BLOCAGE:
        return {"ok": False, "erreur": "Motif possible : perte, vol ou fraude."}
    if utilisateur["role"] == "conformite" and motif != "fraude":
        journaliser(utilisateur, "bloquer_carte", "refuse", {"carte_id": carte_id, "motif": motif})
        return REFUS                                   # la conformité ne bloque que pour fraude
    if carte["statut"] == "bloquee":
        return {"ok": False, "erreur": "Cette carte est déjà bloquée."}

    action_id = secrets.token_hex(8)                   # identifiant impossible à deviner
    _ACTIONS_EN_ATTENTE[action_id] = {
        "utilisateur_id": utilisateur["id"],
        "carte_id": carte_id,
        "motif": motif,
        "expire_a": time.time() + DELAI_CONFIRMATION_SECONDES,
    }
    journaliser(utilisateur, "bloquer_carte", "en_attente", {"carte_id": carte_id, "motif": motif})
    return {
        "ok": True,
        "confirmation_requise": True,
        "action_id": action_id,
        "carte": masquer_carte(carte["numero"]),
        "type": carte["type"],
        "motif": motif,
        "message": "Le blocage est définitif. Confirmez dans l'interface, "
                   "puis ressaisissez les 4 derniers chiffres de la carte.",
    }


def confirmer_blocage_carte(utilisateur, action_id, quatre_derniers_chiffres):
    """Étape 2 (appelée par l'INTERFACE, jamais par le LLM) : exécute le blocage."""
    action = _ACTIONS_EN_ATTENTE.get(action_id)
    if action is None or action["utilisateur_id"] != utilisateur["id"]:
        return {"ok": False, "erreur": "Aucune demande de blocage en attente."}
    del _ACTIONS_EN_ATTENTE[action_id]                 # une demande ne sert qu'une seule fois

    if time.time() > action["expire_a"]:
        journaliser(utilisateur, "bloquer_carte", "annule", {"carte_id": action["carte_id"], "raison": "délai dépassé"})
        return {"ok": False, "erreur": "Délai dépassé : refaites la demande."}

    carte = repository.get_carte(action["carte_id"])
    if str(quatre_derniers_chiffres).strip() != carte["numero"][-4:]:
        journaliser(utilisateur, "bloquer_carte", "annule", {"carte_id": carte["id"], "raison": "chiffres incorrects"})
        return {"ok": False, "erreur": "Les chiffres ne correspondent pas : blocage annulé."}

    repository.bloquer_carte(carte["id"])
    journaliser(utilisateur, "bloquer_carte", "confirme", {"carte_id": carte["id"], "motif": action["motif"]})
    opposition = tarifs.OPPOSITION_CARTE
    return {
        "ok": True,
        "carte": masquer_carte(carte["numero"]),
        "statut": "bloquee",
        "message": f"Carte bloquée. Une nouvelle carte coûte {opposition['frais_remplacement']} MAD "
                   f"et arrive sous {opposition['delai_remplacement_jours_ouvrables']} jours ouvrables.",
    }

def annuler_blocage_carte(utilisateur, action_id):
    """Abandonne une demande de blocage (bouton « Annuler » de l'interface)."""
    action = _ACTIONS_EN_ATTENTE.get(action_id)
    if action is None or action["utilisateur_id"] != utilisateur["id"]:
        return {"ok": False, "erreur": "Aucune demande de blocage en attente."}
    del _ACTIONS_EN_ATTENTE[action_id]
    journaliser(utilisateur, "bloquer_carte", "annule", {"carte_id": action["carte_id"], "raison": "abandon"})
    return {"ok": True, "message": "Blocage annulé."}


# ---------------------------------------------------------------------------
# 4. Réclamations
# ---------------------------------------------------------------------------
#
# Cycle de vie d'une réclamation :
#
#     ouverte  --(un employé la prend en charge)-->  en_cours  --(réponse envoyée)-->  fermee
#
# Ce qui est codé : ouvrir, suivre, et la liste « à traiter » de la conformité.
# Points de branchement prévus pour la suite (rien à casser pour les ajouter) :
#   1. traiter_reclamation(utilisateur, numero, nouveau_statut) : faire avancer le statut
#      dans l'ordre de STATUTS_RECLAMATION (la colonne statut existe déjà dans la base) ;
#   2. le classifieur LoRA : proposer la catégorie à partir de la description.
STATUTS_RECLAMATION = ["ouverte", "en_cours", "fermee"]


def _delais_reclamation(categorie):
    """Délais annoncés au client, lus dans tarifs.py. La fraude est traitée en priorité."""
    regles = tarifs.RECLAMATIONS
    return {
        "accuse_reception_jours": regles["delai_accuse_reception_jours"],
        "reponse_jours": regles["delai_reponse_fraude_jours"] if categorie == "fraude"
                         else regles["delai_reponse_jours"],
    }


def _format_reclamation(reclamation):
    """Ce qu'on montre d'une réclamation (même format partout)."""
    return {
        "numero": reclamation["id"],
        "client_id": reclamation["client_id"],
        "categorie": reclamation["categorie"],
        "statut": reclamation["statut"],
        "date": reclamation["date_creation"],
        "description": reclamation["description"],
        "prioritaire": reclamation["categorie"] == "fraude",
        "delais": _delais_reclamation(reclamation["categorie"]),
    }


def ouvrir_reclamation(utilisateur, categorie, description, client_id=None):
    """Enregistre une réclamation et renvoie son numéro et les délais de réponse."""
    if client_id is None:
        if utilisateur["role"] != "client":
            return {"ok": False, "erreur": "Précisez le numéro du client."}
        client_id = utilisateur["id"]

    if not verifier_acces(utilisateur, "ouvrir_reclamation", client_id=client_id):
        journaliser(utilisateur, "ouvrir_reclamation", "refuse", {"client_id": client_id})
        return REFUS
    categories = tarifs.RECLAMATIONS["categories"]
    if categorie not in categories:
        return {"ok": False, "erreur": f"Catégorie possible : {', '.join(categories)}."}
    description = masquer_texte(str(description).strip())      # au cas où le client a tapé son numéro de carte
    if not description:
        return {"ok": False, "erreur": "Décrivez le problème en quelques mots."}

    numero = repository.creer_reclamation(client_id, categorie, description)
    journaliser(utilisateur, "ouvrir_reclamation", "autorise",
                {"client_id": client_id, "numero": numero, "categorie": categorie})
    return {
        "ok": True,
        "numero": numero,
        "categorie": categorie,
        "statut": STATUTS_RECLAMATION[0],
        "prioritaire": categorie == "fraude",
        "delais": _delais_reclamation(categorie),
    }


def suivre_reclamations(utilisateur, client_id=None):
    """Liste les réclamations d'un client avec leur statut : « où en est ma réclamation ? »"""
    if client_id is None:
        if utilisateur["role"] != "client":
            return {"ok": False, "erreur": "Précisez le numéro du client."}
        client_id = utilisateur["id"]

    if not verifier_acces(utilisateur, "suivre_reclamations", client_id=client_id):
        journaliser(utilisateur, "suivre_reclamations", "refuse", {"client_id": client_id})
        return REFUS

    reclamations = repository.get_reclamations_du_client(client_id)
    journaliser(utilisateur, "suivre_reclamations", "autorise", {"client_id": client_id})
    return {"ok": True, "client_id": client_id, "reclamations": [_format_reclamation(r) for r in reclamations]}


def reclamations_a_traiter(utilisateur):
    """Pour la conformité : toutes les réclamations pas encore fermées, les fraudes en premier."""
    if not verifier_acces(utilisateur, "reclamations_a_traiter"):
        journaliser(utilisateur, "reclamations_a_traiter", "refuse")
        return REFUS

    reclamations = repository.get_reclamations_non_fermees()
    journaliser(utilisateur, "reclamations_a_traiter", "autorise")
    return {"ok": True, "reclamations": [
        {**_format_reclamation(r), "client": repository.get_utilisateur(r["client_id"])["nom_complet"]}
        for r in reclamations]}