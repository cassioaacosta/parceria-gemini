#!/usr/bin/env bash
# Fecha o ciclo de cada uso: checa o gatilho (--check, rápido) e, se disparar, pede ao Gemini (agy, nível padrao) a proposta da próxima versão.
# Uso: bash autoaprimorar.sh [--check|--force|--retro|--status [--curto]|--marcar vX.Y [--todas]|--descartar vX.Y [--todas]|--fila|--sincronizado|--arquivar-local] [--embutir]
# Nível caro (neon-xhigh) só com --force ou --retro (#retro); o gatilho automático usa padrao.
# Padrão: staging (cópias de SKILL.md, da habilidade e de 6 references em propostas/revisao-atual/, lidas pelo Gemini via --add-dir).
# Reserva: se o headless negar a leitura ou a resposta vier vazia, refaz o pedido com SKILL.md e a habilidade embutidos (--embutir, sem os references), se couber no teto.
unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL  # herdadas, quebrariam os caminhos passados ao Python
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
# Python: igual ao agy_call.sh
ok_py() { local p; p="$(command -v -- "$1")" || return 1; case "${p,,}" in *[/\\]windowsapps[/\\]*) timeout -k 2 15 "$p" -c '' </dev/null >/dev/null 2>&1; case $? in 49|124|137) return 1;; esac;; esac; PY="$p"; }
PY=""; if [ -n "${AGY_PYTHON:-}" ]; then ok_py "$AGY_PYTHON"; else while IFS= read -r _p; do [ -n "$_p" ] && ok_py "$_p" && break; done <<< "$(type -aP python python3)"; fi
[ -n "$PY" ] || { echo "erro: Python não encontrado. Instale (winget install Python.Python.3.13) e abra outro terminal, ou ponha em AGY_PYTHON o caminho do python.exe." >&2; exit 127; }
REF="$(cd "$(dirname "$0")" && pwd)"
to_u() { if command -v cygpath >/dev/null 2>&1; then cygpath -u "$1"; else printf '%s' "$1"; fi; }
to_m() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
# nível: padrao por padrão; caro (neon-xhigh) só com --force ou --retro (pedido #retro do usuário)
NIVEL=padrao; ARGS_PY=()
for arg in "$@"; do
  case "$arg" in
    --retro) NIVEL=caro; ARGS_PY+=(--force);;
    --force) NIVEL=caro; ARGS_PY+=("$arg");;
    *) ARGS_PY+=("$arg");;
  esac
done
SAIDA_PY="$("$PY" "$REF/autoaprimorar.py" ${ARGS_PY[@]+"${ARGS_PY[@]}"})"; RC=$?
[ -n "$SAIDA_PY" ] && printf '%s\n' "$SAIDA_PY"
for arg in "$@"; do
  [ "$arg" = "--check" ] && exit $RC
done
[ $RC -eq 2 ] || exit $RC
TIMEOUT=420; [ "$NIVEL" = caro ] && TIMEOUT=600  # caro (neon-xhigh) mantém 600 s
campo() { printf '%s\n' "$SAIDA_PY" | sed -n "s/^$1: //p" | tr -d '\r'; }
chamar() {  # chamar PEDIDO SAIDA [--add-dir DIR]; grava a saída do wrapper em $LOG
  bash "$REF/agy_call.sh" "$(to_u "$1")" "$(to_u "$2")" --nivel "$NIVEL" --timeout "$TIMEOUT" \
    --projeto autoaprimoramento --novo "${@:3}" 2>&1 | tee "$LOG"
  return "${PIPESTATUS[0]}"
}
ST="${AGY_STATE_DIR:-${HOME:-}/.claude/state/parceria-gemini}"; mkdir -p "$ST/.tmp"; LOG="$ST/.tmp/autoaprimorar-$$.log"
trap 'rm -f "$LOG"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
PEDIDO="$(campo PEDIDO)"; SAIDA="$(campo SAIDA)"; DIR="$(campo DIR)"
ADD=(); [ -n "$DIR" ] && ADD=(--add-dir "$(to_m "$DIR")")
chamar "$PEDIDO" "$SAIDA" "${ADD[@]}"; RC=$?
ok() {  # só com proposta não vazia o .estado.json recebe as lições deste pedido
  "$PY" "$REF/autoaprimorar.py" --confirmar "$PEDIDO" >&2 || echo "AVISO: não confirmei o pedido; --marcar usará o anterior." >&2
  echo "PROPOSTA: $SAIDA"; exit 2
}
if [ $RC -eq 0 ] && [ -s "$(to_u "$SAIDA")" ]; then ok; fi
if [ $RC -eq 130 ] || [ $RC -eq 143 ]; then exit $RC; fi
if [ -n "$DIR" ] && [ $RC -ne 124 ] && [ $RC -ne 127 ] && [ $RC -ne 64 ] && [ $RC -ne 65 ] && [ $RC -ne 67 ] && [ $RC -ne 70 ] \
   && ! grep -qiE "problema=.*(tempo esgotado|timeout)" "$LOG" \
   && { grep -q "headless negou" "$LOG" || [ ! -s "$(to_u "$SAIDA")" ]; }; then
  echo "Staging falhou (permissão headless ou resposta vazia); refazendo com os arquivos embutidos." >&2
  SAIDA_PY="$("$PY" "$REF/autoaprimorar.py" --force --embutir)"; RC=$?
  echo "$SAIDA_PY"
  [ $RC -eq 2 ] || { echo "Falhou ao gerar o pedido embutido."; exit 1; }
  PEDIDO="$(campo PEDIDO)"; SAIDA="$(campo SAIDA)"
  chamar "$PEDIDO" "$SAIDA"; RC=$?
  [ $RC -eq 65 ] && { echo "Pedido embutido passa do teto real da linha de comando (32767); reduza as lições pendentes ou rode de novo quando o headless permitir a leitura."; exit 1; }
  if [ $RC -eq 0 ] && [ -s "$(to_u "$SAIDA")" ]; then ok; fi
fi
if [ $RC -eq 124 ] && [ -s "$(to_u "$SAIDA")" ]; then echo "Proposta incompleta (tempo esgotado) em $SAIDA; não aplique."; fi
echo "Falhou ao gerar a proposta; ver uso.jsonl e licoes.md."; exit 1
