"""Apparence : polices Instrument, panneaux givrés, silhouette de l'Atlas."""
from urllib.parse import quote

import streamlit as st

_MONTS = quote("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1280 300' preserveAspectRatio='none'>"
               "<path fill='#ADB1DE' d='M0 196L230 42L371 113L601 -99L806 92L947 17L1280 175V300H0Z'/></svg>")

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Instrument+Serif&display=swap');
.stApp { background: #E9EBF4 url("data:image/svg+xml,__MONTS__") bottom / 100% 300px no-repeat fixed; }
.stApp p, .stApp label, .stApp input, .stApp button { font-family: 'Instrument Sans', sans-serif; }
.stApp h1, .stApp h2, .stApp h3 { font-family: 'Instrument Serif', serif; font-weight: 400; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"], [data-testid="stForm"], [class*="st-key-panneau"] {
  background: rgba(255,255,255,.68); backdrop-filter: blur(24px);
  border: 1px solid #fff; border-radius: 20px; }
[class*="st-key-panneau"] { padding: 1.25rem; }
</style>
"""


def appliquer():
    st.markdown(_CSS.replace("__MONTS__", _MONTS), unsafe_allow_html=True)
