import streamlit as st

from securite import masquer_texte
from ui import commun


def _titre(document):
    return document.removesuffix(".md").replace("_", " ").capitalize()


def afficher():
    utilisateur = st.session_state.utilisateur
    messages = st.session_state.setdefault("messages", [])
    st.title("Assistant")
    if st.button("Nouvelle conversation"):
        messages.clear()
        st.session_state.pop("blocage", None)

    with st.container(key="panneau_chat"):
        if not messages:
            st.write("Posez une question sur vos comptes, vos cartes ou un crédit.")
        for message in messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])
                if message.get("sources"):
                    st.caption("Documents consultés : " + ", ".join(map(_titre, message["sources"])))
    commun.afficher_annonce()
    commun.confirmer_blocage(utilisateur)

    if question := st.chat_input("Posez votre question"):
        question = masquer_texte(question)
        try:
            import assistant  # chargé ici : le RAG est lourd
            with st.spinner("Recherche en cours"):
                reponse = assistant.repondre(utilisateur, question, messages)
        except Exception as erreur:
            print(f"Assistant : {type(erreur).__name__}: {erreur}")
            st.error("L'assistant n'a pas pu démarrer. Le détail est dans le terminal.")
            return
        messages += [{"role": "user", "content": question},
                     {"role": "assistant", "content": reponse["reponse"], "sources": reponse["sources"]}]
        if reponse["confirmation"]:
            st.session_state.blocage = reponse["confirmation"]
        st.rerun()
