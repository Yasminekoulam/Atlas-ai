# Atlas AI

Assistant de la banque fictive **Atlas Finance** (Enterprise AI Challenge 2026/2027). Il répond à partir des documents de la banque et exécute des opérations métier : simulation de crédit, solde, blocage de carte, réclamations. Toutes les données sont fictives.

## Démarrage

```bash
pip install -r requirements.txt
python -m db.seed        # crée la base de test (mot de passe : atlas2026)
python -m pytest
python rag.py "Quel est le taux du crédit auto ?"
```

**Assistant (branche `dev/amine`)** : copier `llm/.env.example` en `llm/.env`, y mettre une clé Gemini, puis, depuis la racine :

```bash
PYTHONPATH=. python llm/assistant.py client.salma
```

Sous PowerShell : `$env:PYTHONPATH="."; python llm/assistant.py client.salma`

## Couche données

```mermaid
classDiagram
direction TB

class Utilisateur {
  <<table>>
  +int id PK
  +text identifiant UNIQUE
  +text mot_de_passe_hash
  +text role
  +text nom_complet
  +int conseiller_id FK
  +get_utilisateur(utilisateur_id)
  +get_utilisateur_par_identifiant(identifiant)
  +get_clients()
  +verifier_identifiants(identifiant, mot_de_passe)
  +verifier_acces(utilisateur, action, client_id)
  +est_dans_le_perimetre(utilisateur, client_id)
  +lister_clients(utilisateur)
  +simuler_credit(utilisateur, type_credit, montant, duree_mois)
  +echeancier_annuel(simulation)
}
class Compte {
  <<table>>
  +int id PK
  +int client_id FK
  +text type
  +text rib UNIQUE
  +int solde_centimes
  +get_compte(compte_id)
  +get_comptes_du_client(client_id)
  +consulter_solde(utilisateur, client_id)
  +masquer_rib(rib)
}
class Carte {
  <<table>>
  +int id PK
  +int client_id FK
  +int compte_id FK
  +text numero UNIQUE
  +text type
  +text statut
  +get_carte(carte_id)
  +get_cartes_du_client(client_id)
  +lister_cartes(utilisateur, client_id)
  +demander_blocage_carte(utilisateur, carte_id, motif)
  +confirmer_blocage_carte(utilisateur, action_id, chiffres)
  +annuler_blocage_carte(utilisateur, action_id)
  +bloquer_carte(carte_id)
  +masquer_carte(numero)
}
class Reclamation {
  <<table>>
  +int id PK
  +int client_id FK
  +text categorie
  +text description
  +text statut
  +text date_creation
  +creer_reclamation(client_id, categorie, description)
  +get_reclamations_du_client(client_id)
  +get_reclamations_non_fermees()
  +ouvrir_reclamation(utilisateur, categorie, description, client_id)
  +suivre_reclamations(utilisateur, client_id)
  +reclamations_a_traiter(utilisateur)
  -_format_reclamation(reclamation)
  -_delais_reclamation(categorie)
}
class Audit {
  <<table, ajout seul>>
  +int id PK
  +text horodatage
  +int utilisateur_id
  +text action
  +text details
  +text decision
  +journaliser(utilisateur, action, decision, details)
  +ajouter_audit(utilisateur_id, action, details, decision)
  +lire_journal(utilisateur, limite)
  +get_audit(limite)
  +masquer_texte(texte)
}

Utilisateur "0..1" --> "0..*" Utilisateur : conseille
Utilisateur "1" --> "0..*" Compte : détient
Utilisateur "1" --> "0..*" Carte : possède
Compte "1" --> "0..*" Carte : rattache
Utilisateur "1" --> "0..*" Reclamation : dépose
Utilisateur "0..1" ..> "0..*" Audit : trace
```

## Pour aller plus loin

Procédures, flux de données, diagrammes de séquence et sécurité : voir `rapport_atlas_ai.pdf`.
