"""Vérifie la conversion vers le format de l'API Gemini, sans réseau."""
import llm


def test_aller_retour_outil(monkeypatch):
    envoyes = []
    parts = [{"functionCall": {"name": "consulter_solde", "args": {}, "id": "a1"}, "thoughtSignature": "sig"}]
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(llm, "_envoyer",
                        lambda r: envoyes.append(r) or {"candidates": [{"content": {"parts": parts}}]})

    message = llm.discuter([{"role": "system", "content": "s"}, {"role": "user", "content": "solde"}])
    assert message["tool_calls"][0]["function"]["name"] == "consulter_solde"

    _, contents = llm._convertir([message, {"role": "tool", "tool_name": "consulter_solde",
                                            "tool_call_id": "a1", "content": '{"ok": true}'}])
    assert contents[0] == {"role": "model", "parts": parts}
    assert contents[1]["parts"][0]["functionResponse"]["id"] == "a1"
