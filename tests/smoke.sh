#!/usr/bin/env bash
# Suíte smoke do agy_call.sh com agy falso, isolada numa cópia temporária da skill.
# Uso: bash tests/smoke.sh [--rapido]
#   padrão (e CI): roda todas as partes tests/smoke/NN-*.sh
#   --rapido ou SMOKE_RAPIDO=1: modo rápido local (pula as partes da lista LENTAS; a linha final diz quais)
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
# Partes puladas no modo rápido. Lista explícita: parte nova roda sempre, até alguém incluí-la aqui de propósito.
#   20 cria o worktree $WT; 30 depende dele e do projeto que a 20 cria; 60 e 62 rodam o sync.sh dezenas de vezes; 85 é a mais longa.
# As demais que usam $WT protegem esses blocos com tem_wt (tests/smoke/lib.sh).
LENTAS=(20-editar 30-cli 60-repo 62-sync-destino 85-wrapper-v115)
for l in "${LENTAS[@]}"; do
  [ -f "$AQUI/smoke/$l.sh" ] || { echo "erro: LENTAS cita parte que não existe: $l" >&2; exit 1; }
done
PULADAS=""; SEM_WT=""
for parte in "$AQUI"/smoke/[0-9][0-9]-*.sh; do
  nome="$(basename -- "$parte" .sh)"
  if [ "$RAPIDO" = 1 ]; then
    case " ${LENTAS[*]} " in *" $nome "*) PULADAS="$PULADAS $nome"; continue;; esac
  fi
  # shellcheck disable=SC1090
  . "$parte"
done
FIM=""
if [ "$RAPIDO" = 1 ]; then
  FIM=" (modo rápido, parcial; partes puladas:$PULADAS"
  [ -z "$SEM_WT" ] || FIM="$FIM; blocos de worktree pulados:$SEM_WT"
  FIM="$FIM)"
fi
echo "OK $OK/$N$FIM"
[ "$N" -gt 0 ] && [ "$OK" -eq "$N" ]
