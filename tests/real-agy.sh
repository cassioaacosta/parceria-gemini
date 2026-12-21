#!/usr/bin/env bash
# Teste de contrato com o agy REAL (manual, fora do CI; entra no checklist de release).
# Uso: bash tests/real-agy.sh [--live]
#   padrão: 0 tokens (agy --help, agy models e agy_call.sh --seco)
#   --live: 1 chamada barata (neon-low) e valida JSON, usage, conversation_id e [GEMINI→CLAUDE]
# Estado isolado num AGY_STATE_DIR temporário; nunca toca no estado real. Saídas: 0 ok, 1 falha, 127 agy ausente.
set -u
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
W="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini/references/agy_call.sh"
LIVE=0; [ "${1:-}" = "--live" ] && LIVE=1
PY=python; command -v python >/dev/null 2>&1 || PY=python3
AGY="${AGY_BIN:-$(command -v agy 2>/dev/null || true)}"; [ -n "$AGY" ] || AGY="${LOCALAPPDATA:-/nada}/agy/bin/agy.exe"
[ -x "$AGY" ] || { echo "agy não encontrado (PATH ou %LOCALAPPDATA%\\agy\\bin); nada testado." >&2; exit 127; }
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export AGY_STATE_DIR="$T/estado" AGY_BIN="$AGY"
N=0; OK=0
t() { N=$((N+1)); if [ "$1" = 0 ]; then OK=$((OK+1)); echo "ok: $2"; else echo "FALHOU: $2"; fi; }
"$AGY" --help > "$T/help.txt" 2>&1; t $? "agy --help sai 0"
for f in --model --mode --output-format --print-timeout --add-dir; do grep -q -- "$f" "$T/help.txt"; t $? "agy --help ainda documenta $f"; done
grep -q -- "plan" "$T/help.txt" && grep -q -- "accept-edits" "$T/help.txt"; t $? "agy --help ainda tem os modos plan e accept-edits"
"$AGY" models > "$T/models.txt" 2>&1; t $? "agy models sai 0"
for m in gemini-4-neon-low gemini-4-neon-high gemini-4-neon-xhigh; do grep -q "$m" "$T/models.txt"; t $? "modelo $m disponível"; done
printf '[CLAUDE→GEMINI] PROJETO: teste-real | PROFUNDIDADE: rápida\nTAREFA: responda só OK.\nFORMATO: [GEMINI→CLAUDE] OK\n' > "$T/p.md"
bash "$W" "$T/p.md" "$T/r.md" --nivel barato --seco > "$T/seco.txt" 2>&1; t $? "agy_call.sh --seco sai 0 com o agy real"
grep -q "modelo=gemini-4-neon-low" "$T/seco.txt" && grep -q "modo=plan" "$T/seco.txt"; t $? "--seco mostra neon-low e plan"
if [ "$LIVE" -eq 1 ]; then
  bash "$W" "$T/p.md" "$T/r.md" --nivel barato > "$T/live.txt" 2>&1; t $? "chamada barata real sai 0"
  grep -q "\[GEMINI→CLAUDE\]" "$T/r.md"; t $? "resposta tem o cabeçalho [GEMINI→CLAUDE]"
  tail -n 1 "$AGY_STATE_DIR/uso.jsonl" | "$PY" -c "import sys,json;d=json.loads(sys.stdin.read());assert d['status']=='SUCCESS', d;assert d.get('conversation_id'), d;assert isinstance(d.get('usage'), dict) and d['usage'], d"; t $? "uso.jsonl: JSON com status SUCCESS, conversation_id e usage"
fi
echo "OK $OK/$N"
[ "$OK" -eq "$N" ]
