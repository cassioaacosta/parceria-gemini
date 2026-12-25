# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# sintaxe, códigos de saída, caminho feliz, níveis, --web, recusa, lixo, timeout e kill
# sintaxe
chk "bash -n agy_call.sh" bash -n "$W"
chk "bash -n fake-agy.sh" bash -n "$AQUI/fake-agy.sh"
for f in registrar.py projetos.py autoaprimorar.py; do chk "py_compile $f" python -c "import sys,py_compile;py_compile.compile(sys.argv[1],cfile=sys.argv[2],doraise=True)" "$REF/$f" "$T/x.pyc"; done
chk "bash -n autoaprimorar.sh" bash -n "$REF/autoaprimorar.sh"

# códigos de saída 64/65/66 e que não registram uso
export FAKE_MODO=ok
U0=$(usos)
run --foo; [ $RC -eq 64 ]; t $? "opção desconhecida deve dar 64 (rc=$RC)"
run --model claude-opus-4; [ $RC -eq 64 ]; t $? "modelo claude-* deve dar 64 (rc=$RC)"
run --nivel inexistente; [ $RC -eq 64 ]; t $? "nível inválido deve dar 64 (rc=$RC)"
run --timeout abc; [ $RC -eq 64 ]; t $? "timeout não numérico deve dar 64 (rc=$RC)"
run --timeout 0; [ $RC -eq 64 ]; t $? "--timeout 0 deve dar 64 (rc=$RC)"
run --model ""; [ $RC -eq 64 ]; t $? "--model vazio deve dar 64 (rc=$RC)"
run --projeto ""; [ $RC -eq 64 ]; t $? "--projeto vazio deve dar 64 (rc=$RC)"
run --resume ""; [ $RC -eq 64 ]; t $? "--resume vazio deve dar 64 (rc=$RC)"
FAKE_LOG="$T/args.log" bash "$W" "$T/nao-existe.md" "$T/r.md" >/dev/null 2>&1; RC=$?; [ $RC -eq 66 ]; t $? "pedido inexistente deve dar 66 (rc=$RC)"
python -c "print('[CLAUDE→GEMINI] ' + 'a'*40000)" > "$T/grande.md"
bash "$W" "$T/grande.md" "$T/r.md" >/dev/null 2>"$T/err.txt"; RC=$?; [ $RC -eq 65 ]; t $? "pedido acima do teto deve dar 65 (rc=$RC)"
[ "$(usos)" = "$U0" ]; t $? "saídas 64/65/66 não devem registrar uso"

# caminho feliz: 1 linha válida por chamada, modo plan
nova; U0=$(usos); run --nivel barato; [ $RC -eq 0 ]; t $? "chamada ok deve sair 0 (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ]; t $? "ok adiciona 1 linha em uso.jsonl"
tail -n 1 "$ST/uso.jsonl" | python -c "import sys,json;d=json.loads(sys.stdin.read());assert isinstance(d,dict)" ; t $? "última linha de uso.jsonl é JSON válido"
tail -n 1 "$ST/uso.jsonl" | python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('nivel')=='barato' and d.get('modo')=='plan' and d.get('editar')=='', d"; t $? "telemetria --nivel barato: nivel=barato, modo=plan, editar=''"
grep -q "ok" "$T/resp.md"; t $? "resposta gravada em RESPOSTA"
grep -qx "ARG:--mode" "$T/args.log" && grep -qx "ARG:plan" "$T/args.log"; t $? "--mode plan presente"
! grep -q "dangerously" "$T/args.log"; t $? "nunca --dangerously-skip-permissions"

# precedência --model sobre --nivel, nas duas ordens
nova; run --nivel barato --model gemini-4-neon-high; grep -qx "ARG:gemini-4-neon-high" "$T/args.log"; t $? "--model vence --nivel (model depois)"
nova; run --model gemini-4-neon-high --nivel barato; grep -qx "ARG:gemini-4-neon-high" "$T/args.log"; t $? "--model vence --nivel (nivel depois)"
nova; run --nivel barato; grep -qx "ARG:gemini-4-neon-low" "$T/args.log" && grep -qx "ARG:90s" "$T/args.log"; t $? "nivel barato = neon-low/90s"
nova; run --nivel barato --timeout 33; grep -qx "ARG:33s" "$T/args.log"; t $? "--timeout explícito vence --nivel"

# --web
nova; run --nivel barato --web; grep -qx "ARG:240s" "$T/args.log"; t $? "--web eleva para >=240s"
nova; run --nivel caro --web; grep -qx "ARG:600s" "$T/args.log"; t $? "--web não reduz timeout maior"
nova; run --nivel barato --web --timeout 50; grep -qx "ARG:50s" "$T/args.log"; t $? "--web com --timeout explícito respeita o explícito"

# recusa
FAKE_MODO=recusa; U0=$(usos); L0=$(licoes); run --nivel barato
[ $RC -eq 3 ]; t $? "recusa deve sair 3 (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ]; t $? "recusa registra 1 linha de uso"
tail -n 1 "$ST/uso.jsonl" | grep -q "recusou"; t $? "recusa registra problema em uso.jsonl"
[ "$(licoes)" -gt "$L0" ]; t $? "recusa gera lição [auto]"

# lixo
FAKE_MODO=lixo; U0=$(usos); L0=$(licoes); run --nivel barato
[ $RC -lt 124 ]; t $? "lixo não quebra o wrapper (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ]; t $? "lixo registra 1 linha de uso"
tail -n 1 "$ST/uso.jsonl" | python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('problema')"; t $? "lixo registra problema"
[ "$(licoes)" -gt "$L0" ]; t $? "lixo gera lição [auto]"

# timeout (fake dorme 5 s; --timeout 1)
FAKE_MODO=timeout; U0=$(usos); L0=$(licoes); AGY_MARGEM=0 run --timeout 1
[ $RC -eq 124 ]; t $? "tempo esgotado sai 124 (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ]; t $? "timeout registra 1 linha de uso"
tail -n 1 "$ST/uso.jsonl" | python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('problema')"; t $? "timeout registra problema"
[ "$(licoes)" -gt "$L0" ]; t $? "timeout gera lição [auto]"

# kill real no timeout (FAKE_MODO=trava ignora SIGTERM e dorme 30 s)
FAKE_MODO=trava; U0=$(usos); T0=$(date +%s)
AGY_MARGEM=0 AGY_KILL=1 FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --timeout 1 >"$T/out.txt" 2>"$T/err.txt"; RC=$?
DUR=$(( $(date +%s) - T0 ))
[ "$DUR" -lt 10 ]; t $? "trava termina em menos de 10 s (${DUR}s)"
[ "$(usos)" = "$((U0+1))" ]; t $? "trava registra 1 linha de uso"
tail -n 1 "$ST/uso.jsonl" | python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('exit') in (124,137), d; assert 'tempo esgotado' in (d.get('problema') or ''), d"; t $? "trava registra exit 124/137 e problema de tempo em uso.jsonl"
FAKE_MODO=ok

# AGY_KILL=0 rejeitado (rc 64); AGY_MARGEM=08 e =010 lidos em base 10 (8 e 10)
U0=$(usos)
AGY_KILL=0 FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --nivel barato >/dev/null 2>"$T/err.txt"; RC=$?
[ $RC -eq 64 ]; t $? "AGY_KILL=0 deve dar 64 (rc=$RC)"
[ "$(usos)" = "$U0" ]; t $? "AGY_KILL=0 não registra uso"
mkdir -p "$T/fakebin"
printf '#!/usr/bin/env bash\necho "$1 $2 $3" > "%s/to.log"\nshift 3\nexec "$@"\n' "$T" > "$T/fakebin/timeout"
chmod +x "$T/fakebin/timeout"
PATH="$T/fakebin:$PATH" AGY_MARGEM=08 AGY_KILL=09 FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --timeout 1 >/dev/null 2>"$T/err.txt"; RC=$?
[ $RC -eq 0 ]; t $? "AGY_MARGEM=08 AGY_KILL=09 sai 0 (rc=$RC)"
[ "$(tr -d '\r' < "$T/to.log")" = "-k 9 9" ]; t $? "AGY_MARGEM=08 e AGY_KILL=09 lidos em base 10 (-k 9 9)"
PATH="$T/fakebin:$PATH" AGY_MARGEM=010 AGY_KILL=010 FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --timeout 1 >/dev/null 2>"$T/err.txt"; RC=$?
[ $RC -eq 0 ]; t $? "AGY_MARGEM=010 AGY_KILL=010 sai 0 (rc=$RC)"
[ "$(tr -d '\r' < "$T/to.log")" = "-k 10 11" ]; t $? "AGY_MARGEM=010 e AGY_KILL=010 lidos em base 10 (-k 10 11)"

