Base : `almanach/camembert-base`. Entraînement : 216 exemples, test : 54.

| Méthode | Accuracy | F1 macro |
| --- | ---: | ---: |
| LoRA (CamemBERT) | 0.907 | 0.899 |

**Matrice de confusion, LoRA (CamemBERT)** (lignes : réel, colonnes : prédit)

| | autre | carte | credit | frais | fraude |
|---|---|---|---|---|---|
| autre | 17 | 0 | 1 | 0 | 0 |
| carte | 1 | 7 | 0 | 0 | 1 |
| credit | 0 | 0 | 8 | 1 | 0 |
| frais | 0 | 1 | 0 | 8 | 0 |
| fraude | 0 | 0 | 0 | 0 | 9 |
