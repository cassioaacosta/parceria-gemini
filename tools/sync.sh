#!/usr/bin/env bash
# Sincroniza a skill do repositório com a skill instalada, sem perder dados locais.
# Uso: bash tools/sync.sh [--destino DIR] [--seco] [--help]
#   --destino DIR  skill alvo (padrão: ~/.claude/skills/parceria-gemini)
#   --seco         mostra o que mudaria, sem gravar nada
# Preserva no alvo: references/{uso.jsonl,licoes.md,.estado.json,projetos/,propostas/,__pycache__/,.tmp/}.
# Troca SEU_DOC_ID pelo Doc ID já presente no SKILL.md do alvo (sem ID: mantém o placeholder e avisa).
# Backup do alvo em ~/.claude/skill-backups/parceria-gemini-<data> (nunca dentro de skills/) antes de sobrescrever.
# Idempotente: sem diferenças imprime "nada a mudar" e sai 0 sem backup. Saídas: 0 ok, 64 uso, 66 origem/alvo ausente.
set -u
LC_COLLATE=C
AQUI="$(cd -P -- "$(dirname -- "$0")" && pwd -P)"
SRC="$AQUI/../plugins/parceria-gemini/skills/parceria-gemini"
DEST="${HOME:-}/.claude/skills/parceria-gemini"; SECO=0
while [ $# -gt 0 ]; do
  case "$1" in
    --destino) [ $# -ge 2 ] && [ -n "$2" ] || { echo "falta valor para --destino" >&2; exit 64; }; DEST="$2"; shift 2;;
    --seco) SECO=1; shift;;
    --help|-h) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0;;
    *) echo "opção desconhecida: $1" >&2; echo "uso: bash tools/sync.sh [--destino DIR] [--seco]" >&2; exit 64;;
  esac
done
[ -f "$SRC/SKILL.md" ] || { echo "erro: origem não encontrada: $SRC" >&2; exit 66; }
SRC="$(cd -P -- "$SRC" && pwd -P)"
VAZIO=0
if [ ! -d "$DEST" ]; then
  if [ "$SECO" -eq 1 ]; then VAZIO=1; else mkdir -p -- "$DEST" || { echo "erro: não consegui criar o alvo: $DEST" >&2; exit 64; }; fi
fi
[ "$VAZIO" -eq 1 ] || DEST="$(cd -P -- "$DEST" && pwd -P)"
[ "$DEST" != "$SRC" ] || { echo "erro: origem e destino são a mesma pasta" >&2; exit 64; }
BKROOT="${SYNC_BACKUP_DIR:-${HOME:-}/.claude/skill-backups}"
# valida o backup ANTES de criar qualquer pasta: resolve o ancestral existente mais próximo e compara sem diferenciar maiúsculas (NTFS)
_bk_abs() { local p="$1" resto=""; while [ ! -d "$p" ]; do resto="/$(basename -- "$p")$resto"; p="$(dirname -- "$p")"; done; printf '%s%s' "$(cd -P -- "$p" && pwd -P)" "$resto"; }
BKROOT="$(_bk_abs "$BKROOT")" || { echo "erro: pasta de backup inválida" >&2; exit 64; }
_low() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
case "$(_low "$BKROOT/")" in "$(_low "$DEST")"/*|*/skills/*) echo "erro: o backup não pode ficar dentro de skills/ nem do alvo: $BKROOT" >&2; exit 64;; esac

# caminhos (relativos à skill) que pertencem ao alvo e nunca são sobrescritos nem removidos
dados() { case "$1" in
  references/uso.jsonl|references/.estado.json|references/licoes.md|references/projetos|references/projetos/*|references/propostas|references/propostas/*|references/.tmp|references/.tmp/*|*/__pycache__|*/__pycache__/*|__pycache__|__pycache__/*) return 0;;
  *) return 1;; esac; }

S="$(mktemp -d)"; trap 'rm -rf "$S"' EXIT
mkdir -p "$S/novo"
[ "$VAZIO" -eq 0 ] || { mkdir -p "$S/vazio"; DEST="$S/vazio"; }
# Doc ID do alvo
ID=""
if [ -f "$DEST/SKILL.md" ]; then
  ID="$(grep -o 'docs\.google\.com/document/d/[A-Za-z0-9_-]\{6,\}' "$DEST/SKILL.md" 2>/dev/null | head -1 | sed 's|.*/d/||')"
fi
if [ -z "$ID" ] || [ "$ID" = "SEU_DOC_ID" ]; then
  ID=""; echo "aviso: nenhum Doc ID no SKILL.md do alvo; mantendo o placeholder SEU_DOC_ID" >&2
fi
# monta a versão nova (sem dados locais; licoes.md só entra se o alvo não tiver)
( cd "$SRC" && find . -type f ! -path '*/__pycache__/*' ! -path './references/.tmp/*' ! -path './references/projetos/*' ! -path './references/propostas/*' ! -name uso.jsonl ! -name .estado.json ! -name '*.pyc' | sed 's|^\./||' | LC_ALL=C sort ) > "$S/lista"
while IFS= read -r rel; do
  [ "$rel" = "references/licoes.md" ] && [ -e "$DEST/$rel" ] && continue
  mkdir -p "$S/novo/$(dirname "$rel")"; cp -- "$SRC/$rel" "$S/novo/$rel"
  if [ -n "$ID" ] && grep -q 'SEU_DOC_ID' "$S/novo/$rel" 2>/dev/null; then sed -i "s/SEU_DOC_ID/$ID/g" "$S/novo/$rel"; fi
done < "$S/lista"
# compara
ALT=0; INS=0; REM=0; : > "$S/resumo"; : > "$S/trocar"; : > "$S/apagar"
while IFS= read -r rel; do
  [ -e "$S/novo/$rel" ] || continue
  if [ ! -e "$DEST/$rel" ]; then
    n=$(wc -l < "$S/novo/$rel" | tr -d ' \r'); ALT=$((ALT+1)); INS=$((INS+n))
    echo " $rel | +$n (novo)" >> "$S/resumo"; echo "$rel" >> "$S/trocar"
  elif ! cmp -s "$S/novo/$rel" "$DEST/$rel"; then
    a=$(diff "$DEST/$rel" "$S/novo/$rel" | grep -c '^>'); r=$(diff "$DEST/$rel" "$S/novo/$rel" | grep -c '^<')
    ALT=$((ALT+1)); INS=$((INS+a)); REM=$((REM+r))
    echo " $rel | +$a -$r" >> "$S/resumo"; echo "$rel" >> "$S/trocar"
  fi
done < "$S/lista"
# arquivos do alvo que não existem mais na origem (exceto dados locais)
( cd "$DEST" && find . -type f | sed 's|^\./||' | LC_ALL=C sort ) | while IFS= read -r rel; do
  dados "$rel" && continue
  grep -qxF -- "$rel" "$S/lista" && continue
  echo "$rel"
done > "$S/apagar"
while IFS= read -r rel; do
  n=$(wc -l < "$DEST/$rel" | tr -d ' \r'); ALT=$((ALT+1)); REM=$((REM+n)); echo " $rel | -$n (removido)" >> "$S/resumo"
done < "$S/apagar"
if [ "$ALT" -eq 0 ]; then echo "nada a mudar"; exit 0; fi
cat "$S/resumo"
echo " $ALT arquivos alterados, $INS inserções(+), $REM remoções(-)"
if [ "$SECO" -eq 1 ]; then echo "seco: nada gravado"; exit 0; fi
mkdir -p -- "$BKROOT" || { echo "erro: não consegui criar a pasta de backup: $BKROOT" >&2; exit 64; }
BK="$BKROOT/parceria-gemini-$(date +%Y%m%d-%H%M%S)"
[ ! -e "$BK" ] || BK="$BK-$$"
cp -r -- "$DEST" "$BK" || { echo "erro: backup falhou; nada foi alterado" >&2; exit 1; }
while IFS= read -r rel; do
  mkdir -p "$DEST/$(dirname "$rel")"; cp -- "$S/novo/$rel" "$DEST/$rel" || { echo "erro ao copiar $rel (backup em $BK)" >&2; exit 1; }
done < "$S/trocar"
while IFS= read -r rel; do rm -f -- "$DEST/$rel"; done < "$S/apagar"
echo "sincronizado em $DEST (backup: $BK)"
