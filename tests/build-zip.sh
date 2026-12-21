#!/usr/bin/env bash
# Gera claude-ai/parceria-gemini-chat.zip (SKILL.md + gem-parceiro-do-claude.md). Uso: bash tests/build-zip.sh [SAIDA.zip]
set -eu
export PYTHONUTF8=1
PY="${AGY_PYTHON:-$(command -v python 2>/dev/null || command -v python3 2>/dev/null || true)}"
[ -n "$PY" ] || { echo "erro: python/python3 não encontrado (defina AGY_PYTHON)." >&2; exit 127; }
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
SAIDA="${1:-$AQUI/claude-ai/parceria-gemini-chat.zip}"
"$PY" - "$AQUI/claude-ai/SKILL.md" "$AQUI/gemini-web/parceiro-do-claude.md" "$SAIDA" <<'PY'
import sys, zipfile
skill, gem, saida = sys.argv[1:4]
with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(skill, "parceria-gemini/SKILL.md")
    z.write(gem, "parceria-gemini/references/gem-parceiro-do-claude.md")
print("zip gerado:", saida)
PY
