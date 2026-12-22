# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.16.2 (1.6): o próprio tests/smoke.sh, numa cópia com partes de mentira: modo rápido por lista explícita e resumo que diz o que pulou
M65="${T:?}/mini"; mkdir -p "$M65/smoke"; cp "$AQUI/smoke.sh" "$M65/smoke.sh"
printf 'N=0; OK=0\nt() { N=$((N+1)); [ "$1" = 0 ] && OK=$((OK+1)); }\n' > "$M65/smoke/lib.sh"
for f in "$AQUI"/smoke/[0-9][0-9]-*.sh; do printf 't 0 x\n' > "$M65/smoke/$(basename -- "$f")"; done
TOT65=$(find "$M65/smoke" -name '[0-9]*.sh' | grep -c .)
mini65() { ( unset SMOKE_RAPIDO; bash "$M65/smoke.sh" "$@" ) >"$T/mini.out" 2>&1; RC=$?; FIM65="$(tail -n 1 "$T/mini.out")"; }
mini65; [ $RC -eq 0 ] && [ "$FIM65" = "OK $TOT65/$TOT65" ]; t $? "v1.16.2: modo completo roda todas as partes ($FIM65)"
mini65 --rapido; NP65=$(printf '%s' "$FIM65" | grep -oE '[0-9]{2}-[a-z0-9-]+' | sort -u | grep -c .); NR65=$(printf '%s' "$FIM65" | sed -n 's|^OK \([0-9]*\)/.*|\1|p')
[ $RC -eq 0 ] && [ "$NP65" -ge 1 ] && [ "$((NP65+${NR65:-0}))" = "$TOT65" ]; t $? "v1.16.2: --rapido nomeia na linha final cada parte pulada ($FIM65)"
[ "${NR65:-0}" -ge 6 ]; t $? "v1.16.2: --rapido roda mais de uma parte (${NR65:-0} de $TOT65)"
P65="$(printf '%s' "$FIM65" | grep -oE '[0-9]{2}-[a-z0-9-]+' | head -1)"
printf '# cita $WT, $REPO e tools/sync.sh\nt 0 x\n' > "$M65/smoke/99-nova.sh"; mini65 --rapido; ! printf '%s' "$FIM65" | grep -q "99-nova" && [ "${FIM65#OK "$((NR65+1))"/}" != "$FIM65" ]; t $? "v1.16.2: parte nova roda no modo rápido até alguém pô-la na lista ($FIM65)"
printf 't 1 falha\n' > "$M65/smoke/99-nova.sh"; mini65 --rapido; [ $RC -eq 1 ]; t $? "v1.16.2: falha no modo rápido sai 1 (rc=$RC)"
printf 't 0 x\n' > "$M65/smoke/99-nova.sh"
if [ -n "$P65" ]; then mv -- "$M65/smoke/$P65.sh" "$M65/fora.sh"; mini65 --rapido; [ $RC -eq 1 ]; else false; fi; t $? "v1.16.2: nome da lista de lentas sem arquivo correspondente é erro ('$P65', rc=$RC)"
