"""Client minimal pour Gemma via l'API Gemini de Google (aucune dépendance en plus).

Réglages (fichier .env ou variables d'environnement) : GEMINI_API_KEY, ATLAS_MODELE.
"""
import json
import os
import time
import urllib.error
import urllib.request

from dotenv import load_dotenv

load_dotenv()

URL = "https://generativelanguage.googleapis.com/v1beta/models"
MODELE = os.getenv("ATLAS_MODELE", "gemma-4-26b-a4b-it")


class ErreurLLM(Exception):
    """L'API est injoignable, mal configurée ou a renvoyé une erreur."""


def _convertir(messages):
    """Messages internes -> (instruction système, contents au format Gemini)."""
    systeme, contents, reponses_outils = "", [], None
    for m in messages:
        if m["role"] == "tool":
            reponse = {"name": m["tool_name"], "response": json.loads(m["content"])}
            if m.get("tool_call_id"):
                reponse["id"] = m["tool_call_id"]
            # les résultats d'un même tour sont regroupés dans un seul message
            if reponses_outils is None:
                reponses_outils = []
                contents.append({"role": "user", "parts": reponses_outils})
            reponses_outils.append({"functionResponse": reponse})
            continue
        reponses_outils = None
        if m["role"] == "system":
            systeme = m["content"]
        elif m["role"] == "assistant":
            # _parts : réponse brute du modèle, à renvoyer telle quelle (signatures, ids)
            contents.append({"role": "model", "parts": m.get("_parts") or [{"text": m["content"]}]})
        else:
            contents.append({"role": "user", "parts": [{"text": m["content"]}]})
    return systeme, contents


def _declaration(outil):
    fonction = dict(outil["function"])
    if not fonction["parameters"]["properties"]:
        del fonction["parameters"]   # pas de schéma vide pour une fonction sans paramètre
    return fonction


def _envoyer(requete):
    """Envoie la requête, avec deux nouvelles tentatives si le service est saturé."""
    for essai in range(3):
        try:
            with urllib.request.urlopen(requete, timeout=60) as reponse:
                return json.load(reponse)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and essai < 2:
                time.sleep(2 ** (essai + 1))
                continue
            raise ErreurLLM(f"API Gemini : {e.code} {e.read().decode(errors='replace')}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise ErreurLLM(f"API Gemini injoignable : {e}") from e


def discuter(messages, outils=None):
    """Envoie la conversation au modèle et renvoie son message (dict)."""
    cle = os.getenv("GEMINI_API_KEY")
    if not cle:
        raise ErreurLLM("GEMINI_API_KEY manquante (fichier .env).")
    systeme, contents = _convertir(messages)
    corps = {
        "systemInstruction": {"parts": [{"text": systeme}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.1, "thinkingConfig": {"thinkingLevel": "minimal"}},
    }
    if outils:
        corps["tools"] = [{"functionDeclarations": [_declaration(o) for o in outils]}]
    donnees = _envoyer(urllib.request.Request(
        f"{URL}/{MODELE}:generateContent",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": cle},
    ))
    try:
        parts = donnees["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError) as e:
        raise ErreurLLM(f"Réponse vide ou bloquée : {donnees}") from e

    return {
        "role": "assistant",
        "content": "".join(p.get("text", "") for p in parts if not p.get("thought")),
        "tool_calls": [
            {"id": p["functionCall"].get("id"),
             "function": {"name": p["functionCall"]["name"],
                          "arguments": p["functionCall"].get("args", {})}}
            for p in parts if "functionCall" in p
        ],
        "_parts": parts,
    }
