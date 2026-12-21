# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.15 espelhos/SO/contrato (Q3/Q4/Q7): paridade dos espelhos, plugin Antigravity v1.1, CI Win+Linux, real-agy.sh
RAIZ="$AQUI/.."; AGP="$RAIZ/plugins/parceiro-do-claude-antigravity"
cmp -s "$RAIZ/gemini-web/parceiro-do-claude.md" "$SKILL/references/gem-parceiro-do-claude.md"; t $? "v1.15: espelho gemini-web = references/gem-parceiro-do-claude.md"
diff <(sed -n '/^## IDENTIDADE E PAPÉIS/,$p' "$AGP/skills/parceiro-do-claude/SKILL.md" | grep '^## ') <(sed -n '/^## IDENTIDADE E PAPÉIS/,$p' "$RAIZ/gemini-web/parceiro-do-claude.md" | grep '^## ') >/dev/null; t $? "v1.15: plugin Antigravity tem as mesmas seções ## da habilidade web (de IDENTIDADE E PAPÉIS em diante)"
for M in '[CLAUDE→GEMINI]' '[GEMINI→CLAUDE]' 'CONFIANÇA' 'FONTES' 'STATUS: BLOQUEADO' 'LIÇÃO:' '#retro' 'PATCH DAS REFERENCES'; do grep -qF -- "$M" "$AGP/skills/parceiro-do-claude/SKILL.md" || { echo "falta $M"; false; } || break; done; t $? "v1.15: plugin Antigravity mantém os marcadores do protocolo"
! grep -qiE 'drive|canvas' "$AGP/skills/parceiro-do-claude/SKILL.md"; t $? "v1.15: plugin Antigravity sem instruções exclusivas da web (Drive/Canvas)"
VJ=$(sed -n 's/.*"version": "\([0-9.]*\)".*/\1/p' "$AGP/plugin.json"); VS=$(sed -n 's/^# Parceiro do Claude — Antigravity v\([0-9.]*\) .*/\1/p' "$AGP/skills/parceiro-do-claude/SKILL.md")
[ "$VJ" = "1.1.0" ] && [ "$VS" = "1.1" ] && grep -q "parceiro-do-claude-antigravity\` | 1.1 |" "$RAIZ/README.md"; t $? "v1.15: plugin Antigravity v1.1 alinhado entre plugin.json, SKILL.md e README ($VJ/$VS)"
grep -q "só\*\* dentro do worktree \`auto/\*\`" "$AGP/skills/parceiro-do-claude/SKILL.md" && grep -q "\`--mode plan\`\*\*: só leitura" "$AGP/skills/parceiro-do-claude/SKILL.md"; t $? "v1.15: plugin Antigravity só lê no plan e só edita em auto/* com --editar"
WF="$RAIZ/.github/workflows/smoke.yml"; grep -q "os: \[windows-latest, ubuntu-latest\]" "$WF" && grep -q 'runs-on: ${{ matrix.os }}' "$WF"; t $? "v1.15: CI em matriz windows-latest + ubuntu-latest"
! grep -n "sed -i" "$RAIZ/tools/sync.sh" >/dev/null; t $? "v1.15: sync.sh sem sed -i"
[ -z "$(grep -n 'cygpath' "$SKILL"/references/*.sh "$RAIZ"/tools/*.sh "$AQUI"/smoke/*.sh | grep -v 'command -v cygpath' | grep -v '^[^:]*:[0-9]*:#' | grep -v 'grep -n')" ]; t $? "v1.15: todo cygpath protegido por command -v"
grep -q 'command -v python3' "$SKILL/references/agy_call.sh" && grep -q 'command -v python3' "$SKILL/references/autoaprimorar.sh"; t $? "v1.15: wrapper aceita python3 quando não há python"
chk "v1.15: bash -n real-agy.sh" bash -n "$AQUI/real-agy.sh"
! grep -q "real-agy" "$WF"; t $? "v1.15: real-agy.sh fica fora do CI"
AGY_BIN="$T/nao-existe-agy" bash "$AQUI/real-agy.sh" >/dev/null 2>&1; RC=$?; [ $RC -eq 127 ]; t $? "v1.15: real-agy.sh sem agy sai 127 sem gastar nada (rc=$RC)"
VC=$(sed -n 's/^# Parceria Claude ⇄ Gemini — v\([0-9.]*\)$/\1/p' "$SKILL/SKILL.md"); [ "$VC" = "1.15.1" ] && grep -q "parceria-gemini v$VC do Claude" "$AGP/skills/parceiro-do-claude/SKILL.md"; t $? "v1.15: plugin Antigravity cita a versão atual da skill do Claude (v$VC)"
grep -q "^- v1.15.0 " "$AQUI/../claude-ai/SKILL.md" && grep -q "^- v1.14 " "$SKILL/references/changelog.md"; t $? "v1.15: changelog do claude-ai tem v1.15.0 e a v1.14 foi para references/changelog.md"
