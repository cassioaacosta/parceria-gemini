# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.15 fundação (Q1/Q6/Q9): estado fora do código, agy pelo PATH, config.json, migrador e suíte dividida
reset_estado
chk "v1.15: py_compile migrar_estado.py" python -c "import sys,py_compile;py_compile.compile(sys.argv[1],cfile=sys.argv[2],doraise=True)" "$REF/migrar_estado.py" "$T/x.pyc"
nova; run --nivel barato; [ $RC -eq 0 ] && [ -s "$ST/uso.jsonl" ] && [ ! -e "$REF/uso.jsonl" ]; t $? "v1.15: uso.jsonl vai para AGY_STATE_DIR, nunca para references/ (rc=$RC)"
mkdir -p "$T/h15"; ( unset AGY_STATE_DIR; HOME="$T/h15" FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --nivel barato >/dev/null 2>&1 ); [ -s "$T/h15/.claude/state/parceria-gemini/uso.jsonl" ]; t $? "v1.15: sem AGY_STATE_DIR o estado vai para ~/.claude/state/parceria-gemini"
mkdir -p "$T/pathbin"; cp "$T/fake-agy.sh" "$T/pathbin/agy"; chmod +x "$T/pathbin/agy"
nova; ( unset AGY_BIN; PATH="$T/pathbin:$PATH" FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --nivel barato >/dev/null 2>&1 ); [ -s "$T/args.log" ]; t $? "v1.15: agy achado no PATH antes de %LOCALAPPDATA%"
if tem_wt 70-estado; then
  nova; U0=$(usos); FAKE_MODO=sobrescreve_wrapper FAKE_WRAPPER="$W" run --editar "$WT" --nivel barato; cp "$SKILL/references/agy_call.sh" "$W"
  [ $RC -eq 0 ] && [ "$(usos)" = "$((U0+1))" ]; t $? "v1.15: cópia congelada grava no AGY_STATE_DIR (rc=$RC)"
fi
reset_estado; python "$REF/projetos.py" feedback seed "semente-70" >/dev/null 2>&1; RC=$?
[ $RC -eq 0 ] && [ "$(head -n 1 "$ST/licoes.md" | tr -d '\r')" = "$(head -n 1 "$REF/licoes.md" | tr -d '\r')" ] && grep -q "semente-70 | \[pendente\]" "$ST/licoes.md" && cmp -s "$REF/licoes.md" "$SKILL/references/licoes.md"; t $? "v1.15: licoes.md (fila local) nasce no estado a partir do modelo, que não muda (rc=$RC)"
python "$REF/autoaprimorar.py" --status >/dev/null 2>&1; t $? "v1.15: autoaprimorar --status roda com estado separado"
[ "$(ls "$AQUI"/smoke/[0-9][0-9]-*.sh | wc -l)" -ge 7 ] && [ -f "$AQUI/smoke/lib.sh" ] && grep -q "reset_estado()" "$AQUI/smoke/lib.sh"; t $? "v1.15: smoke dividido em tests/smoke/*.sh com reset_estado()"
