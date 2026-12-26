# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# --help/--seco, correções do juiz, plugin, uso.jsonl malformado, --add-dir
# C3: --help e --seco
nova; U0=$(usos); bash "$W" --help >"$T/h.txt" 2>"$T/h.err"; RC=$?; [ $RC -eq 0 ] && [ ! -s "$T/args.log" ] && [ "$(usos)" = "$U0" ]; t $? "--help sai 0 sem agy e sem uso (rc=$RC)"
grep -q "rapida" "$T/h.txt" && grep -q "completa" "$T/h.txt" && grep -q -- "--seco" "$T/h.txt" && grep -q -- "--editar DIR" "$T/h.txt"; t $? "--help lista sinônimos rapida/completa, --seco e --editar"
bash "$W" "$T/pedido.md" "$T/resp.md" --help >/dev/null 2>&1; RC=$?; [ $RC -eq 0 ]; t $? "--help depois dos argumentos também sai 0 (rc=$RC)"
(unset AGY_STATE_DIR; bash "$W" --help >/dev/null 2>&1); RC=$?; [ $RC -eq 0 ]; t $? "--help sem AGY_STATE_DIR definido sai 0 (set -u no heredoc) (rc=$RC)"
nova; U0=$(usos); P0="$(cat "$ST/projetos/p-edit.json")"; rm -f "$T/resp.md"
run --seco --nivel caro --resume abc-1 --web; [ $RC -eq 0 ] && [ ! -s "$T/args.log" ] && [ "$(usos)" = "$U0" ] && [ ! -e "$T/resp.md" ]; t $? "--seco sai 0 sem agy, sem uso e sem RESPOSTA (rc=$RC)"
grep -q "modelo=gemini-4-neon-xhigh" "$T/out.txt" && grep -q "timeout=600s" "$T/out.txt" && grep -q "modo=plan" "$T/out.txt" && grep -q "resume=abc-1" "$T/out.txt" && grep -Eq "linha_de_comando=~[0-9]+" "$T/out.txt"; t $? "--seco mostra modelo, timeout, modo, resume e tamanho"
python - "$ST/projetos/p-edit.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8")); d["conversation_id"] = "fake-1"
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"))
PY
P0="$(cat "$ST/projetos/p-edit.json")"
run --seco --projeto p-edit; [ $RC -eq 0 ] && [ "$(cat "$ST/projetos/p-edit.json")" = "$P0" ] && [ "$(usos)" = "$U0" ]; t $? "--seco com --projeto não altera projetos nem uso (rc=$RC)"
run --seco --editar "$WT"; [ $RC -eq 0 ] && grep -q "modo=accept-edits" "$T/out.txt" && [ "$(usos)" = "$U0" ]; t $? "--seco com --editar mostra accept-edits e não registra (rc=$RC)"
run --seco --model claude-opus-4; [ $RC -eq 64 ]; t $? "--seco mantém bloqueio de claude-* (rc=$RC)"
run --seco --resume "-x"; [ $RC -eq 64 ]; t $? "--seco mantém validação de --resume (rc=$RC)"
bash "$W" "$T/grande.md" "$T/r.md" --seco >/dev/null 2>&1; RC=$?; [ $RC -eq 65 ]; t $? "--seco mantém teto 65 (rc=$RC)"

# Correções do juiz (c5-agy-C)
# 1) GIT_DIR/GIT_WORK_TREE herdados não podem burlar --editar
GDWT="$(git -C "$WT" rev-parse --absolute-git-dir | tr -d '\r')"
nova; GIT_DIR="$GDWT" GIT_WORK_TREE="$T/pasta-comum" run --editar "$T/pasta-comum"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "GIT_DIR+GIT_WORK_TREE herdados não burlam --editar (rc=$RC)"
nova; GIT_DIR="$GDWT" GIT_WORK_TREE="$REPO" run --editar "$REPO"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "GIT_DIR+GIT_WORK_TREE herdados não burlam --editar no repo principal (rc=$RC)"
nova; GIT_DIR="$T/lixo-git" GIT_WORK_TREE="$T/pasta-comum" run --editar "$WT"; [ $RC -eq 0 ]; t $? "GIT_DIR lixo herdado não quebra --editar legítimo (rc=$RC)"
# 2) cd -P -- : pasta chamada -L no cwd não vira $HOME
mkdir -p "$T/cwd-dash/-L" "$T/cwd-dash/-x"
nova; ( cd "$T/cwd-dash" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --editar -L >"$T/out.txt" 2>"$T/err.txt" ); RC=$?; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "--editar -L (pasta -L no cwd) dá 64 sem agy (rc=$RC)"
nova; ( cd "$T/cwd-dash" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --add-dir -x >"$T/out.txt" 2>"$T/err.txt" ); RC=$?; [ $RC -eq 0 ] && grep -q "^ARG:.*/-x$" "$T/args.log"; t $? "--add-dir -x resolve a pasta -x do cwd (rc=$RC)"
# 3) cópia congelada: forjada fora do REF é ignorada, token apagado, nada de AGY_* no ambiente do agy
mkdir -p "$REF/.tmp/congelado-forja"; cp "$REF/agy_call.sh" "$REF/registrar.py" "$REF/projetos.py" "$REF/.tmp/congelado-forja/"; printf 'tok' > "$REF/.tmp/congelado-forja/.token"
mkdir -p "$T/falso-ref2"; nova
AGY_CONGELADO=1 AGY_TOKEN=tok AGY_REF_ORIG="$T/falso-ref2" bash "$REF/.tmp/congelado-forja/agy_call.sh" "$T/pedido.md" "$T/resp.md" --nivel barato >/dev/null 2>&1; RC=$?
[ ! -e "$T/falso-ref2/.tmp" ] && [ ! -e "$T/falso-ref2/uso.jsonl" ]; t $? "cópia forjada com AGY_REF_ORIG fora do REF não toca a pasta alvo (rc=$RC)"
[ ! -e "$REF/.tmp/congelado-forja/.token" ]; t $? ".token é apagado logo após a validação"
rm -rf "$REF/.tmp/congelado-forja"
nova; run --editar "$WT" --nivel barato; [ $RC -eq 0 ] && ! grep -q "^ENV:" "$T/args.log"; t $? "agy não recebe AGY_CONGELADO/AGY_REF_ORIG/AGY_TOKEN no ambiente (rc=$RC)"
# 4) --seco valida AGY_MARGEM/AGY_KILL e não congela
AGY_KILL=0 run --seco; [ $RC -eq 64 ]; t $? "AGY_KILL=0 --seco dá 64 (rc=$RC)"
AGY_MARGEM=x run --seco; [ $RC -eq 64 ]; t $? "AGY_MARGEM inválido com --seco dá 64 (rc=$RC)"
mv "$REF/projetos.py" "$REF/projetos.py.bak"
run --seco --editar "$WT"; [ $RC -eq 0 ]; t $? "--editar --seco não cria cópia congelada (rc=$RC)"
run --editar "$WT"; [ $RC -eq 1 ]; t $? "--editar sem --seco ainda congela (controle, rc=$RC)"
mv "$REF/projetos.py.bak" "$REF/projetos.py"
# 5) --model sem injeção de opção
nova; run --model --dangerously-skip-permissions; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "--model começando por - dá 64 (rc=$RC)"
run --model "a b"; [ $RC -eq 64 ]; t $? "--model com espaço dá 64 (rc=$RC)"
run --model 'x;y'; [ $RC -eq 64 ]; t $? "--model com ; dá 64 (rc=$RC)"
nova; run --model gemini-4-neon-low; [ $RC -eq 0 ]; t $? "--model válido continua aceito (rc=$RC)"
# 6) ASCII nos ids, validação antes de 'retomando', --help só como opção, cat --
run --resume "ação"; [ $RC -eq 64 ]; t $? "--resume com acentos dá 64 (rc=$RC)"
python - "$ST/projetos/p-edit.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8")); d["conversation_id"] = "-evil"
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"))
PY
nova; run --projeto p-edit; ! grep -q "retomando" "$T/err.txt" && ! grep -q -- "-evil" "$T/args.log"; t $? "conversation_id inválido do projeto não imprime 'retomando' nem chega ao agy (rc=$RC)"
python - "$ST/projetos/p-edit.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8")); d["conversation_id"] = "fake-1"
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"))
PY
nova; run --projeto -h; [ $RC -eq 0 ] && ! grep -q "Níveis" "$T/out.txt"; t $? "--projeto -h usa -h como nome, não mostra ajuda (rc=$RC)"
run --model --help; [ $RC -eq 64 ] && ! grep -q "Níveis" "$T/out.txt"; t $? "--model --help não mostra ajuda (rc=$RC)"
printf '[CLAUDE→GEMINI] arquivo -n\n' > "$T/cwd-dash/-n"
nova; ( cd "$T/cwd-dash" && FAKE_LOG="$T/args.log" bash "$W" -n "$T/resp.md" >"$T/out.txt" 2>"$T/err.txt" </dev/null ); RC=$?; [ $RC -eq 0 ] && grep -q "arquivo -n" "$T/args.log"; t $? "pedido chamado -n é lido com cat -- (rc=$RC)"

# uso: sem argumentos
bash "$W" >"$T/o.txt" 2>"$T/e.txt"; RC=$?; [ $RC -eq 64 ]; t $? "sem args deve dar 64 (rc=$RC)"
grep -q -- "--editar DIR" "$T/e.txt"; t $? "uso lista --editar"
# timeout com SIGKILL de segurança: um só ponto de chamada (chamar), usado com e sem --editar
[ "$(grep -c 'timeout -k "$AGY_KILL"' "$W")" = 1 ] && [ "$(grep -c 'chamar; COD=' "$W")" = 3 ]; t $? "a chamada, a repetida e a de reserva usam timeout -k"
# SKILL.md: caminho do plugin
! grep -q "skills-parceria-gemini/antigravity" "$SKILL/SKILL.md"; t $? "SKILL.md sem caminho de instalação antigo"
grep -q "agy plugin install .*plugins/parceiro-do-claude-antigravity" "$SKILL/references/agy-detalhes.md"; t $? "agy-detalhes.md aponta o plugin do repo"
# uso.jsonl malformado não derruba o autoaprimorar
printf '%s\n' '[1,2]' '{"quando":"2999-01-01T00:00:00"}' '{"quando":"2999-01-01T00:00:01","modelo":"m","segundos":"x"}' > "$ST/uso.jsonl"
python "$REF/autoaprimorar.py" --status >"$T/aa.txt" 2>"$T/aa.err"; RC=$?
[ $RC -eq 0 ]; t $? "autoaprimorar --status com uso.jsonl malformado sai 0 (rc=$RC)"
grep -q "Uso:" "$T/aa.txt"; t $? "autoaprimorar imprime Uso:"
! grep -q Traceback "$T/aa.err"; t $? "sem Traceback"
rm -f "$ST/uso.jsonl"
# resumo por nivel/modo: agrupa, soma tokens (top-level ou usage), '?' para chaves ausentes, pula malformadas
printf '%s\n' '{"nivel":"barato","modo":"plan","usage":{"total_tokens":10}}' '{"nivel":"barato","modo":"plan","tokens":5}' '{"modo":"plan","usage":{}}' 'lixo {' '[1]' > "$ST/uso.jsonl"
python "$REF/autoaprimorar.py" --status >"$T/aa.txt" 2>"$T/aa.err"; RC=$?
[ $RC -eq 0 ]; t $? "--status com resumo por nivel/modo sai 0 (rc=$RC)"
grep -qF "  nivel=barato modo=plan: 2 usos, 15 tokens" "$T/aa.txt"; t $? "resumo soma tokens de tokens e usage.total_tokens"
grep -qF "  nivel=? modo=plan: 1 usos, tokens ausentes" "$T/aa.txt"; t $? "chave ausente conta como '?' e sem tokens fica 'tokens ausentes'"
rm -f "$ST/uso.jsonl"
# chaves só com espaços viram '?'; tokens negativos/booleanos não contam; marcador parcial
printf '%s\n' '{"nivel":"  ","modo":" plan ","tokens":10}' '{"nivel":"?","modo":"plan","tokens":-3}' '{"nivel":"?","modo":"plan","tokens":true}' > "$ST/uso.jsonl"
python "$REF/autoaprimorar.py" --status >"$T/aa.txt" 2>"$T/aa.err"; RC=$?
[ $RC -eq 0 ]; t $? "--status com chaves em branco sai 0 (rc=$RC)"
grep -qF "  nivel=? modo=plan: 3 usos, 10 tokens (parcial: 2 sem tokens)" "$T/aa.txt"; t $? "chave em branco vira '?', tokens negativos/booleanos ignorados, marcador parcial"
rm -f "$ST/uso.jsonl"
printf '%s\n' '{"nivel":"caro","modo":"plan","tokens":7}' '{"nivel":"caro","modo":"plan","usage":{}}' '{"nivel":"caro","modo":"plan","usage":{"total_tokens":3}}' '{"nivel":"caro","modo":"plan","usage":{}}' > "$ST/uso.jsonl"
python "$REF/autoaprimorar.py" --status >"$T/aa.txt" 2>"$T/aa.err"
grep -qF "  nivel=caro modo=plan: 4 usos, 10 tokens (parcial: 2 sem tokens)" "$T/aa.txt"; t $? "grupo parcial mostra '(parcial: N sem tokens)'"
rm -f "$ST/uso.jsonl"
# --add-dir relativo vira caminho absoluto
mkdir -p "$T/rel-dir"
nova; ( cd "$T" && FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" --add-dir "rel-dir" --nivel barato ) >/dev/null 2>&1; RC=$?
[ $RC -eq 0 ]; t $? "--add-dir relativo deve sair 0 (rc=$RC)"
REL_ABS="$(cd "$T/rel-dir" && pwd)"; command -v cygpath >/dev/null 2>&1 && REL_ABS="$(cygpath -m "$REL_ABS")"
grep -qxF "ARG:$REL_ABS" "$T/args.log"; t $? "--add-dir relativo vira caminho absoluto"

