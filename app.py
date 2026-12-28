"""Interface Atlas AI. Lancer depuis la racine : streamlit run app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent / "llm"))

from securite import verifier_identifiants
from ui import audit, chat, comptes, reclamations, simulateur, theme

st.set_page_config(page_title="Atlas AI", layout="wide")
theme.appliquer()


def connexion():
    _, centre, _ = st.columns([1, 1, 1])
    with centre, st.form("connexion"):
        st.title("Atlas AI")
        identifiant = st.text_input("Identifiant")
        mot_de_passe = st.text_input("Mot de passe", type="password")
        if st.form_submit_button("Se connecter", type="primary", width="stretch"):
            utilisateur = verifier_identifiants(identifiant.strip(), mot_de_passe)
            if utilisateur:
                st.session_state.utilisateur = utilisateur
                st.rerun()
            st.error("Identifiant ou mot de passe incorrect.")


utilisateur = st.session_state.get("utilisateur")
if not utilisateur:
    st.navigation([st.Page(connexion, title="Connexion")], position="hidden").run()
    st.stop()

# Le menu dépend du rôle ; les droits restent vérifiés dans outils.py.
pages = [st.Page(chat.afficher, title="Assistant", url_path="assistant", default=True)]
pages.append(st.Page(comptes.afficher, title="Comptes et cartes", url_path="comptes"))
pages.append(st.Page(simulateur.afficher, title="Simulateur de crédit", url_path="simulateur"))
pages.append(st.Page(reclamations.afficher, title="Réclamations", url_path="reclamations"))
if utilisateur["role"] == "conformite":
    pages.append(st.Page(audit.afficher, title="Journal d'audit", url_path="audit"))
page = st.navigation(pages)
if st.session_state.get("page") != page.url_path:   # changer de page relit les données
    st.session_state.page = page.url_path
    st.session_state.pop("lectures", None)

with st.sidebar:
    st.write(f"{utilisateur['nom_complet']}  \n{utilisateur['role'].capitalize()}")
    if st.button("Se déconnecter"):
        st.session_state.clear()
        st.rerun()
page.run()
