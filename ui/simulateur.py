import pandas as pd
import streamlit as st

import outils
import tarifs
from ui import commun


def afficher():
    utilisateur = st.session_state.utilisateur
    st.title("Simulateur de crédit")
    gauche, droite = st.columns(2)

    with gauche:
        # hors formulaire : les limites affichées suivent le type choisi
        type_credit = st.selectbox("Type de crédit", list(tarifs.CREDITS), index=1, format_func=str.capitalize)
        p = tarifs.CREDITS[type_credit]
        with st.form("simulation"):
            somme = st.number_input(f"Montant (MAD), de {p['montant_min']} à {p['montant_max']}",
                                    min_value=0, value=p["montant_min"], step=5000, key=f"montant_{type_credit}")
            duree = st.number_input(f"Durée (mois), de {p['duree_min_mois']} à {p['duree_max_mois']}",
                                    min_value=1, value=p["duree_min_mois"], step=6, key=f"duree_{type_credit}")
            calcul = st.form_submit_button("Calculer", type="primary", width="stretch")
    if not calcul:
        return

    resultat = outils.simuler_credit(utilisateur, type_credit, somme, duree)
    if not resultat["ok"]:
        st.error(resultat["erreur"])
        return

    with droite, st.container(key="panneau_resultat"):
        st.metric("Mensualité", commun.montant(resultat["mensualite"]))
        st.metric("Total remboursé", commun.montant(resultat["total_rembourse"]))
        st.metric("Intérêts", commun.montant(resultat["interets"]))
        st.metric("Frais de dossier", commun.montant(resultat["frais_dossier"]))
        st.caption(f"Taux annuel : {resultat['taux_annuel_pourcent']} %. Frais non inclus dans le total.")

    with st.container(key="panneau_graphe"):
        st.subheader("Ce que vous remboursez chaque année")
        table = pd.DataFrame([{"Année": a["annee"], "Capital": float(a["capital"]),
                               "Intérêts": float(a["interets"])} for a in outils.echeancier_annuel(resultat)])
        st.bar_chart(table, x="Année", y=["Capital", "Intérêts"], color=["#2B39B0", "#9AA5E8"])
