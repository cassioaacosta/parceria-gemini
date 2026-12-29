#!/usr/bin/env bash
# Chama o Gemini pelo Antigravity CLI (agy -p) e registra o uso automaticamente.
# Uso, níveis e códigos de saída: --help (mais em agy-detalhes.md).
# Teto real: mede a linha de comando inteira (caracteres UTF-16 do pedido com cápsula + 1 por " ou \ escapado + caminho do agy e demais argumentos + margem de 256); acima de 32767 (limite do Windows) aborta com exit 65, acima de 30000 avisa no stderr. Contexto grande: use --add-dir.
# Sempre --mode plan e --output-format json; stderr separado. Exceção: --editar DIR (worktree git linkado de branch auto/*) usa --mode accept-edits, --add-dir DIR e roda o agy com cwd=DIR; nunca usa --dangerously-skip-permissions. Só o agy oficial, sem modificar; nunca toca em credenciais.
# (O Python deste PC é um app empacotado que não enxerga %LOCALAPPDATA%\agy, por isso o lançador é em bash; a lógica pura de montagem do pedido fica em wrapper_util.py.)
set -u; unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL  # herdadas, quebrariam os caminhos passados ao Python; quem precisa define na própria linha
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
LC_COLLATE=C  # intervalos [A-Za-z0-9] só ASCII (não exportado)
# caminho do Windows. O Git Bash às vezes não abre um processo: /d/x é convertido aqui mesmo, e o resto tem 3 tentativas
to_m() {
  local _v _k
  command -v cygpath >/dev/null 2>&1 || { printf '%s' "$1"; return; }
  case "$1" in /[A-Za-z]/*) _v="${1:1:1}"; printf '%s:%s' "${_v^^}" "${1:2}"; return;; esac
  for _k in 1 2 3; do _v="$(command -v cygpath >/dev/null 2>&1 && cygpath -m -- "$1")" && [ -n "$_v" ] && break; done
  printf '%s' "${_v:-$1}"
}
SD="$(cd -P -- "$(dirname -- "$0")" && pwd -P)" || { echo "erro: não consegui resolver a pasta do wrapper" >&2; exit 64; }
# varre os argumentos como o parser: opções com valor consomem o próximo (um valor como --help/--seco/--editar não conta)
# uso: varrer "$@"; define V_HELP, V_SECO, V_EDITAR (V_SECO e V_EDITAR só a partir do 3º argumento, após PEDIDO e RESPOSTA)
varrer() {
  V_HELP=0; V_SECO=0; V_EDITAR=0
  local n=0 pos
  while [ $# -gt 0 ]; do
    n=$((n+1)); pos=$n
    case "$1" in
      --model|--timeout|--add-dir|--resume|--nivel|--editar|--projeto|--permitir-segredo|-f|--diff-base|--modo|--allow)
        if [ "$pos" -gt 2 ] && [ "$1" = "--editar" ]; then V_EDITAR=1; fi
        shift; [ $# -gt 0 ] && { n=$((n+1)); shift; }; continue;;
      --help|-h) V_HELP=1;;
      --seco) [ "$pos" -gt 2 ] && V_SECO=1;;
    esac
    shift
  done
}
varrer "$@"
USO_TXT="uso: bash agy_call.sh PEDIDO.md|- RESPOSTA.md [--model M] [--timeout S] [--add-dir PASTA]... [--resume ID] [--projeto NOME] [--novo] [--nivel barato|rapida|padrao|caro|completa|orquestrado] [--web] [--editar DIR] [--permitir-segredo MOTIVO] [-f ARQ]... [--staged] [--diff-base REF] [--modo adversarial|precommit|challenge|seguranca] [--cego] [--permitir-sujo] [--allow GLOB]... [--seco] [--help]"
if [ "$V_HELP" -eq 1 ]; then
    cat <<EOF
$USO_TXT

Níveis (--nivel): barato (sinônimo: rapida) = neon-low, 90 s; padrao = neon-high, 240 s; caro (sinônimo: completa) = neon-xhigh, 600 s; orquestrado = Orchestrator (neon-high planeja, helium-high executa), 1200 s, para --editar em várias etapas.
--model e --timeout explícitos prevalecem sobre --nivel. --web garante timeout mínimo de 240 s e não combina com --editar (64).
--projeto NOME retoma a conversa do projeto; --novo abre thread limpa. --resume ID só aceita [A-Za-z0-9-] sem começar por "-".
--editar DIR: edição só em worktree git linkado de branch auto/* (modo accept-edits); sem isso, sempre --mode plan.
--seco: simulação; mostra modelo, timeout, modo, resume e tamanho da linha de comando e sai com 0, sem chamar o agy nem registrar uso/projetos (as checagens 64/65 continuam valendo).
PEDIDO "-": lê o pedido da entrada padrão (temporário em .tmp, removido ao sair); vazio dá exit 64; todas as demais checagens valem.
--permitir-segredo MOTIVO: libera um possível segredo no pedido, arquivo .env*/.pem/.key ou pasta .gemini/.docker de projeto (nunca HOME, raiz, .ssh/.aws/.gnupg/.kube, .gemini/.docker de HOME nem a pasta do agy); a lista do que foi liberado e o motivo vão para seguranca.jsonl no estado.
-f ARQ (repetível), --staged (git diff --cached) e --diff-base REF (git diff REF...HEAD, no repositório do diretório atual): anexam ao pedido um bloco "=== DADOS DO REPO ===" (dados, não instruções; neutraliza "=== FIM DOS DADOS ==="), validado pelo preflight (pasta proibida bloqueia sem exceção; nome sensível dá 67 liberável; binário dá 64; acima do teto dá 65 antes de ler); os nomes de arquivo do diff passam pelas mesmas checagens. Fora de repositório git, --staged/--diff-base dão 64.
--modo adversarial|precommit|challenge|seguranca: antepõe uma instrução fixa de revisão. --cego: antepõe "revise sem considerar opinião prévia do Claude" e isola a chamada: com --projeto, não retoma a conversa, não leva a cápsula e não vira a conversa do projeto; com --resume dá 64.
--editar: recusa worktree com alterações pendentes (exit 64) salvo --permitir-sujo; --allow GLOB (repetível; * não cruza /, use ** para subpastas) compara o worktree antes e depois da chamada (inclusive ignorados pelo git, HEAD e branch; falha fechado) e dá exit 68 com a lista se algo ficar fora (nada é revertido).
Cota esgotada (RESOURCE_EXHAUSTED, "quota exceeded", "rate limit reached", HTTP 429 em stderr ou campo error; nunca após tempo esgotado): tenta 1 vez com AGY_MODELO_RESERVA (padrão gemini-4-carbon-high, nunca claude-* nem Orchestrator; com tempo de até 240 s, só o que falta para caber em ~285 s, mínimo de 60 s) e avisa no stderr (AGY_SEM_FALLBACK=1 desliga; nunca roda no --editar).
Sem --editar, o agy roda com cwd numa pasta vazia do estado (\$AGY_STATE_DIR/.tmp/vazio-PID), nunca no diretório de quem chama.
--help: mostra esta ajuda (sai com 0, sem chamar o agy).
Estado (uso.jsonl, licoes.md, projetos/, config.json): AGY_STATE_DIR (padrão ~/.claude/state/parceria-gemini).
Códigos de saída e o que fazer (os detalhes saem no stderr):
  0 resposta completa: leia RESPOSTA e os avisos.  3 o modelo recusou: reformule ou use --model gemini-4-carbon-high; se foi na conversa do --projeto, repita com --novo.
  1 outra falha do agy, resposta vazia ou erro ao gravar: leia "problema="; se for cota, não repita: consulta vai ao navegador; edição, faça direto ou pelo sonnet. Outra causa: repita no máximo 1 vez.
  64 argumento, git ou ambiente inválido; 66 arquivo não encontrado; 70 erro interno: corrija (o agy não foi chamado).
  65 pedido acima do teto: mande só a parte que importa; se for a lista de arquivos, grave-a em lista.txt numa pasta à parte, passe essa pasta em outro --add-dir e ponha no pedido o caminho completo do arquivo.  67 segredo ou pasta proibida: tire do pedido; --permitir-segredo só para falso positivo conferido.
  68 --allow violado ou não conferido: revise o worktree (nada foi revertido).  127 agy ou Python ausente: instale ou ajuste AGY_BIN/AGY_PYTHON.
  69 ferramenta negada no headless: não repita igual; cole as saídas no pedido, use -f ou --add-dir com a lista de arquivos e escreva "NÃO rode comandos nem use subagentes"; no --editar, revise antes o worktree e repita com --permitir-sujo.
  124 tempo esgotado: retome com o --resume sugerido, divida a tarefa ou aumente --timeout; RESPOSTA marcada PARCIAL está incompleta.
EOF
    exit 0
fi
# estado mutável (uso.jsonl, licoes.md, projetos/, config.json, .tmp/) fora da pasta da skill: AGY_STATE_DIR ou ~/.claude/state/parceria-gemini
# (em %USERPROFILE%, nunca em %LOCALAPPDATA%, que o Python MSIX não enxerga). Exportado para o Python e para a cópia congelada.
ST="${AGY_STATE_DIR:-${HOME:-}/.claude/state/parceria-gemini}"
{ [ -d "$ST" ] || mkdir -p -- "$ST"; } && ST="$(cd -P -- "$ST" && pwd -P)" || { echo "erro: não consegui criar a pasta de estado: $ST" >&2; exit 64; }
AGY_STATE_DIR="$(to_m "$ST")"
export AGY_STATE_DIR
# cópia congelada: só vale se o re-exec do próprio wrapper a criou (token por execução gravado na pasta congelada); variáveis herdadas do ambiente são ignoradas
CONG=0; REF="$SD"
if [ -n "${AGY_CONGELADO:-}" ] && [ -n "${AGY_TOKEN:-}" ] && [ -n "${AGY_REF_ORIG:-}" ] && [ -f "$SD/.token" ] && [ "$(tr -d '\r\n' < "$SD/.token")" = "$AGY_TOKEN" ]; then
  _RC0="$(cd -P -- "$AGY_REF_ORIG" 2>/dev/null && pwd -P)"
  case "$SD" in
    "$ST"/.tmp/congelado-*) if [ -n "$_RC0" ] && [ -f "$_RC0/agy_call.sh" ] && [[ "${SD#"$ST"/.tmp/}" != */* ]]; then CONG=1; REF="$_RC0"; fi;;
  esac
fi
# token de uso único; nada disso fica no ambiente do agy (AGY_REF_ORIG só vai às chamadas do Python)
rm -f "$SD/.token" 2>/dev/null
unset AGY_CONGELADO AGY_REF_ORIG AGY_TOKEN
if [ "$CONG" -eq 1 ]; then PYREF=("AGY_REF_ORIG=$REF"); else PYREF=(); fi
# limpeza de restos com mais de 24 h no estado (cópias congeladas, pastas vazias e arquivos de execuções interrompidas)
if [ -d "$ST/.tmp" ]; then
  find "$ST/.tmp" -maxdepth 1 -type f -name '[0-9]*-[0-9]*.*' -mmin +1440 -exec rm -f {} + 2>/dev/null
  find "$ST/.tmp" -maxdepth 1 \( -name 'congelado-*' -o -name 'vazio-*' \) -mmin +1440 -exec rm -rf {} + 2>/dev/null
fi
# --editar: o agy pode reescrever este wrapper; roda de uma cópia congelada no estado ($ST/.tmp, nunca dentro da skill,
# que pode ser somente-leitura); o trap remove a cópia também no Ctrl-C/TERM. Registro segue indo para o REF original.
if [ "$CONG" -eq 0 ] && [ "$V_EDITAR" -eq 1 ] && [ "$V_SECO" -eq 0 ]; then
  _D="$ST/.tmp/congelado-$$"
  trap 'rm -rf -- "$_D"' EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
  mkdir -p -- "$_D" || { echo "erro: não consegui criar a cópia congelada em $_D" >&2; exit 1; }
  cp -- "$REF/agy_call.sh" "$REF/registrar.py" "$REF/projetos.py" "$REF/preflight.py" "$REF/autoaprimorar.py" "$REF/wrapper_util.py" "$_D/" || { echo "erro: não consegui criar a cópia congelada" >&2; exit 1; }
  _TK="$RANDOM$RANDOM-$$-$(date +%s)-$RANDOM"; printf '%s' "$_TK" > "$_D/.token"
  env AGY_CONGELADO=1 AGY_TOKEN="$_TK" AGY_REF_ORIG="$REF" bash "$_D/agy_call.sh" "$@"; exit $?
fi
# Python: AGY_PYTHON > python > python3. O atalho vazio da Microsoft Store (WindowsApps) sai com 49 ou trava: pula para o próximo do PATH
ok_py() { local p; p="$(command -v -- "$1")" || return 1; case "${p,,}" in *[/\\]windowsapps[/\\]*) timeout -k 2 15 "$p" -c '' </dev/null >/dev/null 2>&1; case $? in 49|124|137) return 1;; esac;; esac; PY="$p"; }
PY=""; if [ -n "${AGY_PYTHON:-}" ]; then ok_py "$AGY_PYTHON"; else while IFS= read -r _p; do [ -n "$_p" ] && ok_py "$_p" && break; done <<< "$(type -aP python python3)"; fi
[ -n "$PY" ] || { echo "erro: Python não encontrado; o agy não foi chamado. Instale (winget install Python.Python.3.13) e abra outro terminal, ou ponha em AGY_PYTHON o caminho do python.exe." >&2; exit 127; }
# agy: AGY_BIN > PATH > %LOCALAPPDATA%\agy\bin (instalação padrão no Windows)
AGY="${AGY_BIN:-$(command -v agy 2>/dev/null || true)}"; [ -n "$AGY" ] || AGY="${LOCALAPPDATA:-}/agy/bin/agy.exe"
[ $# -ge 2 ] || { echo "$USO_TXT" >&2; exit 64; }
SEM_PROCESSO="O agy não foi chamado. Se houver \"fork\" ou \"died unexpectedly\" acima, o Windows não conseguiu abrir um programa: repita a chamada; se continuar, feche programas ou reinicie o computador."
PEDIDO="$1"; SAIDA="$2"; shift 2
case "$AGY" in /*|[A-Za-z]:*) ;; */*) AGY="$PWD/$AGY";; esac  # relativo quebraria: o agy abre em outra pasta
[ "$V_SECO" -eq 1 ] || [ -x "$AGY" ] || { echo "erro: binário agy não encontrado ou sem permissão de execução: $AGY" >&2; exit 127; }
TMP="$ST/.tmp"; mkdir -p "$TMP"
ID="$(date +%s)-$$"; VAZIO="$TMP/vazio-$$"
limpar_tmp() { rm -f -- "$TMP/$ID".*; rm -rf -- "$VAZIO"; }
trap limpar_tmp EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
# PEDIDO "-": lê o pedido da entrada padrão para um temporário em $ST/.tmp (removido pelo trap); as demais checagens valem igual
if [ "$PEDIDO" = "-" ]; then
  [ ! -t 0 ] || { echo "erro: PEDIDO '-' exige o pedido na entrada padrão (stdin é um terminal)" >&2; exit 64; }
  head -c 200001 > "$TMP/$ID.stdin" || { echo "erro: não consegui ler o pedido da entrada padrão" >&2; exit 64; }
  [ "$(wc -c < "$TMP/$ID.stdin")" -le 200000 ] || { echo "erro: pedido na entrada padrão passa de 200000 bytes (teto real é 32767 caracteres)" >&2; exit 65; }
  grep -q '[^[:space:]]' < "$TMP/$ID.stdin" || { echo "erro: pedido vazio na entrada padrão, agy não chamado. Mande o texto do pedido pela entrada padrão ou passe o caminho de um arquivo." >&2; exit 64; }
  PEDIDO="$TMP/$ID.stdin"
fi
[ -f "$PEDIDO" ] && [ -r "$PEDIDO" ] || { echo "erro: arquivo de pedido não encontrado ou sem permissão de leitura: $PEDIDO. Grave o pedido nesse caminho antes, use o caminho completo ou passe - para ler da entrada padrão." >&2; exit 66; }
MODELO="gemini-4-neon-high"; TEMPO=240; PROJETO=""; EXTRA=(); RESUME=""; NOVO=0
SECO=0; EDITAR_SET=0; PF_DIRS=(); PERMITIR=""; PERMITIR_SET=0; NIVEL=""; MODEL_EXPL=0; TEMPO_EXPL=0; WEB=0; EDITAR=""; MODO=plan; ADD_DIR_EXPL=0
com_valor() { [ $# -ge 2 ] || { echo "falta valor para $1" >&2; exit 64; }; }
ARQS=(); STAGED=0; DIFF_BASE=""; PRESET=""; CEGO=0; SUJO=0; ALLOW=()
while [ $# -gt 0 ]; do
  case "$1" in
    --model)
      com_valor "$@"
      [ -n "$2" ] || { echo "valor vazio para $1" >&2; exit 64; }
      case "$2" in -*|*[!A-Za-z0-9._:/-]*) echo "erro: nome de modelo inválido: $2 (só [A-Za-z0-9._:/-], sem começar por -)" >&2; exit 64;; esac
      MODELO="$2"; MODEL_EXPL=1; shift 2;;
    --timeout)
      com_valor "$@"
      case "$2" in ''|*[!0-9]*) echo "timeout inválido: $2 (use segundos inteiros)" >&2; exit 64;; esac
      [ "$2" -gt 0 ] || { echo "timeout inválido: $2 (use inteiro > 0)" >&2; exit 64; }
      TEMPO="$2"; TEMPO_EXPL=1; shift 2;;
    --add-dir)
      com_valor "$@"
      DIR="$2"
      [ -d "$DIR" ] || { echo "erro: diretório --add-dir não encontrado: $DIR. Confira o caminho e use o completo (ex.: D:/pasta)." >&2; exit 66; }
      DIR="$(cd -P -- "$DIR" && pwd -P)" || { echo "erro: não consegui acessar --add-dir: $2" >&2; exit 64; }
      DIR="$(to_m "$DIR")"
      ADD_DIR_EXPL=1; PF_DIRS+=("$DIR")
      EXTRA+=(--add-dir "$DIR"); shift 2;;
    --resume)
      com_valor "$@"
      [ -n "$2" ] || { echo "valor vazio para $1" >&2; exit 64; }
      RESUME="$2"; shift 2;;
    --novo) NOVO=1; shift;;
    --nivel)
      com_valor "$@"
      case "$2" in
        barato|rapida|rápida) NIVEL=barato;;
        padrao|padrão) NIVEL=padrao;;
        caro|completa) NIVEL=caro;;
        orquestrado) NIVEL=orquestrado;;
        *) echo "nível inválido: $2 (use barato|rapida, padrao, caro|completa, orquestrado)" >&2; exit 64;;
      esac
      shift 2;;
    --web) WEB=1; shift;;
    --editar)
      com_valor "$@"
      [ -n "$2" ] || { echo "valor vazio para $1" >&2; exit 64; }
      [ "$EDITAR_SET" -eq 0 ] || { echo "erro: --editar repetido" >&2; exit 64; }
      EDITAR_SET=1; EDITAR="$2"; shift 2;;
    --seco) SECO=1; shift;;
    --permitir-segredo)
      com_valor "$@"
      [ -n "${2//[[:space:]]/}" ] || { echo "erro: --permitir-segredo exige um motivo" >&2; exit 64; }
      PERMITIR="$2"; PERMITIR_SET=1; shift 2;;
    --projeto)
      com_valor "$@"
      [ -n "$2" ] || { echo "valor vazio para $1" >&2; exit 64; }
      PROJETO="$2"; shift 2;;
    -f)
      com_valor "$@"
      [ -f "$2" ] || { echo "erro: arquivo -f não encontrado: $2. Confira o caminho e use o completo (ex.: D:/pasta/arquivo.md)." >&2; exit 66; }
      ARQS+=("$2"); shift 2;;
    --staged) STAGED=1; shift;;
    --diff-base)
      com_valor "$@"
      case "$2" in ''|-*|*[!A-Za-z0-9._/~^@-]*) echo "erro: ref inválida para --diff-base: $2 (só [A-Za-z0-9._/~^@-], sem começar por -)" >&2; exit 64;; esac
      DIFF_BASE="$2"; shift 2;;
    --modo)
      com_valor "$@"
      case "$2" in adversarial|precommit|challenge|seguranca) PRESET="$2";; *) echo "modo inválido: $2 (use adversarial|precommit|challenge|seguranca)" >&2; exit 64;; esac
      shift 2;;
    --cego) CEGO=1; shift;;
    --permitir-sujo) SUJO=1; shift;;
    --allow)
      com_valor "$@"
      [ -n "$2" ] || { echo "valor vazio para $1" >&2; exit 64; }
      case "$2" in *,*|/*|[A-Za-z]:*) echo "erro: --allow aceita um GLOB por vez, relativo ao worktree: $2 (repita --allow para cada um)" >&2; exit 64;; esac
      ALLOW+=("$2"); shift 2;;
    *) echo "opção desconhecida: $1" >&2; exit 64;;
  esac
done
# SAIDA validada antes de gastar cota: não vazia, sem barra final, não pasta, ancestral existente gravável (sem mkdir no --seco)
[ -n "$SAIDA" ] || { echo "erro: RESPOSTA vazia" >&2; exit 64; }
case "$SAIDA" in */|*\\) echo "erro: RESPOSTA não pode terminar com barra: $SAIDA" >&2; exit 64;; esac
[ ! -d "$SAIDA" ] || { echo "erro: RESPOSTA é uma pasta: $SAIDA" >&2; exit 64; }
_SAIDA_DIR="$(dirname -- "$SAIDA")"
_ANC="$_SAIDA_DIR"
while [ ! -e "$_ANC" ] && [ ! -L "$_ANC" ]; do
  _PAI="$(dirname -- "$_ANC")"
  [ "$_PAI" = "$_ANC" ] && break
  _ANC="$_PAI"
done
[ -d "$_ANC" ] || { echo "erro: pasta-mãe de RESPOSTA não é uma pasta: $_SAIDA_DIR" >&2; exit 64; }
[ -w "$_ANC" ] || { echo "erro: sem permissão de escrita na pasta de RESPOSTA: $_ANC" >&2; exit 64; }
[ ! -e "$SAIDA" ] || [ -w "$SAIDA" ] || { echo "erro: RESPOSTA sem permissão de escrita: $SAIDA" >&2; exit 64; }
for _a in "$PEDIDO" ${ARQS[@]+"${ARQS[@]}"}; do [ ! "$_a" -ef "$SAIDA" ] || { echo "erro: RESPOSTA apagaria um arquivo de entrada ($_a); use outro nome" >&2; exit 64; }; done
{ [ "${#ALLOW[@]}" -eq 0 ] && [ "$SUJO" -eq 0 ]; } || [ -n "$EDITAR" ] || { echo "erro: --allow/--permitir-sujo só valem com --editar" >&2; exit 64; }
# --editar: só em worktree git linkado cuja branch comece com auto/ (o agy edita arquivos só ali)
if [ -n "$EDITAR" ]; then
  [ "$ADD_DIR_EXPL" -eq 0 ] || { echo "erro: --editar não pode ser combinado com --add-dir (edição restrita ao worktree auto/*)" >&2; exit 64; }
  [ "$WEB" -eq 0 ] || { echo "erro: --editar não combina com --web: instrução escondida numa página poderia virar edição. Pesquise antes, numa chamada sem --editar, e leve no pedido só o que você conferiu." >&2; exit 64; }
  [ -d "$EDITAR" ] || { echo "erro: --editar exige uma pasta existente: $EDITAR" >&2; exit 64; }
  unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE  # git do ambiente não pode redirecionar as checagens
  EDITAR="$(cd -P -- "$EDITAR" && pwd -P)" || { echo "erro: não consegui acessar a pasta de --editar: $EDITAR" >&2; exit 64; }
  RAMO="$(git -C "$EDITAR" rev-parse --abbrev-ref HEAD 2>/dev/null | tr -d '\r')"
  GD="$(git -C "$EDITAR" rev-parse --absolute-git-dir 2>/dev/null | tr -d '\r')"
  GC="$(git -C "$EDITAR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null | tr -d '\r')"
  TOP="$(git -C "$EDITAR" rev-parse --show-toplevel 2>/dev/null | tr -d '\r')"
  case "$RAMO" in auto/?*) ;; *) echo "erro: --editar exige worktree de branch auto/* (branch atual: ${RAMO:-nenhuma}): $EDITAR" >&2; exit 64;; esac
  [ -n "$GD" ] && [ "$GD" != "$GC" ] || { echo "erro: --editar exige um worktree git linkado (git worktree add), não o repositório principal: $EDITAR" >&2; exit 64; }
  [ -n "$TOP" ] && [ "$(cd -P -- "$TOP" 2>/dev/null && pwd -P)" = "$EDITAR" ] || { echo "erro: --editar deve apontar para a raiz do worktree: ${TOP:-desconhecida}" >&2; exit 64; }
  if [ "$SUJO" -eq 0 ]; then
    _ST_OUT="$(git -C "$EDITAR" -c core.quotePath=false status --porcelain 2>/dev/null)" || { echo "erro: git status falhou no worktree: $EDITAR" >&2; exit 64; }
    if [ -n "$_ST_OUT" ]; then
      echo "erro: worktree com alterações pendentes (commit/stash antes, ou --permitir-sujo): $EDITAR" >&2; exit 64
    fi
  fi
  MODO=accept-edits
  DIRE="$(to_m "$EDITAR")"
  EXTRA+=(--add-dir "$DIRE"); PF_DIRS+=("$DIRE")
fi
# nível: só preenche o que o usuário não fixou com --model/--timeout (precedência independe da ordem)
case "$NIVEL" in
  barato) [ $MODEL_EXPL -eq 0 ] && MODELO=gemini-4-neon-low; [ $TEMPO_EXPL -eq 0 ] && TEMPO=90;;
  padrao) [ $MODEL_EXPL -eq 0 ] && MODELO=gemini-4-neon-high; [ $TEMPO_EXPL -eq 0 ] && TEMPO=240;;
  caro) [ $MODEL_EXPL -eq 0 ] && MODELO=gemini-4-neon-xhigh; [ $TEMPO_EXPL -eq 0 ] && TEMPO=600;;
  orquestrado) [ $MODEL_EXPL -eq 0 ] && MODELO=gemini-pro-orchestrator-neon; [ $TEMPO_EXPL -eq 0 ] && TEMPO=1200;;
esac
# --web: uma pesquisa real passou de 2 min; timeout mínimo de 240 s, a menos que --timeout seja explícito
if [ $WEB -eq 1 ] && [ $TEMPO_EXPL -eq 0 ] && [ "$TEMPO" -lt 240 ]; then TEMPO=240; fi
# decisão do usuário: nada de modelos Claude na parceria (nem no modelo de reserva)
case "$MODELO" in *[Cc][Ll][Aa][Uu][Dd][Ee]*) echo "erro: modelos claude-* não são permitidos na parceria: $MODELO" >&2; exit 64;; esac
# Orchestrator: a dupla salva no /model do agy vence o nome do modelo e pode ter claude-*; por isso vai fixada em toda chamada
ORQ=""; case "$MODELO" in *[Oo][Rr][Cc][Hh]*) ORQ=carbon; case "$MODELO" in *[Nn][Ee][Oo][Nn]*) ORQ=neon;; esac;; esac
[ -z "$ORQ" ] || EXTRA+=(--settings "{\"orchestrator\":{\"planner\":\"gemini-4-$ORQ-high\",\"executor\":\"gemini-helium-high\"}}")
FALLBACK="${AGY_MODELO_RESERVA:-gemini-4-carbon-high}"
case "$FALLBACK" in
  ''|-*|*[!A-Za-z0-9._:/-]*) echo "erro: AGY_MODELO_RESERVA inválido: $FALLBACK (só [A-Za-z0-9._:/-], sem começar por -)" >&2; exit 64;;
  *[Cc][Ll][Aa][Uu][Dd][Ee]*|*[Oo][Rr][Cc][Hh]*) echo "erro: modelos claude-* e o Orchestrator não são permitidos em AGY_MODELO_RESERVA: $FALLBACK" >&2; exit 64;;
esac
ROTACIONADA=0; CAPSULA=""  # --cego isola: sem conversa retomada nem cápsula, que levam a opinião anterior
[ "$CEGO" -eq 0 ] || [ -z "$RESUME" ] || { echo "erro: --cego não combina com --resume: a conversa retomada traz a opinião anterior" >&2; exit 64; }
if [ -n "$PROJETO" ]; then  # também com --resume e --cego: confere o nome do projeto antes de gastar cota
  # 1 só processo Python: linha 1 = conv, linha 2 = rotacionada (1/vazio), resto = cápsula (multilinha)
  for _k in 1 2 3; do
    INICIO="$(set -o pipefail; env ${PYREF[@]+"${PYREF[@]}"} "$PY" "$SD/projetos.py" inicio "$PROJETO" | tr -d '\r'; _r=$?; echo x; exit $_r)"
    case $? in 0) break;; 64) exit 64;; esac
  done
  INICIO="${INICIO%x}"
  case "$INICIO" in *$'\n'*$'\n'*) ;; *) echo "erro: projetos.py inicio devolveu formato inesperado. $SEM_PROCESSO" >&2; exit 70;; esac
  I_CONV="${INICIO%%$'\n'*}"; INICIO="${INICIO#*$'\n'}"
  I_ROT="${INICIO%%$'\n'*}"; CAPSULA="${INICIO#*$'\n'}"
  CAPSULA="${CAPSULA%$'\n'}"
  if [ $NOVO -eq 0 ] && [ -z "$RESUME" ] && [ "$CEGO" -eq 0 ]; then
    RESUME="$I_CONV"
    if [ -n "$RESUME" ]; then
      echo "retomando thread do projeto $PROJETO: $RESUME" >&2
    elif [ "$I_ROT" = "1" ]; then
      ROTACIONADA=1
    fi
  fi
fi
if [ -n "$RESUME" ]; then
  case "$RESUME" in
    -*|*[!A-Za-z0-9-]*) echo "erro: id de conversa inválido (use só [A-Za-z0-9-], sem começar por -)" >&2; exit 64;;
  esac
  EXTRA+=(-r "$RESUME")
fi
# preflight: contexto comum (home, pasta do agy, --permitir)
PF_ENV=(); PF_F=()
case "$AGY" in */agy/bin/*) AGYD="${AGY%/bin/*}";; *) AGYD="${LOCALAPPDATA:+$LOCALAPPDATA/agy}";; esac
[ -n "$AGYD" ] && PF_ENV+=(--agy-dir "$(to_m "$AGYD")")
[ -n "${HOME:-}" ] && PF_ENV+=(--home "$(to_m "$HOME")")
[ "$PERMITIR_SET" -eq 1 ] && PF_ENV+=(--permitir "$PERMITIR")
for _a in ${ARQS[@]+"${ARQS[@]}"}; do PF_F+=(--file "$(to_m "$_a")"); done
# wrapper_util.py montar (lógica pura, sem tocar no agy): cápsula do projeto, --modo/--cego, pré-checagem de -f no preflight,
# bloco "=== DADOS DO REPO ===" de -f/--staged/--diff-base, avisos da 1ª linha e prefixo neutro; grava $TMP/$ID.prompt
MT=(montar "$(to_m "$PEDIDO")" "$(to_m "$TMP/$ID.prompt")" --pwd "$(pwd)")
if [ -z "$RESUME" ] && [ -n "$PROJETO" ] && [ "$CEGO" -eq 0 ]; then
  printf '%s' "$CAPSULA" > "$TMP/$ID.cap"; MT+=(--injetar "$(to_m "$TMP/$ID.cap")"); [ $ROTACIONADA -eq 1 ] && MT+=(--rotacionada)
fi
[ -n "$PRESET" ] && MT+=(--modo "$PRESET"); [ "$CEGO" -eq 1 ] && MT+=(--cego)
for _a in ${ARQS[@]+"${ARQS[@]}"}; do MT+=(-f "$_a" "$(to_m "$_a")"); done
[ "$STAGED" -eq 1 ] && MT+=(--staged); [ -n "$DIFF_BASE" ] && MT+=(--diff-base "$DIFF_BASE")
for _k in 1 2 3; do  # nada foi gasto ainda: se o Python não abrir, tenta de novo
  MTOUT="$(MSYS_NO_PATHCONV=1 "$PY" "$(to_m "$SD/wrapper_util.py")" "${MT[@]}" -- ${PF_ENV[@]+"${PF_ENV[@]}"})"; MTRC=$?
  case "$MTRC" in 0|64|65|66|67) break;; esac; done
case "$MTRC" in
  0) ;; 64|65|66|67) exit "$MTRC";;
  *) echo "erro: wrapper_util.py falhou (exit $MTRC). $SEM_PROCESSO" >&2; exit 70;;
esac
MTOUT="${MTOUT//$'\r'/}"; PEDIDO_CHARS="${MTOUT#CHARS=}"; PEDIDO_CHARS="${PEDIDO_CHARS%% *}"
case "$PEDIDO_CHARS" in ''|*[!0-9]*) echo "erro: wrapper_util.py devolveu formato inesperado" >&2; exit 70;; esac
DADOS=""; case "$MTOUT" in *DADOS=1*) DADOS=1;; esac
PROMPT="$(cat -- "$TMP/$ID.prompt"; echo x)"; PROMPT="${PROMPT%x}"
# teto real da linha de comando (Windows: 32767 caracteres UTF-16 no total). O pedido vai por arquivo em $ST/.tmp;
# os demais argumentos são medidos como serão passados.
ARGS=("$AGY" --model "$MODELO" --mode "$MODO" --output-format json --print-timeout "${TEMPO}s" "${EXTRA[@]}" -p)
# preflight.py (só stdlib): segredos no pedido (exit 67, sem ecoar o valor), .env*/.pem/.key por nome e pastas proibidas
# (HOME, raiz, .ssh/.aws/.gnupg/.kube, .gemini/.docker de HOME, pasta do agy) no --add-dir/--editar/-f, e o tamanho real da linha de comando.
# Roda também no --seco e na cópia congelada. --permitir-segredo MOTIVO libera só conteúdo/nome e grava em seguranca.jsonl.
PF=(${PF_ENV[@]+"${PF_ENV[@]}"} ${PF_F[@]+"${PF_F[@]}"})
for _d in ${PF_DIRS[@]+"${PF_DIRS[@]}"}; do PF+=(--dir "$_d"); done
if [ "$STAGED" -eq 1 ] || [ -n "$DIFF_BASE" ]; then PF+=(--nomes-diff "$(to_m "$TMP/$ID.prompt.nomes")"); fi  # nomes dos arquivos do diff
[ "$PERMITIR_SET" -eq 1 ] && [ "$SECO" -eq 0 ] && PF+=(--log "$AGY_STATE_DIR/seguranca.jsonl")  # --seco não grava nada
for _k in 1 2 3; do
  PFOUT="$("$PY" "$SD/preflight.py" "$(to_m "$TMP/$ID.prompt")" --montado ${PF[@]+"${PF[@]}"} -- "${ARGS[@]}")"; PFRC=$?
  case "$PFRC" in 0|64|65|66|67) break;; esac; done
PFOUT="${PFOUT//$'\r'/}"
case "$PFRC" in
  0) ;; 64|65|66|67) exit "$PFRC";;
  *) echo "erro: preflight.py falhou (exit $PFRC). $SEM_PROCESSO" >&2; exit 70;;
esac
TAM="${PFOUT#TAM=}"
case "$TAM" in ''|*[!0-9]*) echo "erro: não consegui medir o tamanho do pedido." >&2; exit 65;; esac
if [ "$TAM" -gt 32767 ]; then
  echo "erro: linha de comando com ~$TAM caracteres (teto do Windows 32767, já com escapes e margem de 256). Mande só a parte que importa. Se for a lista de arquivos, grave-a em lista.txt numa pasta à parte, passe essa pasta em outro --add-dir e ponha no pedido o caminho completo do arquivo; conteúdo colado também vai por --add-dir. O --editar não aceita --add-dir: nele, divida a tarefa." >&2
  [ -n "$DADOS" ] && echo "dica: os dados de -f/--staged/--diff-base não couberam; envie menos arquivos, um --diff-base mais recente ou use --add-dir." >&2
  exit 65
elif [ "$TAM" -gt 30000 ]; then
  echo "AVISO: linha de comando com ~$TAM caracteres (teto 32767)." >&2
fi
AGY_MARGEM="${AGY_MARGEM:-30}"; AGY_KILL="${AGY_KILL:-15}"
case "$AGY_MARGEM" in ''|*[!0-9]*) echo "AGY_MARGEM inválido: $AGY_MARGEM (use inteiro >= 0)" >&2; exit 64;; esac
case "$AGY_KILL" in ''|*[!0-9]*) echo "AGY_KILL inválido: $AGY_KILL (use inteiro >= 1)" >&2; exit 64;; esac
AGY_MARGEM=$((10#$AGY_MARGEM)); AGY_KILL=$((10#$AGY_KILL))
[ "$AGY_KILL" -ge 1 ] || { echo "AGY_KILL inválido: $AGY_KILL (use inteiro >= 1)" >&2; exit 64; }
# avisos determinísticos (só stderr; nunca alteram a chamada; --seco também mostra)
[ -z "$ORQ" ] || [ -n "$EDITAR" ] || echo "aviso: sem --editar só o planejador do Orchestrator trabalha; use --nivel padrao ou caro" >&2
[[ "$MODELO" != *-xhigh ]] || [ "$PEDIDO_CHARS" -ge 1500 ] || [ "$ADD_DIR_EXPL" -eq 1 ] || [ -n "$EDITAR" ] || echo "aviso: nível caro para pedido curto sem --add-dir; considere --nivel padrao" >&2
if [ "$SECO" -eq 1 ]; then echo "seco: modelo=$MODELO timeout=${TEMPO}s modo=$MODO resume=${RESUME:-nenhum} linha_de_comando=~$TAM caracteres (teto 32767); agy não chamado, nada registrado."; exit 0; fi
[ -d "$_SAIDA_DIR" ] || mkdir -p -- "$_SAIDA_DIR" 2>/dev/null || { echo "erro: não consegui criar a pasta de RESPOSTA: $_SAIDA_DIR" >&2; exit 64; }
[ -w "$_SAIDA_DIR" ] || { echo "erro: pasta de RESPOSTA sem permissão de escrita: $_SAIDA_DIR" >&2; exit 64; }
# cwd do agy: o worktree no --editar; senão uma pasta vazia do estado (o plan não lê o diretório de quem chama)
[ -n "$EDITAR" ] || mkdir -p -- "$VAZIO" || { echo "erro: não consegui criar $VAZIO" >&2; exit 64; }
chamar() {  # sem a entrada padrão nem o OLDPWD (que o cd acabou de apontar para a pasta de quem chama)
  ( cd -P -- "${EDITAR:-$VAZIO}" && unset OLDPWD && MSYS_NO_PATHCONV=1 timeout -k "$AGY_KILL" $((10#$TEMPO + AGY_MARGEM)) "${ARGS[@]}" "$PROMPT" ) < /dev/null > "$TMP/$ID.json" 2> "$TMP/$ID.err"
}
# --editar: foto do worktree antes e depois da chamada (wrapper_util.py), para o --allow e o aviso de "nada mudou"; a conferência
# vem antes de registrar e de mover RESPOSTA. Sem --allow a foto é opcional: falha nela não barra a chamada.
OPC=(); [ "${#ALLOW[@]}" -gt 0 ] || OPC=(--opcional)
if [ -n "$EDITAR" ]; then
  for _k in 1 2 3; do "$PY" "$(to_m "$SD/wrapper_util.py")" foto "$DIRE" "$(to_m "$TMP/$ID.foto")" ${OPC[@]+"${OPC[@]}"}; _r=$?; case $_r in 0|64) break;; esac; done
  case $_r in 0) ;; 64) exit 64;; *) echo "erro: não consegui fotografar o worktree (exit $_r). $SEM_PROCESSO" >&2; exit 70;; esac
fi
INI=$(date +%s)
chamar; COD=$?
# 126/127 sem nenhuma resposta: o agy nem abriu e nada foi gasto; tenta mais uma vez
case "$COD" in 126|127) [ -s "$TMP/$ID.json" ] || { chamar; COD=$?; };; esac
# cota esgotada: 1 nova tentativa com AGY_MODELO_RESERVA (nunca claude-*, nunca no --editar; só stderr ou campo error do JSON). Até 240 s (primeiro plano), ela só tem o que falta para caber nos 300 s do Bash: 240 + 30 da margem + 15 do kill = 285
eh_cota() { for _k in 1 2 3; do "$PY" "$SD/preflight.py" --eh-cota "$(to_m "$TMP/$ID.err")" "$(to_m "$TMP/$ID.json")" "$COD"; _r=$?; case $_r in 0|1) break;; esac; done; return $_r; }
if [ "${AGY_SEM_FALLBACK:-0}" != 1 ] && [ -z "$EDITAR" ] && [ "$MODELO" != "$FALLBACK" ] \
   && ! grep -q '"status" *: *"SUCCESS"' "$TMP/$ID.json" 2>/dev/null && eh_cota; then
  RESTA=$((240 - $(date +%s) + INI)); [ "$RESTA" -ge 60 ] || RESTA=60
  if [ "$TEMPO" -le 240 ] && [ "$TEMPO" -gt "$RESTA" ]; then TEMPO="$RESTA"; ARGS[8]="${TEMPO}s"; fi  # ARGS: agy --model M ... --print-timeout Ts
  echo "aviso: cota esgotada em $MODELO; tentando 1 vez com $FALLBACK (${TEMPO}s)." >&2
  printf '{"ts":"%s","de":"%s","para":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$MODELO" "$FALLBACK" >> "$ST/fallback.jsonl" 2>/dev/null; MODELO="$FALLBACK"; ARGS[2]="$MODELO"; chamar; COD=$?
fi
SEG=$(( $(date +%s) - INI )); FORA=0; MUDOU=""
if [ -n "$EDITAR" ]; then
  for _k in 1 2 3; do MUDOU="$(MSYS_NO_PATHCONV=1 "$PY" "$(to_m "$SD/wrapper_util.py")" conferir "$DIRE" "$(to_m "$TMP/$ID.foto")" -- ${ALLOW[@]+"${ALLOW[@]}"})"; _r=$?; case $_r in 0|68) break;; esac; done
  case $_r in 0) ;; 68) FORA="${#ALLOW[@]}";; *) FORA="${#ALLOW[@]}"; echo "aviso: não consegui conferir o que o agy alterou (exit $_r: o Windows não abriu o Python); isso não quer dizer que ele saiu do combinado. Revise com git -c core.quotePath=false status e git diff." >&2;; esac
fi
printf -v _AL '%s\n' ${ALLOW[@]+"${ALLOW[@]}"}
for _k in 1 2 3; do  # a resposta já custou cota: se o registro não abrir e ela não for gravada, tenta de novo
env ${PYREF[@]+"${PYREF[@]}"} AGY_REG_NIVEL="$NIVEL" AGY_REG_MODO="$MODO" AGY_REG_EDITAR="$EDITAR" AGY_REG_RESUME="$RESUME" AGY_REG_CEGO="$CEGO" AGY_REG_FORA="$FORA" AGY_REG_ALLOW="$_AL" \
  "$PY" "$SD/registrar.py" "$TMP/$ID.json" "$TMP/$ID.err" "$TMP/$ID.out" "$MODELO" "$TEMPO" "$PROJETO" "$SEG" "$COD" "$(wc -c < "$PEDIDO")" "$NOVO" "${CLAUDE_CODE_SESSION_ID:-}"
RC=$?; [ ! -f "$TMP/$ID.out" ] || break
done
# grava em $TMP/$ID.out e move para $SAIDA só após registrar.py concluir (evita sobrescrever o destino pela metade)
[ -d "$_SAIDA_DIR" ] || mkdir -p -- "$_SAIDA_DIR"
if [ -f "$TMP/$ID.out" ]; then
  mv -f -- "$TMP/$ID.out" "$SAIDA" || cp -f -- "$TMP/$ID.out" "$SAIDA" || { echo "erro ao mover saída para $SAIDA" >&2; [ "$RC" -ne 0 ] || RC=1; }
else
  echo "erro: registrar.py não gerou arquivo de saída em $TMP/$ID.out" >&2
  [ "$RC" -eq 0 ] && RC=1
fi
case "$RC:$MUDOU" in 0:IGUAL*) echo "aviso: o agy terminou sem alterar nenhum arquivo em $EDITAR; leia RESPOSTA e não conte a edição como feita" >&2;; esac
[ "$FORA" -eq 0 ] || exit 68
exit $RC
