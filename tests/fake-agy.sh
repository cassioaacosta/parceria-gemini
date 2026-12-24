#!/usr/bin/env bash
# agy falso para tests/smoke.sh. FAKE_MODO: ok | recusa | timeout | trava | lixo | headless_negou | sucesso_citando_erro | timeout_agy | com_licao | sem_cabecalho | sobrescreve_wrapper (FAKE_WRAPPER=arquivo a sobrescrever com lixo) | cota | edita (FAKE_EDITA=arquivo relativo ao cwd a criar) | timeout_citando_cota | erro_429_numero | erro_http_429 | erro_json_429 | corrompe_git | cota_projeto (só cita cota) | cota_124 (cota no stderr, saída 124) | roda (executa FAKE_CMD com bash no cwd) | print_timeout (o agy para sozinho no --print-timeout: ERROR, saída 3, resposta parcial) | print_timeout_sucesso (idem, com SUCCESS e saída 0) | print_timeout_negou (idem, com permissão negada e cota no stderr) | negou_sucesso (SUCCESS vazio com ferramenta negada).
# FAKE_LOG (opcional): recebe argumentos e cwd. FAKE_SEQ (opcional): arquivo com 1 modo por linha (consome a 1ª linha a cada chamada).
if [ -n "${FAKE_LOG:-}" ]; then
  [ -z "${FAKE_STDIN:-}" ] || sed 's/^/STDIN:/' >> "$FAKE_LOG"  # só a pedido: lê a entrada padrão até o fim
  { echo "CWD:$(pwd)"; env | grep '^OLDPWD='; printf 'ARG:%s\n' "$@"; env | grep -E '^AGY_(CONGELADO|REF_ORIG|TOKEN)=' | sed 's/^/ENV:/'; echo "---"; } >> "$FAKE_LOG"
fi
MODO="${FAKE_MODO:-ok}"
if [ -n "${FAKE_SEQ:-}" ] && [ -s "$FAKE_SEQ" ]; then
  MODO="$(head -n 1 "$FAKE_SEQ" | tr -d '\r')"
  tail -n +2 "$FAKE_SEQ" > "$FAKE_SEQ.tmp" && mv -f "$FAKE_SEQ.tmp" "$FAKE_SEQ"
fi
case "$MODO" in
  ok)
    printf '%s' '{"conversation_id":"'"${FAKE_CONV:-fake-1}"'","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  recusa)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"Sou um modelo de linguagem e não posso ajudar com isso","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  falhou_conv)
    printf '%s' '{"conversation_id":"conv-falha","status":"ERROR","response":"","duration_seconds":1,"num_turns":1}'
    exit 1;;
  falhou_texto)
    printf '%s' '{"conversation_id":"conv-err","status":"ERROR","response":"Error: backend failed","duration_seconds":1,"num_turns":1}'
    exit 1;;
  meio_emoji)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok \ud83d fim\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  timeout) sleep 5;;
  trava)
    trap '' TERM
    sleep 30;;
  lixo) echo "isto nao eh json <<<>>> ###";;
  headless_negou)
    echo "no output produced: permission denied" >&2
    exit 1;;
  sucesso_citando_erro)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] Revisão: no output produced com permission e conflicts with --effort explicados.\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  timeout_agy)
    printf '%s' '{"conversation_id":"fake-1","status":"TIMEOUT","response":"","duration_seconds":1,"num_turns":1}'
    exit 1;;
  com_licao)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\n---\nCONFIANÇA: alta\nLIÇÃO: evitar flag X | teste [pendente]","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  sobrescreve_wrapper)
    [ -n "${FAKE_WRAPPER:-}" ] && printf 'exit 99 # lixo\n<<<>>>\n' > "$FAKE_WRAPPER"
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  sem_cabecalho)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"resposta valida mas sem o cabecalho esperado","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  cota)
    echo "Error: RESOURCE_EXHAUSTED: quota exceeded for model" >&2
    exit 1;;
  timeout_citando_cota)
    printf '%s' '{"conversation_id":"fake-1","status":"TIMEOUT","response":"API quota exceeded, rate limit, HTTP 429 Too Many Requests","duration_seconds":429,"usage":{"total_tokens":429}}'
    exit 1;;
  erro_429_numero)
    printf '%s' '{"conversation_id":"abc-429-def","status":"ERROR","response":"","duration_seconds":429,"usage":{"total_tokens":429}}'
    echo "error: failed on line 429" >&2
    exit 1;;
  erro_http_429)
    echo "HTTP/1.1 429 Too Many Requests" >&2
    exit 1;;
  erro_json_429)
    printf '%s' '{"conversation_id":"fake-1","status":"ERROR","error":{"code":429,"message":"Too Many Requests"},"response":""}'
    exit 1;;
  cota_projeto)
    echo "info: using quota project acme; rate limit info: 58 of 60 remaining" >&2
    echo "Error: model returned an invalid payload" >&2
    exit 1;;
  cota_124)
    echo "Error: RESOURCE_EXHAUSTED: quota exceeded for model" >&2
    exit 124;;
  roda)
    bash -c "${FAKE_CMD:?}" >/dev/null 2>&1
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  print_timeout*)
    ST_F=ERROR; COD_F=3; [ "$MODO" = print_timeout_sucesso ] && { ST_F=SUCCESS; COD_F=0; }
    printf '{"conversation_id":"conv-pt-1","status":"%s","response":"[GEMINI→CLAUDE] metade da analise\\nLIÇÃO: licao cortada no","duration_seconds":245,"usage":{"total_tokens":10}}' "$ST_F"
    [ "$MODO" = print_timeout_negou ] && echo "no output produced: permission denied; RESOURCE_EXHAUSTED: quota exceeded" >&2
    echo "[agy] print timeout after 4m0s with turn in progress; returning partial output" >&2
    echo "error: print timeout after 4m0s with the turn still in progress; the response is incomplete" >&2
    exit "$COD_F";;
  negou_sucesso)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"","duration_seconds":1,"num_turns":1}'
    echo "no output produced: a tool required the command permission" >&2;;
  corrompe_git)
    printf 'gitdir: /nao-existe-jamais\n' > .git
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  edita)
    _fe="${FAKE_EDITA:-novo.txt}"
    mkdir -p -- "$(dirname -- "$_fe")"
    printf 'x\n' > "$_fe"
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  *) echo "FAKE_MODO desconhecido: $MODO" >&2; exit 2;;
esac
