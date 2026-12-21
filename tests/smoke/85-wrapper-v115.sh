# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.15 wrapper: cwd neutro, SAIDA validada, cópia congelada no estado, -f/--staged/--diff-base, --modo/--cego, --editar limpo/--allow, fallback de cota
# cwd neutro (item 1)
nova; run; [ $RC -eq 0 ]; t $? "chamada plan sai 0 (rc=$RC)"
CW="$(grep '^CWD:' "$T/args.log" | head -1)"; case "$CW" in *"/.tmp/vazio-"*) t 0 "";; *) t 1 "plan roda em cwd neutro vazio-* ($CW)";; esac
! ls -d "$ST/.tmp"/vazio-* >/dev/null 2>&1; t $? "pasta vazio-* removida ao sair"
# SAIDA (item 7)
nova; U0=$(usos); bash "$W" "$T/pedido.md" "" >/dev/null 2>&1; RC=$?; [ $RC -eq 64 ]; t $? "RESPOSTA vazia dá 64 (rc=$RC)"
mkdir -p "$T/umapasta"; FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/umapasta" >/dev/null 2>&1; RC=$?
[ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && [ "$(usos)" = "$U0" ]; t $? "RESPOSTA pasta dá 64 sem chamar o agy (rc=$RC)"
: > "$T/arqcomum"; FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/arqcomum/x/r.md" >/dev/null 2>&1; RC=$?
[ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "pasta-mãe de RESPOSTA não criável dá 64 sem agy (rc=$RC)"
# -f / --staged / --diff-base (item 14)
printf 'conteudo-unico-123\n' > "$T/dado.txt"
nova; run -f "$T/dado.txt"; [ $RC -eq 0 ]; t $? "-f sai 0 (rc=$RC)"
grep -q "=== DADOS DO REPO" "$T/args.log" && grep -q "conteudo-unico-123" "$T/args.log"; t $? "-f anexa bloco DADOS DO REPO"
run -f "$T/nao-existe.txt"; [ $RC -eq 66 ]; t $? "-f inexistente dá 66 (rc=$RC)"
head -c 40000 /dev/zero | tr '\0' 'a' > "$T/enorme.txt"
nova; run -f "$T/enorme.txt"; [ $RC -eq 65 ] && grep -q "dica:" "$T/err.txt" && [ ! -s "$T/args.log" ]; t $? "-f grande demais dá 65 com dica (rc=$RC)"
printf 'AWS=AKIA%s\n' "ABCDEFGHIJKLMNOP" > "$T/seg.txt"
nova; run -f "$T/seg.txt"; [ $RC -eq 67 ]; t $? "-f com segredo passa pelo preflight (67) (rc=$RC)"
mkdir -p "$T/fora"; ( cd "$T/fora" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --staged >/dev/null 2>"$T/err.txt" ); RC=$?
[ $RC -eq 64 ] && grep -q "repositório git" "$T/err.txt"; t $? "--staged fora de repo dá 64 (rc=$RC)"
R2="$T/repo2"; git init -q -b main "$R2"; git -C "$R2" -c user.name=t -c user.email=t@t commit -q --allow-empty -m a
printf 'linha-staged\n' > "$R2/a.txt"; git -C "$R2" add a.txt
nova; ( cd "$R2" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --staged >/dev/null 2>&1 ); RC=$?
[ $RC -eq 0 ] && grep -q "linha-staged" "$T/args.log"; t $? "--staged anexa git diff --cached (rc=$RC)"
git -C "$R2" -c user.name=t -c user.email=t@t commit -q -m b
nova; ( cd "$R2" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --diff-base HEAD~1 >/dev/null 2>&1 ); RC=$?
[ $RC -eq 0 ] && grep -q "git diff HEAD~1...HEAD" "$T/args.log"; t $? "--diff-base anexa diff REF...HEAD (rc=$RC)"
run --diff-base "-x"; [ $RC -eq 64 ]; t $? "--diff-base começando com - dá 64 (rc=$RC)"
# --modo / --cego (item 15)
nova; run --modo adversarial --cego; [ $RC -eq 0 ] && grep -q "MODO ADVERSARIAL" "$T/args.log" && grep -q "REVISÃO CEGA" "$T/args.log"; t $? "--modo e --cego antepõem instruções (rc=$RC)"
run --modo outro; [ $RC -eq 64 ]; t $? "--modo inválido dá 64 (rc=$RC)"
run --allow '*.md'; [ $RC -eq 64 ]; t $? "--allow sem --editar dá 64 (rc=$RC)"
# --editar: worktree sujo, --allow, cópia congelada no estado (itens 8 e 15)
if [ -n "${WT:-}" ] && [ -d "$WT" ]; then
  printf 'sujo\n' > "$WT/sujo.txt"
  nova; run --editar "$WT"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "--editar com worktree sujo dá 64 (rc=$RC)"
  nova; run --editar "$WT" --permitir-sujo; [ $RC -eq 0 ]; t $? "--permitir-sujo libera worktree sujo (rc=$RC)"
  ! grep -q "^CWD:.*/.tmp/congelado-" "$T/args.log"; t $? "cwd do --editar não é a cópia congelada"
  ! ls -d "$ST/.tmp"/congelado-* >/dev/null 2>&1 && ! ls -d "$REF/.tmp"/congelado-* >/dev/null 2>&1; t $? "cópia congelada removida (estado e skill)"
  rm -f "$WT/sujo.txt"
  nova; FAKE_MODO=edita FAKE_EDITA=fora.txt run --editar "$WT" --allow 'docs/*'; [ $RC -eq 68 ] && grep -q "fora.txt" "$T/err.txt" && [ -f "$WT/fora.txt" ]; t $? "--allow violado dá 68 com a lista, sem reverter (rc=$RC)"
  rm -f "$WT/fora.txt"
  nova; FAKE_MODO=edita FAKE_EDITA=ok.md run --editar "$WT" --allow '*.md'; [ $RC -eq 0 ]; t $? "--allow respeitado sai 0 (rc=$RC)"
  rm -f "$WT/ok.md"
  # skill somente-leitura não impede a cópia congelada (vai para o estado)
  chmod -w "$REF" 2>/dev/null; nova; run --editar "$WT"; RC1=$RC; chmod +w "$REF" 2>/dev/null
  [ $RC1 -eq 0 ]; t $? "--editar com references/ sem escrita sai 0 (rc=$RC1)"
fi
# fallback de cota (item 22)
printf 'cota\nok\n' > "$T/seq"; nova; FAKE_SEQ="$T/seq" run; [ $RC -eq 0 ] && grep -q "gemini-4-carbon-high" "$T/err.txt"; t $? "cota esgotada: retenta com carbon-high e sai 0 (rc=$RC)"
[ "$(grep -c '^---$' "$T/args.log")" = 2 ] && grep -qx "ARG:gemini-4-carbon-high" "$T/args.log" && [ -s "$ST/fallback.jsonl" ]; t $? "fallback: 2 chamadas e registro em fallback.jsonl"
printf 'cota\nok\n' > "$T/seq"; nova; AGY_SEM_FALLBACK=1 FAKE_SEQ="$T/seq" run; [ "$(grep -c '^---$' "$T/args.log")" = 1 ]; t $? "AGY_SEM_FALLBACK=1 não retenta"
rm -f "$T/seq"; FAKE_MODO=ok
