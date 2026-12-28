"""LoRA sur CamemBERT, comparé au prompt seul (Gemma) sur le même jeu de test.

    python lora/train.py data/dataset_lora.csv            # LoRA + prompt seul
    python lora/train.py data/dataset_lora.csv --sans-api # LoRA seulement
"""
import os
import sys
import time
from pathlib import Path

import pandas as pd
import torch
from peft import LoraConfig, TaskType, get_peft_model
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from transformers import AutoModelForSequenceClassification, AutoTokenizer, set_seed

BASE = os.getenv("MODELE_BASE", "almanach/camembert-base")
EPOQUES, LOT = 15, 16
DOSSIER = Path(__file__).resolve().parent

set_seed(42)
df = pd.read_csv(sys.argv[1], encoding="utf-8-sig")
CLASSES = sorted(df["etiquette"].unique())
train, test = train_test_split(df, test_size=0.2, random_state=42, stratify=df["etiquette"])

tok = AutoTokenizer.from_pretrained(BASE)
modele = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=len(CLASSES))
modele = get_peft_model(modele, LoraConfig(
    task_type=TaskType.SEQ_CLS, r=8, lora_alpha=16, lora_dropout=0.1,
    target_modules=["query", "value"]))
modele.print_trainable_parameters()


def encoder(textes):
    return tok(list(textes), padding=True, truncation=True, max_length=64, return_tensors="pt")


optimiseur = torch.optim.AdamW((p for p in modele.parameters() if p.requires_grad), lr=5e-4)
modele.train()
for epoque in range(EPOQUES):
    melange = train.sample(frac=1, random_state=epoque)
    total = 0.0
    for i in range(0, len(melange), LOT):
        lot = melange.iloc[i:i + LOT]
        cibles = torch.tensor([CLASSES.index(e) for e in lot["etiquette"]])
        perte = modele(**encoder(lot["texte"]), labels=cibles).loss
        perte.backward()
        optimiseur.step()
        optimiseur.zero_grad()
        total += perte.item() * len(lot)
    print(f"époque {epoque + 1}/{EPOQUES} : perte {total / len(melange):.3f}")

modele.eval()
with torch.no_grad():
    indices = modele(**encoder(test["texte"])).logits.argmax(dim=1).tolist()
predictions = {"LoRA (CamemBERT)": [CLASSES[i] for i in indices]}
modele.save_pretrained(DOSSIER / "adaptateur")
tok.save_pretrained(DOSSIER / "adaptateur")

if "--sans-api" not in sys.argv:
    racine = DOSSIER.parent
    sys.path[:0] = [str(racine / "llm"), str(racine)]
    import llm

    consigne = ("Classe la demande d'un client de banque dans une seule de ces catégories : "
                f"{', '.join(CLASSES)}. Réponds uniquement par le nom de la catégorie.")
    reponses = []
    for n, texte in enumerate(test["texte"], 1):
        message = llm.discuter([{"role": "system", "content": consigne},
                                {"role": "user", "content": texte}])
        brut = message["content"].strip().lower().replace("é", "e").strip(" .`*'\"")
        reponses.append(brut if brut in CLASSES else "invalide")
        print(f"prompt seul : {n}/{len(test)}", end="\r")
        time.sleep(5)   # limite de débit de l'API
    predictions[f"Prompt seul ({llm.MODELE})"] = reponses

lignes = [f"Base : `{BASE}`. Entraînement : {len(train)} exemples, test : {len(test)}.", "",
          "| Méthode | Accuracy | F1 macro |", "| --- | ---: | ---: |"]
for nom, pred in predictions.items():
    f1 = f1_score(test["etiquette"], pred, labels=CLASSES, average="macro", zero_division=0)
    lignes.append(f"| {nom} | {accuracy_score(test['etiquette'], pred):.3f} | {f1:.3f} |")
for nom, pred in predictions.items():
    etiquettes = CLASSES + (["invalide"] if "invalide" in pred else [])
    matrice = confusion_matrix(test["etiquette"], pred, labels=etiquettes)
    lignes += ["", f"**Matrice de confusion, {nom}** (lignes : réel, colonnes : prédit)", "",
               "| | " + " | ".join(etiquettes) + " |", "|---" * (len(etiquettes) + 1) + "|"]
    lignes += [f"| {c} | " + " | ".join(map(str, matrice[i])) + " |" for i, c in enumerate(CLASSES)]
(DOSSIER / "resultats.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
print("\n" + "\n".join(lignes))
