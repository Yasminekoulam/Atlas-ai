from db.database import get_connexion


# --- Fonctions internes : ouvrir, exécuter, fermer ---

def _lire(requete, parametres=()):
    """Exécute un SELECT et renvoie une liste de dictionnaires."""
    connexion = get_connexion()
    try:
        lignes = connexion.execute(requete, parametres).fetchall()
        return [dict(ligne) for ligne in lignes]
    finally:
        connexion.close()


def _ecrire(requete, parametres=()):
    """Exécute un INSERT ou un UPDATE, l'enregistre, et renvoie l'id de la ligne créée."""
    connexion = get_connexion()
    try:
        curseur = connexion.execute(requete, parametres)
        connexion.commit()
        return curseur.lastrowid
    finally:
        connexion.close()


def _premier(lignes):
    """Premier élément d'une liste, ou None si elle est vide."""
    return lignes[0] if lignes else None


# --- Utilisateurs ---

def get_utilisateur_par_identifiant(identifiant):
    return _premier(_lire("SELECT * FROM utilisateurs WHERE identifiant = ?", (identifiant,)))


def get_utilisateur(utilisateur_id):
    return _premier(_lire("SELECT * FROM utilisateurs WHERE id = ?", (utilisateur_id,)))


def get_clients():
    return _lire("SELECT id, nom_complet FROM utilisateurs WHERE role = 'client' ORDER BY nom_complet")


# --- Comptes ---

def get_comptes_du_client(client_id):
    return _lire("SELECT * FROM comptes WHERE client_id = ?", (client_id,))


def get_compte(compte_id):
    return _premier(_lire("SELECT * FROM comptes WHERE id = ?", (compte_id,)))


# --- Cartes ---

def get_cartes_du_client(client_id):
    return _lire("SELECT * FROM cartes WHERE client_id = ?", (client_id,))


def get_carte(carte_id):
    return _premier(_lire("SELECT * FROM cartes WHERE id = ?", (carte_id,)))


def bloquer_carte(carte_id):
    _ecrire("UPDATE cartes SET statut = 'bloquee' WHERE id = ?", (carte_id,))


# --- Réclamations ---

def creer_reclamation(client_id, categorie, description):
    return _ecrire(
        "INSERT INTO reclamations (client_id, categorie, description) VALUES (?, ?, ?)",
        (client_id, categorie, description),
    )


def get_reclamations_du_client(client_id):
    return _lire("SELECT * FROM reclamations WHERE client_id = ? ORDER BY id DESC", (client_id,))


def get_reclamations_non_fermees():
    """Toutes les réclamations encore à traiter, les fraudes en premier."""
    return _lire("SELECT * FROM reclamations WHERE statut != 'fermee' ORDER BY categorie = 'fraude' DESC, id")
# --- Journal d'audit ---

def ajouter_audit(utilisateur_id, action, details, decision):
    _ecrire(
        "INSERT INTO audit (utilisateur_id, action, details, decision) VALUES (?, ?, ?, ?)",
        (utilisateur_id, action, details, decision),
    )


def get_audit(limite=100):
    return _lire("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limite,))