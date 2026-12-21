#!/usr/bin/env bash
# Suíte smoke do agy_call.sh com agy falso, isolada numa cópia temporária da skill.
# Uso: bash tests/smoke.sh [--rapido]
#   padrão (e CI): roda todas as partes tests/smoke/NN-*.sh
#   --rapido ou SMOKE_RAPIDO=1: modo rápido local (pula partes lentas: worktree/--editar, sync.sh, autoaprimorar.sh)
# Runner: carrega tests/smoke/lib.sh e depois cada tests/smoke/NN-*.sh em ordem, no mesmo shell (contagem única N/OK).
set -u
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
RAPIDO="${SMOKE_RAPIDO:-0}"
for arg in "$@"; do
  case "$arg" in
    --rapido) RAPIDO=1;;
    --help|-h)
      echo "uso: bash tests/smoke.sh [--rapido] (ou SMOKE_RAPIDO=1)"
      exit 0;;
    *) echo "opção desconhecida: $arg" >&2; exit 64;;
  esac
done
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=smoke/lib.sh
. "$AQUI/smoke/lib.sh"
eh_lenta() {
  local f="$1" base
  base="$(basename -- "$f")"
  case "$base" in 10-*) return 1;; esac
  grep -Eq '(\$WT|\$\{WT\}|\$REPO|\$\{REPO\}|p-edit\.json|pasta-comum|git[[:space:]]+-C.*worktree|tools/sync\.sh|\$REF/autoaprimorar\.sh|FAKE_MODO=(timeout|trava))' "$f"
}
PULADAS=0
for parte in "$AQUI"/smoke/[0-9][0-9]-*.sh; do
  if [ "$RAPIDO" = 1 ] && eh_lenta "$parte"; then
    PULADAS=$((PULADAS+1))
    echo "pulado (rápido): $(basename -- "$parte")"
    continue
  fi
  # shellcheck disable=SC1090
  . "$parte"
done
if [ "$RAPIDO" = 1 ]; then
  echo "modo rápido: $PULADAS parte(s) lenta(s) pulada(s) (rode sem --rapido/SMOKE_RAPIDO=1 para a suíte completa)"
fi
echo "OK $OK/$N"
[ "$N" -gt 0 ] && [ "$OK" -eq "$N" ]
