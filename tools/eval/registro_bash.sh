# Carregado por BASH_ENV em todo bash não interativo da execução. Só age no agy_call.sh: anota argumentos e código de saída
# do wrapper da versão em teste, sem mudar o comportamento dele (roda o mesmo arquivo, com a mesma entrada padrão).
case "$0" in
  *agy_call.sh)
    if [ -z "${PGW_DENTRO:-}" ] && [ -n "${PGW_AGY:-}" ]; then
      export PGW_DENTRO=1
      _pgw_n=1; while ! mkdir "$PGW_AGY/wrapper-$_pgw_n" 2>/dev/null; do _pgw_n=$((_pgw_n+1)); [ "$_pgw_n" -le 99 ] || break; done
      printf '%s\0' "$@" > "$PGW_AGY/wrapper-$_pgw_n/args"
      bash "$0" "$@"; _pgw_rc=$?
      printf '%s' "$_pgw_rc" > "$PGW_AGY/wrapper-$_pgw_n/rc"
      exit "$_pgw_rc"
    fi;;
esac
