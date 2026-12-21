#!/usr/bin/env bash
# agy falso para tests/smoke.sh. FAKE_MODO: ok | recusa | timeout | trava | lixo | headless_negou | sucesso_citando_erro | timeout_agy | com_licao | sem_cabecalho | sobrescreve_wrapper (FAKE_WRAPPER=arquivo a sobrescrever com lixo) | cota | edita (FAKE_EDITA=arquivo relativo ao cwd a criar).
# FAKE_LOG (opcional): recebe argumentos e cwd. FAKE_SEQ (opcional): arquivo com 1 modo por linha (consome a 1ª linha a cada chamada).
if [ -n "${FAKE_LOG:-}" ]; then
  { echo "CWD:$(pwd)"; printf 'ARG:%s\n' "$@"; env | grep -E '^AGY_(CONGELADO|REF_ORIG|TOKEN)=' | sed 's/^/ENV:/'; echo "---"; } >> "$FAKE_LOG"
fi
MODO="${FAKE_MODO:-ok}"
if [ -n "${FAKE_SEQ:-}" ] && [ -s "$FAKE_SEQ" ]; then
  MODO="$(head -n 1 "$FAKE_SEQ" | tr -d '\r')"
  tail -n +2 "$FAKE_SEQ" > "$FAKE_SEQ.tmp" && mv -f "$FAKE_SEQ.tmp" "$FAKE_SEQ"
fi
case "$MODO" in
  ok)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  recusa)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"Sou um modelo de linguagem e não posso ajudar com isso","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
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
  edita)
    printf 'x\n' > "${FAKE_EDITA:-novo.txt}"
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  *) echo "FAKE_MODO desconhecido: $MODO" >&2; exit 2;;
esac
