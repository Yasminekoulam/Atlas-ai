from collections import Counter

import streamlit as st

import outils
import tarifs
from ui import commun

STATUTS = {"ouverte": "Ouverte", "en_cours": "En cours", "fermee": "Clôturée"}


def _ligne(r):
    return {"Numéro": f"R-{r['numero']:04d}", "Type": r["categorie"].capitalize(),
            "Ouverte le": f"{r['date'][8:10]}/{r['date'][5:7]}", "Statut": STATUTS[r["statut"]]}


def afficher():
    utilisateur = st.session_state.utilisateur
    (_a_traiter if utilisateur["role"] == "conformite" else _dossier)(utilisateur)


def _dossier(utilisateur):
    st.title("Réclamations")
    commun.afficher_annonce()
    client_id, _ = commun.choisir_client(utilisateur)
    # une nouvelle clé vide le formulaire après un envoi ou un changement de client
    cle = f"{client_id}_{st.session_state.get('envois', 0)}"
    gauche, droite = st.columns([2, 3])
    with gauche, st.form(f"reclamation_{cle}"):
        st.subheader("Nouvelle réclamation")
        categorie = st.selectbox("Objet", tarifs.RECLAMATIONS["categories"], format_func=str.capitalize)
        description = st.text_area("Description", placeholder="Que s'est-il passé ?", key=f"texte_{cle}")
        if st.form_submit_button("Envoyer la réclamation", type="primary", width="stretch"):
            r = outils.ouvrir_reclamation(utilisateur, categorie, description, client_id)
            if r["ok"]:
                r["message"] = (f"Réclamation R-{r['numero']:04d} envoyée. "
                                f"Réponse sous {r['delais']['reponse_jours']} jours.")
                st.session_state.annonce = r
                st.session_state.envois = st.session_state.get("envois", 0) + 1
                commun.oublier_lectures()
                st.rerun()
            st.error(r["erreur"])

    with droite, st.container(key="panneau_suivi"):
        st.subheader("Suivi")
        suivi = commun.lire(outils.suivre_reclamations, utilisateur, client_id)
        if not suivi["ok"]:
            st.error(suivi["erreur"])
        elif suivi["reclamations"]:
            st.dataframe([{**_ligne(r), "Description": r["description"]} for r in suivi["reclamations"]],
                         hide_index=True)
        else:
            st.write("Aucune réclamation pour le moment.")


def _a_traiter(utilisateur):
    st.title("Réclamations non clôturées")
    st.write("Les fraudes passent en premier, puis les plus anciennes.")
    resultat = commun.lire(outils.reclamations_a_traiter, utilisateur)
    if not resultat["ok"]:
        st.error(resultat["erreur"])
        return
    liste = resultat["reclamations"]
    if not liste:
        st.write("Aucune réclamation à traiter.")
        return
    with st.container(key="panneau_liste"):
        st.dataframe([{**_ligne(r), "Client": r["client"]} for r in liste], hide_index=True)
    with st.container(key="panneau_types"):
        st.subheader("Par type")
        total = Counter(r["categorie"].capitalize() for r in liste)
        st.bar_chart({"Type": list(total), "Nombre": list(total.values())}, x="Type", y="Nombre", horizontal=True)
