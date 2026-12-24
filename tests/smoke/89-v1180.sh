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
