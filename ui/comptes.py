import streamlit as st

import outils
from ui import commun


def afficher():
    utilisateur = st.session_state.utilisateur
    st.title("Comptes et cartes")
    commun.afficher_annonce()

    client_id, nom = commun.choisir_client(utilisateur)
    soldes = commun.lire(outils.consulter_solde, utilisateur, client_id)
    cartes = commun.lire(outils.lister_cartes, utilisateur, client_id)
    if not (soldes["ok"] and cartes["ok"]):
        st.error("Impossible d'afficher les comptes.")
        return

    noms = {"courant": "Compte courant", "epargne": "Compte épargne"}
    for colonne, compte in zip(st.columns(2), soldes["comptes"]):
        with colonne, st.container(key=f"panneau_compte_{compte['compte_id']}"):
            st.subheader(noms[compte["type"]])
            st.header(commun.montant(compte["solde"]))
            st.caption(f"RIB •••• {compte['rib'][-4:]}")

    colonnes = st.columns(2)
    for i, carte in enumerate(cartes["cartes"]):
        with colonnes[i % 2], st.container(key=f"panneau_carte_{carte['carte_id']}"):
            st.subheader(f"{carte['type']} •••• {carte['numero'][-4:]}")
            if carte["statut"] == "bloquee":
                st.badge("Bloquée", color="red")
                continue
            st.badge("Active", color="blue")
            motif = st.radio("Motif du blocage", ["fraude"] if utilisateur["role"] == "conformite" else ["perte", "vol", "fraude"],
                             format_func=str.capitalize, horizontal=True, key=f"motif_{carte['carte_id']}")
            if st.button("Bloquer la carte", key=f"bloquer_{carte['carte_id']}"):
                demande = outils.demander_blocage_carte(utilisateur, carte["carte_id"], motif)
                if demande["ok"]:
                    st.session_state.blocage = {**demande, "titulaire": nom}
                else:
                    st.session_state.annonce = demande
                st.rerun()

    commun.confirmer_blocage(utilisateur)
