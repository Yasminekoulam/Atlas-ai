CREATE TABLE utilisateurs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    identifiant       TEXT    NOT NULL UNIQUE,
    mot_de_passe_hash TEXT    NOT NULL,
    role              TEXT    NOT NULL CHECK (role IN ('client', 'conseiller', 'conformite')),
    nom_complet       TEXT    NOT NULL,
    conseiller_id     INTEGER REFERENCES utilisateurs(id)
);

CREATE TABLE comptes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id      INTEGER NOT NULL REFERENCES utilisateurs(id),
    type           TEXT    NOT NULL CHECK (type IN ('courant', 'epargne')),
    rib            TEXT    NOT NULL UNIQUE,                 
    solde_centimes INTEGER NOT NULL
);

CREATE TABLE cartes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES utilisateurs(id),
    compte_id INTEGER NOT NULL REFERENCES comptes(id),
    numero    TEXT    NOT NULL UNIQUE,                      -- 16 chiffres
    type      TEXT    NOT NULL CHECK (type IN ('Classic', 'Gold', 'Platinum')),
    statut    TEXT    NOT NULL DEFAULT 'active' CHECK (statut IN ('active', 'bloquee'))
);

CREATE TABLE reclamations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL REFERENCES utilisateurs(id),
    categorie     TEXT    NOT NULL,
    description   TEXT    NOT NULL,
    statut        TEXT    NOT NULL DEFAULT 'ouverte',
    date_creation TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE audit (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    horodatage     TEXT    NOT NULL DEFAULT (datetime('now')),
    utilisateur_id INTEGER,
    action         TEXT    NOT NULL,
    details        TEXT,
    decision       TEXT    NOT NULL
);

-- Le journal d'audit est en ajout seul : toute modification ou suppression est refusée.
CREATE TRIGGER audit_sans_modification BEFORE UPDATE ON audit
BEGIN
    SELECT RAISE(ABORT, 'Le journal d''audit ne peut pas être modifié');
END;

CREATE TRIGGER audit_sans_suppression BEFORE DELETE ON audit
BEGIN
    SELECT RAISE(ABORT, 'Le journal d''audit ne peut pas être supprimé');
END;