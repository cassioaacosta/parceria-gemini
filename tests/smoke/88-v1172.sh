# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.17.2: entradas preservadas, pedido vazio, MSYS_NO_PATHCONV herdado, recusa e --allow violado no registro
D88="$T/d88"; mkdir -p "$D88"; cp "$T/pedido.md" "$D88/p.md"; printf 'codigo\n' > "$D88/cod.py"
w88() { nova; FAKE_LOG="$T/args.log" bash "$W" "$@" >"$T/out.txt" 2>"$T/err.txt"; RC=$?; }
conv88() { python -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8'))['conversation_id'])" "$(cpm "$ST/projetos/$1.json")" | tr -d '\r'; }

# RESPOSTA igual a uma entrada
w88 "$D88/p.md" "$D88/cod.py" -f "$D88/cod.py"; [ $RC -eq 64 ] && [ "$(cat "$D88/cod.py")" = codigo ] && [ ! -s "$T/args.log" ]; t $? "1.17.2: RESPOSTA igual ao -f dá 64 e não apaga o arquivo (rc=$RC)"
w88 "$D88/p.md" "$D88/../d88/p.md"; [ $RC -eq 64 ] && cmp -s "$D88/p.md" "$T/pedido.md"; t $? "1.17.2: RESPOSTA igual ao PEDIDO dá 64, mesmo escrita de outro jeito (rc=$RC)"
printf 'velha\n' > "$D88/r.md"; w88 "$D88/p.md" "$D88/r.md" -f "$D88/cod.py"; [ $RC -eq 0 ] && ! grep -q velha "$D88/r.md"; t $? "1.17.2: RESPOSTA que já existe e não é entrada continua sendo trocada (rc=$RC)"

# pedido vazio
printf ' \n\t\n' > "$D88/v.md"; w88 "$D88/v.md" "$D88/r2.md"; [ $RC -eq 64 ] && grep -q "pedido vazio" "$T/err.txt" && [ ! -s "$T/args.log" ]; t $? "1.17.2: pedido vazio dá 64 sem chamar o agy (rc=$RC)"

# conversão de caminhos do Git Bash desligada por quem chama
for v in MSYS_NO_PATHCONV=1 'MSYS2_ARG_CONV_EXCL=*'; do
  ( export "$v"; w88 "$D88/p.md" "$D88/r3.md" --projeto msys88 -f "$D88/cod.py" --add-dir "$D88"; exit "$RC" ); t $? "1.17.2: funciona com $v no ambiente"
done
( export MSYS_NO_PATHCONV=1; bash "$REF/autoaprimorar.sh" --status >/dev/null 2>&1 ); t $? "1.17.2: autoaprimorar.sh funciona com MSYS_NO_PATHCONV=1"

# recusa não troca a conversa do projeto
FAKE_CONV=boa-1 run --projeto rec88; C88="$(conv88 rec88)"
FAKE_MODO=recusa run --projeto rec88 --novo; [ $RC -eq 3 ] && [ "$(conv88 rec88)" = "$C88" ] && [ "$C88" = boa-1 ]; t $? "1.17.2: conversa nova recusada não vira a do projeto (rc=$RC)"
FAKE_MODO=recusa run --projeto rec88b; [ $RC -eq 3 ] && [ "$(conv88 rec88b)" = None ] && grep -q "não virou a do projeto" "$T/err.txt"; t $? "1.17.2: projeto que começa com recusa fica sem conversa (rc=$RC)"
nova; run --projeto rec88b; [ $RC -eq 0 ] && ! grep -qx "ARG:-r" "$T/args.log"; t $? "1.17.2: depois da recusa, a chamada seguinte não retoma a conversa recusada (rc=$RC)"

# --allow violado aparece no registro
R88="$T/repo88"; W88="$T/wt88"
git init -q -b main "$R88" && git -C "$R88" -c user.name=t -c user.email=t@t commit -q --allow-empty -m i && git -C "$R88" worktree add -q -b auto/t88 "$W88" >/dev/null 2>&1; t $? "1.17.2: worktree de teste criado"
FAKE_MODO=edita FAKE_EDITA=fora.txt run --editar "$W88" --allow 'docs/*' --projeto fora88
[ $RC -eq 68 ] && tail -n 1 "$ST/uso.jsonl" | grep -q '"fora_allow": true' && tail -n 1 "$ST/uso.jsonl" | grep -q 'fora do --allow'; t $? "1.17.2: 68 fica registrado como problema em uso.jsonl (rc=$RC)"
grep -q 'problema=edição fora' "$T/out.txt" && grep -q "auto:fora88.*edição fora" "$ST/licoes.md" && grep -q '"problemas": 1' "$ST/projetos/fora88.json"; t $? "1.17.2: 68 aparece no stdout, em licoes.md e no projeto"
git -C "$W88" clean -fdxq; FAKE_MODO=edita FAKE_EDITA=fora.txt run --editar "$W88" --allow '*.txt'; [ $RC -eq 0 ] && ! tail -n 1 "$ST/uso.jsonl" | grep -q fora_allow; t $? "1.17.2: edição dentro do --allow não conta como problema (rc=$RC)"
git -C "$R88" worktree remove --force "$W88" >/dev/null 2>&1
