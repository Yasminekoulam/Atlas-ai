"""sécurité (masquage, authentification, autorisations, audit)."""
import re
import json
import bcrypt
from db import repository

# ---------------------------------------------------------------------------
# 1. Masquage des données sensibles
# ---------------------------------------------------------------------------
# Une suite de 13 à 24 chiffres (carte = 16, RIB = 24),
# avec ou sans un espace ou un tiret entre les chiffres.
_NUMERO_SENSIBLE = re.compile(r"\b\d(?:[ -]?\d){12,23}\b")


def _seulement_chiffres(texte):
    """'4000 1234-1234' -> '400012341234'  (\\D = tout ce qui n'est pas un chiffre)"""
    return re.sub(r"\D", "", texte)


def masquer_carte(numero):
    """'4000 1234 1234 1234' -> '**** **** **** 1234'"""
    return "**** **** **** " + _seulement_chiffres(numero)[-4:]


def masquer_rib(rib):
    """'190780000123456789012345' -> '********************2345'"""
    chiffres = _seulement_chiffres(rib)
    return "*" * (len(chiffres) - 4) + chiffres[-4:]


def masquer_texte(texte):
    """Masque tous les numéros de carte ou de RIB présents dans un texte libre."""
    return _NUMERO_SENSIBLE.sub(lambda trouve: masquer_rib(trouve.group()), texte)

# ---------------------------------------------------------------------------
# 2. Authentification
# ---------------------------------------------------------------------------

def verifier_identifiants(identifiant, mot_de_passe):
    """Renvoie l'utilisateur (sans son mot de passe) si les identifiants sont bons, sinon None."""
    utilisateur = repository.get_utilisateur_par_identifiant(identifiant)
    if utilisateur is None or not bcrypt.checkpw(mot_de_passe.encode(), utilisateur["mot_de_passe_hash"].encode()):
        journaliser(None, "connexion", "refuse", {"identifiant": identifiant})   # jamais le mot de passe
        return None
    del utilisateur["mot_de_passe_hash"]   # l'empreinte ne doit jamais sortir de cette couche
    journaliser(utilisateur, "connexion", "autorise")
    return utilisateur

    # ---------------------------------------------------------------------------
# 3. Autorisations 
# ---------------------------------------------------------------------------

PERMISSIONS = {
    "simuler_credit":     {"client", "conseiller", "conformite"},
    "consulter_solde":    {"client", "conseiller", "conformite"},
    "bloquer_carte":      {"client", "conseiller", "conformite"},
    "ouvrir_reclamation": {"client", "conseiller"},
    "consulter_audit":    {"conformite"},
    "lister_clients":     {"conseiller", "conformite"},
    "lister_cartes":      {"client", "conseiller", "conformite"},
    "suivre_reclamations": {"client", "conseiller", "conformite"},
    "reclamations_a_traiter": {"conformite"},
}


def est_dans_le_perimetre(utilisateur, client_id):
    """Ce client fait-il partie de ceux que cet utilisateur peut voir ?"""
    role = utilisateur["role"]
    if role == "conformite":
        return True                                  # la conformité contrôle tous les clients
    if role == "client":
        return client_id == utilisateur["id"]        # un client ne voit que lui-même
    if role == "conseiller":
        client = repository.get_utilisateur(client_id)
        return (
            client is not None
            and client["role"] == "client"
            and client["conseiller_id"] == utilisateur["id"]   # un client de son portefeuille
        )
    return False                                     # rôle inconnu : refus par défaut


def verifier_acces(utilisateur, action, client_id=None):
    """True si l'utilisateur a le droit de faire cette action (sur ce client, si client_id est donné)."""
    if utilisateur["role"] not in PERMISSIONS.get(action, set()):
        return False                                 # action inconnue ou rôle non autorisé
    if client_id is None:
        return True                                  # action qui ne concerne aucun client
    return est_dans_le_perimetre(utilisateur, client_id)

# ---------------------------------------------------------------------------
# 4. Journal d'audit 
# ---------------------------------------------------------------------------

def journaliser(utilisateur, action, decision, details=None):
    """Écrit une ligne dans le journal d'audit. Les détails sont masqués avant d'être enregistrés.

    decision : "autorise", "refuse", "confirme", "annule" ou "erreur"
    """
    texte = masquer_texte(json.dumps(details, ensure_ascii=False)) if details else None
    utilisateur_id = utilisateur["id"] if utilisateur else None
    repository.ajouter_audit(utilisateur_id, action, texte, decision)


def lire_journal(utilisateur, limite=50):
    """Les dernières lignes du journal, réservées à la conformité. Pour les autres : None."""
    if not verifier_acces(utilisateur, "consulter_audit"):
        journaliser(utilisateur, "consulter_audit", "refuse")
        return None
    lignes = repository.get_audit(limite)
    for ligne in lignes:   # identifiant et rôle, pour l'affichage (jamais l'empreinte)
        auteur = repository.get_utilisateur(ligne["utilisateur_id"]) if ligne["utilisateur_id"] else None
        ligne["identifiant"] = auteur["identifiant"] if auteur else "inconnu"
        ligne["role"] = auteur["role"] if auteur else "aucun"
    return lignes