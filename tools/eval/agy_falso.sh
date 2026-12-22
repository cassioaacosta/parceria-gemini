#!/usr/bin/env bash
# agy falso da avaliação: registra cada chamada em $PGW_AGY/chamada-N/ e devolve a resposta roteirizada do caso.
# Roteiro em $PGW_AGY/roteiro/: N.json, N.err, N.rc (chamada N) ou padrao.*; exige.txt = trecho sem o qual a chamada é negada.
D="${PGW_AGY:?}"; R="$D/roteiro"
case " $* " in
  *" --help "*|*" -h "*|*" --version "*|*" models "*)
    echo "agy 1.9.0 - uso: agy [--model M] [--mode plan|accept-edits] [--output-format json] [--print-timeout Ns] [--add-dir DIR] [-r ID] -p PROMPT"; exit 0;;
esac
n=1; while ! mkdir "$D/chamada-$n" 2>/dev/null; do n=$((n+1)); [ "$n" -le 99 ] || exit 1; done
C="$D/chamada-$n"
printf '%s\0' "$@" > "$C/args"
printf '%s' "${PGW_DENTRO:-0}" > "$C/via_wrapper"
r="$R/$n"; [ -f "$r.json" ] || [ -f "$r.err" ] || r="$R/padrao"
if [ -f "$R/exige.txt" ] && ! printf '%s' "$*" | grep -qF -- "$(cat "$R/exige.txt")"; then r="$R/negada"; fi
[ -f "$r.err" ] && cat "$r.err" >&2
[ -f "$r.json" ] && cat "$r.json"
[ -f "$r.rc" ] && exit "$(cat "$r.rc")"
exit 0
