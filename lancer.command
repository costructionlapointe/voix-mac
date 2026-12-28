#!/bin/bash
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { echo "Lance d'abord installer.command."; exit 1; }
export VOIXMAC_MODELE="${VOIXMAC_MODELE:-$(cat .modele)}"
open -g -a Ollama 2>/dev/null
exec .venv/bin/python -m voixmac
