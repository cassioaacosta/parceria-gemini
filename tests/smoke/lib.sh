# Ambiente comum da suíte smoke: cópia temporária da skill, estado isolado (AGY_STATE_DIR), agy falso e helpers.
# Carregado por tests/smoke.sh com 'source' (exige AQUI = pasta tests/).
set -u
unset WT REPO  # herdados do ambiente, os testes dariam commit e reset num repositório de verdade
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
SKILL="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini"
T="$(mktemp -d)"
# nome longo: no Windows do CI o temporário vem como C:/Users/RUNNER~1, e a skill devolve o caminho sem abreviar
command -v cygpath >/dev/null 2>&1 && T="$(cygpath -u "$(cygpath -lm "$T")")"
cleanup() {
  [ -n "${REPO:-}" ] && git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1
  rm -rf "$T"
}
trap cleanup EXIT
cp -r "$SKILL" "$T/skill"; REF="$T/skill/references"
ST="$T/estado"; export AGY_STATE_DIR="$ST"  # estado separado do código (v1.15)
rm -rf "$REF/.tmp" "$REF/uso.jsonl" "$REF/projetos" "$REF/propostas" "$REF/.estado.json" "$ST/projetos" "$ST/uso.jsonl" "$REF/__pycache__"
cp "$AQUI/fake-agy.sh" "$T/fake-agy.sh"; chmod +x "$T/fake-agy.sh"
export AGY_BIN="$T/fake-agy.sh"
W="$REF/agy_call.sh"
printf '[CLAUDE→GEMINI] teste\nTAREFA: x\n' > "$T/pedido.md"
N=0; OK=0
t() { N=$((N+1)); if [ "$1" = 0 ]; then OK=$((OK+1)); else echo "FALHOU: $2"; fi; }
chk() { local d="$1"; shift; "$@" >/dev/null 2>&1; t $? "$d"; }
usos() { [ -f "$ST/uso.jsonl" ] && wc -l < "$ST/uso.jsonl" | tr -d ' \r' || echo 0; }
licoes() { local n; n=$(grep -c '\[auto\]' "$ST/licoes.md" 2>/dev/null); echo "${n:-0}"; }
run() { FAKE_LOG="$T/args.log" bash "$W" "$T/pedido.md" "$T/resp.md" "$@" >"$T/out.txt" 2>"$T/err.txt"; RC=$?; }
nova() { : > "$T/args.log"; }
# reset_estado: zera o estado mutável (uso.jsonl, licoes.md, projetos/, config.json, .tmp/) para um bloco independente
# cpm: caminho no formato do Python (C:/... no Git Bash; igual no Linux)
cpm() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
# tem_wt BLOCO: há worktree para testar? Quem o cria é a 20-editar, pulada no modo rápido: aí o bloco fica de fora e entra na
# linha final (SEM_WT). Na suíte completa, faltar o worktree é falha, não motivo para pular.
tem_wt() {
  [[ "${WT:-}" == "$T"/* ]] && [ -d "$WT" ] && return 0  # só o worktree temporário da 20-editar
  if [ "${RAPIDO:-0}" = 1 ]; then SEM_WT="${SEM_WT:-} $1"; else t 1 "$1: worktree de teste ausente (a 20-editar falhou?)"; fi
  return 1
}
congeladas() { find "$ST/.tmp" -maxdepth 1 -name 'congelado-*' | grep -c .; }  # cópias congeladas ficam no estado desde a v1.15.1
reset_estado() { rm -rf -- "$ST"; mkdir -p -- "$ST"; }
