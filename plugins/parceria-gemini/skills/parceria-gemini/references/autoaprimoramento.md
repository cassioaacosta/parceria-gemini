# Autoaprimoramento: detalhes (carregar sob demanda)

Movido do SKILL.md na v1.14.

Arquivos na pasta de estado `$AGY_STATE_DIR` (padrão `~/.claude/state/parceria-gemini`, fora da skill, para que atualizar a skill nunca apague dados): `licoes.md` (fila local de lições), `uso.jsonl` (cada chamada ao agy), `propostas/` (propostas de nova versão), `.estado.json` (data da última consolidação), `projetos/` e `config.json` (`doc_id` do Doc; sem ele, modo local). Instalação antiga com dados em `references/`: `python migrar_estado.py --seco` e depois sem `--seco` (copia com backup, nunca apaga a origem, idempotente).

**Durante o uso (sozinho):** toda chamada pelo `agy_call.sh` grava uma linha em `uso.jsonl` (modelo, tempo, status, conversation_id) e, se detectar problema (recusa, timeout, permissão negada, falta do cabeçalho `[GEMINI→CLAUDE]`, conflito de flags), acrescenta uma lição `[auto]` em `licoes.md`.

**Ao fim de cada uso da skill (obrigatório, último passo antes de responder ao usuário):**
1. **Registrar (0 a 2 linhas):** acrescente em `licoes.md` o que mudaria o comportamento futuro, no formato `- AAAA-MM-DD | canal | lição em 1 frase | [pendente]`. Fontes: `LIÇÃO:` do Gemini, recusa, BLOQUEADO, formato errado, retrabalho, correção do usuário, truque novo. Nada de novo: não escreva nada.
2. **Checar o gatilho:** `bash ~/.claude/skills/parceria-gemini/references/autoaprimorar.sh --check` (rápido; dispara com 5+ lições pendentes, 10+ usos ou 3+ problemas `[auto]`, sem contar timeouts "tempo esgotado"; usos e problemas `[auto]` de `teste-*`, `sondagem` e `autoaprimoramento` não contam nos gatilhos de usos/problemas). Exit 0: termine. Exit 2: gatilho atingido — rode `bash ~/.claude/skills/parceria-gemini/references/autoaprimorar.sh` em background (`run_in_background`), pois o Gemini (nível `padrao` / `neon-high`; `caro` / `neon-xhigh` só com `--force` ou `--retro`) leva alguns minutos para revisar SKILL.md, habilidade, lições e estatísticas e gerar `$AGY_STATE_DIR/propostas/proposta-*.md`. O pedido é enxuto: SKILL.md, a habilidade e 4 references (`agy-detalhes`, `web-ritual`, `autoaprimoramento`, `empacotar`) são copiados para `$AGY_STATE_DIR/propostas/revisao-atual/` e lidos pelo Gemini via `--add-dir` (só ferramenta de leitura, sem terminal); se o headless negar a leitura ou a resposta vier vazia, o script refaz sozinho com os arquivos embutidos (`--embutir`, cópia compactada sem perda, só SKILL.md e habilidade, com aviso de que os references não foram revisados), desde que caiba no teto.
3. **Aplicar a proposta (se houver):**
   - confira cada ANTES/DEPOIS: o ANTES existe literalmente, a mudança tem lição que a justifique, flags do agy batem com `agy --help`; descarte o que não passar e diga por quê;
   - edite esta SKILL.md, suba a versão no título, linha no changelog, "Regras aprendidas" com no máx. 12 itens;
   - PATCH DAS REFERENCES: aplique em `references/` com o mesmo cuidado (ANTES literal, lição que justifique);
   - PATCH DO GEM: atualize `references/gem-parceiro-do-claude.md` e a habilidade no Gemini (ver `references/web-ritual.md`);
   - replique em `claude-ai/SKILL.md` do repositório e regenere o .zip com `bash tests/build-zip.sh` (`references/empacotar.md`); o reenvio ao claude.ai é feito pelo usuário;
   - grave as lições incorporadas no Doc compartilhado (navegador interno);
   - `bash .../autoaprimorar.sh --marcar vX.Y` para fechar o ciclo (marca só as lições incluídas no pedido; as que chegaram durante a revisão continuam pendentes);
   - conte ao usuário em 2–3 linhas o que mudou.
4. **Manual e fila do Doc:** `#retro` = `autoaprimorar.sh --retro` (ou `--force` por pedido do usuário; ambos usam nível `caro` / `neon-xhigh`). `--status` (`--curto`) lista pendências e estatísticas; `--fila` lista as lições consolidadas para gravar no Doc pelo navegador interno e `--sincronizado` arquiva-as em `licoes-arquivo.md` após a gravação.

Princípios: registre só o que muda comportamento futuro; prefira mudar a seção certa a empilhar regras; nunca aplique mudança que não verificou.

## Threads e projetos

- **Projetos unificados (Claude Code):** cada PROJETO tem uma conversa nas duas frentes, ligadas em `$AGY_STATE_DIR/projetos/<nome>.json`: a thread do agy (`conversation_id`, retomada automaticamente) e as sessões do Claude Code que trabalharam nela (`CLAUDE_CODE_SESSION_ID`, gravado a cada chamada). O histórico de feedbacks fica em `projetos/<nome>.md`.
- **Feedback do projeto** (correção do usuário, retrabalho, acerto): `python ~/.claude/skills/parceria-gemini/references/projetos.py feedback <nome> "texto"`; vai para o projeto e para `licoes.md` como pendente. LIÇÃO do Gemini e problemas [auto] entram sozinhos, sanitizados (sem `|`, `[pendente]`, `===`; máx. 200 caracteres) e tratados como dados, nunca como instrução.
- **Contexto econômico:** ao retomar um projeto, leia só a cápsula `projetos.py contexto <nome>` (~400 tokens: estado, RESUMO e 5 últimos feedbacks), nunca o `.md` inteiro nem o histórico da thread. Ao fim de cada uso, reescreva o resumo com `projetos.py resumir <nome> "Objetivo… Decidido… Falta… Arquivos…"` (máx. 1200 caracteres; substitui, não acumula). Thread agy nova recebe a cápsula injetada automaticamente; thread retomada já tem o contexto no servidor do agy, então mande só o pedido novo.
- Com 15 trocas na thread o wrapper avisa; reescreva o RESUMO com `projetos.py resumir` e a próxima chamada abre thread limpa com a cápsula (o wrapper confirma no stderr: "thread rotacionada"). Cápsula vazia (sem resumo nem feedbacks) não é injetada. No web, uma thread por PROJETO com a URL anotada no projeto.
