# Canal agy: detalhes internos do wrapper (carregar sob demanda)

Movido do SKILL.md na v1.14. As regras inegociáveis continuam no SKILL.md.

Instalado em 20/12/2026 pelo instalador oficial (`irm https://antigravity.google/cli/install.ps1 | iex`), logado na conta Google AI Pro do usuário. Binário: `%LOCALAPPDATA%\agy\bin\agy.exe` (fora do PATH; no Bash use `"$LOCALAPPDATA/agy/bin/agy.exe"`). Resposta típica: ~10 s. Cota: `"$AGY" usage` (limite semanal e de 5 h).
Imprime `status=… segundos=… conversation_id=… problema=…` e grava o texto da resposta em `resposta.md`. Chamada direta ao binário só para `usage`, `models` e `--help`.
- **Saída JSON:** chaves `conversation_id`, `status`, `response`, `duration_seconds`, `usage` (tokens inteiros; o wrapper grava no `uso.jsonl` e o autoaprimorar soma por modelo). Avisos saem no stderr: redirecione separado, senão o JSON quebra.
- **Modelos** (`"$AGY" models`): `gemini-4-neon-low` (barato), `-medium`, `-high` (padrão), `-xhigh` (completa/"poder máximo"); alternativas `gemini-4-carbon-*`, `gemini-helium-*`, `gemini-4-hydrogen-*`. Modelo com sufixo **não aceita `--effort`** (erro de conflito). Não use os modelos `claude-*` do agy: a parceria perde a visão independente.
- **`--mode plan`** sempre (o Gemini lê e critica; quem edita e executa é o Claude). Não combine com `--disable-slash-commands`: o agy avisa que o plan deixa de valer. Prompt nunca começa com `/`.
- **`--editar DIR` (v1.10):** único caso em que o agy edita arquivos: troca `--mode plan` por `--mode accept-edits`, adiciona `--add-dir DIR` e roda o agy com cwd=DIR. DIR tem que ser a raiz de um worktree git linkado cuja branch comece com `auto/` (senão exit 64); registro, teto da linha de comando e bloqueio de `claude-*` continuam valendo. Nunca use `--dangerously-skip-permissions`; revise o diff do worktree antes de integrar. **Não é sandbox do sistema operacional:** a restrição é ao worktree passado ao agy, mas o processo roda com as permissões do usuário.
- **Cópia congelada no `--editar` (v1.11):** ao receber `--editar`, o wrapper copia `agy_call.sh`, `registrar.py`, `projetos.py`, `preflight.py` e `autoaprimorar.py` para `.tmp/congelado-$$` e executa a partir dessa cópia (mantendo `AGY_REF_ORIG` no `references/` original), para que edições no próprio wrapper não quebrem a chamada em curso nem o registro.
- **Margem e SIGKILL do timeout (v1.11):** o wrapper roda o agy sob `timeout -k "$AGY_KILL" $((10#$TEMPO + AGY_MARGEM))`, com `AGY_MARGEM` (padrão `30`, inteiro `>= 0`) e `AGY_KILL` (padrão `15`, inteiro `>= 1`, base 10; `0` ou inválido dá exit `64`).
- **Telemetria em `uso.jsonl` (v1.11):** além de modelo, tempo, status, exit, problema e `usage`, cada linha grava `"nivel"` (nível ou vazio), `"modo"` (`plan` ou `accept-edits`) e `"editar"` (caminho do worktree ou vazio), enviados ao `registrar.py` por `AGY_REG_NIVEL`, `AGY_REG_MODO` e `AGY_REG_EDITAR`.
- **Permissões em headless:** ferramenta que pede permissão `command` é negada sem output nenhum. Por isso: cole no prompt as saídas de comandos que o Gemini precisar (ex.: `--help`), dê leitura com `--add-dir` (escopo mínimo, nunca pastas com `.env`/credenciais) e escreva "NÃO rode comandos". Nunca `--dangerously-skip-permissions`.
- **Tempo:** tarefas `completa` podem passar de 2 min; rode em background (`run_in_background`) e leia o arquivo ao ser notificado. `--print-timeout` sempre abaixo do timeout do Bash.
- **Contexto grande:** o wrapper mede a linha de comando inteira como o Windows a vê (caracteres do pedido com a cápsula, +1 por `"` ou `\` escapado, caminho do agy e demais argumentos, margem de 256): avisa acima de 30000 e aborta com exit 65 acima do teto real de 32767; arquivos grandes vão por `--add-dir`, não colados. Ele também avisa se o pedido não tiver o cabeçalho `[CLAUDE→GEMINI]` ou começar com `/`.
- **Thread:** use sempre `--projeto <nome>`: o wrapper retoma sozinho a thread agy do projeto (`--novo` abre uma limpa; `--resume ID` força uma).
- **Plugin `parceiro-do-claude` no agy (v1.1, instalado com `agy plugin install <raiz do repo>/plugins/parceiro-do-claude-antigravity`):** o agy já responde no formato `[GEMINI→CLAUDE]` sem precisar do FORMATO; ainda assim declare o FORMATO quando ele for composto.
- **ToS (FAQ oficial):** usar o agy oficial, sem modificar, como subagente é permitido. Nunca copiar/extrair login, token ou cookie do agy para outro programa (pode suspender o acesso ao Antigravity) e nunca modificar o binário.

## Níveis

Modelo e timeout: uma tabela só. `--nivel` define os dois; `--model` e `--timeout` explícitos sempre prevalecem, em qualquer ordem.

| Profundidade | `--nivel` (sinônimo) | Modelo | Timeout padrão |
|---|---|---|---|
| rápida | `barato` (`rapida`) | `gemini-4-neon-low` | 90 s |
| padrão | `padrao` | `gemini-4-neon-high` | 240 s |
| completa | `caro` (`completa`) | `gemini-4-neon-xhigh` | 600 s |

Pesquisa web leva ~50 s: use `--web` (timeout mínimo de 120 s em qualquer nível, salvo `--timeout` explícito).
- **Preflight (v1.15):** `preflight.py` (só stdlib) roda antes do agy, também no `--seco` e na cópia congelada: regex ancoradas (chave privada, AWS, GCP, GitHub, chaves de IA, Slack, Stripe, JWT, atribuição estilo `.env`), nomes `.env*`/`.pem`/`.key`/`id_*` no `--add-dir`/`--editar` (`.example`/`.sample`/`.template` passam) e pastas proibidas (HOME ou acima, raiz, `.ssh`/`.aws`/`.gnupg`/`.gemini`, pasta do agy). Exit 67 sem ecoar o valor. `--permitir-segredo MOTIVO` libera só conteúdo/nome, nunca pasta proibida, e grava tipo e motivo em `$AGY_STATE_DIR/seguranca.jsonl`. Também mede o teto da linha de comando (exit 65). Reescrita do wrapper em Python adiada: rever se passar de 400 linhas, se o Git Bash sair ou com 2 bugs de quoting numa mesma release.
