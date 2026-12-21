#!/usr/bin/env bash
# Suíte smoke do agy_call.sh com agy falso, isolada numa cópia temporária da skill. Uso: bash tests/smoke.sh
# Runner: carrega tests/smoke/lib.sh e depois cada tests/smoke/NN-*.sh em ordem, no mesmo shell (contagem única N/OK).
set -u
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=smoke/lib.sh
. "$AQUI/smoke/lib.sh"
for parte in "$AQUI"/smoke/[0-9][0-9]-*.sh; do
  # shellcheck disable=SC1090
  . "$parte"
done
echo "OK $OK/$N"
[ "$OK" -eq "$N" ]
