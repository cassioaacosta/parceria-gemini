#!/usr/bin/env bash
# Fecha o ciclo de cada uso: checa o gatilho (--check, rápido) e, se disparar, pede ao Gemini (agy, neon-xhigh) a proposta da próxima versão.
# Uso: bash autoaprimorar.sh [--check|--force|--status|--marcar vX.Y|--descartar vX.Y] [--embutir]
# Padrão: staging (cópias de SKILL.md e da habilidade em propostas/revisao-atual/, lidas pelo Gemini via --add-dir).
# Fallback sem perda: se o headless negar a leitura ou a resposta vier vazia, refaz o pedido embutido (--embutir), se couber no teto.
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
REF="$(cd "$(dirname "$0")" && pwd)"
SAIDA_PY="$(python "$REF/autoaprimorar.py" "$@")"; RC=$?
echo "$SAIDA_PY"
for arg in "$@"; do
  [ "$arg" = "--check" ] && exit $RC
done
[ $RC -eq 2 ] || exit $RC
campo() { printf '%s\n' "$SAIDA_PY" | sed -n "s/^$1: //p" | tr -d '\r'; }
chamar() {  # chamar PEDIDO SAIDA [--add-dir DIR]; grava a saída do wrapper em $LOG
  bash "$REF/agy_call.sh" "$(cygpath -u "$1")" "$(cygpath -u "$2")" --model gemini-4-neon-xhigh --timeout 420 \
    --projeto autoaprimoramento --novo "${@:3}" 2>&1 | tee "$LOG"
  return "${PIPESTATUS[0]}"
}
mkdir -p "$REF/.tmp"; LOG="$REF/.tmp/autoaprimorar-$$.log"
trap 'rm -f "$LOG"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
PEDIDO="$(campo PEDIDO)"; SAIDA="$(campo SAIDA)"; DIR="$(campo DIR)"
ADD=(); [ -n "$DIR" ] && ADD=(--add-dir "$(cygpath -m "$DIR")")
chamar "$PEDIDO" "$SAIDA" "${ADD[@]}"; RC=$?
if [ $RC -eq 0 ] && [ -s "$(cygpath -u "$SAIDA")" ]; then echo "PROPOSTA: $SAIDA"; exit 2; fi
if [ $RC -eq 130 ] || [ $RC -eq 143 ]; then exit $RC; fi
if [ -n "$DIR" ] && [ $RC -ne 124 ] && [ $RC -ne 127 ] && [ $RC -ne 64 ] && [ $RC -ne 65 ] \
   && ! grep -qi "problema=.*timeout" "$LOG" \
   && { grep -q "headless negou" "$LOG" || [ ! -s "$(cygpath -u "$SAIDA")" ]; }; then
  echo "Staging falhou (permissão headless ou resposta vazia); refazendo com os arquivos embutidos." >&2
  SAIDA_PY="$(python "$REF/autoaprimorar.py" --force --embutir)"; RC=$?
  echo "$SAIDA_PY"
  [ $RC -eq 2 ] || { echo "Falhou ao gerar o pedido embutido."; exit 1; }
  PEDIDO="$(campo PEDIDO)"; SAIDA="$(campo SAIDA)"
  chamar "$PEDIDO" "$SAIDA"; RC=$?
  [ $RC -eq 65 ] && { echo "Pedido embutido passa do teto real da linha de comando (32767); reduza as lições pendentes ou rode de novo quando o headless permitir a leitura."; exit 1; }
  if [ $RC -eq 0 ] && [ -s "$(cygpath -u "$SAIDA")" ]; then echo "PROPOSTA: $SAIDA"; exit 2; fi
fi
echo "Falhou ao gerar a proposta; ver uso.jsonl e licoes.md."; exit 1
