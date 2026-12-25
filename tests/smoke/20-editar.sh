# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# --editar, cópia congelada, --resume e limpeza de restos
# --editar
nova; run --editar "$T/nao-existe"; [ $RC -eq 64 ]; t $? "--editar pasta inexistente deve dar 64 (rc=$RC)"
mkdir -p "$T/pasta-comum"
run --editar "$T/pasta-comum"; [ $RC -eq 64 ]; t $? "--editar fora de worktree deve dar 64 (rc=$RC)"
REPO="$T/repo"; WT="$T/wt-auto"
git init -q -b main "$REPO" && git -C "$REPO" -c user.name=t -c user.email=t@t commit -q --allow-empty -m init
run --editar "$REPO"; [ $RC -eq 64 ]; t $? "--editar repositório principal (main) deve dar 64 (rc=$RC)"
git -C "$REPO" worktree add -q -b outro/ramo "$T/wt-outro" >/dev/null 2>&1
run --editar "$T/wt-outro"; [ $RC -eq 64 ]; t $? "--editar worktree de branch não auto/* deve dar 64 (rc=$RC)"
git -C "$REPO" worktree remove --force "$T/wt-outro" >/dev/null 2>&1
git -C "$REPO" worktree add -q -b auto/teste-smoke "$WT" >/dev/null 2>&1
mkdir -p "$WT/sub"; run --editar "$WT/sub"; [ $RC -eq 64 ]; t $? "--editar em subpasta do worktree deve dar 64 (rc=$RC)"
nova; U0=$(usos); run --editar "$WT" --nivel barato; [ $RC -eq 0 ]; t $? "--editar válido deve sair 0 (rc=$RC)"
grep -qx "ARG:accept-edits" "$T/args.log"; t $? "--editar usa accept-edits"
! grep -qx "ARG:plan" "$T/args.log"; t $? "--editar não usa plan"
grep -qx "ARG:--add-dir" "$T/args.log"; t $? "--editar passa --add-dir"
! grep -q "dangerously" "$T/args.log"; t $? "--editar sem --dangerously-skip-permissions"
WTM="$(cd "$WT" && pwd)"; grep -q "^CWD:$WTM$" "$T/args.log"; t $? "--editar roda com cwd = worktree"
[ "$(usos)" = "$((U0+1))" ]; t $? "--editar registra 1 linha de uso"
# cópia congelada: o agy sobrescreve o wrapper durante --editar e a chamada termina bem
nova; U0=$(usos); rm -f "$T/resp.md"; FAKE_MODO=sobrescreve_wrapper FAKE_WRAPPER="$W" run --editar "$WT" --nivel barato
[ $RC -eq 0 ]; t $? "--editar com wrapper sobrescrito pelo agy sai 0 (rc=$RC)"
grep -q "ok" "$T/resp.md"; t $? "--editar congelado salva a resposta"
[ "$(usos)" = "$((U0+1))" ]; t $? "--editar congelado registra no uso.jsonl original"
[ -d "$ST/.tmp" ] && [ "$(congeladas)" = 0 ]; t $? "cópia congelada é removida"
cp "$SKILL/references/agy_call.sh" "$W"; FAKE_MODO=ok
tail -n 1 "$ST/uso.jsonl" | MSYS_NO_PATHCONV=1 python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('nivel')=='barato' and d.get('modo')=='accept-edits' and d.get('editar')==sys.argv[1], (d, sys.argv[1])" "$(cpm "$WTM")"; t $? "telemetria --editar --nivel barato: nivel=barato, modo=accept-edits, editar=worktree"
nova; run --editar "$WT"; [ $RC -eq 0 ]; t $? "--editar sem --nivel deve sair 0 (rc=$RC)"
tail -n 1 "$ST/uso.jsonl" | MSYS_NO_PATHCONV=1 python -c "import sys,json;d=json.loads(sys.stdin.read());assert d.get('nivel')=='' and d.get('modo')=='accept-edits' and d.get('editar')==sys.argv[1], (d, sys.argv[1])" "$(cpm "$WTM")"; t $? "telemetria --editar sem --nivel: nivel='', modo=accept-edits, editar=worktree"
nova; run --editar "$WT" --nivel orquestrado; [ $RC -eq 0 ] && grep -xA1 -- "ARG:--settings" "$T/args.log" | grep -q '"planner":"gemini-4-neon-high","executor":"gemini-helium-high"' && grep -qx "ARG:gemini-pro-orchestrator-neon" "$T/args.log" && ! grep -q "só o planejador" "$T/err.txt"; t $? "--editar com --nivel orquestrado manda a dupla, sem aviso (rc=$RC)"
# --editar combinado com --projeto: cópia congelada lê e grava estado no references/ original via AGY_REF_ORIG
python "$REF/projetos.py" resumir p-edit "Resumo edit congelado" >/dev/null 2>&1; t $? "projetos.py resumir p-edit sai 0"
nova; run --editar "$WT" --projeto p-edit --nivel barato; [ $RC -eq 0 ]; t $? "--editar + --projeto 1ª chamada sai 0 (rc=$RC)"
grep -q "Resumo edit congelado" "$T/args.log"; t $? "--editar + --projeto lê cápsula do references/ original"
python -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert d["usos"]==1 and d["trocas"]==1 and d["conversation_id"]=="fake-1",d' "$ST/projetos/p-edit.json"; t $? "--editar + --projeto grava estado em references/projetos/ original"
[ -d "$ST/.tmp" ] && [ "$(congeladas)" = 0 ]; t $? "--editar + --projeto remove cópia congelada"
nova; run --editar "$WT" --projeto p-edit --nivel barato; [ $RC -eq 0 ]; t $? "--editar + --projeto 2ª chamada sai 0 (rc=$RC)"
grep -qx "ARG:-r" "$T/args.log" && grep -qx "ARG:fake-1" "$T/args.log"; t $? "--editar + --projeto retoma -r fake-1 do references/ original"
python -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert d["usos"]==2 and d["trocas"]==2,d' "$ST/projetos/p-edit.json"; t $? "--editar + --projeto incrementa usos/trocas no references/ original"
run --editar "$WT" --model claude-opus-4; [ $RC -eq 64 ]; t $? "--editar mantém bloqueio de claude-* (rc=$RC)"
run --editar "$WT" --add-dir "$REPO"; [ $RC -eq 64 ]; t $? "--editar com --add-dir deve dar 64 (rc=$RC)"
run --add-dir "$REPO" --editar "$WT"; [ $RC -eq 64 ]; t $? "--add-dir antes de --editar deve dar 64 (rc=$RC)"
bash "$W" "$T/grande.md" "$T/r.md" --editar "$WT" >/dev/null 2>&1; RC=$?; [ $RC -eq 65 ]; t $? "--editar mantém teto da linha de comando (rc=$RC)"

# C1: validação de --resume / conversation_id do projeto e 1ª linha começando com "-"
for v in "-x" "a b" 'a;b' 'a$b' '../x' 'a"b'; do
  nova; U0=$(usos); run --resume "$v"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && [ "$(usos)" = "$U0" ]; t $? "--resume '$v' inválido: 64, sem agy e sem uso (rc=$RC)"
done
nova; run --resume "abc-123-DEF"; [ $RC -eq 0 ]; t $? "--resume válido sai 0 (rc=$RC)"
grep -qx "ARG:abc-123-DEF" "$T/args.log"; t $? "--resume válido repassado ao agy"
python - "$ST/projetos/p-edit.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8")); d["conversation_id"] = "-evil"
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"))
PY
nova; run --projeto p-edit; [ $RC -eq 0 ] && ! grep -q -- "-evil" "$T/args.log" && ! grep -qx "ARG:-r" "$T/args.log"; t $? "conversation_id do projeto inválido é descartado: thread nova, nunca chega ao agy (rc=$RC)"
printf -- '-opcao-falsa\nresto\n' > "$T/pedido-dash.md"
nova; FAKE_LOG="$T/args.log" bash "$W" "$T/pedido-dash.md" "$T/resp.md" >"$T/out.txt" 2>"$T/err.txt"; RC=$?
[ $RC -eq 0 ]; t $? "pedido com 1ª linha '-' sai 0 (rc=$RC)"
grep -q "começando com -" "$T/err.txt"; t $? "pedido com 1ª linha '-' avisa no stderr"
! grep -q '^ARG:-opcao-falsa' "$T/args.log"; t $? "pedido com 1ª linha '-' não vai ao agy como opção"
grep -q '^ARG:Pedido: -opcao-falsa' "$T/args.log"; t $? "pedido com 1ª linha '-' recebe prefixo neutro"

# C2: --editar endurecido
run --editar ""; [ $RC -eq 64 ]; t $? "--editar vazio deve dar 64 (rc=$RC)"
run --editar "$WT" --editar "$WT"; [ $RC -eq 64 ]; t $? "--editar repetido deve dar 64 (rc=$RC)"
# caminho com .. e symlink resolvem para a raiz canônica do worktree
nova; run --editar "$WT/sub/.."; [ $RC -eq 0 ]; t $? "--editar com .. que resolve à raiz do worktree sai 0 (rc=$RC)"
if ln -s "$WT" "$T/link-wt" 2>/dev/null && [ -L "$T/link-wt" ]; then
  nova; run --editar "$T/link-wt"; [ $RC -eq 0 ]; t $? "--editar via symlink canonicalizado sai 0 (rc=$RC)"
  grep -q "^CWD:$WTM$" "$T/args.log"; t $? "--editar via symlink roda no caminho canônico"
fi
# AGY_CONGELADO/AGY_REF_ORIG herdados do ambiente são ignorados
mkdir -p "$T/falso-ref"
nova; U0=$(usos); AGY_CONGELADO=1 AGY_REF_ORIG="$T/falso-ref" run; [ $RC -eq 0 ]; t $? "AGY_CONGELADO/AGY_REF_ORIG herdados: chamada sai 0 (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ] && [ ! -e "$T/falso-ref/uso.jsonl" ] && [ ! -d "$T/falso-ref/.tmp" ]; t $? "AGY_REF_ORIG herdado é ignorado (uso vai ao REF real)"
nova; U0=$(usos); AGY_CONGELADO=1 AGY_TOKEN=x AGY_REF_ORIG="$T/falso-ref" run --editar "$WT"; [ $RC -eq 0 ]; t $? "token herdado falso com --editar sai 0 (rc=$RC)"
[ "$(usos)" = "$((U0+1))" ] && [ ! -e "$T/falso-ref/uso.jsonl" ]; t $? "token herdado falso é ignorado (uso vai ao REF real)"
# limpeza de restos > 24 h
mkdir -p "$ST/.tmp" && mkdir -p "$ST/.tmp/congelado-velho" "$ST/.tmp/congelado-novo"
: > "$ST/.tmp/111-222.json"; : > "$ST/.tmp/111-222.prompt"; : > "$ST/.tmp/outro.txt"
touch -d "3 days ago" "$ST/.tmp/congelado-velho" "$ST/.tmp/111-222.json" "$ST/.tmp/111-222.prompt" "$ST/.tmp/outro.txt"
: > "$ST/.tmp/333-444.json"
run; [ $RC -eq 0 ]; t $? "chamada com restos antigos sai 0 (rc=$RC)"
[ ! -e "$ST/.tmp/congelado-velho" ] && [ ! -e "$ST/.tmp/111-222.json" ] && [ ! -e "$ST/.tmp/111-222.prompt" ]; t $? "limpeza remove congelado-* e ID.* com mais de 24 h"
[ ! -d "$REF/.tmp" ]; t $? "v1.15.1: restos e cópias congeladas nunca ficam em references/.tmp da skill"
[ -d "$ST/.tmp/congelado-novo" ] && [ -e "$ST/.tmp/333-444.json" ] && [ -e "$ST/.tmp/outro.txt" ]; t $? "limpeza preserva restos recentes e arquivos alheios"
rm -rf "$ST/.tmp/congelado-novo" "$ST/.tmp/333-444.json" "$ST/.tmp/outro.txt"

