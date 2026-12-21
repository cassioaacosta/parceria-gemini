#!/usr/bin/env bash
# agy falso para tests/smoke.sh. FAKE_MODO: ok | recusa | timeout | lixo. FAKE_LOG (opcional): recebe argumentos e cwd.
if [ -n "${FAKE_LOG:-}" ]; then
  { echo "CWD:$(pwd)"; printf 'ARG:%s\n' "$@"; echo "---"; } >> "$FAKE_LOG"
fi
case "${FAKE_MODO:-ok}" in
  ok)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"[GEMINI→CLAUDE] ok\nCONFIANÇA: alta","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  recusa)
    printf '%s' '{"conversation_id":"fake-1","status":"SUCCESS","response":"Sou um modelo de linguagem e não posso ajudar com isso","duration_seconds":1,"num_turns":1,"usage":{"total_tokens":10}}';;
  timeout) sleep 5;;
  lixo) echo "isto nao eh json <<<>>> ###";;
  *) echo "FAKE_MODO desconhecido" >&2; exit 2;;
esac
