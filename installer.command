#!/bin/bash
# Installe Voix-Mac. À lancer une seule fois.
set -e
cd "$(dirname "$0")"
[ "$(uname)" = "Darwin" ] || { echo "Ça marche seulement sur un Mac."; exit 1; }
if ! command -v ollama >/dev/null; then
  echo "Il manque Ollama (gratuit). Installe-le, ouvre-le une fois, puis relance ce fichier."
  open "https://ollama.com/download"
  exit 1
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "Il faut Python 3.10 ou plus récent (gratuit). Installe-le, puis relance ce fichier."
  open "https://www.python.org/downloads/macos/"
  exit 1
fi
# Modèle selon la mémoire du Mac.
if [ "$(sysctl -n hw.memsize)" -ge 16000000000 ]; then M="qwen2.5:7b"; else M="qwen3:4b"; fi
echo "$M" > .modele
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
echo "Je télécharge l'IA $M (quelques Go)…"
ollama pull "$M"
echo; echo "Installé. Lance maintenant lancer.command."
