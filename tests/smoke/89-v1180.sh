# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.18.0: erros com o próximo passo, aviso de binário na pasta enviada e mensagem do agy na saída 69
D89="$T/d89"; mkdir -p "$D89/pasta"; printf '%%PDF-1.4\n\0\0x\n' > "$D89/pasta/laudo.pdf"
w89() { nova; FAKE_LOG="$T/args.log" bash "$W" "$@" >"$T/out.txt" 2>"$T/err.txt"; RC=$?; }
nova; run --seco --add-dir "$D89/pasta"; [ $RC -eq 0 ] && grep -q "não verificado: .*laudo.pdf" "$T/err.txt"; t $? "1.18.0: PDF na pasta aparece no aviso do --seco (rc=$RC)"
nova; run --add-dir "$D89/pasta"; [ $RC -eq 0 ] && grep -q "laudo.pdf" "$T/err.txt" && [ -s "$T/args.log" ]; t $? "1.18.0: o aviso não barra a chamada (rc=$RC)"
: > "$D89/v.md"; w89 "$D89/v.md" "$D89/r.md"; [ $RC -eq 64 ] && grep -q "Escreva o pedido" "$T/err.txt"; t $? "1.18.0: pedido vazio diz o que fazer (rc=$RC)"
w89 "$D89/nao.md" "$D89/r.md"; [ $RC -eq 66 ] && grep -q "Grave o pedido" "$T/err.txt"; t $? "1.18.0: pedido ausente diz o que fazer (rc=$RC)"
nova; run -f "$D89/nao.txt"; [ $RC -eq 66 ] && grep -q "Confira o caminho" "$T/err.txt"; t $? "1.18.0: -f ausente diz o que fazer (rc=$RC)"
nova; run -f "$D89/pasta/laudo.pdf"; [ $RC -eq 64 ] && grep -q "pasta só dele" "$T/err.txt"; t $? "1.18.0: binário no -f diz o que fazer (rc=$RC)"
FAKE_MODO=headless_negou run; [ $RC -eq 69 ] && grep -q "o agy disse: .*permission denied" "$T/err.txt"; t $? "1.18.0: 69 mostra a mensagem do agy (rc=$RC)"
nova; printf '' | FAKE_LOG="$T/args.log" bash "$W" - "$D89/r.md" >/dev/null 2>"$T/err.txt"; RC=$?; [ $RC -eq 64 ] && grep -q "vazio na entrada padrão" "$T/err.txt" && ! grep -q "stdin e repita" "$T/err.txt"; t $? "1.18.0: entrada padrão vazia não manda editar o temporário (rc=$RC)"
# rodada de notas de 24/12/2026
S89="S3nh4""Forte9"
printf '\377\376' > "$D89/u16.md"; printf '[CLAUDE→GEMINI] x\nDB_PASSWORD=%s\n' "$S89" | iconv -f UTF-8 -t UTF-16LE >> "$D89/u16.md"
w89 "$D89/u16.md" "$D89/r.md"; [ $RC -eq 67 ] && [ ! -s "$T/args.log" ]; t $? "1.18.0: pedido UTF-16 com senha é barrado (rc=$RC)"
w89 "$D89/u16.md" "$D89/r.md" -f "$T/pedido.md"; [ $RC -eq 67 ] && [ ! -s "$T/args.log" ]; t $? "1.18.0: pedido UTF-16 com senha e -f é barrado (rc=$RC)"
printf '\377\376' > "$D89/u16b.md"; printf '[CLAUDE→GEMINI] ação limpa\n' | iconv -f UTF-8 -t UTF-16LE >> "$D89/u16b.md"
w89 "$D89/u16b.md" "$D89/r.md"; [ $RC -eq 0 ] && grep -q "ação limpa" "$T/args.log"; t $? "1.18.0: pedido UTF-16 limpo chega legível ao agy (rc=$RC)"
printf '\377\376' > "$D89/u16v.md"; w89 "$D89/u16v.md" "$D89/r.md"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ]; t $? "1.18.0: pedido só com a marca UTF-16 é vazio (rc=$RC)"
conv89() { python -c 'import json,sys;print(json.load(open(sys.argv[1],encoding="utf-8"))["conversation_id"])' "$(cpm "$ST/projetos/p-89.json")" | tr -d '\r'; }
FAKE_CONV=conv-boa run --projeto p-89; FAKE_MODO=falhou_conv run --projeto p-89 --novo; [ $RC -ne 0 ] && [ "$(conv89)" = conv-boa ]; t $? "1.18.0: conversa nova que falha não troca a boa do projeto (rc=$RC, $(conv89))"
FAKE_MODO=timeout_agy run --projeto p-89 --novo; [ $RC -eq 124 ] && [ "$(conv89)" = conv-boa ]; t $? "1.18.0: tempo esgotado sem resposta não troca a conversa (rc=$RC, $(conv89))"
FAKE_MODO=falhou_texto run --projeto p-89 --novo; [ $RC -eq 1 ] && [ "$(conv89)" = conv-boa ]; t $? "1.18.0: erro com texto na resposta não troca a conversa (rc=$RC, $(conv89))"
printf '%%PDF-1.4: explique este cabeçalho\n' > "$D89/p.md"; w89 "$D89/p.md" "$D89/r.md" --seco; [ $RC -eq 0 ]; t $? "1.18.0: texto que começa com %PDF- não é barrado (rc=$RC)"
printf 'PK\003\004\000\000\377' > "$D89/x.zip"; w89 "$D89/x.zip" "$D89/r.md"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && grep -q "x.zip" "$T/err.txt"; t $? "1.18.0: zip como pedido é barrado (rc=$RC)"
FAKE_CONV=conv-nova run --projeto p-89 --novo; [ $RC -eq 0 ] && [ "$(conv89)" = conv-nova ]; t $? "1.18.0: conversa nova que deu certo é adotada (rc=$RC)"
U89=$(usos); FAKE_MODO=meio_emoji run; [ $RC -eq 0 ] && grep -q "CONFIANÇA: alta" "$T/resp.md" && [ "$(usos)" = $((U89+1)) ]; t $? "1.18.0: meio emoji não apaga a resposta nem o registro (rc=$RC)"
mkdir -p "$ST/propostas"; echo x > "$ST/propostas/p89.md"; cp "$ST/.estado.json" "$D89/estado.bak" 2>/dev/null
printf '{"ultima":"","versao":"1.0","pedido_em":"2099-01-01T00:00:00","proposta":"p89.md","incluidas":[]}' > "$ST/.estado.json"
cp "$ST/licoes.md" "$D89/licoes.bak" 2>/dev/null; : > "$ST/licoes.md"
for _ in 1 2 3 4 5 6 7 8 9 10 11; do printf '{"quando":"2026-12-24T10:00:00","exit":0}\n'; done >> "$ST/uso.jsonl"
nova; FAKE_LOG="$T/args.log" bash "$REF/autoaprimorar.sh" > "$T/out.txt" 2>"$T/err.txt"; RC=$?; [ $RC -eq 0 ] && grep -q "aguarda a decisão" "$T/out.txt" && [ ! -s "$T/args.log" ]; t $? "1.18.0: proposta pendente não gera outra revisão (rc=$RC)"
rm -f "$ST/propostas/p89.md" "$ST/.estado.json"; [ -f "$D89/estado.bak" ] && cp "$D89/estado.bak" "$ST/.estado.json"; [ -f "$D89/licoes.bak" ] && cp "$D89/licoes.bak" "$ST/licoes.md"
true
# auditoria de 24/12/2026
printf '[CLAUDE→GEMINI] x\nCPF: 529.982.247-25\n' > "$D89/cpf.md"
w89 "$D89/cpf.md" "$D89/r.md"; [ $RC -eq 0 ] && [ -s "$T/args.log" ] && grep -q "possível dado pessoal no pedido (CPF" "$T/err.txt" && grep -q "o envio já segue" "$T/err.txt" && ! grep -qi "interrompa" "$T/err.txt" && ! grep -q "529" "$T/err.txt"; t $? "1.18.0: CPF no pedido avisa sem barrar nem mostrar o valor (rc=$RC)"
nova; run; ! grep -q "dado pessoal" "$T/err.txt"; t $? "1.18.0: pedido comum não gera aviso de dado pessoal"
python "$REF/projetos.py" feedback "C++" "nota do C++" >/dev/null 2>&1
for op in "" "--cego" "--resume fake-9"; do
  # shellcheck disable=SC2086
  nova; run --projeto "C#" $op; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && grep -q 'mesmos arquivos de "C++"' "$T/err.txt"; t $? "1.18.0: projeto C# não usa os arquivos do C++ ${op:-sem opção} (rc=$RC)"
done
nova; run --projeto "c++"; [ $RC -eq 0 ] && grep -q "nota do C++" "$T/args.log"; t $? "1.18.0: maiúscula não separa projeto (rc=$RC)"
# o Windows às vezes não consegue abrir um processo: PY falso que falha com 126 nas N primeiras vezes do script escolhido
PYR89="$(command -v "${AGY_PYTHON:-python3}" 2>/dev/null || command -v python)"
cat > "$D89/py.sh" <<X
#!/usr/bin/env bash
case "\$*" in *"\$FALHA89"*) n=\$(cat "$D89/n" 2>/dev/null || echo 0); if [ "\$n" -gt 0 ]; then echo \$((n-1)) > "$D89/n"; exit 126; fi;; esac
exec "$PYR89" "\$@"
X
chmod +x "$D89/py.sh"
for s in "wrapper_util.py montar" "projetos.py inicio" "preflight.py" "registrar.py"; do
  nova; rm -f "$T/resp.md"; echo 1 > "$D89/n"; U89=$(usos); FALHA89="$s" AGY_PYTHON="$D89/py.sh" run --projeto p-89
  [ $RC -eq 0 ] && grep -q "CONFIANÇA" "$T/resp.md" && [ "$(usos)" = $((U89+1)) ] && [ "$(cat "$D89/n")" = 0 ]; t $? "1.18.0: falha passageira em $s não perde a chamada nem a resposta (rc=$RC)"
done
nova; echo 9 > "$D89/n"; FALHA89="preflight.py" AGY_PYTHON="$D89/py.sh" run
[ $RC -eq 70 ] && [ ! -s "$T/args.log" ] && grep -q "O agy não foi chamado" "$T/err.txt"; t $? "1.18.0: falha que persiste sai 70 com a explicação (rc=$RC)"
printf '#!/usr/bin/env bash\n[ -f "%s" ] || { : > "%s"; exit 127; }\nexec "%s" "$@"\n' "$D89/abriu" "$D89/abriu" "$T/fake-agy.sh" > "$D89/agy.sh"; chmod +x "$D89/agy.sh"
nova; U89=$(usos); AGY_BIN="$D89/agy.sh" run; [ $RC -eq 0 ] && [ "$(usos)" = $((U89+1)) ]; t $? "1.18.0: agy que não abriu é chamado de novo (rc=$RC)"
( cd "$T" && AGY_BIN=./fake-agy.sh bash "$W" pedido.md resp.md >/dev/null 2>"$T/err.txt" ); RC=$?; [ $RC -eq 0 ]; t $? "1.18.0: AGY_BIN relativo funciona (rc=$RC)"
AGY_BIN="$T/nao-existe" run --seco; [ $RC -eq 0 ]; t $? "1.18.0: --seco não exige o agy instalado (rc=$RC)"
for a in "a.py,b.py" "/tmp/a.py" "C:/x/a.py"; do nova; run --editar "$T" --allow "$a"; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && grep -q "um GLOB por vez" "$T/err.txt"; t $? "1.18.0: --allow $a é recusado antes da chamada (rc=$RC)"; done
# Orchestrator: dupla de modelos fixada em toda chamada (uma dupla salva no agy, talvez com claude-*, venceria o nome do modelo)
dupla89() { grep -xA1 -- "ARG:--settings" "$T/args.log" | grep -qxF 'ARG:{"orchestrator":{"planner":"'"$1"'","executor":"gemini-helium-high"}}'; }
nova; run --nivel orquestrado; [ $RC -eq 0 ] && dupla89 gemini-4-neon-high && grep -qx "ARG:gemini-pro-orchestrator-neon" "$T/args.log" && grep -qx "ARG:1200s" "$T/args.log" && grep -q "só o planejador" "$T/err.txt"; t $? "1.18.0: --nivel orquestrado fixa Neon + Helium e avisa sem --editar (rc=$RC)"
nova; run --model gemini-pro-orchestrator; [ $RC -eq 0 ] && dupla89 gemini-4-carbon-high; t $? "1.18.0: Orchestrator carbon também tem a dupla fixada (rc=$RC)"
nova; run --model Gemini-Pro-ORCHESTRATOR-Neon; [ $RC -eq 0 ] && dupla89 gemini-4-neon-high; t $? "1.18.0: maiúscula no nome não escapa da dupla fixada (rc=$RC)"
nova; run --nivel orquestrado --model gemini-4-neon-low --timeout 33; [ $RC -eq 0 ] && ! grep -q "ARG:--settings" "$T/args.log" && grep -qx "ARG:gemini-4-neon-low" "$T/args.log" && grep -qx "ARG:33s" "$T/args.log"; t $? "1.18.0: --model e --timeout vencem o nível orquestrado (rc=$RC)"
nova; AGY_MODELO_RESERVA=gemini-pro-orchestrator run; [ $RC -eq 64 ] && grep -q "e o Orchestrator não" "$T/err.txt" && [ ! -s "$T/args.log" ]; t $? "1.18.0: Orchestrator não serve de modelo reserva (rc=$RC)"
FAKE_MODO=print_timeout run --nivel orquestrado; [ $RC -eq 124 ] && grep -q -- "--resume .* --model gemini-pro-orchestrator-neon" "$T/err.txt"; t $? "1.18.0: retomada sugerida mantém o Orchestrator (rc=$RC)"
FAKE_MODO=print_timeout run --nivel caro; [ $RC -eq 124 ] && grep -q -- "--resume .* --model gemini-4-neon-xhigh" "$T/err.txt"; t $? "1.18.0: retomada sugerida mantém o modelo do nível caro (rc=$RC)"
# terceira rodada de notas: edição (retomada e falha passageira), dado pessoal em arquivo, Python ausente
R89="$T/r89"; E89="$T/e89"; git init -q -b main "$R89" && git -C "$R89" -c user.name=t -c user.email=t@t commit -q --allow-empty -m init && git -C "$R89" worktree add -q -b auto/v89 "$E89" >/dev/null 2>&1
nova; FAKE_MODO=print_timeout run --editar "$E89" --allow 'src/**' --allow '*.md'; [ $RC -eq 124 ] && grep -q -- "--editar [^ ]*e89 --allow 'src/\*\*' --allow '\*.md' --permitir-sujo" "$T/err.txt"; t $? "1.18.0: retomada da edição traz --editar, --allow e --permitir-sujo (rc=$RC)"
for s in "wrapper_util.py foto" "wrapper_util.py conferir"; do
  nova; echo 1 > "$D89/n"; FALHA89="$s" AGY_PYTHON="$D89/py.sh" run --editar "$E89" --allow '*.md'; [ $RC -eq 0 ] && [ "$(cat "$D89/n")" = 0 ]; t $? "1.18.0: falha passageira em $s não vira violação (rc=$RC)"
done
nova; echo 9 > "$D89/n"; FALHA89="wrapper_util.py conferir" AGY_PYTHON="$D89/py.sh" run --editar "$E89" --allow '*.md'; [ $RC -eq 68 ] && grep -q "não quer dizer que ele saiu do combinado" "$T/err.txt"; t $? "1.18.0: conferência que não abre continua 68, com a explicação (rc=$RC)"
nova; echo 9 > "$D89/n"; FALHA89="wrapper_util.py foto" AGY_PYTHON="$D89/py.sh" run --editar "$E89" --allow '*.md'; [ $RC -eq 70 ] && [ ! -s "$T/args.log" ]; t $? "1.18.0: foto que não abre sai 70 sem chamar o agy (rc=$RC)"
nova; echo 1 > "$D89/n"; FALHA89="--eh-cota" AGY_PYTHON="$D89/py.sh" FAKE_MODO=cota run; grep -q "cota esgotada" "$T/err.txt"; t $? "1.18.0: falha passageira no teste de cota não perde o modelo reserva"
for op in "--editar $E89 --web" "--web --seco --editar $E89"; do nova; run $op; [ $RC -eq 64 ] && [ ! -s "$T/args.log" ] && grep -q -- "--editar não combina com --web" "$T/err.txt" && grep -q "numa chamada sem --editar" "$T/err.txt"; t $? "1.22.0: ${op%% *} com --editar e --web é recusado e diz o que fazer (rc=$RC)"; done
rm -rf "$E89"; git -C "$R89" worktree prune
mkdir -p "$D89/ficha"; cp "$D89/cpf.md" "$D89/ficha/lista.csv"
nova; run -f "$D89/cpf.md"; [ $RC -eq 0 ] && grep -q "dado pessoal no pedido (CPF, em .*cpf.md" "$T/err.txt"; t $? "1.18.0: aviso de dado pessoal diz o arquivo do -f (rc=$RC)"
nova; run --add-dir "$D89/ficha"; [ $RC -eq 0 ] && [ -s "$T/args.log" ] && grep -q "dado pessoal: .*lista.csv (CPF" "$T/err.txt" && grep -q "o envio já segue" "$T/err.txt" && ! grep -qi "interrompa" "$T/err.txt" && ! grep -q "529" "$T/err.txt"; t $? "1.18.0: CPF em arquivo da pasta avisa sem barrar (rc=$RC)"
printf 'paciente;data_nascimento;cid\nMaria Souza;12/03/1961;B20\n' > "$D89/ficha/lista.csv"
for op in -f --add-dir; do
  A89="$D89/ficha"; [ "$op" = -f ] && A89="$A89/lista.csv"
  nova; run "$op" "$A89"; [ $RC -eq 0 ] && [ -s "$T/args.log" ] && grep -q "lista.csv" "$T/err.txt" && grep -q "coluna de identificação" "$T/err.txt" && ! grep -q "Souza" "$T/err.txt"; t $? "1.21.0: planilha com nomes por $op avisa sem barrar nem mostrar o valor (rc=$RC)"
done
printf '[CLAUDE→GEMINI] x\nTAREFA: resuma\nCONTEXTO: abaixo\n\n| Nome | Nascimento | CID |\n|---|---|---|\n| Maria Souza | 12/03/1961 | B20 |\n' > "$D89/tabela.md"
w89 "$D89/tabela.md" "$D89/r.md"; [ $RC -eq 0 ] && [ -s "$T/args.log" ] && grep -q "dado pessoal no pedido.*coluna de identificação" "$T/err.txt" && ! grep -q "Souza" "$T/err.txt"; t $? "1.22.0: tabela de pacientes colada no pedido avisa sem barrar nem mostrar o valor (rc=$RC)"
{ printf '[CLAUDE→GEMINI] x\n'; for i in $(seq 1000); do echo "pasta/de/exemplo/arquivo-com-nome-comprido-$i.md"; done; } > "$D89/lista.md"
w89 "$D89/lista.md" "$D89/r.md" --add-dir "$D89/ficha"; [ $RC -eq 65 ] && [ ! -s "$T/args.log" ] && grep -q "lista.txt numa pasta à parte" "$T/err.txt"; t $? "1.21.0: lista de arquivos grande demais diz como mandar (rc=$RC)"
mkdir -p "$D89/WindowsApps"; printf '#!/usr/bin/env bash\nexit 49\n' > "$D89/WindowsApps/python"; chmod +x "$D89/WindowsApps/python"
for p in "$D89/WindowsApps/python" "$D89/sem-python"; do
  nova; AGY_PYTHON="$p" run; [ $RC -eq 127 ] && grep -q "Python não encontrado" "$T/err.txt" && [ ! -s "$T/args.log" ]; t $? "1.18.0: ${p##*/} que não funciona dá 127 com o que fazer (rc=$RC)"
  AGY_PYTHON="$p" bash "$REF/autoaprimorar.sh" --check > "$T/out.txt" 2>"$T/err.txt"; RC=$?; [ $RC -eq 127 ] && grep -q "Python não encontrado" "$T/err.txt"; t $? "1.18.0: autoaprimorar com ${p##*/} que não funciona dá 127 (rc=$RC)"
done
nova; FAKE_LOG="$T/args.log" env -u AGY_PYTHON PATH="$(cd "$D89/WindowsApps" && pwd):$(dirname "$PYR89"):$PATH" bash "$W" "$T/pedido.md" "$D89/r.md" >/dev/null 2>"$T/err.txt"; RC=$?; [ $RC -eq 0 ]; t $? "1.18.0: atalho vazio da Store antes do Python de verdade é pulado (rc=$RC)"
w89 "$D89/cpf.md" "$D89/r.md" -f "$D89/cpf.md"; grep -q "(CPF, em texto do pedido, .*cpf.md" "$T/err.txt"; t $? "1.18.0: aviso cita o texto do pedido e o arquivo quando os dois têm CPF (rc=$RC)"
