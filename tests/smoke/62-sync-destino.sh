# Parte da suíte smoke (carregada por tests/smoke.sh com 'source'; usa o ambiente de tests/smoke/lib.sh).
# v1.16.2: sync.sh só mexe numa instalação da skill (1.4), remove só o que está no manifesto (1.4) e usa a regra única de doc_id (1.10)
SY="$AQUI/../tools/sync.sh"; S62="${T:?}/s62"; mkdir -p "$S62/estado"; BK62="$S62/bk"; MAN=".sync-manifest"
sy62() { HOME="$S62/h" AGY_STATE_DIR="$S62/estado" SYNC_BACKUP_DIR="$BK62" bash "$SY" "$@" >"$S62/out" 2>&1; RC=$?; }
foto62() { ( cd "$1" && find . -type f -exec md5sum {} + | LC_ALL=C sort ); }
# skill62 PASTA [LINHAS_EXTRAS_NO_SKILL.md]: instalação antiga, com a description inválida em YAML que a v1.16.1 real tem
skill62() { mkdir -p "$1/references"; printf -- '---\nname: parceria-gemini\ndescription: Dupla. No Claude Code: Antigravity CLI #retro\n---\n# x v0.1\n%s' "${2:-}" > "$1/SKILL.md"; }

# destino que não é a skill: recusa com 64, sem tocar em nada, com e sem --seco
mkdir -p "$S62/docs/sub"; printf 'tese\n' > "$S62/docs/tese.md"; printf 'x\n' > "$S62/docs/sub/a.txt"
mkdir -p "$S62/outra"; printf -- '---\nname: outra-skill\ndescription: fala da parceria-gemini\n---\nname: parceria-gemini\n' > "$S62/outra/SKILL.md"; printf 'y\n' > "$S62/outra/b.txt"
mkdir -p "$S62/sufixo"; printf -- '---\nname: parceria-gemini-fork\n---\n' > "$S62/sufixo/SKILL.md"
mkdir -p "$S62/semfm"; printf '# notas\nname: parceria-gemini\n' > "$S62/semfm/SKILL.md"
for d in docs outra sufixo semfm; do for s in "" --seco; do
  foto62 "$S62/$d" > "$S62/antes"; sy62 --destino "$S62/$d" $s
  [ $RC -eq 64 ] && grep -q "name: parceria-gemini" "$S62/out" && foto62 "$S62/$d" | cmp -s - "$S62/antes" && [ ! -e "$BK62" ]; t $? "v1.16.2: sync recusa destino '$d' ${s:-(gravando)} com 64 e não altera nada (rc=$RC)"
done; done
printf 'z\n' > "$S62/arquivo"; for s in "" --seco; do sy62 --destino "$S62/arquivo" $s; [ $RC -eq 64 ] && [ "$(cat "$S62/arquivo")" = z ]; t $? "v1.16.2: sync recusa destino que é arquivo ${s:-(gravando)} (rc=$RC)"; done
# destinos aceitos: inexistente, vazio e SKILL.md em CRLF, com BOM ou com o nome entre aspas
sy62 --destino "$S62/nova" --seco; [ $RC -eq 0 ] && [ ! -e "$S62/nova" ]; t $? "v1.16.2: --seco em destino inexistente sai 0 e não cria a pasta (rc=$RC)"
mkdir -p "$S62/vazia"; for d in nova vazia; do sy62 --destino "$S62/$d"; [ $RC -eq 0 ] && [ -f "$S62/$d/SKILL.md" ] && [ -s "$S62/$d/$MAN" ]; t $? "v1.16.2: sync instala em destino '$d' e grava o manifesto (rc=$RC)"; done
mkdir -p "$S62/crlf" "$S62/bom" "$S62/aspas"
printf -- '---\r\nname: parceria-gemini\r\ndescription: a: b\r\n---\r\n' > "$S62/crlf/SKILL.md"
printf -- '\xef\xbb\xbf---\nname: parceria-gemini\n---\n' > "$S62/bom/SKILL.md"
printf -- "---\ndescription: x\nname: 'parceria-gemini'  \n---\n" > "$S62/aspas/SKILL.md"
for d in crlf bom aspas; do sy62 --destino "$S62/$d" --seco; [ $RC -eq 0 ]; t $? "v1.16.2: sync aceita SKILL.md da skill em variante '$d' (rc=$RC)"; done

# caminho em unidade inexistente termina com 64 (era laço infinito) e ancestral na raiz não vira caminho de rede //x
Z62=""; for l in Z Y X W V U T; do [ -d "$l:/" ] || { Z62="$l:/x/pg"; break; }; done
if command -v cygpath >/dev/null 2>&1 && [ -n "$Z62" ]; then
  HOME="$S62/h" AGY_STATE_DIR="$S62/estado" SYNC_BACKUP_DIR="$BK62" timeout 20 bash "$SY" --destino "$Z62" --seco >"$S62/out" 2>&1; RC=$?
  [ $RC -eq 64 ] && grep -q "erro:" "$S62/out"; t $? "v1.16.2: --destino em unidade inexistente dá 64 (rc=$RC)"
  HOME="$S62/h" AGY_STATE_DIR="$S62/estado" SYNC_BACKUP_DIR="$Z62" timeout 20 bash "$SY" --destino "$S62/nova2" --seco >"$S62/out" 2>&1; RC=$?
  [ $RC -eq 64 ] && [ ! -e "$S62/nova2" ]; t $? "v1.16.2: backup em unidade inexistente dá 64 (rc=$RC)"
fi
sed -n '/^_abs() /,/^}/p' "$SY" > "$S62/abs.sh"
[ "$(bash -c '. "$1"; _abs /pg-nao-existe/a; echo; _abs /; echo; _abs "$2/x/y"' _ "$S62/abs.sh" "$S62")" = "$(printf '/pg-nao-existe/a\n/\n%s/x/y' "$(cd -P "$S62" && pwd -P)")" ]; t $? "v1.16.2: _abs resolve caminho na raiz sem barra dupla"

# instalação real, sem manifesto e com description inválida: aceita, preserva o desconhecido, avisa e cria o manifesto
A62="$S62/alvo"; skill62 "$A62"; printf 'velho\n' > "$A62/references/obsoleto.md"; printf 'meu\n' > "$A62/minhas-notas.txt"; printf 'u\n' > "$A62/references/uso.jsonl"
foto62 "$A62" > "$S62/antes"; sy62 --destino "$A62" --seco
[ $RC -eq 0 ] && grep -q "minhas-notas.txt" "$S62/out" && ! grep -q "removido" "$S62/out" && foto62 "$A62" | cmp -s - "$S62/antes"; t $? "v1.16.2: --seco sem manifesto avisa os desconhecidos, não promete remover e não grava (rc=$RC)"
sy62 --destino "$A62"
[ $RC -eq 0 ] && [ "$(cat "$A62/references/obsoleto.md")" = velho ] && [ "$(cat "$A62/minhas-notas.txt")" = meu ]; t $? "v1.16.2: sem manifesto, arquivos desconhecidos ficam (rc=$RC)"
grep -q "aviso:.*manifesto" "$S62/out" && grep -q "references/obsoleto.md" "$S62/out" && grep -q "minhas-notas.txt" "$S62/out" && ! grep -q "uso.jsonl" "$S62/out"; t $? "v1.16.2: o aviso lista os desconhecidos e não os dados locais"
grep -qxF "SKILL.md" "$A62/$MAN" && grep -qxF "references/agy_call.sh" "$A62/$MAN" && ! grep -qE "minhas-notas|obsoleto|uso\.jsonl|licoes\.md|sync-manifest" "$A62/$MAN"; t $? "v1.16.2: o manifesto lista só o que o sync instalou"
sy62 --destino "$A62"; [ $RC -eq 0 ] && grep -qx "nada a mudar" "$S62/out" && [ "$(find "$BK62" -mindepth 1 -maxdepth 1 | grep -c .)" -ge 1 ]; t $? "v1.16.2: segunda execução diz nada a mudar (rc=$RC)"

# com manifesto: remove só o que ele lista e saiu da origem (com CRLF, dados locais e caminhos de fora no manifesto)
printf 'saiu\n' > "$A62/references/saiu.md"; printf 'fora\n' > "$S62/fora.txt"
printf 'references/saiu.md\r\nreferences/uso.jsonl\r\n../fora.txt\r\n%s\r\n' "$MAN" >> "$A62/$MAN"
sy62 --destino "$A62" --seco; [ $RC -eq 0 ] && grep -q "references/saiu.md.*removido" "$S62/out" && [ -f "$A62/references/saiu.md" ]; t $? "v1.16.2: --seco mostra o que o manifesto manda remover (rc=$RC)"
sy62 --destino "$A62"
[ $RC -eq 0 ] && [ ! -e "$A62/references/saiu.md" ] && find "$BK62" -name saiu.md | grep -q .; t $? "v1.16.2: arquivo do manifesto que saiu da origem é removido, com cópia no backup (rc=$RC)"
[ -f "$A62/references/obsoleto.md" ] && [ -f "$A62/minhas-notas.txt" ] && [ -f "$A62/references/uso.jsonl" ] && [ -f "$S62/fora.txt" ] && [ -s "$A62/$MAN" ]; t $? "v1.16.2: desconhecidos, dados locais, arquivos de fora e o próprio manifesto ficam"
[ -s "$A62/$MAN" ] && ! grep -q "saiu.md" "$A62/$MAN"; t $? "v1.16.2: o manifesto novo não lista o que saiu"
# instalação idêntica sem manifesto: nada a mudar, mas o manifesto nasce (menos em --seco)
rm -f -- "${A62:?}/${MAN:?}"; sy62 --destino "$A62" --seco; [ $RC -eq 0 ] && [ ! -e "$A62/$MAN" ]; t $? "v1.16.2: --seco nunca grava o manifesto (rc=$RC)"
sy62 --destino "$A62"; [ $RC -eq 0 ] && grep -qx "nada a mudar" "$S62/out" && [ -s "$A62/$MAN" ]; t $? "v1.16.2: instalação idêntica sem manifesto ganha o manifesto (rc=$RC)"

# regra única de doc_id: sync e migrador concordam em cada config.json, e o migrador sempre destrava o sync
ID62="1AbC_dEf-123"; URL62="https://docs.google.com/document/d"; CFG62="$S62/estado/config.json"
B62="$S62/doc"; mig62() { python "$REF/migrar_estado.py" --origem "$B62/references" --destino "$S62/estado" --backup "$S62/bkm" >"$S62/mout" 2>&1; }
novo62() { rm -rf -- "${S62:?}/doc" "${S62:?}/estado"; mkdir -p "$S62/estado"; skill62 "$B62" "$1"; }
conf62() { case "$1" in
  ausente) ;; vazio-obj) printf '{}' > "$CFG62";; placeholder) printf '{"doc_id": "SEU_DOC_ID"}' > "$CFG62";;
  numero) printf '{"doc_id": 1234567}' > "$CFG62";; curto) printf '{"doc_id": "abc"}' > "$CFG62";; esac; }
for c in ausente vazio-obj placeholder numero curto; do
  novo62 "Doc $URL62/SEU_DOC_ID/edit e $URL62/$ID62/edit"; conf62 $c; foto62 "$B62" > "$S62/antes"; sy62 --destino "$B62"; R1=$RC
  foto62 "$B62" | cmp -s - "$S62/antes"; I1=$?; ! grep -q "$ID62" "$S62/out"; E1=$?; mig62; R2=$?; sy62 --destino "$B62"
  [ $R1 -eq 1 ] && [ $I1 -eq 0 ] && [ $E1 -eq 0 ] && [ $R2 -eq 0 ] && [ $RC -eq 0 ]; t $? "v1.16.2: doc_id '$c': sync para sem mostrar o ID, migrador resolve, sync passa ($R1/$R2/$RC)"
done
novo62 "Doc $URL62/$ID62/edit"; printf '\xef\xbb\xbf{"doc_id": "%s"}' "$ID62" > "$CFG62"; sy62 --destino "$B62"; [ $RC -eq 0 ]; t $? "v1.16.2: config.json com BOM é lido pelo sync (rc=$RC)"
for c in '{quebrado' '[]' ''; do for s in "" --seco; do
  novo62 "Doc $URL62/$ID62/edit"; printf '%s' "$c" > "$CFG62"; foto62 "$B62" > "$S62/antes"; sy62 --destino "$B62" $s; R1=$RC; grep -q "config.json inválido" "$S62/out"; G1=$?; mig62; R2=$?
  [ $R1 -eq 1 ] && [ $G1 -eq 0 ] && [ $R2 -eq 1 ] && grep -q "config.json inválido" "$S62/mout" && ! grep -q "nada a migrar" "$S62/mout" && foto62 "$B62" | cmp -s - "$S62/antes"; t $? "v1.16.2: config.json inválido '$c' $s: sync e migrador saem 1 nomeando o arquivo ($R1/$R2)"
done; done
novo62 "Doc $URL62/SEU_DOC_ID/edit"; sy62 --destino "$B62"; [ $RC -eq 0 ]; t $? "v1.16.2: SKILL.md só com o modelo SEU_DOC_ID não bloqueia (rc=$RC)"
novo62 "Doc $URL62/$ID62/edit"; foto62 "$B62" > "$S62/antes"; AGY_PYTHON="$S62/nao-existe" sy62 --destino "$B62"; [ $RC -eq 1 ] && foto62 "$B62" | cmp -s - "$S62/antes"; t $? "v1.16.2: sem Python e com Doc ID no alvo, sync para em vez de adivinhar (rc=$RC)"
