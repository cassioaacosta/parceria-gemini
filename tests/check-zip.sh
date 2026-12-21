#!/usr/bin/env bash
# Confere claude-ai/parceria-gemini-chat.zip: estrutura e conteúdo iguais ao que build-zip.sh geraria agora.
# Não compara bytes do zip (data/hora dos membros muda a cada build): compara nomes e conteúdo, com CRLF normalizado para LF.
# Uso: bash tests/check-zip.sh [ZIP_COMMITADO]
set -eu
export PYTHONUTF8=1
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
ZIP="${1:-$AQUI/claude-ai/parceria-gemini-chat.zip}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
bash "$AQUI/tests/build-zip.sh" "$T/novo.zip" >/dev/null
python - "$ZIP" "$T/novo.zip" <<'PY'
import sys, zipfile
a, b = zipfile.ZipFile(sys.argv[1]), zipfile.ZipFile(sys.argv[2])
esperado = ["parceria-gemini/SKILL.md", "parceria-gemini/references/gem-parceiro-do-claude.md"]
assert sorted(a.namelist()) == sorted(esperado), a.namelist()
assert a.testzip() is None, "zip corrompido"
n = lambda x: x.replace(b"\r\n", b"\n")
for k in esperado:
    assert n(a.read(k)) == n(b.read(k)), f"{k} está desatualizado: rode bash tests/build-zip.sh e commite o zip"
print("zip ok")
PY
