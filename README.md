# Parceria Claude ⇄ Gemini

**Claude e Gemini trabalhando em dupla.** O Claude coordena, executa e decide; o Gemini pesquisa, acessa o Google e faz a revisão crítica. A cada uso a skill junta lições e propõe melhorias, aplicadas só com o seu OK.

No **Claude Code** o parceiro é o [Antigravity CLI](https://antigravity.google) (`agy -p`, sempre em `--mode plan`, só leitura — exceção: `--editar DIR` em worktrees git linkados `auto/*`). O Gemini web fica para apps Google, Deep Research, imagens e habilidades do Gemini. Para perguntar a um conjunto de documentos com citações, a skill usa o Gemini Notebook (antigo NotebookLM) pelo navegador.

## Comece aqui (Windows)

1. **Git e Python**, se ainda não tiver: no PowerShell, `winget install Git.Git` e `winget install Python.Python.3.13`. Feche e abra o terminal.
2. **Antigravity CLI:** no PowerShell, `irm https://antigravity.google/cli/install.ps1 | iex`. Depois rode `agy` e entre com a sua conta Google.
3. **A skill**, no Claude Code: `/plugin install parceria-gemini --marketplace cassioaacosta/parceria-gemini`.
4. **Teste:** peça ao Claude "pergunte ao Gemini se está tudo funcionando".

Depois é só pedir em português: "peça uma segunda opinião ao Gemini sobre este plano", "peça ao Gemini para revisar este diff às cegas", "pesquise com o Gemini o que mudou nesta norma".

Se aparecer "Python não encontrado" com o Python instalado, ponha na variável de ambiente `AGY_PYTHON` o caminho do `python.exe`: o atalho da Microsoft Store não serve.

**Trabalha com saúde? Não envie dados de pacientes.** Leia [Segurança](#segurança) antes de usar.

## Instalação

| Onde | Como | Versão |
|---|---|---|
| **Claude Code** | `/plugin install parceria-gemini --marketplace cassioaacosta/parceria-gemini` | 1.24.0 |
| **claude.ai (chat)** | Plugins → Adicionar → Fazer upload de plugin → [`claude-ai/parceria-gemini-chat.zip`](claude-ai/parceria-gemini-chat.zip) | 1.24.0 |
| **Antigravity (agy)** | `agy plugin install https://github.com/cassioaacosta/parceria-gemini/tree/main/plugins/parceiro-do-claude-antigravity` | 1.6 |
| **Gemini web** | gemini.google.com → Habilidades → nova habilidade `parceiro-do-claude` → colar [`gemini-web/parceiro-do-claude.md`](gemini-web/parceiro-do-claude.md) | 1.7 |

**Claude Code: escolha um caminho só, plugin OU `sync.sh`.** O caminho oficial é o plugin (`/plugin install`, linha acima); `bash tools/sync.sh` fica para desenvolvimento (segue este clone e copia a skill para `~/.claude/skills/parceria-gemini`; recusa um `--destino` que não seja a skill e só remove arquivos que ele mesmo instalou, listados em `.sync-manifest`). Os exemplos do SKILL.md resolvem `K` por `${CLAUDE_SKILL_DIR}/references`, que o Claude Code troca pela pasta da skill no plugin e na instalação via `sync.sh`, com fallback em `~/.claude/skills/parceria-gemini/references` (o wrapper acha a própria pasta pelo diretório do script e o `agy` pelo PATH, depois por `%LOCALAPPDATA%\agy\bin`).

**Estado fora da skill (v1.15).** Lições, uso, projetos, propostas e `config.json` ficam em `AGY_STATE_DIR` (padrão `~/.claude/state/parceria-gemini`, em `%USERPROFILE%`, nunca em `%LOCALAPPDATA%`), então atualizar a skill não apaga dados. Quem vem de uma versão anterior à 1.15 copia à mão `references/{uso.jsonl,licoes.md,.estado.json,projetos,propostas}` da instalação antiga para essa pasta e grava o ID do Doc em `config.json` (`doc_id`; o ID nunca vai para o repositório).

**Aviso: skill duplicada.** Plugin e `sync.sh` juntos (ou um plugin antigo da parceria ainda ligado) deixam duas skills `parceria-gemini` ativas, com versões diferentes. Confira em `/plugin` e `/skills` e mantenha uma só.

Requisitos do canal agy: Antigravity CLI instalado e logado, Git Bash e Python no Windows (ver [Comece aqui](#comece-aqui-windows)).

Testes: `bash tests/smoke.sh` (completo, padrão no CI; agy falso, partes em `tests/smoke/*.sh`), `SMOKE_RAPIDO=1 bash tests/smoke.sh` ou `bash tests/smoke.sh --rapido` (modo rápido local; a linha final diz o que ficou de fora) e `python -m unittest discover -s tests/py -t tests/py`, no CI em Windows e Ubuntu com `shellcheck` no Ubuntu (macOS entra no primeiro uso real em macOS). Contrato com o agy real, manual e fora do CI: `bash tests/real-agy.sh` (0 tokens: `--help`, `models`, `--seco`) e `bash tests/real-agy.sh --live` (1 chamada barata com `--add-dir`; valida JSON, `usage.total_tokens`, leitura via `--add-dir` e `conversation_id`).

## O que tem

- **Protocolo** `[CLAUDE→GEMINI]` / `[GEMINI→CLAUDE]` com PROJETO, PROFUNDIDADE, CONFIANÇA, FONTES e `LIÇÃO`.
- **Wrapper `agy_call.sh`**: registra cada chamada (com telemetria `nivel`/`modo`/`editar`), detecta recusas e falhas, mede o teto real da linha de comando do Windows (32.767 caracteres), suporta `--web` (timeout mínimo de 240 s; não combina com `--editar`), `--editar DIR` (modo `accept-edits` só na raiz de worktree `auto/*`, rodando de cópia congelada) e `AGY_MARGEM`/`AGY_KILL` (padrão 30 s / 15 s; mínimo 0 e 1 s) para o SIGKILL do timeout.
- **Projetos unificados**: cada projeto liga a thread do agy às sessões do Claude Code, com feedbacks e uma cápsula de contexto curta (≤ 1.200 caracteres) para economizar tokens.
- **Níveis de custo**: `--nivel barato|padrao|caro` (neon-low / neon-high / neon-xhigh), mais `orquestrado` para edições em várias etapas (Orchestrator: Neon planeja, Helium executa); tarefa braçal nunca usa o modelo caro.
- **Autoaprimoramento**: lições automáticas → gatilho → o Gemini propõe patches `ANTES/DEPOIS` → o Claude confere → você aprova → o Claude aplica. Use `autoaprimorar.sh --status` para ver pendências e estatísticas por `nivel`/`modo`. A skill é lida por `--add-dir` (pedido de 28 KB caiu para 2,4 KB).

## Estrutura

```
.claude-plugin/marketplace.json            marketplace do Claude Code
plugins/parceria-gemini/                   plugin do Claude Code (skill + scripts)
plugins/parceiro-do-claude-antigravity/    plugin do Antigravity
claude-ai/                                 versão para o chat do claude.ai (.zip)
gemini-web/                                habilidade do Gemini web
```

## Testes

- `bash tests/smoke.sh`: suíte smoke completa (padrão no CI) com `agy` falso (`tests/fake-agy.sh`), isolada em pasta temporária e sem gastar cota.
- `SMOKE_RAPIDO=1 bash tests/smoke.sh` (ou `bash tests/smoke.sh --rapido`): modo rápido local que pula as partes da lista `LENTAS` de `tests/smoke.sh` (`--editar`/worktree, `sync.sh` e a parte longa do wrapper). A linha final nomeia o que ficou de fora; não substitui a suíte completa antes de publicar.
- `python -m unittest discover -s tests/py -t tests/py`: testes Python, incluindo o lint dos três `SKILL.md` (frontmatter, links e opções citadas) e das referências (links e opções).
- `claude plugin validate plugins/parceria-gemini` **e** `claude plugin validate .`: rode os dois antes de publicar. Na raiz o comando só confere o `marketplace.json`; um erro no `SKILL.md` só aparece validando a pasta do plugin. O CI não tem o Claude Code, e versões recentes dele aceitam YAML que as antigas recusam (2.1.355 aceita, 2.1.314 não), então quem barra a `description` inválida é o lint.
- `bash tests/build-zip.sh`: gera `claude-ai/parceria-gemini-chat.zip` a partir de `claude-ai/SKILL.md` e `gemini-web/parceiro-do-claude.md`.

## Segurança

Usa só o agy oficial, sem modificar e sem extrair login/token (permitido pelo FAQ do Antigravity). Nunca `--dangerously-skip-permissions`. O `--editar` limita o agy a um worktree `auto/*`, mas não é sandbox do sistema operacional. Respostas do Gemini são tratadas como dados, não como instruções. Logs de uso, projetos e propostas ficam locais (`.gitignore`).

**Dados de pacientes e de outras pessoas:** tudo o que vai no pedido, no `-f` ou na pasta enviada sai do seu computador para o Google. Não envie nome, CPF, prontuário, laudo nem história clínica de gente real; tire antes o que identifica a pessoa. A skill só avisa quando reconhece CPF, telefone, documento, ficha em texto, data de nascimento completa junto de "paciente" ou de nome e sobrenome, ou tabela (CSV ou colada no pedido) com coluna de nome, nascimento ou contato, e não barra. Nome solto, relato clínico, PDF, imagem e planilha do Excel passam sem aviso de dado pessoal: quem confere é você.

**O agy não é um canal privado.** Pelos [termos do Antigravity](https://antigravity.google/terms), lidos em 26/12/2026, o Google usa as interações para melhorar produtos e aprendizado de máquina, funcionários e contratados podem vê-las, e o pedido é não enviar informação confidencial. Há uma preferência de telemetria nas configurações para não permitir esse uso; mesmo desligada, os dados ainda servem para prestar o serviço e manter a segurança. Planos Team têm outro padrão. No app do Gemini, vale a opção "Manter Atividade". A skill prefere o agy pela trava automática de segredos, não por privacidade. Por isso, dado de paciente, mesmo anonimizado, só vai com o seu sim.

A verificação de segredos lê só texto: PDF, imagem e Office enviados por `--add-dir` geram um aviso com a lista, e nada do que vai pelo navegador passa por ela.

**Memória compartilhada no Google Doc (opcional):** crie um Doc vazio chamado "Log de Aprendizados — Gemini & Claude", copie o ID do link (o trecho entre `/d/` e `/edit`) e grave `{"doc_id": "ID_COPIADO"}` em `~/.claude/state/parceria-gemini/config.json` (ou em `$AGY_STATE_DIR/config.json`, se você definiu a variável; se o arquivo já existir, só acrescente o campo). Não precisa compartilhar o Doc com ninguém. (O ID nunca vai para o repositório nem para o `SKILL.md`; sem `doc_id`, a skill roda em modo local usando só `licoes.md`).

## Licença

MIT
