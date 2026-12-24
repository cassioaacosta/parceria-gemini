#!/usr/bin/env bash
# Sincroniza a skill do repositório com a skill instalada, sem perder dados locais.
# Uso: bash tools/sync.sh [--destino DIR] [--seco] [--help]
#   --destino DIR  skill alvo (padrão: ~/.claude/skills/parceria-gemini)
#   --seco         mostra o que mudaria, sem gravar nada
# O destino precisa não existir, estar vazio ou já ser a skill (SKILL.md com "name: parceria-gemini"); senão sai 64 sem tocar nele.
# Remove só arquivos que um sync anterior instalou (lista em .sync-manifest, no destino) e que saíram da origem; os demais ficam, com aviso.
# Preserva no alvo: references/{uso.jsonl,licoes.md,.estado.json,projetos/,propostas/,__pycache__/,.tmp/}.
# O Doc ID vive em $AGY_STATE_DIR/config.json (v1.15). Se o SKILL.md do alvo tiver um ID sem doc_id lá, aborta antes de sobrescrever;
# config.json inválido também aborta. Backup do alvo em ~/.claude/skill-backups/parceria-gemini-<data> (nunca dentro de skills/).
# Idempotente: sem diferenças imprime "nada a mudar" e sai 0 sem backup. Saídas: 0 ok, 1 bloqueio/erro, 64 uso ou destino errado, 66 origem ausente.
set -u
LC_COLLATE=C
AQUI="$(cd -P -- "$(dirname -- "$0")" && pwd -P)"
SRC="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini"
DEST="${HOME:-}/.claude/skills/parceria-gemini"; SECO=0; MANIFESTO=".sync-manifest"
while [ $# -gt 0 ]; do
  case "$1" in
    --destino) [ $# -ge 2 ] && [ -n "$2" ] || { echo "falta valor para --destino" >&2; exit 64; }; DEST="$2"; shift 2;;
    --seco) SECO=1; shift;;
    --help|-h) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0;;
    *) echo "opção desconhecida: $1" >&2; echo "uso: bash tools/sync.sh [--destino DIR] [--seco]" >&2; exit 64;;
  esac
done
[ -f "$SRC/SKILL.md" ] || { echo "erro: origem não encontrada: $SRC" >&2; exit 66; }
SRC="$(cd -P -- "$SRC" && pwd -P)"
# caminho absoluto sem criar nada: resolve o ancestral existente mais próximo e repõe o resto; falha se nenhum existir (unidade ausente)
_abs() {
  local p="$1" resto="" pai base
  while [ ! -d "$p" ]; do
    pai="$(dirname -- "$p")"; [ "$pai" != "$p" ] || return 1
    resto="/$(basename -- "$p")$resto"; p="$pai"
  done
  base="$(cd -P -- "$p" && pwd -P)" || return 1
  base="${base%/}$resto"; printf '%s' "${base:-/}"  # sem barra dupla na raiz: //x seria caminho de rede no Git Bash
}
_low() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }

# o destino é mesmo a skill? Lê só o campo name do frontmatter (aceita CRLF, BOM e aspas) e não valida o YAML:
# instalações até a v1.16.1 têm description inválida e precisam ser aceitas
eh_skill() {
  [ -f "$1" ] && LC_ALL=C awk '
    { sub(/\r$/, "") }
    NR == 1 { sub(/^\357\273\277/, ""); if ($0 != "---") exit; next }
    $0 == "---" { fim = 1; exit }
    /^name:[ \t]*(parceria-gemini|"parceria-gemini"|\047parceria-gemini\047)[ \t]*$/ { ok = 1 }
    END { exit !(ok && fim) }' "$1"
}
DEST_PEDIDO="$DEST"
DEST="$(_abs "$DEST")" || { echo "erro: não consegui resolver o destino (a unidade existe?): $DEST_PEDIDO" >&2; exit 64; }
[ "$DEST" != "$SRC" ] || { echo "erro: origem e destino são a mesma pasta" >&2; exit 64; }
EXISTE=0  # 1 = destino com conteúdo (já conferido como sendo a skill)
if [ -d "$DEST" ]; then
  CONTEUDO="$(ls -A -- "$DEST")" || { echo "erro: não consegui ler o destino: $DEST" >&2; exit 64; }
  if [ -n "$CONTEUDO" ]; then
    eh_skill "$DEST/SKILL.md" || { echo "erro: o destino não está vazio e não é a skill (falta SKILL.md com \"name: parceria-gemini\" no frontmatter): $DEST. Nada foi alterado." >&2; exit 64; }
    EXISTE=1
  fi
elif [ -e "$DEST" ] || [ -L "$DEST" ]; then
  echo "erro: o destino existe e não é uma pasta: $DEST" >&2; exit 64
fi
# valida o backup ANTES de criar qualquer pasta; compara sem diferenciar maiúsculas (NTFS)
BKROOT="$(_abs "${SYNC_BACKUP_DIR:-${HOME:-}/.claude/skill-backups}")" || { echo "erro: não consegui resolver a pasta de backup: ${SYNC_BACKUP_DIR:-}" >&2; exit 64; }
case "$(_low "$BKROOT/")" in "$(_low "$DEST")"/*|*/skills/*) echo "erro: o backup não pode ficar dentro de skills/ nem do alvo: $BKROOT" >&2; exit 64;; esac

# caminhos (relativos à skill) que pertencem ao alvo e nunca são sobrescritos nem removidos
dados() { case "$1" in
  "$MANIFESTO"|references/uso.jsonl|references/.estado.json|references/licoes.md|references/projetos|references/projetos/*|references/propostas|references/propostas/*|references/.tmp|references/.tmp/*|*/__pycache__|*/__pycache__/*|__pycache__|__pycache__/*) return 0;;
  *) return 1;; esac; }

S="$(mktemp -d)"; trap 'rm -rf "$S"' EXIT
ST="${AGY_STATE_DIR:-${HOME:-}/.claude/state/parceria-gemini}"
# caminho que o Python do Windows entende (C:/...)
_win() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
COMO_DOC="copie o ID (o trecho entre /d/ e /edit do link do Doc nesse SKILL.md) para {\"doc_id\": \"ID\"} em $(_win "$ST/config.json")"
# Doc ID do alvo x doc_id do config.json, pela regra única de references/projetos.py (nunca ecoa o ID).
# Imprime "ok", "falta" (o alvo tem ID e o config.json não) ou "invalido: MOTIVO"; vazio se não houver Python.
estado_doc() {
  local py="${AGY_PYTHON:-$(command -v python 2>/dev/null || command -v python3 2>/dev/null || true)}"
  [ -n "$py" ] || return 0
  "$py" -I -B - "$(_win "$SRC/references")" "$(_win "$DEST/SKILL.md")" "$(_win "$ST/config.json")" 2>/dev/null <<'PY' | tr -d '\r'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from projetos import ConfigInvalido, doc_id_valido, docs_no_texto, ler_config
skill = Path(sys.argv[2])
try:
    tem = doc_id_valido(ler_config(sys.argv[3]).get("doc_id"))
    docs = docs_no_texto(skill.read_text(encoding="utf-8", errors="replace")) if skill.is_file() else []
    print("falta" if docs and not tem else "ok")
except ConfigInvalido as e:
    print("invalido:", e)
PY
}
DOC="$(estado_doc)"; DOC_BLOQ=0
case "$DOC" in
  ok) ;;
  falta) DOC_BLOQ=1;;
  invalido:*) echo "erro: ${DOC#invalido: } Nada foi alterado." >&2; exit 1;;
  *) # sem Python: não dá para ler o config.json; só segue se o SKILL.md do alvo não citar Doc nenhum além do modelo
    if [ -f "$DEST/SKILL.md" ] && grep -Eo 'docs\.google\.com/document/(u/[0-9]+/)?d/[A-Za-z0-9_-]{6,}' "$DEST/SKILL.md" | grep -qv '/SEU_DOC_ID$'; then
      echo "erro: o SKILL.md do alvo tem um Doc ID e não consegui rodar o Python para conferir $ST/config.json (defina AGY_PYTHON). Nada foi alterado." >&2; exit 1
    fi;;
esac

# o que a origem instala (sem dados locais; licoes.md é só modelo: entra se o alvo não tiver)
( cd "$SRC" && find . -type f ! -path '*/__pycache__/*' ! -path './references/.tmp/*' ! -path './references/projetos/*' ! -path './references/propostas/*' ! -name uso.jsonl ! -name .estado.json ! -name "$MANIFESTO" ! -name '*.pyc' | sed 's|^\./||' | LC_ALL=C sort ) > "$S/lista"
[ -s "$S/lista" ] || { echo "erro: não consegui listar a origem: $SRC" >&2; exit 66; }
grep -vxF 'references/licoes.md' "$S/lista" > "$S/manifesto"
# compara
ALT=0; INS=0; REM=0; : > "$S/resumo"; : > "$S/trocar"; : > "$S/apagar"; : > "$S/sobra"; : > "$S/anterior"
while IFS= read -r rel; do
  if [ ! -e "$DEST/$rel" ]; then
    n=$(wc -l < "$SRC/$rel" | tr -d ' \r'); ALT=$((ALT+1)); INS=$((INS+n))
    echo " $rel | +$n (novo)" >> "$S/resumo"; echo "$rel" >> "$S/trocar"
  elif [ "$rel" != "references/licoes.md" ] && ! cmp -s "$SRC/$rel" "$DEST/$rel"; then
    a=$(diff "$DEST/$rel" "$SRC/$rel" | grep -c '^>'); r=$(diff "$DEST/$rel" "$SRC/$rel" | grep -c '^<')
    ALT=$((ALT+1)); INS=$((INS+a)); REM=$((REM+r))
    echo " $rel | +$a -$r" >> "$S/resumo"; echo "$rel" >> "$S/trocar"
  fi
done < "$S/lista"
# o que o alvo tem a mais: só sai o que o manifesto do sync anterior lista. Os nomes vêm do find (nunca do manifesto, que
# poderia citar ../x) e a comparação com a origem ignora maiúsculas (no NTFS, X.md e x.md são o mesmo arquivo)
if [ "$EXISTE" -eq 1 ]; then
  ( cd "$DEST" && find . -type f | sed 's|^\./||' | LC_ALL=C sort ) | while IFS= read -r rel; do dados "$rel" || printf '%s\n' "$rel"; done | grep -vixFf "$S/lista" > "$S/sobra"
  [ ! -f "$DEST/$MANIFESTO" ] || tr -d '\r' < "$DEST/$MANIFESTO" > "$S/anterior"
  grep -xFf "$S/anterior" "$S/sobra" > "$S/apagar"
  grep -vxFf "$S/anterior" "$S/sobra" > "$S/alheios"
  if [ -s "$S/alheios" ]; then
    { echo "aviso: arquivos fora do manifesto do sync ficam como estão (se forem restos de versão antiga, apague à mão):"; sed 's/^/  /' "$S/alheios"; } >&2
  fi
fi
while IFS= read -r rel; do
  n=$(wc -l < "$DEST/$rel" | tr -d ' \r'); ALT=$((ALT+1)); REM=$((REM+n)); echo " $rel | -$n (removido)" >> "$S/resumo"
done < "$S/apagar"
# grava SRC em DEST de forma atômica: cópia temporária ao lado e mv -f (ninguém lê arquivo pela metade)
gravar() { local tmpf="$2.sync-$$.tmp"; { mkdir -p -- "$(dirname -- "$2")" && cp -- "$1" "$tmpf" && mv -f -- "$tmpf" "$2"; } || { rm -f -- "$tmpf"; return 1; }; }
gravar_manifesto() {
  cmp -s "$S/manifesto" "$S/anterior" || gravar "$S/manifesto" "$DEST/$MANIFESTO" || { echo "erro ao gravar $DEST/$MANIFESTO" >&2; exit 1; }
}
if [ "$ALT" -eq 0 ]; then
  [ "$SECO" -eq 1 ] || gravar_manifesto
  echo "nada a mudar"; exit 0
fi
MSG_DOC="o SKILL.md do alvo tem um Doc ID e $ST/config.json não tem doc_id válido"
if [ "$DOC_BLOQ" -eq 1 ] && [ "$SECO" -eq 0 ]; then
  echo "erro: $MSG_DOC; abortado antes de sobrescrever (nada foi alterado). Antes, $COMO_DOC" >&2
  exit 1
fi
cat "$S/resumo"
echo " $ALT arquivos alterados, $INS inserções(+), $REM remoções(-)"
if [ "$SECO" -eq 1 ]; then
  [ "$DOC_BLOQ" -eq 0 ] || echo "aviso: $MSG_DOC; sem --seco o sync abortará. Antes, $COMO_DOC" >&2
  echo "seco: nada gravado"
  exit 0
fi
BK="nenhum, destino novo"
if [ "$EXISTE" -eq 1 ]; then
  mkdir -p -- "$BKROOT" || { echo "erro: não consegui criar a pasta de backup: $BKROOT" >&2; exit 64; }
  BK="$BKROOT/parceria-gemini-$(date +%Y%m%d-%H%M%S)"
  [ ! -e "$BK" ] || BK="$BK-$$"
  cp -r -- "$DEST" "$BK" || { echo "erro: backup falhou; nada foi alterado" >&2; exit 1; }
fi
while IFS= read -r rel; do
  gravar "$SRC/$rel" "$DEST/$rel" || { echo "erro ao copiar $rel (backup: $BK)" >&2; exit 1; }
done < "$S/trocar"
while IFS= read -r rel; do
  rm -f -- "${DEST:?}/${rel:?}" || { echo "erro ao remover $rel (backup: $BK)" >&2; exit 1; }  # o manifesto antigo fica: o próximo sync tenta de novo
done < "$S/apagar"
gravar_manifesto  # por último: só descreve um sync que terminou
echo "sincronizado em $DEST (backup: $BK)"
