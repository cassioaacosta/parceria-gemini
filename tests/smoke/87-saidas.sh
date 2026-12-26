# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.17 (2.7): saídas 124 e 69 com o próximo passo, avisos de --cego e de --editar sem alteração, stdin e OLDPWD do agy
FAKE_MODO=ok
fallbacks() { [ -f "$ST/fallback.jsonl" ] && wc -l < "$ST/fallback.jsonl" | tr -d ' \r' || echo 0; }

# tempo esgotado: o agy para sozinho no --print-timeout (caso real: status ERROR, saída 3, resposta parcial)
nova; L0=$(licoes); FAKE_MODO=print_timeout run --timeout 200
[ $RC -eq 124 ]; t $? "1.17: print timeout do agy sai 124 (rc=$RC)"
grep -qE -- "--resume conv-pt-1( |$)" "$T/err.txt" && grep -q -- "--timeout 400" "$T/err.txt" && grep -qi "divid" "$T/err.txt"; t $? "1.17: 124 sugere --resume ID, --timeout maior ou dividir"
grep -q "tempo esgotado" "$T/out.txt" && [ "$(licoes)" -gt "$L0" ]; t $? "1.17: print timeout é registrado como tempo esgotado"
head -n 1 "$T/resp.md" | grep -q "PARCIAL" && grep -q "metade da analise" "$T/resp.md"; t $? "1.17: resposta parcial fica em RESPOSTA, marcada na 1ª linha"
! grep -q "licao cortada" "$ST/licoes.md"; t $? "1.17: LIÇÃO de resposta parcial não é registrada"
nova; FAKE_MODO=print_timeout_sucesso run; [ $RC -eq 124 ] && head -n 1 "$T/resp.md" | grep -q "PARCIAL"; t $? "1.17: SUCCESS com print timeout no stderr não passa por completo (rc=$RC)"
nova; F0=$(fallbacks); FAKE_MODO=print_timeout_negou run; [ $RC -eq 124 ] && ! grep -q "headless negou" "$T/out.txt" "$T/err.txt"; t $? "1.17: tempo esgotado vem antes de ferramenta negada (rc=$RC)"
[ "$(grep -c '^---$' "$T/args.log")" = 1 ] && [ "$(fallbacks)" = "$F0" ]; t $? "1.17: print timeout não dispara a troca de modelo por cota"

# tempo esgotado: morto pelo wrapper, sem JSON
trava87() { AGY_MARGEM=0 AGY_KILL=1 FAKE_MODO=trava run --timeout 1 "$@"; }
printf 'resposta antiga\n' > "$T/resp.md"
nova; trava87; [ $RC -eq 124 ] && ! grep -q -- "--resume" "$T/err.txt"; t $? "1.17: agy morto sem JSON sai 124, sem inventar --resume (rc=$RC)"
[ ! -s "$T/resp.md" ]; t $? "1.17: sem parcial, RESPOSTA fica vazia (não sobra a anterior)"
nova; trava87 --resume conv-antiga; [ $RC -eq 124 ] && grep -q -- "--resume conv-antiga" "$T/err.txt"; t $? "1.17: morto numa thread retomada sugere o id já conhecido (rc=$RC)"

# ferramenta negada
nova; FAKE_MODO=negou_sucesso run; [ $RC -eq 69 ] && grep -q "headless negou" "$T/out.txt" && grep -q "lista de arquivos" "$T/err.txt" && grep -q "NÃO rode comandos nem use subagentes" "$T/err.txt"; t $? "1.17: SUCCESS vazio com ferramenta negada sai 69 com o que fazer (rc=$RC)"

# autoaprimorar.sh: 69 refaz embutido; tempo esgotado não refaz nem vira proposta
printf 'negou_sucesso\nok\n' > "$T/seq.txt"; U0=$(usos)
FAKE_SEQ="$T/seq.txt" bash "$REF/autoaprimorar.sh" --force >"$T/auto.out" 2>"$T/auto.err"; RC=$?
[ $RC -eq 2 ] && [ "$(usos)" = "$((U0+2))" ]; t $? "1.17: autoaprimorar refaz com --embutir depois de 69 (rc=$RC)"
U0=$(usos); FAKE_MODO=print_timeout bash "$REF/autoaprimorar.sh" --force >"$T/auto.out" 2>"$T/auto.err"; RC=$?
[ $RC -eq 1 ] && [ "$(usos)" = "$((U0+1))" ] && ! grep -q "^PROPOSTA: " "$T/auto.out" && grep -qi "incompleta" "$T/auto.out"; t $? "1.17: autoaprimorar com resposta parcial não refaz nem anuncia proposta (rc=$RC)"

# --cego
# (v1.17.1) com --projeto, o --cego isola sozinho: não retoma a conversa, não leva a cápsula e não vira a conversa do projeto
AVC="REVISÃO CEGA"; PJ="$ST/projetos/cego-usado.json"; conv87() { python -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8'))['conversation_id'])" "$(cpm "$PJ")"; }
run --cego; [ $RC -eq 0 ]; t $? "1.17.1: --cego sem projeto funciona (rc=$RC)"
nova; run --cego --resume abc-1; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && grep -q -- "--cego" "$T/err.txt"; t $? "1.17.1: --cego com --resume é recusado sem chamar o agy (rc=$RC)"
FAKE_CONV=conv-antiga run --projeto cego-usado; python "$REF/projetos.py" resumir cego-usado "opiniao-do-claude" >/dev/null 2>&1; C1="$(conv87)"
for x in "" --novo; do
  nova; FAKE_CONV=conv-cega run --cego --projeto cego-usado $x
  [ $RC -eq 0 ] && grep -qF -- "$AVC" "$T/args.log" && ! grep -q "opiniao-do-claude" "$T/args.log" && ! grep -qx "ARG:-r" "$T/args.log"; t $? "1.17.1: --cego $x não leva o resumo nem retoma a conversa (rc=$RC)"
  [ -n "$C1" ] && [ "$(conv87)" = "$C1" ]; t $? "1.17.1: --cego $x não troca a conversa do projeto"
done
nova; FAKE_CONV=conv-cega run --projeto cego-usado --resume conv-cega
[ $RC -eq 0 ] && grep -qx "ARG:conv-cega" "$T/args.log" && [ "$(conv87)" = "$C1" ]; t $? "1.17.1: a 2ª rodada da revisão cega não troca a conversa do projeto (rc=$RC)"
nova; run --projeto cego-usado; grep -qx "ARG:$C1" "$T/args.log"; t $? "1.17.1: a chamada normal seguinte retoma a conversa do projeto"

# --editar sem alteração (worktree próprio, para rodar também no modo rápido)
R87="$T/repo87"; W87="$T/wt87"; AVE="sem alterar nenhum arquivo"
git init -q -b main "$R87" && printf '*.ign\n' > "$R87/.gitignore" && printf 'a\n' > "$R87/a.txt" && git -C "$R87" add . && git -C "$R87" -c user.name=t -c user.email=t@t commit -q -m init
git -C "$R87" worktree add -q -b auto/t87 "$W87" >/dev/null 2>&1; t $? "1.17: worktree de teste criado"
ed87() { nova; run --editar "$W87" "$@"; }
limpa87() { git -C "$W87" reset -q --hard main; git -C "$W87" clean -fdxq; }
ed87; [ $RC -eq 0 ] && grep -q "$AVE" "$T/err.txt"; t $? "1.17: --editar sem alteração avisa e mantém 0 (rc=$RC)"
ed87 --allow '*.md'; [ $RC -eq 0 ] && grep -q "$AVE" "$T/err.txt"; t $? "1.17: idem com --allow (rc=$RC)"
ed87 --permitir-sujo; grep -q "$AVE" "$T/err.txt"; t $? "1.17: --permitir-sujo com worktree limpo também avisa"
FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$W87/resposta.txt" --editar "$W87" >/dev/null 2>"$T/err.txt"; grep -q "$AVE" "$T/err.txt"; t $? "1.17: RESPOSTA dentro do worktree não conta como alteração"; limpa87
for c in 'echo x > novo.txt' 'echo b > a.txt' 'rm a.txt' 'echo x > z.ign' 'git -c user.name=t -c user.email=t@t commit -q --allow-empty -m x'; do
  FAKE_CMD="$c" FAKE_MODO=roda ed87; [ $RC -eq 0 ] && ! grep -q "$AVE" "$T/err.txt"; t $? "1.17: --editar com '$c' não avisa (rc=$RC)"; limpa87
done
H87="$(git -C "$W87" rev-parse --short=12 HEAD)"; FAKE_CMD='echo x > c.txt; git add c.txt; git -c user.name=t -c user.email=t@t commit -q -m x' FAKE_MODO=roda ed87
[ $RC -eq 0 ] && grep -q "HEAD mudou" "$T/err.txt" && grep -q "git diff $H87" "$T/err.txt"; t $? "1.17.1: commit do agy sem --allow avisa e diz como ver (rc=$RC)"; limpa87
printf 'pendente\n' > "$W87/antes.txt"; ed87 --permitir-sujo; [ $RC -eq 0 ] && ! grep -q "$AVE" "$T/err.txt"; t $? "1.17: alterações anteriores à chamada: não avisa (rc=$RC)"; limpa87
FAKE_MODO=recusa ed87; [ $RC -eq 3 ] && ! grep -q "$AVE" "$T/err.txt"; t $? "1.17: em falha vale o código, sem o aviso extra (rc=$RC)"
FAKE_MODO=print_timeout ed87; [ $RC -eq 124 ] && grep -q -- "--permitir-sujo" "$T/err.txt"; t $? "1.17: 124 no --editar lembra do --permitir-sujo (rc=$RC)"
FAKE_MODO=corrompe_git ed87; [ $RC -eq 0 ] && ! grep -q "$AVE" "$T/err.txt"; t $? "1.17: sem --allow, git quebrado não vira 68 (rc=$RC)"
rm -rf "$W87"; git -C "$R87" worktree prune

# stdin vazio e sem OLDPWD, nos dois modos
git -C "$R87" worktree add -q -f "$W87" auto/t87 >/dev/null 2>&1
mkdir -p "$T/segredo87"
for m in plan editar; do
  A87=(); [ "$m" = editar ] && A87=(--editar "$W87")
  nova; ( cd "$T/segredo87" && printf 'vazou\n' | FAKE_STDIN=1 FAKE_LOG="$T/args.log" OLDPWD="$T/segredo87" bash "$W" "$T/pedido.md" "$T/resp.md" ${A87[@]+"${A87[@]}"} >/dev/null 2>&1 ); RC=$?
  [ $RC -eq 0 ] && grep -q '^CWD:' "$T/args.log" && ! grep -q '^STDIN:' "$T/args.log"; t $? "1.17: agy ($m) não herda a entrada padrão (rc=$RC)"
  ! grep -q 'OLDPWD\|segredo87' "$T/args.log"; t $? "1.17: agy ($m) não recebe OLDPWD"
done

# --help e agy-detalhes.md listam os códigos
bash "$W" --help | sed -n '/^Códigos de saída/,$p' > "$T/out.txt"
F1=""; F2=""
for c in 0 1 3 64 65 66 67 68 69 70 124 127; do
  grep -qE "(^ +|[.;] +)$c [a-zA-Z-]" "$T/out.txt" || F1="$F1 $c"
  grep -qE "^\| $c \|" "$SKILL/references/agy-detalhes.md" || F2="$F2 $c"
done
[ -z "$F1" ]; t $? "1.17: --help lista cada código de saída (faltam:$F1)"
[ -z "$F2" ]; t $? "1.17: agy-detalhes.md lista cada código de saída (faltam:$F2)"
grep -q "69 .*lista de arquivos.*NÃO rode comandos nem use subagentes" "$T/out.txt"; t $? "1.20.0: --help da saída 69 pede a lista de arquivos e proíbe subagentes"
for A in "$T/out.txt" "$SKILL/SKILL.md" "$SKILL/references/agy-detalhes.md"; do
  tr -d '`' < "$A" > "$T/sem-crase.txt"; F3=""
  for M in "se for cota, não repita" "se foi na conversa do --projeto, repita com --novo" "no --editar, revise antes o worktree e repita com --permitir-sujo" "grave-a em lista.txt numa pasta à parte"; do grep -qF -- "$M" "$T/sem-crase.txt" || F3="$F3 [$M]"; done
  [ -z "$F3" ]; t $? "1.21.0: ${A##*/} diz o mesmo nas saídas 1, 3, 65 e 69 (falta:$F3)"
done
