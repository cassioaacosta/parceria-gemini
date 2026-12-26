# Gemini web: ritual no navegador (carregar sob demanda)

Movido do SKILL.md na v1.14.

Cadernos do Gemini Notebook (antigo NotebookLM) têm ritual próprio: `references/notebook.md`.

## Antes de enviar
**A trava de segredos não roda no navegador.** Salve o texto numa pasta temporária, rode `"${AGY_PYTHON:-python}" "$K/preflight.py" texto.md --dados-pessoais` (`K` é a pasta `references/` da skill; defina-a na mesma chamada, como no SKILL.md) e apague o arquivo no fim, também se desistir de enviar. Saída 67: tire o que o stderr aponta; 64: arquivo que ela não lê (PDF, imagem, Office), abra e confira você. Mesmo com `TAM=`, leia o texto: nome solto, endereço e história clínica passam. Planilha ou caso clínico: anonimize antes, pela receita de `references/delegacao.md`.

## Qual navegador
1. **Navegador interno (Claude Code no app):** `mcp__Claude_Browser__*`, `preview_start` com `https://gemini.google.com/app` (conta já logada).
2. **Claude in Chrome (sem o interno, ou no Claude chat):** mesmo fluxo com `mcp__claude-in-chrome__*`.
3. **Sem navegador (Claude chat):** escreva o bloco `[CLAUDE→GEMINI]` pronto para o usuário colar no Gem e peça que ele cole a resposta de volta.

### Ritual de envio no navegador
1. Abrir a thread do projeto (ver log) ou um chat novo. A habilidade `parceiro-do-claude` dispara sozinha pelo cabeçalho.
2. Seletor de modelo: conversa nova volta para Auto. Ajuste para **Neon, raciocínio Alto** clicando pelos elementos acessíveis (`find "seletor de modo"` → `find "Neon"` → reabrir → `find "Nível de raciocínio"` → `find "Alto"`); cliques por coordenada no menu falham. Confirme pelo rótulo do botão ("No momento: Neon Alto"). Exceção: ver Regra aprendida 1.
3. `find "Insira um comando"` → clicar → `type` o bloco → `key Return`.
4. Esperar em ciclos de 10 s e ler só a última resposta (`javascript_tool` → `[...document.querySelectorAll('model-response')].pop().innerText`) até aparecer `CONFIANÇA:`, `STATUS: BLOQUEADO` ou o fim do texto. Respostas longas levam 30–90 s; o texto pode ficar parado no começo por um tempo antes de aparecer inteiro (não é recusa).
5. Se vier recusa genérica ("Sou um modelo de linguagem…"): "Refazer" → "Tentar de novo" (via `button[aria-label="Refazer"]`); se persistir, troque para Auto e tente de novo; depois volte ao Neon Alto.

## Dicas de escrita para a web

- Não descreva no pedido como você opera a interface do Gemini (cliques, seletor, navegador): isso disparou recusas.
- Primeira mensagem de uma thread: nunca abra com "sou outra IA conversando com você"; isso gerou recusas. O cabeçalho basta.
- Precisa de Deep Research ou Canvas? Eles são ligados manualmente na interface: clique na ferramenta (botão "Envio e ferramentas") ou peça ao usuário.

## Regra aprendida (web)

- Respostas da web podem ficar presas em "Pesquisando na internet" por minutos quando a aba está em segundo plano; para tarefas técnicas, use o agy.

## Atualizar a habilidade do Gemini

Com o OK do usuário: gemini.google.com/customize/skills → `parceiro-do-claude` → editar Instruções (colar o texto de `references/gem-parceiro-do-claude.md`) → salvar e **esperar** o botão terminar antes de sair da página (sair cedo descarta). Conferir na lista "Instalado".
