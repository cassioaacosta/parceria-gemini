#!/usr/bin/env bash
# Teste de contrato com o agy REAL (manual, fora do CI; entra no checklist de release).
# Uso: bash tests/real-agy.sh [--live]
#   padrão: 0 tokens (agy --help, agy models e agy_call.sh --seco)
#   --live: 1 chamada barata (neon-low) com --add-dir; valida JSON, usage.total_tokens, conversation_id, leitura via --add-dir e [GEMINI→CLAUDE]
# Estado isolado num AGY_STATE_DIR temporário; nunca toca no estado real. Saídas: 0 ok, 1 falha, 127 agy/python ausente.
set -u
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
W="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini/references/agy_call.sh"
LIVE=0; [ "${1:-}" = "--live" ] && LIVE=1
PY="${AGY_PYTHON:-$(command -v python 2>/dev/null || command -v python3 2>/dev/null || true)}"
[ -n "$PY" ] || { echo "python/python3 não encontrado (defina AGY_PYTHON); nada testado." >&2; exit 127; }
AGY="${AGY_BIN:-$(command -v agy 2>/dev/null || true)}"; [ -n "$AGY" ] || AGY="${LOCALAPPDATA:-/nada}/agy/bin/agy.exe"
[ -x "$AGY" ] || { echo "agy não encontrado (PATH ou %LOCALAPPDATA%\\agy\\bin); nada testado." >&2; exit 127; }
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export AGY_STATE_DIR="$T/estado" AGY_BIN="$AGY"
N=0; OK=0
t() { N=$((N+1)); if [ "$1" = 0 ]; then OK=$((OK+1)); echo "ok: $2"; else echo "FALHOU: $2"; fi; }
"$AGY" --help > "$T/help.txt" 2>&1; t $? "agy --help sai 0"
for f in --model --mode --output-format --print-timeout --add-dir --settings; do grep -q -- "$f" "$T/help.txt"; t $? "agy --help ainda documenta $f"; done
grep -q -- "plan" "$T/help.txt" && grep -q -- "accept-edits" "$T/help.txt"; t $? "agy --help ainda tem os modos plan e accept-edits"
"$AGY" models > "$T/models.txt" 2>&1; t $? "agy models sai 0"
for m in gemini-4-neon-low gemini-4-neon-high gemini-4-neon-xhigh gemini-4-carbon-high gemini-pro-orchestrator gemini-pro-orchestrator-neon gemini-helium-high; do grep -qE "^$m([[:space:]]|\$)" "$T/models.txt"; t $? "modelo $m disponível"; done
printf '[CLAUDE→GEMINI] PROJETO: teste-real | PROFUNDIDADE: rápida\nTAREFA: responda só OK.\nFORMATO: [GEMINI→CLAUDE] OK\n' > "$T/p.md"
bash "$W" "$T/p.md" "$T/r.md" --nivel barato --seco > "$T/seco.txt" 2>&1; t $? "agy_call.sh --seco sai 0 com o agy real"
grep -q "modelo=gemini-4-neon-low" "$T/seco.txt" && grep -q "modo=plan" "$T/seco.txt"; t $? "--seco mostra neon-low e plan"
if [ "$LIVE" -eq 1 ]; then
  mkdir -p "$T/amostra"
  printf 'SINAL_REAL_AGY_42\n' > "$T/amostra/sinal.txt"
  AMOSTRA_P="$T/amostra"; command -v cygpath >/dev/null 2>&1 && AMOSTRA_P="$(cygpath -m "$T/amostra")"
  printf '[CLAUDE→GEMINI] PROJETO: teste-real | PROFUNDIDADE: rápida\nTAREFA: leia o arquivo %s/sinal.txt usando SOMENTE a ferramenta de leitura (NÃO rode comandos) e devolva o código encontrado.\nFORMATO: [GEMINI→CLAUDE] <código>\n' "$AMOSTRA_P" > "$T/p-live.md"
  bash "$W" "$T/p-live.md" "$T/r.md" --nivel barato --add-dir "$T/amostra" > "$T/live.txt" 2>&1; t $? "chamada barata real com --add-dir sai 0"
  grep -qF "[GEMINI→CLAUDE]" "$T/r.md"; t $? "resposta tem o cabeçalho [GEMINI→CLAUDE]"
  grep -qF "SINAL_REAL_AGY_42" "$T/r.md"; t $? "resposta leu o arquivo passado via --add-dir"
  tail -n 1 "$AGY_STATE_DIR/uso.jsonl" | "$PY" -c "import sys,json;d=json.loads(sys.stdin.read());u=d.get('usage');assert d['status']=='SUCCESS', d;assert d.get('conversation_id'), d;assert isinstance(u, dict) and isinstance(u.get('total_tokens'), int) and not isinstance(u.get('total_tokens'), bool) and u['total_tokens'] > 0, d"; t $? "uso.jsonl: JSON com status SUCCESS, conversation_id e usage.total_tokens > 0"
fi
echo "OK $OK/$N"
[ "$OK" -eq "$N" ]
