"""connexion à la base SQLite"""
import sqlite3

import config


def get_connexion():
    connexion = sqlite3.connect(config.DB_PATH)
    connexion.row_factory = sqlite3.Row
    connexion.execute("PRAGMA foreign_keys = ON")
    return connexion