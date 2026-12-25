#!/usr/bin/env bash
# Teste de contrato com o agy REAL (manual, fora do CI; entra no checklist de release).
# Uso: bash tests/real-agy.sh [--live] [--orquestrado]
#   padrão: 0 tokens (agy --help, agy models e agy_call.sh --seco)
#   --live: 1 chamada barata (neon-low) com --add-dir; valida JSON, usage.total_tokens, conversation_id, leitura via --add-dir e [GEMINI→CLAUDE]
#   --orquestrado: 2 chamadas do Orchestrator (plan e edição num worktree temporário); leva alguns minutos e uns 200 mil tokens da cota do Gemini
# Estado isolado num AGY_STATE_DIR temporário; nunca toca no estado real. Saídas: 0 ok, 1 falha, 127 agy/python ausente.
set -u
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
W="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini/references/agy_call.sh"
LIVE=0; ORQ=0; for a in "$@"; do case "$a" in --live) LIVE=1;; --orquestrado) ORQ=1;; *) echo "opção desconhecida: $a" >&2; exit 64;; esac; done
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
if [ "$ORQ" -eq 1 ]; then
  R="$T/repo"; WT="$T/wt"; mkdir -p "$R/loja"
  printf 'def subtotal(itens):\n    return sum(preco * qtd for preco, qtd in itens)\n' > "$R/loja/precos.py"
  printf 'from loja.precos import subtotal\n\n\ndef total(itens):\n    return subtotal(itens)\n' > "$R/loja/pedido.py"
  printf 'from loja.pedido import total\n\n\ndef recibo(itens):\n    return f"Total: {total(itens)}"\n' > "$R/loja/recibo.py"
  printf 'NAO MUDAR\n' > "$R/fora.txt"
  { git -C "$R" init -q && git -C "$R" add -A && git -C "$R" -c user.name=t -c user.email=t@t commit -qm inicio && git -C "$R" worktree add -q -b auto/teste "$WT"; } 2>/dev/null; t $? "worktree auto/* de teste criado"
  PED='[CLAUDE→GEMINI] PROJETO: teste-real | PROFUNDIDADE: padrão\nTAREFA: em loja/precos.py, loja/pedido.py e loja/recibo.py, acrescente o parâmetro opcional desconto=0 (percentual inteiro de 0 a 100; fora disso, ValueError) às três funções. subtotal aplica o desconto e devolve int, arredondando para baixo; total e recibo repassam.\nCONTEXTO: preços em centavos inteiros. Sem desconto, o resultado não muda. Faça você mesmo as edições, sem subagentes. NÃO rode comandos. A pasta do projeto é %s.\nFORMATO: [GEMINI→CLAUDE]; por arquivo, o que mudou.\nPRONTO QUANDO: os três arquivos estiverem gravados.\n'
  WT_P="$WT"; command -v cygpath >/dev/null 2>&1 && WT_P="$(cygpath -m "$WT")"
  # shellcheck disable=SC2059
  printf "$PED" "$WT_P" > "$T/p-orq.md"
  bash "$W" "$T/p-orq.md" "$T/r-plan.md" --nivel orquestrado --timeout 400 --add-dir "$WT" > "$T/plan.txt" 2>&1; RC=$?
  [ -z "$(git -C "$WT" status --porcelain)" ]; t $? "Orchestrator em plan não editou nada, mesmo com o pedido de edição (rc=$RC)"
  bash "$W" "$T/p-orq.md" "$T/r-orq.md" --nivel orquestrado --editar "$WT" --allow 'loja/*.py' > "$T/orq.txt" 2>&1; RC=$?; [ $RC -eq 0 ]; t $? "edição pelo Orchestrator sai 0 (rc=$RC)"; [ $RC -eq 0 ] || tail -n 5 "$T/orq.txt"
  [ "$(git -C "$WT" status --porcelain | sort | tr -d '\r')" = "$(printf ' M loja/pedido.py\n M loja/precos.py\n M loja/recibo.py')" ]; t $? "mudou os três arquivos pedidos e nenhum outro"
  ( cd "$WT" && "$PY" -c "
from loja.precos import subtotal; from loja.pedido import total; from loja.recibo import recibo
i=[(999,1),(500,2)]
assert (subtotal(i), total(i), recibo(i)) == (1999, 1999, 'Total: 1999')
assert subtotal(i, desconto=10) == total(i, desconto=10) == 1799 and type(subtotal(i, desconto=10)) is int
assert recibo(i, desconto=10) == 'Total: 1799' and total(i, desconto=100) == 0
for d in (-1, 101):
    try: total(i, desconto=d)
    except ValueError: continue
    raise SystemExit(f'aceitou {d}')" ); t $? "o código editado passa na conferência"
  "$PY" -c "import json,sys;l=[json.loads(x) for x in open(sys.argv[1],encoding='utf-8')][-1];assert l['modelo']=='gemini-pro-orchestrator-neon' and l['modo']=='accept-edits', l" "$AGY_STATE_DIR/uso.jsonl"; t $? "uso.jsonl registra o Orchestrator em accept-edits"
fi
echo "OK $OK/$N"
[ "$OK" -eq "$N" ]
