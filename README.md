# DARK COAX v1.0.0

Assistant de chat local pour [Ollama](https://ollama.com), écrit en Python avec Tkinter, sans dépendance externe.

## Fonctions

- Réponses affichées en direct, avec bouton Arrêter
- Historique des conversations enregistré sur le PC
- Bouton Copier sur chaque message
- Choix du modèle Ollama

## Prérequis

- Windows 10 ou 11
- Python 3.12 ou plus
- Ollama installé et lancé

## Installation

```
ollama pull hf.co/bartowski/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF:Q5_K_M
py dark-coax.py
```

Sous Windows, vous pouvez aussi double-cliquer sur `lancer.bat`.

Si le nom affiché par `ollama list` diffère, copiez-le dans le champ « Modèle ».

## Avertissement

Le modèle par défaut est une version « abliterated » : la plupart de ses refus ont été supprimés. Relisez le code produit avant de l'exécuter. Vous êtes responsable de l'usage que vous en faites.

## Licence

La licence MIT couvre uniquement le code de cette application. Le modèle n'est pas inclus et garde sa propre licence.
