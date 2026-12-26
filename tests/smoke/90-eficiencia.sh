# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.15 eficiência (Q5/Q6/Q9): gatilho no registrar.py, autoaprimorar em padrao, fila do Doc, description curta
desc_ok() {  # desc_ok ARQUIVO FRASE...: description até 385 caracteres, com "Não use para" e as frases de acionamento
  python - "$@" <<'PY'
import re, sys
txt = open(sys.argv[1], encoding="utf-8").read()
d = re.search(r"^description: (.+)$", txt, re.M).group(1)
assert len(d.strip("'")) <= 385, len(d.strip("'"))
assert "segredo" not in d, "a skill tem de carregar justo quando pedem para mandar um segredo"
falta = [f for f in ("áudio", "slides", "mapa mental") if f not in d]
assert not falta, falta
assert "Não use para" in d, "sem Não use para"
assert "caderno" not in d.lower(), "caderno solto"
assert "API do Gemini" in d.split("Não use para", 1)[1], "falta excluir a API do Gemini"
falta = [f for f in sys.argv[2:] if f not in d]
assert not falta, falta
PY
}
desc_ok "$SKILL/SKILL.md" "perguntar ao Gemini" "usar o Antigravity" "rodar o agy" "segunda opinião" "Deep Research" "#retro" "[GEMINI→CLAUDE]" "agy_call.sh" "poupar o limite do Claude" "Orchestrator" "Gemini Notebook" "pesquisa web" "imagens"; t $? "v1.21.0: description do Code até 385, sem excluir segredos, com 'Não use para' e as frases de acionamento"
desc_ok "$AQUI/../claude-ai/SKILL.md" "perguntar ao Gemini" "segunda opinião" "trabalhar junto com o Gemini" "Deep Research" "#retro" "[GEMINI→CLAUDE]" "Gemini Notebook"; t $? "v1.21.0: description do claude-ai até 385, sem excluir segredos, com 'Não use para' e as frases de acionamento"
cinco() { reset_estado; { echo "# Lições"; for i in 1 2 3 4 5; do echo "- 2026-12-0$i | x | lição $i | [pendente]"; done; } > "$ST/licoes.md"; }
reset_estado; nova; run --nivel barato; [ $RC -eq 0 ] && ! grep -q "autoaprimorar=sim" "$T/out.txt"; t $? "v1.15: abaixo do gatilho o wrapper não pede autoaprimorar (rc=$RC)"
cinco; nova; run --nivel barato; [ $RC -eq 0 ] && grep -q "autoaprimorar=sim" "$T/out.txt"; t $? "v1.15: registrar.py avisa autoaprimorar=sim no gatilho (rc=$RC)"
cinco; nova; run --nivel barato --projeto autoaprimoramento --novo; ! grep -q "autoaprimorar=sim" "$T/out.txt"; t $? "v1.15: o próprio autoaprimoramento não pede outro"
cinco; nova; FAKE_LOG="$T/args.log" bash "$REF/autoaprimorar.sh" >/dev/null 2>&1; grep -qx "ARG:gemini-4-neon-high" "$T/args.log" && ! grep -q "xhigh" "$T/args.log"; t $? "v1.15: autoaprimorar.sh roda no nível padrao"
cinco; nova; FAKE_LOG="$T/args.log" bash "$REF/autoaprimorar.sh" --retro >/dev/null 2>&1; grep -qx "ARG:gemini-4-neon-xhigh" "$T/args.log"; t $? "v1.15: --retro (#retro) usa o nível caro"
reset_estado; nova; FAKE_LOG="$T/args.log" bash "$REF/autoaprimorar.sh" --force >/dev/null 2>&1; grep -qx "ARG:gemini-4-neon-xhigh" "$T/args.log"; t $? "v1.15: --force usa o nível caro"
reset_estado; printf '# Lições\n- 2026-12-01 | x | feita | [aplicada v1.15]\n- 2026-12-02 | x | nova | [pendente]\n' > "$ST/licoes.md"
python "$REF/autoaprimorar.py" --fila > "$T/fila.out" 2>&1; grep -q "doc=local" "$T/fila.out" && grep -q "feita" "$T/fila.out"; t $? "v1.15: --fila mostra modo local e as consolidadas"
python "$REF/autoaprimorar.py" --sincronizado >/dev/null 2>&1; RC=$?; [ $RC -eq 1 ] && grep -q "feita" "$ST/licoes.md"; t $? "v1.15: sem doc_id, --sincronizado não mexe na fila (rc=$RC)"
printf '{"doc_id": "1AbC_dEf-123"}' > "$ST/config.json"
python "$REF/autoaprimorar.py" --sincronizado >/dev/null 2>&1; RC=$?
[ $RC -eq 0 ] && ! grep -q "feita" "$ST/licoes.md" && grep -q "nova | \[pendente\]" "$ST/licoes.md" && grep -q "sincronizado com o Doc" "$ST/licoes.md" && grep -q "feita" "$ST/licoes-arquivo.md"; t $? "v1.15: --sincronizado esvazia a fila, mantém pendentes, grava marcador e arquivo (rc=$RC)"
grep -q "autoaprimorar=sim" "$SKILL/SKILL.md" && grep -q "Fechamento manual opcional" "$SKILL/SKILL.md"; t $? "v1.15: SKILL.md documenta autoaprimorar=sim e fechamento opcional"
