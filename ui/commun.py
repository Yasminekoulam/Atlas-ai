"""Éléments partagés entre les pages."""
from decimal import Decimal

import streamlit as st

import outils


def montant(valeur):
    """'12540.50' -> '12 540,50 MAD'"""
    return f"{Decimal(valeur):,.2f}".replace(",", " ").replace(".", ",") + " MAD"


def lire(outil, utilisateur, *args):
    """Lecture mémorisée : Streamlit relance la page à chaque clic, le journal ne doit pas le suivre."""
    lectures = st.session_state.setdefault("lectures", {})
    cle = (outil.__name__, *args)
    if cle not in lectures:
        resultat = outil(utilisateur, *args)
        if not resultat["ok"]:
            return resultat
        lectures[cle] = resultat
    return lectures[cle]


def oublier_lectures():
    st.session_state.pop("lectures", None)


def choisir_client(utilisateur):
    """(client_id, nom) : soi-même pour un client, sinon le client choisi."""
    if utilisateur["role"] == "client":
        return utilisateur["id"], None
    liste = lire(outils.lister_clients, utilisateur)
    if not liste["ok"] or not liste["clients"]:
        st.info("Aucun client à afficher.")
        st.stop()
    noms = {c["client_id"]: c["nom"] for c in liste["clients"]}
    precedent = st.session_state.get("client_id")
    if "choix_client" not in st.session_state and precedent in noms:
        st.session_state.choix_client = precedent
    choisi = st.selectbox("Client", list(noms), format_func=noms.get, key="choix_client")
    if precedent is not None and choisi != precedent:   # ne pas garder le blocage d'un autre client
        demande = st.session_state.pop("blocage", None)
        if demande:
            outils.annuler_blocage_carte(utilisateur, demande["action_id"])
    st.session_state.client_id = choisi
    return choisi, noms[choisi]


def confirmer_blocage(utilisateur):
    """Étape 2 du blocage, commune à l'assistant et à la page des cartes."""
    demande = st.session_state.get("blocage")
    if not demande:
        return
    with st.form("form_blocage", clear_on_submit=True):
        st.subheader(f"Bloquer la carte {demande['type']} •••• {demande['carte'][-4:]}")
        if demande.get("titulaire"):
            st.write(f"Client : {demande['titulaire']}")
        st.write(f"Motif : {demande['motif']}. Ce blocage est définitif.")
        chiffres = st.text_input("Saisissez les 4 derniers chiffres de la carte", max_chars=4)
        oui, non = st.columns(2)
        confirme = oui.form_submit_button("Confirmer le blocage", type="primary")
        annule = non.form_submit_button("Annuler")
    if confirme or annule:
        if confirme:
            resultat = outils.confirmer_blocage_carte(utilisateur, demande["action_id"], chiffres)
        else:
            resultat = outils.annuler_blocage_carte(utilisateur, demande["action_id"])
        del st.session_state["blocage"]
        oublier_lectures()
        st.session_state.annonce = resultat
        st.rerun()


def afficher_annonce():
    resultat = st.session_state.pop("annonce", None)
    if resultat:
        (st.success if resultat["ok"] else st.error)(resultat.get("message") or resultat["erreur"])
