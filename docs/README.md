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
}
class Compte {
  <<table>>
  +int id PK
  +int client_id FK
  +text type
  +text rib UNIQUE
  +int solde_centimes
}
class Carte {
  <<table>>
  +int id PK
  +int client_id FK
  +int compte_id FK
  +text numero UNIQUE
  +text type
  +text statut
}
class Reclamation {
  <<table>>
  +int id PK
  +int client_id FK
  +text categorie
  +text description
  +text statut
  +text date_creation
}
class Audit {
  <<table, ajout seul>>
  +int id PK
  +text horodatage
  +int utilisateur_id
  +text action
  +text details
  +text decision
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
