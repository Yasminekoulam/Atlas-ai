"""sécurité (masquage, authentification, autorisations, audit)."""
import re

# Une suite de 13 à 24 chiffres (carte = 16, RIB = 24),
# avec ou sans un espace ou un tiret entre les chiffres.
_NUMERO_SENSIBLE = re.compile(r"\b\d(?:[ -]?\d){12,23}\b")


def _seulement_chiffres(texte):
    """'4000 1234-1234' -> '400012341234'  (\\D = tout ce qui n'est pas un chiffre)"""
    return re.sub(r"\D", "", texte)


def masquer_carte(numero):
    """'4000 1234 1234 1234' -> '**** **** **** 1234'"""
    return "**** **** **** " + _seulement_chiffres(numero)[-4:]


def masquer_rib(rib):
    """'190780000123456789012345' -> '********************2345'"""
    chiffres = _seulement_chiffres(rib)
    return "*" * (len(chiffres) - 4) + chiffres[-4:]


def masquer_texte(texte):
    """Masque tous les numéros de carte ou de RIB présents dans un texte libre."""
    return _NUMERO_SENSIBLE.sub(lambda trouve: masquer_rib(trouve.group()), texte)