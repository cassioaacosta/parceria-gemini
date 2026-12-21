# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.15 segurança (Q2/Q8): preflight.py (segredos exit 67, nomes sensíveis, pastas proibidas, escape com motivo)
reset_estado
chk "v1.15: py_compile preflight.py" python -c "import sys,py_compile;py_compile.compile(sys.argv[1],cfile=sys.argv[2],doraise=True)" "$REF/preflight.py" "$T/x.pyc"
K1="AKIA""QWERTYUIOPASDFGH"   # montado em tempo de execução: o repositório não guarda nada com cara de chave
printf '[CLAUDE→GEMINI] revise\nTAREFA: chave %s aqui\n' "$K1" > "$T/seg.md"
segrun() { FAKE_LOG="$T/args.log" bash "$W" "$T/seg.md" "$T/resp.md" "$@" >"$T/out.txt" 2>"$T/err.txt"; RC=$?; }
nova; U0=$(usos); segrun --nivel barato; [ $RC -eq 67 ] && [ ! -s "$T/args.log" ] && [ "$(usos)" = "$U0" ]; t $? "v1.15: chave AWS no pedido dá 67, sem agy e sem uso (rc=$RC)"
! grep -q "$K1" "$T/err.txt" "$T/out.txt"; t $? "v1.15: o valor do segredo nunca é exibido"
segrun --seco; [ $RC -eq 67 ]; t $? "v1.15: --seco também roda o preflight (rc=$RC)"
nova; segrun --nivel barato --permitir-segredo "chave de teste revogada"; [ $RC -eq 0 ] && grep -q "chave de teste revogada" "$ST/seguranca.jsonl" && ! grep -q "$K1" "$ST/seguranca.jsonl"; t $? "v1.15: --permitir-segredo libera e grava o motivo sem o valor (rc=$RC)"
L0=$(wc -l < "$ST/seguranca.jsonl" | tr -d ' '); segrun --seco --permitir-segredo "so ver"; [ $RC -eq 0 ] && [ "$(wc -l < "$ST/seguranca.jsonl" | tr -d ' ')" = "$L0" ]; t $? "r1: --seco com --permitir-segredo não grava seguranca.jsonl (rc=$RC)"
segrun --permitir-segredo "  "; [ $RC -eq 64 ]; t $? "v1.15: --permitir-segredo sem motivo dá 64 (rc=$RC)"
for k in "-----BEGIN RSA PRIVATE"" KEY-----" "ghp_""aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5" "eyJhbGciOiJIUzI1NiJ9"".eyJzdWIiOiIxMjM0NTY3ODkwIn0"".c2lnbmF0dXJhZmFrZQ" "xoxb-""1234567890-abcdefghij" "sk_live_""4eC39HqLyjWDarjtT1zdp7dc" "DB_PASSWORD""=hunter2hunter2"; do
  printf '[CLAUDE→GEMINI] x\n%s\n' "$k" > "$T/seg.md"; nova; segrun --nivel barato; [ $RC -eq 67 ]; t $? "v1.15: preflight barra ${k:0:12}… (rc=$RC)"
done
printf '[CLAUDE→GEMINI] x\nNunca mande .env, tokens, senhas; o arquivo .env.example e a variável API_KEY=$VALOR são só texto. AGY_TOKEN e sk-curto.\n' > "$T/seg.md"
nova; segrun --nivel barato; [ $RC -eq 0 ]; t $? "v1.15: citar .env/token/API_KEY=\$X em texto não bloqueia (rc=$RC)"
mkdir -p "$T/ad-env" "$T/ad-ok/sub"; : > "$T/ad-env/.env"; : > "$T/ad-ok/sub/.env.example"; : > "$T/ad-ok/cert.pem.template"
nova; run --nivel barato --add-dir "$T/ad-env"; [ $RC -eq 67 ] && [ ! -s "$T/args.log" ]; t $? "v1.15: --add-dir com .env dá 67 (rc=$RC)"
nova; run --nivel barato --add-dir "$T/ad-ok"; [ $RC -eq 0 ]; t $? "v1.15: .env.example e .template passam (rc=$RC)"
: > "$T/ad-ok/servidor.key"; nova; run --nivel barato --add-dir "$T/ad-ok"; [ $RC -eq 67 ]; t $? "v1.15: --add-dir com .key dá 67 (rc=$RC)"; rm -f "$T/ad-ok/servidor.key"
mkdir -p "$T/hh/.ssh" "$T/hh/proj"
nova; HOME="$T/hh" run --nivel barato --add-dir "$T/hh"; [ $RC -eq 67 ]; t $? "v1.15: --add-dir no HOME dá 67 (rc=$RC)"
nova; HOME="$T/hh" run --nivel barato --add-dir "$T/hh/.ssh" --permitir-segredo "quero"; [ $RC -eq 67 ]; t $? "v1.15: .ssh dá 67 mesmo com --permitir-segredo (rc=$RC)"
nova; HOME="$T/hh" run --nivel barato --add-dir "$T/hh/proj"; [ $RC -eq 0 ]; t $? "v1.15: subpasta comum do HOME passa (rc=$RC)"
RAIZD=/; command -v cygpath >/dev/null 2>&1 && RAIZD="$(cygpath -m "${SYSTEMDRIVE:-C:}/")"  # Git Bash: "/" é a pasta do Git, não a raiz
nova; run --nivel barato --add-dir "$RAIZD"; [ $RC -eq 67 ] && grep -q "raiz do disco" "$T/err.txt"; t $? "v1.15: --add-dir na raiz do disco dá 67 pelo motivo certo (rc=$RC)"
mkdir -p "$T/lad/agy/bin"; cp "$T/fake-agy.sh" "$T/lad/agy/bin/agy"; chmod +x "$T/lad/agy/bin/agy"
nova; AGY_BIN="$T/lad/agy/bin/agy" run --nivel barato --add-dir "$T/lad/agy"; [ $RC -eq 67 ]; t $? "v1.15: --add-dir na pasta do agy dá 67 (rc=$RC)"
printf '[CLAUDE→GEMINI] x\nchave %s\n' "$K1" > "$T/seg.md"
C0=$(ls "$REF/.tmp" 2>/dev/null | grep -c congelado); nova; segrun --editar "$WT" --nivel barato; C1=$(ls "$REF/.tmp" 2>/dev/null | grep -c congelado)
[ $RC -eq 67 ] && [ ! -s "$T/args.log" ] && [ "$C1" = "$C0" ]; t $? "v1.15: cópia congelada roda o preflight e é removida (rc=$RC, congeladas $C0->$C1, $(ls "$REF/.tmp" 2>/dev/null | tr '\n' ' '))"
python "$REF/autoaprimorar.py" --force --embutir > "$T/aa.out" 2>/dev/null; PD="$(sed -n 's/^PEDIDO: //p' "$T/aa.out" | tr -d '\r')"
[ -n "$PD" ] && python "$REF/preflight.py" "$PD" --home "$T/hh" >/dev/null; t $? "v1.15: o pedido do próprio autoaprimorar (que cita .env) passa no preflight"
cat "$SKILL"/SKILL.md "$SKILL"/references/*.md "$AQUI"/../README.md > "$T/docs.md"; python "$REF/preflight.py" "$T/docs.md" >/dev/null; t $? "v1.15: a documentação da skill não dispara o preflight"
grep -q "preflight.py" "$SKILL/SKILL.md" && grep -q -- "--permitir-segredo" "$SKILL/SKILL.md"; t $? "v1.15: SKILL.md documenta preflight e --permitir-segredo"
# r1 agy: a cópia congelada leva o autoaprimorar.py e o registrar.py não importa o do worktree em edição
grep -q 'cp .*"$REF/autoaprimorar.py" .*"$_D/"' "$REF/agy_call.sh" && ! grep -q "AGY_REF_ORIG" "$REF/registrar.py"; t $? "r1: autoaprimorar.py congelado no --editar e sem import via AGY_REF_ORIG"
grep -q 'RC -ne 67' "$REF/autoaprimorar.sh"; t $? "r1: bloqueio do preflight (67) não dispara o fallback --embutir"
