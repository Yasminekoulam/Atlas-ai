"""
generer_documents.py : fabrique les documents « de données » à partir de tarifs.py.

Pourquoi ? Les chiffres (taux, frais, plafonds, liste des cartes ou des crédits)
existent à UN seul endroit : tarifs.py. Les fichiers Markdown de data/documents/
qui les contiennent sont produits par ce script. Plus personne ne les modifie à
la main : on change tarifs.py, on relance ce script, et tous les documents
concernés sont cohérents.

Documents générés (12) :
    compte_courant.md, compte_epargne.md, compte_jeunes.md,
    credit_<type>.md (un par crédit de tarifs.CREDITS),
    cartes_bancaires.md, grille_tarifaire.md,
    operations_courantes.md, procedure_reclamation.md, protection_fraude.md,
    ouverture_cloture_compte.md

Documents rédigés à la main (non générés, 3) :
    conditions_generales.md (texte juridique). Un test vérifie que les chiffres
    qu'il cite (délais, frais de remplacement) restent ceux de tarifs.py.
    banque_en_ligne.md et glossaire_bancaire.md : aucun chiffre, donc rien à
    synchroniser avec tarifs.py.

Utilisation :
    python generer_documents.py             écrit les fichiers dans data/documents/
    python generer_documents.py --verifier  ne change rien ; code de sortie 1 si
                                            les fichiers ne sont pas à jour

Ensuite, l'index du RAG se met à jour tout seul (seuls les chunks modifiés sont
recalculés, voir rag.py).
"""

import difflib
import sys
from pathlib import Path

import tarifs as T

RACINE = Path(__file__).resolve().parent
DOSSIER_DOCUMENTS = RACINE / "data" / "documents"

ENTETE = (
    "<!-- Document généré par generer_documents.py à partir de tarifs.py. "
    "Ne pas modifier à la main : changer tarifs.py puis relancer le script. -->"
)
MENTION = "Document fictif de la banque Atlas Finance. Tous les montants sont en dirhams (MAD)."

# Phrases de présentation propres à chaque type de crédit (texte rédigé, absent de tarifs.py).
# Un nouveau crédit sans entrée ici reçoit un texte générique.
TEXTES_CREDITS = {
    "immobilier": {"type": "crédit immobilier", "intro": "Il finance l'achat d'un logement."},
    "consommation": {
        "type": "crédit consommation",
        "intro": "Il finance des projets personnels : équipement, voyage, travaux, mariage, etc.",
    },
    "auto": {"type": "crédit auto", "intro": "Il finance l'achat d'un véhicule."},
}

# Libellés des opérations de T.FRAIS (clé -> texte). Une clé inconnue est affichée telle quelle.
LIBELLES_FRAIS = {
    "retrait_dab_atlas": "Retrait dans un distributeur Atlas",
    "retrait_dab_autre_banque": "Retrait dans un distributeur d'une autre banque",
    "virement_interne": "Virement interne (Atlas Finance)",
    "virement_autre_banque": "Virement vers une autre banque",
    "virement_international": "Virement international",
    "incident_de_paiement": "Incident de paiement",
    "releve_papier_mensuel": "Relevé papier mensuel",
}

NOMBRES_EN_LETTRES = {1: "une", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 8: "huit"}


# --------------------------------------------------------------------------
# Mise en forme des valeurs
# --------------------------------------------------------------------------
def nombre(n):
    """100000 -> « 100 000 »."""
    return f"{n:,}".replace(",", " ")


def mad(n):
    return f"{nombre(n)} MAD"


def pct(x):
    """4.5 -> « 4,5 % » ; 10 -> « 10 % »."""
    return f"{x:g}".replace(".", ",") + " %"


def annees(mois):
    """Nombre d'années rond à afficher pour une durée en mois, ou None."""
    return mois // 12 if mois >= 24 and mois % 12 == 0 else None


def duree(mois):
    """60 -> « 60 mois (5 ans) » ; 6 -> « 6 mois »."""
    a = annees(mois)
    return f"{mois} mois ({a} ans)" if a else f"{mois} mois"


def duree_courte(mois):
    """300 -> « 300 mois, soit 25 ans » ; 6 -> « 6 mois »."""
    a = annees(mois)
    return f"{mois} mois, soit {a} ans" if a else f"{mois} mois"


def gratuit_ou_prix(n):
    return "gratuit, 0 MAD" if n == 0 else mad(n)


def prix_tableau(n):
    return "0 MAD (gratuit)" if n == 0 else mad(n)


def liste_fr(elements):
    """['a', 'b', 'c'] -> « a, b et c »."""
    elements = list(elements)
    if len(elements) <= 1:
        return "".join(elements)
    return ", ".join(elements[:-1]) + " et " + elements[-1]


def oui_non(b):
    return "oui" if b else "non"


def libelle_frais(cle):
    return LIBELLES_FRAIS.get(cle, cle.replace("_", " ").capitalize())


# --------------------------------------------------------------------------
# Comptes
# --------------------------------------------------------------------------
def doc_compte_courant():
    c = T.COMPTES["courant"]
    nom = c["nom"]
    cartes = list(T.CARTES)
    operations = [
        ("Virement vers un compte Atlas Finance (virement interne)", T.FRAIS["virement_interne"]),
        ("Virement vers une autre banque", T.FRAIS["virement_autre_banque"]),
        ("Virement international", T.FRAIS["virement_international"]),
        ("Retrait dans un distributeur Atlas", T.FRAIS["retrait_dab_atlas"]),
        ("Retrait dans un distributeur d'une autre banque", T.FRAIS["retrait_dab_autre_banque"]),
        ("Relevé papier mensuel", T.FRAIS["releve_papier_mensuel"]),
        ("Incident de paiement", T.FRAIS["incident_de_paiement"]),
    ]
    lignes_operations = "\n".join(f"- {libelle} : {gratuit_ou_prix(n)}." for libelle, n in operations)
    return f"""# Compte courant {nom}

{MENTION}

## Présentation

{nom} est le compte courant de la banque Atlas Finance. Il sert à la gestion quotidienne : recevoir un salaire, payer par carte, retirer de l'argent, faire des virements et suivre ses dépenses.

## Frais de tenue de compte

Le compte courant {nom} coûte {c['frais_tenue_mensuels']} MAD par mois de frais de tenue de compte.

## Découvert autorisé

Le compte {nom} permet un découvert autorisé. Le découvert autorisé maximum est de {mad(c['decouvert_autorise_max'])}. Le montant accordé à chaque client dépend de son dossier.

## Opérations courantes sur le compte {nom}

{lignes_operations}

Le détail de tous les tarifs figure dans le document « Grille tarifaire ».

## Cartes bancaires associées

Un titulaire d'{nom} peut choisir une carte {liste_fr(cartes).replace(' et ', ' ou ')}. Les cotisations et les plafonds de chaque carte sont indiqués dans la grille tarifaire.

## Questions fréquentes

**Combien coûte le compte {nom} ?** {c['frais_tenue_mensuels']} MAD par mois.

**Quel est le découvert maximum ?** {mad(c['decouvert_autorise_max'])}.

**Combien coûte un virement vers une autre banque depuis {nom} ?** {mad(T.FRAIS['virement_autre_banque'])}.

**Comment ouvrir ou clôturer ce compte ?** Les conditions d'ouverture et de clôture sont décrites dans les conditions générales.
"""


def doc_compte_epargne():
    c = T.COMPTES["epargne"]
    nom = c["nom"]
    r = c["retraits_gratuits_par_mois"]
    return f"""# Compte épargne {nom}

{MENTION}

## Présentation

{nom} est le compte épargne de la banque Atlas Finance. Il permet de mettre de l'argent de côté et de le faire fructifier avec un taux de rémunération fixe.

## Taux de rémunération

Le compte épargne {nom} est rémunéré à {pct(c['taux_remuneration'])} par an.

## Dépôt minimum

Le dépôt minimum pour le compte {nom} est de {mad(c['depot_minimum'])}.

## Plafond du compte

Le plafond du compte épargne {nom} est de {mad(c['plafond'])}. Au-delà de ce montant, les sommes ne peuvent plus être déposées sur le compte.

## Retraits

Le compte {nom} permet {r} retraits gratuits par mois.

## Questions fréquentes

**Quel est le taux du compte épargne {nom} ?** {pct(c['taux_remuneration'])} par an.

**Quel est le dépôt minimum pour ouvrir {nom} ?** {mad(c['depot_minimum'])}.

**Jusqu'à quel montant puis-je épargner sur {nom} ?** Le plafond est de {mad(c['plafond'])}.

**Combien de retraits gratuits par mois ?** {r} retraits gratuits par mois.

**Comment ouvrir ou clôturer ce compte ?** Les conditions d'ouverture et de clôture sont décrites dans les conditions générales.
"""


def doc_compte_jeunes():
    c = T.COMPTES["jeunes"]
    nom = c["nom"]
    age = c["age_maximum"]
    carte = c["carte_incluse"]
    return f"""# Compte {nom} (Jeunes et Étudiants)

{MENTION}

## Présentation

{nom} est le compte de la banque Atlas Finance destiné aux jeunes et aux étudiants. Il offre les services d'un compte courant sans frais de tenue de compte.

## Qui peut ouvrir un compte {nom} ?

Le compte {nom} est réservé aux clients âgés de {age} ans au maximum. L'âge maximum pour ouvrir ce compte est donc de {age} ans.

## Frais de tenue de compte

Les frais de tenue de compte du compte {nom} sont de {c['frais_tenue_mensuels']} MAD par mois : le compte est gratuit.

## Carte incluse

Le compte {nom} inclut une carte bancaire {carte}. Les plafonds de la carte {carte} sont indiqués dans la grille tarifaire.

## Opérations courantes

Les frais des opérations courantes (virements, retraits, relevés) sont ceux de la grille tarifaire d'Atlas Finance.

## Questions fréquentes

**Quel âge faut-il avoir pour le compte {nom} ?** {age} ans au maximum.

**Le compte {nom} est-il payant ?** Non, les frais de tenue de compte sont de {c['frais_tenue_mensuels']} MAD par mois.

**Quelle carte est incluse avec {nom} ?** Une carte {carte}.

**Comment ouvrir ou clôturer ce compte ?** Les conditions d'ouverture et de clôture sont décrites dans les conditions générales.
"""


# --------------------------------------------------------------------------
# Crédits (un document par entrée de T.CREDITS)
# --------------------------------------------------------------------------
def doc_credit(cle):
    c = T.CREDITS[cle]
    nom = c["nom"]
    textes = TEXTES_CREDITS.get(cle, {"type": f"crédit {cle}", "intro": "Il finance un projet."})
    type_credit = textes["type"]
    max_endettement = T.TAUX_ENDETTEMENT_MAX_POURCENT
    a_un_apport = "apport_minimum_pourcent" in c

    section_apport = ""
    question_apport = ""
    if a_un_apport:
        apport = pct(c["apport_minimum_pourcent"])
        section_apport = f"""## Apport personnel

{nom} demande un apport minimum de {apport} du prix du bien.

"""
        question_apport = f"**Quel apport faut-il pour {nom} ?** Au minimum {apport} du prix du bien.\n"

    return f"""# {type_credit.capitalize()} {nom}

{MENTION}

## Présentation

{nom} est le {type_credit} de la banque Atlas Finance. {textes['intro']}

## Taux

Le taux annuel du {type_credit} {nom} est de {pct(c['taux_annuel'])}.

## Montant du crédit

Le montant d'un crédit {nom} est compris entre {mad(c['montant_min'])} (minimum) et {mad(c['montant_max'])} (maximum).

## Durée du crédit

La durée d'un crédit {nom} est comprise entre {duree(c['duree_min_mois'])} et {duree(c['duree_max_mois'])}.

{section_apport}## Frais de dossier

Les frais de dossier du crédit {nom} sont de {mad(c['frais_dossier'])}.

## Règle d'octroi du crédit {nom}

Pour le crédit {nom}, les mensualités ne doivent pas dépasser {max_endettement} % des revenus mensuels du client (taux d'endettement maximum de {max_endettement} %).

## Simuler son crédit

Pour connaître la mensualité exacte, utilisez l'outil de simulation de crédit de l'assistant.

## Questions fréquentes sur le crédit {nom}

**Quel est le taux du crédit {nom} ?** {pct(c['taux_annuel'])} par an.
**Quelle est la durée maximale du crédit {nom} ?** {duree_courte(c['duree_max_mois'])}.
{question_apport}**Quel montant puis-je emprunter avec {nom} ?** De {mad(c['montant_min'])} à {mad(c['montant_max'])}.
**Quels sont les frais de dossier du crédit {nom} ?** {mad(c['frais_dossier'])}.
"""


# --------------------------------------------------------------------------
# Cartes bancaires
# --------------------------------------------------------------------------
def phrase_options(nom, carte):
    international = "permet" if carte["paiement_international"] else "ne permet pas"
    assurance = "inclut une assurance voyage" if carte["assurance_voyage"] else "n'inclut pas d'assurance voyage"
    return f"La carte {nom} {international} le paiement international et {assurance}."


def doc_cartes():
    cartes = T.CARTES
    noms = list(cartes)
    nombre_cartes = NOMBRES_EN_LETTRES.get(len(noms), str(len(noms)))
    jeunes = T.COMPTES["jeunes"]
    liste_cartes = liste_fr(f"la carte {n}" for n in noms)

    sections = ""
    for nom, c in cartes.items():
        sections += f"""## Carte {nom}

La carte {nom} a une cotisation annuelle de {mad(c['cotisation_annuelle'])}. Son plafond de paiement mensuel est de {mad(c['plafond_paiement_mensuel'])} et son plafond de retrait hebdomadaire est de {mad(c['plafond_retrait_hebdomadaire'])}. {phrase_options(nom, c)}

"""

    lignes_tableau = "\n".join(
        f"| {n} | {mad(c['cotisation_annuelle'])} | {mad(c['plafond_paiement_mensuel'])} | "
        f"{mad(c['plafond_retrait_hebdomadaire'])} | {oui_non(c['paiement_international'])} | {oui_non(c['assurance_voyage'])} |"
        for n, c in cartes.items()
    )

    # FAQ : mêmes exemples qu'avant (Gold, Classic, Platinum) s'ils existent, sinon première carte
    def carte(nom):
        return nom if nom in cartes else noms[0]

    faq_internat = [n for n, c in cartes.items() if c["paiement_international"]]
    faq_assurance = [n for n, c in cartes.items() if c["assurance_voyage"]]

    def qui(liste):
        return f"Les cartes {liste_fr(liste)}." if len(liste) > 1 else f"La carte {''.join(liste)}."

    o = T.OPPOSITION_CARTE
    blocage = "est gratuit, 0 MAD," if o["frais_blocage"] == 0 else f"coûte {mad(o['frais_blocage'])},"
    rien = "Rien : le blocage est gratuit." if o["frais_blocage"] == 0 else f"{mad(o['frais_blocage'])}."

    return f"""# Cartes bancaires Atlas Finance

{MENTION}

## Présentation des cartes bancaires Atlas Finance

Atlas Finance propose {nombre_cartes} cartes bancaires : {liste_cartes}. Elles se différencient par leur cotisation annuelle, leurs plafonds, le paiement international et l'assurance voyage. La carte {jeunes['carte_incluse']} est incluse avec le compte {jeunes['nom']}.

{sections}## Comparaison des cartes {liste_fr(noms)}

| Carte | Cotisation annuelle | Paiement mensuel | Retrait hebdomadaire | Paiement international | Assurance voyage |
|---|---|---|---|---|---|
{lignes_tableau}

## Blocage et remplacement d'une carte bancaire

Le blocage (opposition) d'une carte {blocage} et disponible {o['disponible']}. Le remplacement d'une carte coûte {mad(o['frais_remplacement'])} et prend {o['delai_remplacement_jours_ouvrables']} jours ouvrables. Le blocage est une action irréversible : l'assistant demande une double confirmation avant de l'effectuer.

## Questions fréquentes sur les cartes bancaires

**Quelle est la cotisation annuelle de la carte {carte('Gold')} ?** {mad(cartes[carte('Gold')]['cotisation_annuelle'])}.

**Quelle carte permet le paiement international ?** {qui(faq_internat)}

**Quelle carte inclut une assurance voyage ?** {qui(faq_assurance)}

**Quel est le plafond de retrait hebdomadaire de la carte {carte('Classic')} ?** {mad(cartes[carte('Classic')]['plafond_retrait_hebdomadaire'])}.

**Quel est le plafond de paiement mensuel de la carte {carte('Platinum')} ?** {mad(cartes[carte('Platinum')]['plafond_paiement_mensuel'])}.

**Combien coûte le blocage d'une carte ?** {rien}
"""


# --------------------------------------------------------------------------
# Grille tarifaire
# --------------------------------------------------------------------------
def duree_tableau(c):
    """60 / 300 -> « 60 à 300 mois (5 à 25 ans) » ; 6 / 84 -> « 6 à 84 mois (jusqu'à 7 ans) »."""
    mini, maxi = c["duree_min_mois"], c["duree_max_mois"]
    base = f"{mini} à {maxi} mois"
    if annees(mini) and annees(maxi):
        return f"{base} ({annees(mini)} à {annees(maxi)} ans)"
    if annees(maxi):
        return f"{base} (jusqu'à {annees(maxi)} ans)"
    return base


def doc_grille():
    cpt = T.COMPTES
    courant, epargne, jeunes = cpt["courant"], cpt["epargne"], cpt["jeunes"]
    lignes_credits = "\n".join(
        f"| {c['nom']} ({cle}) | {pct(c['taux_annuel'])} | {nombre(c['montant_min'])} à {mad(c['montant_max'])} | "
        f"{duree_tableau(c)} | {mad(c['frais_dossier'])} |"
        for cle, c in T.CREDITS.items()
    )
    apports = " ".join(
        f"{c['nom']} demande un apport minimum de {pct(c['apport_minimum_pourcent'])}."
        for c in T.CREDITS.values()
        if "apport_minimum_pourcent" in c
    )
    apports = (apports + " ") if apports else ""
    lignes_cartes = "\n".join(
        f"| {n} | {mad(c['cotisation_annuelle'])} | {mad(c['plafond_paiement_mensuel'])} | "
        f"{mad(c['plafond_retrait_hebdomadaire'])} | {oui_non(c['paiement_international'])} | {oui_non(c['assurance_voyage'])} |"
        for n, c in T.CARTES.items()
    )

    # Ordre d'affichage voulu pour les frais ; les clés absentes de cette liste sont ajoutées à la fin
    ordre = [
        "retrait_dab_atlas", "retrait_dab_autre_banque", "retrait_etranger",
        "virement_interne", "virement_autre_banque", "virement_international",
        "incident_de_paiement", "releve_papier_mensuel",
    ]
    autres = [k for k in T.FRAIS if k not in ordre and not k.startswith("retrait_etranger")]
    lignes_frais = []
    for cle in ordre + autres:
        if cle == "retrait_etranger":
            lignes_frais.append(
                f"| Retrait à l'étranger | {pct(T.FRAIS['retrait_etranger_pourcent'])} du montant retiré, "
                f"minimum {mad(T.FRAIS['retrait_etranger_minimum'])} |"
            )
        elif cle in T.FRAIS:
            lignes_frais.append(f"| {libelle_frais(cle)} | {prix_tableau(T.FRAIS[cle])} |")
    frais = "\n".join(lignes_frais)

    o = T.OPPOSITION_CARTE
    r = T.RECLAMATIONS
    blocage = "gratuit, 0 MAD" if o["frais_blocage"] == 0 else mad(o["frais_blocage"])

    return f"""# Grille tarifaire Atlas Finance

{MENTION} Les taux sont des pourcentages annuels.

## Comptes

| Compte | Frais de tenue mensuels | Autres caractéristiques |
|---|---|---|
| {courant['nom']} (compte courant) | {mad(courant['frais_tenue_mensuels'])} | Découvert autorisé maximum : {mad(courant['decouvert_autorise_max'])} |
| {epargne['nom']} (compte épargne) | — | Rémunération {pct(epargne['taux_remuneration'])} par an, dépôt minimum {mad(epargne['depot_minimum'])}, plafond {mad(epargne['plafond'])}, {epargne['retraits_gratuits_par_mois']} retraits gratuits par mois |
| {jeunes['nom']} ({jeunes['age_maximum']} ans maximum) | {mad(jeunes['frais_tenue_mensuels'])} | Carte {jeunes['carte_incluse']} incluse |

## Crédits

| Crédit | Taux annuel | Montant | Durée | Frais de dossier |
|---|---|---|---|---|
{lignes_credits}

{apports}Pour tous les crédits, les mensualités ne doivent pas dépasser {T.TAUX_ENDETTEMENT_MAX_POURCENT} % des revenus mensuels.

## Cartes bancaires

| Carte | Cotisation annuelle | Plafond de paiement mensuel | Plafond de retrait hebdomadaire | Paiement international | Assurance voyage |
|---|---|---|---|---|---|
{lignes_cartes}

## Frais des opérations courantes

| Opération | Frais |
|---|---|
{frais}

## Blocage et remplacement d'une carte

- Blocage (opposition) d'une carte : {blocage}.
- Service disponible {o['disponible']}.
- Remplacement d'une carte : {mad(o['frais_remplacement'])}.
- Délai de remplacement : {o['delai_remplacement_jours_ouvrables']} jours ouvrables.

## Délais de traitement des réclamations

- Accusé de réception : {r['delai_accuse_reception_jours']} jours.
- Réponse : {r['delai_reponse_jours']} jours.
- Cas de fraude : réponse sous {r['delai_reponse_fraude_jours']} jours, traités en priorité.
"""


# --------------------------------------------------------------------------
# Opérations courantes (virements, retraits, relevés)
# --------------------------------------------------------------------------
def doc_operations_courantes():
    f = T.FRAIS
    lignes_plafonds = "\n".join(
        f"- Carte {n} : {mad(c['plafond_retrait_hebdomadaire'])} par semaine."
        for n, c in T.CARTES.items()
    )
    return f"""# Virements, retraits et opérations courantes

{MENTION}

## Virements : frais selon la destination

Les frais d'un virement dépendent de sa destination. Un virement interne, vers un autre compte Atlas Finance, est {gratuit_ou_prix(f['virement_interne'])}. Un virement vers une autre banque coûte {mad(f['virement_autre_banque'])}. Un virement international coûte {mad(f['virement_international'])}.

## Combien coûte un virement vers une autre banque ?

Un virement vers une autre banque coûte {mad(f['virement_autre_banque'])}. Les virements entre comptes Atlas Finance restent gratuits. Les frais sont débités du compte qui émet le virement.

## Retraits : frais selon le distributeur

Un retrait dans un distributeur Atlas Finance est {gratuit_ou_prix(f['retrait_dab_atlas'])}. Un retrait dans un distributeur d'une autre banque coûte {mad(f['retrait_dab_autre_banque'])}. Un retrait à l'étranger coûte {pct(f['retrait_etranger_pourcent'])} du montant retiré, avec un minimum de {mad(f['retrait_etranger_minimum'])}.

## Plafonds de retrait

Le montant qu'un client peut retirer chaque semaine dépend de sa carte bancaire :

{lignes_plafonds}

Les retraits à l'étranger demandent une carte qui permet le paiement international, voir le document « Cartes bancaires Atlas Finance ».

## Relevés de compte

Le relevé papier mensuel coûte {mad(f['releve_papier_mensuel'])}. Le client doit consulter régulièrement ses relevés et signaler sans délai toute opération qu'il ne reconnaît pas.

## Incident de paiement

Un incident de paiement (par exemple un paiement refusé faute de provision) coûte {mad(f['incident_de_paiement'])}.  

## Questions fréquentes sur les opérations courantes

**Combien coûte un virement vers une autre banque ?** {mad(f['virement_autre_banque'])}.

**Un virement entre deux comptes Atlas Finance est-il payant ?** Non, il est {gratuit_ou_prix(f['virement_interne'])}.

**Combien coûte un virement international ?** {mad(f['virement_international'])}.

**Combien coûte un retrait dans un distributeur d'une autre banque ?** {mad(f['retrait_dab_autre_banque'])}.

**Combien coûte un retrait à l'étranger ?** {pct(f['retrait_etranger_pourcent'])} du montant retiré, minimum {mad(f['retrait_etranger_minimum'])}.

**Combien coûte un relevé papier ?** {mad(f['releve_papier_mensuel'])} par mois.
"""


# --------------------------------------------------------------------------
# Procédure de réclamation
# --------------------------------------------------------------------------
LIBELLES_CATEGORIES = {
    "fraude": "fraude (opération non reconnue, usage frauduleux d'une carte)",
    "frais": "frais (frais prélevés que le client conteste)",
    "carte": "carte bancaire (carte bloquée, avalée ou non reçue)",
    "credit": "crédit (offre, mensualités, remboursement)",
    "autre": "autre sujet",
}


def doc_reclamation():
    r = T.RECLAMATIONS
    categories = "\n".join(
        f"- {LIBELLES_CATEGORIES.get(c, c)}." for c in r["categories"]
    )
    return f"""# Procédure de réclamation

{MENTION}

## Quand déposer une réclamation ?

Un client peut déposer une réclamation s'il n'est pas satisfait d'un produit ou d'un service de la banque Atlas Finance, ou s'il constate une erreur ou une opération qu'il ne reconnaît pas. Une réclamation est gratuite.

## Les catégories de réclamation

Chaque réclamation est classée dans l'une des catégories suivantes :

{categories}

## Comment déposer une réclamation ?

Le client décrit son problème à l'assistant Atlas AI ou à son conseiller, en précisant la catégorie, la date des faits, l'opération concernée et ce qu'il demande. Plus la description est précise, plus le traitement est rapide. La banque enregistre la réclamation et la transmet au service concerné.

## Délais de traitement d'une réclamation

La banque envoie un accusé de réception sous {r['delai_accuse_reception_jours']} jours. Elle répond sous {r['delai_reponse_jours']} jours. Les cas de fraude sont traités en priorité, avec une réponse sous {r['delai_reponse_fraude_jours']} jours.

## Réclamation pour fraude

Pour une fraude, la rapidité compte : le client commence par bloquer sa carte (le blocage est gratuit, voir le document « Protection contre la fraude »), puis dépose sa réclamation dans la catégorie fraude. La banque y répond sous {r['delai_reponse_fraude_jours']} jours.

## Si la réponse ne convient pas

Si la réponse ne satisfait pas le client, il peut demander un nouvel examen de son dossier auprès de son conseiller en indiquant les éléments qui n'ont pas été pris en compte.

## Questions fréquentes sur les réclamations

**En combien de jours la banque répond-elle à une réclamation ?** Sous {r['delai_reponse_jours']} jours.

**En combien de jours la banque répond-elle à une réclamation pour fraude ?** Sous {r['delai_reponse_fraude_jours']} jours.

**Sous quel délai reçoit-on un accusé de réception ?** Sous {r['delai_accuse_reception_jours']} jours.

**Une réclamation est-elle payante ?** Non, elle est gratuite.
"""


# --------------------------------------------------------------------------
# Protection contre la fraude
# --------------------------------------------------------------------------
def doc_fraude():
    o = T.OPPOSITION_CARTE
    r = T.RECLAMATIONS
    blocage = "gratuit" if o["frais_blocage"] == 0 else f"facturé {mad(o['frais_blocage'])}"
    return f"""# Protection contre la fraude

{MENTION}

## Les règles de prudence

Le client garde son code confidentiel secret et ne le communique à personne, y compris à un employé de la banque. La banque Atlas Finance ne demande jamais à un client son code confidentiel, par message ou par téléphone. Un message qui demande ce code est une tentative de fraude.

## Comment reconnaître une fraude ?

Plusieurs signes doivent alerter : une opération sur un relevé que le client ne reconnaît pas, un message ou un appel qui demande un code confidentiel, une carte utilisée alors qu'elle est entre les mains de son propriétaire, ou une carte perdue ou volée.

## Que faire en cas de fraude ou de vol de carte ?

1. Bloquer immédiatement la carte. Le blocage (opposition) est {blocage}, disponible {o['disponible']}.
2. Déposer une réclamation dans la catégorie fraude. La banque répond sous {r['delai_reponse_fraude_jours']} jours : les cas de fraude sont traités en priorité.
3. Demander le remplacement de la carte : il coûte {mad(o['frais_remplacement'])} et prend {o['delai_remplacement_jours_ouvrables']} jours ouvrables.

## Le blocage d'une carte est irréversible

Une carte bloquée ne peut plus être débloquée : seul un remplacement permet de payer de nouveau. C'est pourquoi l'assistant demande une double confirmation avant d'effectuer le blocage.

## Les mesures de protection de la banque

Atlas Finance masque les numéros de carte et les RIB dans les réponses de l'assistant et dans les journaux. Chaque client ne peut consulter que ses propres comptes et ses propres opérations. Les actions sensibles, comme le blocage d'une carte, demandent une confirmation explicite du client.

## Questions fréquentes sur la fraude

**Que faire si ma carte est volée ?** La bloquer immédiatement : c'est {blocage} et possible {o['disponible']}.

**La banque peut-elle me demander mon code confidentiel ?** Non, jamais, ni par message ni par téléphone.

**En combien de jours une fraude est-elle traitée ?** La banque répond sous {r['delai_reponse_fraude_jours']} jours.

**Combien coûte le remplacement d'une carte bloquée ?** {mad(o['frais_remplacement'])}, en {o['delai_remplacement_jours_ouvrables']} jours ouvrables.
"""


# --------------------------------------------------------------------------
# Ouverture et clôture d'un compte
# --------------------------------------------------------------------------
def doc_ouverture_cloture():
    cpt = T.COMPTES
    courant, epargne, jeunes = cpt["courant"], cpt["epargne"], cpt["jeunes"]
    return f"""# Ouvrir ou clôturer un compte

{MENTION}

## Ouvrir un compte : les documents à fournir

Pour ouvrir un compte chez Atlas Finance, le client présente une pièce d'identité valide et un justificatif de domicile. La banque peut refuser l'ouverture si le dossier est incomplet.

## Conditions propres à chaque compte

- Compte courant {courant['nom']} : aucune condition d'âge ni de dépôt particulière.
- Compte épargne {epargne['nom']} : dépôt minimum de {mad(epargne['depot_minimum'])} à l'ouverture.
- Compte {jeunes['nom']} : réservé aux clients de {jeunes['age_maximum']} ans au maximum.

## Comment clôturer son compte ?

Le client peut clôturer son compte à tout moment en en faisant la demande auprès de son conseiller. Avant la clôture, le solde doit être positif et les opérations en cours doivent être dénouées (paiements différés, virements programmés). Si le client possède une carte bancaire, elle est désactivée avec le compte.

## Clôture à l'initiative de la banque

La banque peut aussi clôturer un compte en cas de non-respect des conditions générales.

## Questions fréquentes

**Comment clôturer mon compte ?** En en faisant la demande auprès de son conseiller, à condition que le solde soit positif et que les opérations en cours soient dénouées.

**Quels documents faut-il pour ouvrir un compte ?** Une pièce d'identité valide et un justificatif de domicile.

**Peut-on clôturer son compte à tout moment ?** Oui, à tout moment, sous les conditions ci-dessus.

**La clôture est-elle payante ?** Aucun frais de clôture n'est prévu dans la grille tarifaire.
"""


# --------------------------------------------------------------------------
# Ensemble des documents générés
# --------------------------------------------------------------------------
def generer():
    """Renvoie {nom_de_fichier: contenu} pour tous les documents générés."""
    documents = {
        "compte_courant.md": doc_compte_courant(),
        "compte_epargne.md": doc_compte_epargne(),
        "compte_jeunes.md": doc_compte_jeunes(),
        "cartes_bancaires.md": doc_cartes(),
        "grille_tarifaire.md": doc_grille(),
        "operations_courantes.md": doc_operations_courantes(),
        "procedure_reclamation.md": doc_reclamation(),
        "protection_fraude.md": doc_fraude(),
        "ouverture_cloture_compte.md": doc_ouverture_cloture(),
    }
    for cle in T.CREDITS:
        documents[f"credit_{cle}.md"] = doc_credit(cle)
    return {nom: f"{ENTETE}\n{contenu}" for nom, contenu in documents.items()}


def _lire(chemin):
    """Contenu d'un fichier avec des fins de ligne normalisées (Windows écrit parfois \\r\\n)."""
    return chemin.read_text(encoding="utf-8").replace("\r\n", "\n")


def ecrire(dossier=DOSSIER_DOCUMENTS):
    dossier.mkdir(parents=True, exist_ok=True)
    modifies = []
    for nom, contenu in generer().items():
        chemin = dossier / nom
        if not chemin.exists() or _lire(chemin) != contenu:
            chemin.write_text(contenu, encoding="utf-8", newline="\n")
            modifies.append(nom)
    return modifies


def verifier(dossier=DOSSIER_DOCUMENTS):
    """Renvoie la liste des écarts (texte) entre les fichiers et ce que produirait le générateur."""
    ecarts = []
    for nom, attendu in generer().items():
        chemin = dossier / nom
        if not chemin.exists():
            ecarts.append(f"{nom} : fichier manquant")
            continue
        actuel = _lire(chemin)
        if actuel != attendu:
            diff = difflib.unified_diff(
                actuel.splitlines(), attendu.splitlines(),
                fromfile=f"{nom} (fichier)", tofile=f"{nom} (généré)", lineterm="", n=0,
            )
            ecarts.append("\n".join(diff))
    return ecarts


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if "--verifier" in sys.argv:
        ecarts = verifier()
        if ecarts:
            print("Documents pas à jour avec tarifs.py :\n")
            print("\n\n".join(ecarts))
            print("\nRelancer : python generer_documents.py")
            sys.exit(1)
        print("Tous les documents générés sont à jour avec tarifs.py.")
        sys.exit(0)

    modifies = ecrire()
    if modifies:
        print("Documents écrits ou mis à jour :")
        for nom in modifies:
            print(f"  - data/documents/{nom}")
    else:
        print("Rien à faire : les documents sont déjà à jour avec tarifs.py.")
