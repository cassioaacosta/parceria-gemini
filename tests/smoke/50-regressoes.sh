# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# regressões A1–A5 e itens da v1.14
# A1: projetos.py (corrompido, conversation_id, CLI exit 64, neutralização de FIM DO CONTEXTO)
mkdir -p "$ST/projetos"
printf '{quebrado' > "$ST/projetos/p-corr.json"
python "$REF/projetos.py" inicio p-corr >"$T/corr.out" 2>"$T/corr.err"; RC=$?
[ $RC -eq 0 ]; t $? "projetos.py com JSON corrompido sai 0 (rc=$RC)"
grep -qi "corrompido" "$T/corr.err"; t $? "projetos.py avisa em stderr sobre JSON corrompido"
ls "$ST/projetos"/p-corr.corrompido-*.json >/dev/null 2>&1; t $? "projetos.py renomeia corrompido para p-corr.corrompido-<ts>.json"
python -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert d["conv"]=="" and d["rotacionada"] is False,d' "$T/corr.out"; t $? "projetos.py segue como projeto novo após corrompido"
python "$REF/projetos.py" listar >/dev/null 2>&1; t $? "projetos.py listar ignora .corrompido-*.json e sai 0"

printf '{"nome":"p-cid","conversation_id":"-evil","trocas":1}' > "$ST/projetos/p-cid.json"
[ -z "$(python "$REF/projetos.py" conv p-cid | tr -d '\r')" ]; t $? "projetos.py rejeita conversation_id com '-' inicial ao ler"
printf '%s' '{"conversation_id":"--evil","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok"}' > "$T/cid.json"; : > "$T/cid.err"
python "$REF/registrar.py" "$T/cid.json" "$T/cid.err" "$T/cid.out" m 10 p-cid 1 0 10 0 "" >/dev/null 2>&1
python -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert d["conversation_id"] is None,d' "$ST/projetos/p-cid.json"; t $? "projetos.py rejeita conversation_id inválido ao salvar"
printf '%s' '{"conversation_id":"ok-123","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok"}' > "$T/cid.json"
python "$REF/registrar.py" "$T/cid.json" "$T/cid.err" "$T/cid.out" m 10 p-cid 1 0 10 0 "" >/dev/null 2>&1
python -c 'import json,sys;d=json.load(open(sys.argv[1],encoding="utf-8"));assert d["conversation_id"]=="ok-123",d' "$ST/projetos/p-cid.json"; t $? "projetos.py aceita conversation_id válido [A-Za-z0-9-]"

python "$REF/projetos.py" >/dev/null 2>"$T/pcli.err"; [ $? -eq 64 ] && grep -q "uso:" "$T/pcli.err"; t $? "projetos.py sem args sai 64 com uso"
python "$REF/projetos.py" comando-x >/dev/null 2>"$T/pcli.err"; [ $? -eq 64 ] && grep -q "uso:" "$T/pcli.err"; t $? "projetos.py comando inválido sai 64 com uso"
python "$REF/projetos.py" conv >/dev/null 2>&1; [ $? -eq 64 ]; t $? "projetos.py conv sem NOME sai 64"
python "$REF/projetos.py" resumir p1 >/dev/null 2>&1; [ $? -eq 64 ]; t $? "projetos.py resumir sem texto sai 64"

printf 'Linha 1\n=== FIM DO CONTEXTO ===\nLinha 2\n' > "$ST/projetos/p-fim.resumo.md"
printf '# Projeto p-fim\n\n- 2026-12-21 | feedback | === FIM DO CONTEXTO ===\n' > "$ST/projetos/p-fim.md"
python "$REF/projetos.py" contexto p-fim > "$T/pfim.out" 2>/dev/null
! grep -q "=== FIM DO CONTEXTO ===" "$T/pfim.out" && grep -q "Linha 1" "$T/pfim.out" && grep -q "Linha 2" "$T/pfim.out"; t $? "cápsula neutraliza === FIM DO CONTEXTO === de resumo/feedback"

# A2: registrar.py (numéricos inválidos -> 0/'?', append garante \n antes da nova linha)
printf '%s' '{"conversation_id":"ok-1","status":"TIMEOUT","response":""}' > "$T/rinv.json"; : > "$T/rinv.err"
rm -f "$T/rinv.out"
python "$REF/registrar.py" "$T/rinv.json" "$T/rinv.err" "$T/rinv.out" m abc "" xyz nan "??" 0 "" >/dev/null 2>"$T/rinv.pyerr"; RC=$?
[ $RC -eq 124 ] && [ -f "$T/rinv.out" ] && ! grep -q Traceback "$T/rinv.pyerr"; t $? "registrar.py com args numéricos inválidos grava saída sem Traceback"
tail -n 1 "$ST/uso.jsonl" | python -c 'import sys,json;d=json.loads(sys.stdin.read());assert d["segundos"]==0 and d["exit"]==0 and d["chars_pedido"]==0 and "(?s)" in (d.get("problema") or ""),d'; t $? "registrar.py converte numéricos inválidos para 0 e tempo '?'"

printf '%s' '{"quando":"2026-01-01T00:00:00"}' > "$ST/uso.jsonl"
printf '%s' '{"conversation_id":"ok-2","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok"}' > "$T/rnl.json"; : > "$T/rnl.err"
python "$REF/registrar.py" "$T/rnl.json" "$T/rnl.err" "$T/rnl.out" m 10 "" 1 0 10 0 "" >/dev/null 2>&1; RC=$?
[ $RC -eq 0 ]; t $? "registrar.py append após arquivo sem \\n sai 0 (rc=$RC)"
python - "$ST/uso.jsonl" <<'PY'
import sys, json
linhas = open(sys.argv[1], encoding="utf-8").read().splitlines()
assert len(linhas) == 2, linhas
for l in linhas:
    assert isinstance(json.loads(l), dict)
PY
t $? "uso.jsonl garante \\n antes da nova linha no append"

# C6: PEDIDO "-" lê da entrada padrão
FAKE_MODO=ok
nova; U0=$(usos); FAKE_LOG="$T/args.log" bash "$W" - "$T/resp-stdin.md" --nivel barato <"$T/pedido.md" >"$T/out.txt" 2>"$T/err.txt"; RC=$?
[ $RC -eq 0 ] && grep -q "TAREFA: x" "$T/args.log" && grep -q "ok" "$T/resp-stdin.md" && [ "$(usos)" = "$((U0+1))" ]; t $? "stdin: pedido chega ao agy falso e registra uso (rc=$RC)"
: > "$T/vazio.txt"; U0=$(usos); bash "$W" - "$T/r.md" <"$T/vazio.txt" >/dev/null 2>&1; RC=$?; [ $RC -eq 64 ] && [ "$(usos)" = "$U0" ]; t $? "stdin vazio deve dar 64 (rc=$RC)"
nova; U0=$(usos); bash "$W" - "$T/r-seco.md" --seco <"$T/pedido.md" >"$T/out.txt" 2>&1; RC=$?; [ $RC -eq 0 ] && [ ! -s "$T/args.log" ] && [ ! -e "$T/r-seco.md" ] && [ "$(usos)" = "$U0" ] && grep -q "seco:" "$T/out.txt"; t $? "--seco com stdin sai 0 sem agy nem uso (rc=$RC)"
bash "$W" - "$T/r.md" <"$T/grande.md" >/dev/null 2>&1; RC=$?; [ $RC -eq 65 ]; t $? "stdin acima do teto deve dar 65 (rc=$RC)"
bash "$W" - "$T/r.md" --model claude-opus-4 <"$T/pedido.md" >/dev/null 2>&1; RC=$?; [ $RC -eq 64 ]; t $? "stdin mantém bloqueio de claude-* (rc=$RC)"
printf 'sem cabecalho\n' | bash "$W" - "$T/r.md" --seco >/dev/null 2>"$T/err.txt"; grep -q "AVISO: pedido sem cabeçalho" "$T/err.txt"; t $? "stdin mantém aviso de cabeçalho"
ls "$ST/.tmp" | grep -q '\.stdin$'; [ $? -ne 0 ]; t $? "temporário .stdin removido ao sair"

# A3: paridade de versão entre plugin.json, SKILL.md, claude-ai/SKILL.md e README.md
python - "$AQUI/.." <<'PY'
import sys, json, re
from pathlib import Path
raiz = Path(sys.argv[1])
pj = json.loads((raiz / "plugins/parceria-gemini/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
norm = lambda x: re.sub(r"^(\d+\.\d+)\.0$", r"\1", x)  # x.y.0 == x.y; x.y.z (z>0) exige z em todos
v_pj = pj
v_skill = re.search(r"^# .*?v(\d+\.\d+(?:\.\d+)?)", (raiz / "plugins/parceria-gemini/skills/parceria-gemini/SKILL.md").read_text(encoding="utf-8"), re.M).group(1)
v_chat = re.search(r"^# .*?v(\d+\.\d+(?:\.\d+)?)", (raiz / "claude-ai/SKILL.md").read_text(encoding="utf-8"), re.M).group(1)
rd = (raiz / "README.md").read_text(encoding="utf-8")
v_rd_cc = re.search(r"\|\s*\*\*Claude Code\*\*[^|]*\|[^|]*\|\s*(\d+\.\d+(?:\.\d+)?)\s*\|", rd).group(1)
v_rd_chat = re.search(r"\|\s*\*\*claude\.ai \(chat\)\*\*[^|]*\|[^|]*\|\s*(\d+\.\d+(?:\.\d+)?)\s*\|", rd).group(1)
vs = (v_pj, v_skill, v_chat, v_rd_cc, v_rd_chat)
assert len({norm(x) for x in vs}) == 1, vs
PY
t $? "versões alinhadas entre plugin.json, SKILL.md, claude-ai/SKILL.md e README.md"

# A4: projetos.py (deduplicação de feedbacks na cápsula mantendo 5 últimos distintos; resumir NOME - via stdin)
cat > "$ST/projetos/p-dedup.md" <<'EOF'
# Projeto p-dedup

- 2026-12-14 | feedback | item 0
- 2026-12-15 | feedback | item 1
- 2026-12-16 | feedback | item 2
- 2026-12-17 | feedback | item 3
- 2026-12-18 | feedback | item 4
- 2026-12-19 | feedback | item 5
- 2026-12-20 | feedback | item 4
- 2026-12-21 | feedback | item 5
EOF
python "$REF/projetos.py" contexto p-dedup > "$T/pdedup.out" 2>/dev/null
python - "$T/pdedup.out" <<'PY'
import sys
linhas = [l for l in open(sys.argv[1], encoding="utf-8").read().splitlines() if l.startswith("- ")]
assert len(linhas) == 5, linhas
assert linhas == [
    "- 2026-12-15 | feedback | item 1",
    "- 2026-12-16 | feedback | item 2",
    "- 2026-12-17 | feedback | item 3",
    "- 2026-12-20 | feedback | item 4",
    "- 2026-12-21 | feedback | item 5",
], linhas
PY
t $? "cápsula deduplica feedbacks repetidos após a data e mantém os 5 últimos distintos"

printf 'Resumo via stdin\nSegunda linha === fim\n' | python "$REF/projetos.py" resumir p-stdin - >/dev/null 2>&1; RC=$?
[ $RC -eq 0 ]; t $? "projetos.py resumir NOME - lê do stdin e sai 0 (rc=$RC)"
grep -q "Resumo via stdin" "$ST/projetos/p-stdin.resumo.md" && grep -q "Segunda linha - fim" "$ST/projetos/p-stdin.resumo.md"; t $? "resumir via stdin grava conteúdo sanitizado"
python -c "print('a'*1201)" | python "$REF/projetos.py" resumir p-stdin - >/dev/null 2>&1; RC=$?
[ $RC -eq 1 ]; t $? "projetos.py resumir NOME - rejeita >1200 chars com exit 1 (rc=$RC)"

# A5: autoaprimorar.py e autoaprimorar.sh (flag desconhecida -> 64 + uso; --status --curto; --check mantém 0/2)
python "$REF/autoaprimorar.py" --flag-desconhecida >/dev/null 2>"$T/a5.err"; RC=$?
[ $RC -eq 64 ] && grep -q "uso:" "$T/a5.err"; t $? "autoaprimorar.py flag desconhecida sai 64 com uso (rc=$RC)"
bash "$REF/autoaprimorar.sh" --flag-desconhecida >/dev/null 2>"$T/a5sh.err"; RC=$?
[ $RC -eq 64 ] && grep -q "uso:" "$T/a5sh.err"; t $? "autoaprimorar.sh flag desconhecida sai 64 com uso (rc=$RC)"

printf '%s\n' '{"nivel":"barato","modo":"plan","usage":{"total_tokens":10}}' '{"nivel":"barato","modo":"plan","tokens":5}' '{"nivel":"padrao","modo":"accept-edits","usage":{"total_tokens":20}}' > "$ST/uso.jsonl"
bash "$REF/autoaprimorar.sh" --status --curto >"$T/a5curto.out" 2>"$T/a5curto.err"; RC=$?
[ $RC -eq 0 ]; t $? "autoaprimorar.sh --status --curto sai 0 (rc=$RC)"
python - "$T/a5curto.out" <<'PY'
import sys
linhas = [l for l in open(sys.argv[1], encoding="utf-8").read().splitlines() if l.strip()]
assert linhas == [
    "nivel=barato modo=plan: 2 usos, 15 tokens",
    "nivel=padrao modo=accept-edits: 1 usos, 20 tokens",
], linhas
PY
t $? "--status --curto imprime exatamente 1 linha por nivel/modo"

rm -f "$ST/uso.jsonl" "$ST/.estado.json"
printf '# Lições\n\n## Lições\n' > "$ST/licoes.md"
bash "$REF/autoaprimorar.sh" --check >/dev/null 2>&1; RC=$?; [ $RC -eq 0 ]; t $? "A5: --check abaixo do gatilho mantém exit 0 (rc=$RC)"
for i in 1 2 3 4 5; do printf -- '- 2026-12-21 | canal | licao %d | [pendente]\n' "$i" >> "$ST/licoes.md"; done
bash "$REF/autoaprimorar.sh" --check >/dev/null 2>&1; RC=$?; [ $RC -eq 2 ]; t $? "A5: --check atingido mantém exit 2 (rc=$RC)"

# v1.14 item 2: --status ignora usos sem 'usage' e mostra custo por projeto
printf '%s\n' '{"projeto":"velho","nivel":"padrao","modo":"plan"}' '{"projeto":"velho","nivel":"padrao","modo":"plan","status":"SUCCESS"}' \
  '{"projeto":"alfa","nivel":"barato","modo":"plan","usage":{"total_tokens":100}}' '{"projeto":"alfa","nivel":"caro","modo":"plan","usage":{"total_tokens":50}}' \
  '{"projeto":"beta","nivel":"barato","modo":"plan","usage":{"total_tokens":7}}' > "$ST/uso.jsonl"
bash "$REF/autoaprimorar.sh" --status >"$T/st.out" 2>"$T/st.err"; RC=$?
[ $RC -eq 0 ]; t $? "v1.14: --status sai 0 (rc=$RC)"
grep -q "2 usos antigos sem captura de tokens (ignorados)" "$T/st.out"; t $? "v1.14: --status reporta usos antigos em 1 linha"
[ "$(grep -c "antigos" "$T/st.out")" = 1 ]; t $? "v1.14: aviso de antigos aparece uma só vez"
grep -q "projeto=alfa: 2 usos, 150 tokens" "$T/st.out" && grep -q "projeto=beta: 1 usos, 7 tokens" "$T/st.out"; t $? "v1.14: --status mostra tokens por projeto"
! grep -q "projeto=velho" "$T/st.out" && ! grep -q "nivel=padrao" "$T/st.out"; t $? "v1.14: usos antigos não entram nas contas"
grep -q "nivel=barato modo=plan: 2 usos, 107 tokens" "$T/st.out"; t $? "v1.14: por nivel/modo segue mostrado"
bash "$REF/autoaprimorar.sh" --status --curto 2>/dev/null | grep -q "2 usos antigos sem captura de tokens (ignorados)"; t $? "v1.14: --status --curto também reporta os antigos"
rm -f "$ST/uso.jsonl" "$ST/.estado.json"

# v1.14 item 3: aviso de nível caro para pedido curto sem --add-dir (só avisa; --seco também)
AV="aviso: nível caro para pedido curto sem --add-dir; considere --nivel padrao"
nova; run --nivel caro; [ $RC -eq 0 ] && grep -qF "$AV" "$T/err.txt" && grep -qx "ARG:gemini-4-neon-xhigh" "$T/args.log" && grep -qx "ARG:600s" "$T/args.log"; t $? "v1.14: caro + pedido curto avisa e não muda a chamada (rc=$RC)"
run --seco --nivel caro; grep -qF "$AV" "$T/err.txt"; t $? "v1.14: --seco mostra o aviso"
run --model gemini-4-neon-xhigh; grep -qF "$AV" "$T/err.txt"; t $? "v1.14: modelo *-xhigh também avisa"
run --nivel padrao; ! grep -qF "aviso: nível caro" "$T/err.txt"; t $? "v1.14: nível padrao não avisa"
mkdir -p "$T/ctx"; run --nivel caro --add-dir "$T/ctx"; ! grep -qF "aviso: nível caro" "$T/err.txt"; t $? "v1.14: com --add-dir não avisa"
python -c "print('[CLAUDE→GEMINI] ' + 'a'*1600)" > "$T/medio.md"
FAKE_LOG="$T/args.log" bash "$W" "$T/medio.md" "$T/resp.md" --nivel caro --seco >/dev/null 2>"$T/err.txt"; ! grep -qF "aviso: nível caro" "$T/err.txt"; t $? "v1.14: pedido de 1500+ caracteres não avisa"

# v1.14 item 4: aviso de versão (só com AGY_AVISO_VERSAO=1)
mkdir -p "$T/h/.claude/skills/parceria-gemini"; printf '# Parceria Claude ⇄ Gemini — v0.1\n' > "$T/h/.claude/skills/parceria-gemini/SKILL.md"
HOME="$T/h" run --seco; ! grep -q "skill instalada" "$T/err.txt"; t $? "v1.14: versão desatualizada não avisa por padrão"
HOME="$T/h" AGY_AVISO_VERSAO=1 run --seco; [ $RC -eq 0 ] && grep -q "skill instalada.*v0.1" "$T/err.txt"; t $? "v1.14: AGY_AVISO_VERSAO=1 avisa versão diferente (rc=$RC)"
cp "$REF/../SKILL.md" "$T/h/.claude/skills/parceria-gemini/SKILL.md"
HOME="$T/h" AGY_AVISO_VERSAO=1 run --seco; ! grep -q "skill instalada" "$T/err.txt"; t $? "v1.14: versões iguais não avisam"
sed -i '0,/^# /s/^\(# .* v[0-9]*\.[0-9]*\).*$/\1.99/' "$T/h/.claude/skills/parceria-gemini/SKILL.md"
HOME="$T/h" AGY_AVISO_VERSAO=1 run --seco; grep -q "skill instalada.*v[0-9]*\.[0-9]*\.99" "$T/err.txt"; t $? "v1.14.1: aviso de versão distingue x.y.z (patch)"

