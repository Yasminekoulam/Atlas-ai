from datetime import datetime, timezone

import streamlit as st

from securite import lire_journal

ACTIONS = {"connexion": "Connexion", "simuler_credit": "Simulation de crédit",
           "consulter_solde": "Consultation des soldes", "lister_cartes": "Consultation des cartes",
           "bloquer_carte": "Blocage de carte", "ouvrir_reclamation": "Nouvelle réclamation",
           "suivre_reclamations": "Suivi des réclamations", "reclamations_a_traiter": "Réclamations à traiter",
           "consulter_audit": "Consultation du journal", "lister_clients": "Liste des clients"}
RESULTATS = {"autorise": "Réussi", "refuse": "Refusé", "en_attente": "En attente",
             "confirme": "Confirmé", "annule": "Annulé", "erreur": "Erreur"}


def _heure_locale(utc):
    return datetime.fromisoformat(utc).replace(tzinfo=timezone.utc).astimezone().strftime("%d/%m %H:%M")


def afficher():
    st.title("Journal d'audit")
    st.caption("Lecture seule, 50 dernières actions")
    lignes = lire_journal(st.session_state.utilisateur)
    if lignes is None:
        st.error("Action non autorisée.")
        return
    with st.container(key="panneau_journal"):
        st.dataframe([{"Date et heure": _heure_locale(l["horodatage"]), "Utilisateur": l["identifiant"],
                       "Rôle": l["role"].capitalize(), "Action": ACTIONS.get(l["action"], l["action"]),
                       "Résultat": RESULTATS.get(l["decision"], l["decision"])} for l in lignes],
                     hide_index=True)
