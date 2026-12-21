"""crée la base et la remplit avec des données fictives
Lancer depuis la racine du projet :  python -m db.seed
"""
import bcrypt

import config
from db.database import get_connexion

MOT_DE_PASSE_TEST = "atlas2026"   # le même pour tous les comptes de test

# (id, identifiant, rôle, nom complet, conseiller_id)
UTILISATEURS = [
    (1, "conseiller.nadia", "conseiller", "Nadia El Amrani", None),
    (2, "conseiller.youssef", "conseiller", "Youssef Alaoui", None),
    (3, "conformite.omar", "conformite", "Omar Tazi", None),
    (4, "client.salma", "client", "Salma Idrissi", 1),    # conseillère : Nadia
    (5, "client.karim", "client", "Karim Benali", 2),     # conseiller : Youssef
]
# (id, client_id, type, rib, solde_centimes)
COMPTES = [
    (1, 4, "courant", "190780000123456789012345", 1254050),
    (2, 4, "epargne", "190780000123456789067890", 4500000),
    (3, 5, "courant", "190780000987654321098765", 320075),
]
# (id, client_id, compte_id, numero, type)
CARTES = [
    (1, 4, 1, "4000123412341234", "Classic"),
    (2, 4, 1, "5300567856785678", "Gold"),
    (3, 5, 3, "4000987698769876", "Classic"),
]


def hacher(mot_de_passe):
    return bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()


def main():
    config.DB_PATH.unlink(missing_ok=True)
        empreinte = hacher(MOT_DE_PASSE_TEST)   # bcrypt est lent : on hache une seule fois pour tous les comptes de test
    connexion = get_connexion()
    connexion.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))
    connexion.executemany(
        "INSERT INTO utilisateurs (id, identifiant, role, nom_complet, conseiller_id, mot_de_passe_hash) "
        "VALUES (?, ?, ?, ?, ?, ?)",
                [u + (empreinte,) for u in UTILISATEURS],
    )
    connexion.executemany(
        "INSERT INTO comptes (id, client_id, type, rib, solde_centimes) VALUES (?, ?, ?, ?, ?)", COMPTES
    )
    connexion.executemany(
        "INSERT INTO cartes (id, client_id, compte_id, numero, type) VALUES (?, ?, ?, ?, ?)", CARTES
    )
    connexion.commit()
    connexion.close()
    print("Base créée :", config.DB_PATH)


if __name__ == "__main__":
    main()