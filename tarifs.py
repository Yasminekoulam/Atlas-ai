"""
Grille tarifaire FICTIVE de la banque Atlas Finance.

C'est la source unique des chiffres du projet :
- les documents (data/documents/*.md) recopient ces valeurs ;
- l'outil simuler_credit lit les taux et les limites ici ;
- les tests vérifient les calculs avec ces valeurs.

Si un chiffre change, on le change ICI, puis dans les documents concernés.
Montants en dirhams (MAD). Taux en pourcentage annuel (4.5 = 4,50 %).
"""

DEVISE = "MAD"


# ---------------------------------------------------------------------------
# Comptes
# ---------------------------------------------------------------------------
COMPTES = {
    "courant": {
        "nom": "Atlas Essentiel",
        "frais_tenue_mensuels": 15,
        "decouvert_autorise_max": 5_000,
    },
    "epargne": {
        "nom": "Atlas Plus",
        "taux_remuneration": 2.5,
        "depot_minimum": 500,
        "plafond": 400_000,
        "retraits_gratuits_par_mois": 2,
    },
    "jeunes": {
        "nom": "Atlas Jeunes",
        "age_maximum": 25,
        "frais_tenue_mensuels": 0,
        "carte_incluse": "Classic",
    },
}


# ---------------------------------------------------------------------------
# Crédits (utilisés par l'outil simuler_credit)
# ---------------------------------------------------------------------------
CREDITS = {
    "immobilier": {
        "nom": "Atlas Habitat",
        "taux_annuel": 4.5,
        "montant_min": 100_000,
        "montant_max": 3_000_000,
        "duree_min_mois": 60,      # 5 ans
        "duree_max_mois": 300,     # 25 ans
        "apport_minimum_pourcent": 10,
        "frais_dossier": 1_500,
    },
    "consommation": {
        "nom": "Atlas Projet",
        "taux_annuel": 7.5,
        "montant_min": 5_000,
        "montant_max": 200_000,
        "duree_min_mois": 6,
        "duree_max_mois": 84,      # 7 ans
        "frais_dossier": 300,
    },
    "auto": {
        "nom": "Atlas Auto",
        "taux_annuel": 5.9,
        "montant_min": 20_000,
        "montant_max": 500_000,
        "duree_min_mois": 12,
        "duree_max_mois": 84,      # 7 ans
        "frais_dossier": 500,
    },
}

# Règle d'octroi (fictive) : les mensualités ne doivent pas dépasser 40 % des revenus mensuels.
TAUX_ENDETTEMENT_MAX_POURCENT = 40


# ---------------------------------------------------------------------------
# Cartes (les noms correspondent à la colonne cartes.type de la base)
# ---------------------------------------------------------------------------
CARTES = {
    "Classic": {
        "cotisation_annuelle": 150,
        "plafond_paiement_mensuel": 20_000,
        "plafond_retrait_hebdomadaire": 5_000,
        "paiement_international": False,
        "assurance_voyage": False,
    },
    "Gold": {
        "cotisation_annuelle": 500,
        "plafond_paiement_mensuel": 50_000,
        "plafond_retrait_hebdomadaire": 15_000,
        "paiement_international": True,
        "assurance_voyage": True,
    },
    "Platinum": {
        "cotisation_annuelle": 1_200,
        "plafond_paiement_mensuel": 150_000,
        "plafond_retrait_hebdomadaire": 30_000,
        "paiement_international": True,
        "assurance_voyage": True,
    },
}


# ---------------------------------------------------------------------------
# Frais des opérations courantes
# ---------------------------------------------------------------------------
FRAIS = {
    "retrait_dab_atlas": 0,
    "retrait_dab_autre_banque": 6,
    "retrait_etranger_pourcent": 2,        # 2 % du montant retiré...
    "retrait_etranger_minimum": 25,        # ...avec un minimum de 25 MAD
    "virement_interne": 0,
    "virement_autre_banque": 5,
    "virement_international": 150,
    "incident_de_paiement": 200,
    "releve_papier_mensuel": 10,
}


# ---------------------------------------------------------------------------
# Blocage (opposition) de carte
# ---------------------------------------------------------------------------
OPPOSITION_CARTE = {
    "frais_blocage": 0,                    # bloquer une carte est toujours gratuit
    "disponible": "24h/24, 7j/7",
    "frais_remplacement": 100,
    "delai_remplacement_jours_ouvrables": 7,
}


# ---------------------------------------------------------------------------
# Réclamations
# ---------------------------------------------------------------------------
RECLAMATIONS = {
    "delai_accuse_reception_jours": 2,
    "delai_reponse_jours": 15,
    "delai_reponse_fraude_jours": 5,       # les cas de fraude sont traités en priorité
    # Mêmes catégories que le classifieur LoRA
    "categories": ["fraude", "frais", "carte", "credit", "autre"],
}