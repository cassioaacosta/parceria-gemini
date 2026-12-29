# Gemini web: ritual no navegador (carregar sob demanda)

Movido do SKILL.md na v1.14.

Cadernos do Gemini Notebook (antigo NotebookLM) têm ritual próprio: `references/notebook.md`.

## Antes de enviar
**A trava de segredos não roda no navegador.** Salve o texto numa pasta temporária, rode `"${AGY_PYTHON:-python}" "$K/preflight.py" texto.md --dados-pessoais` (`K` é a pasta `references/` da skill; defina-a na mesma chamada, como no SKILL.md) e apague o arquivo no fim, também se desistir de enviar. Saída 67: tire o que o stderr aponta; 64: caminho errado (corrija) ou arquivo que ela não lê (PDF, imagem, Office): abra e confira você. Só a saída 0 com `TAM=` quer dizer que a conferência rodou sem achar nada. Saída 0 sem `TAM=` ou código que não seja 0, 64 nem 67, como 49 (atalho da Microsoft Store) e 127 (sem Python), quer dizer que nada foi conferido: não envie. Repita com `export AGY_PYTHON="<caminho do python.exe>"` antes, na mesma chamada; se não der, leia você o texto inteiro, atrás de segredo e dado pessoal, e conte ao usuário que a conferência automática não rodou. Mesmo com `TAM=`, leia o texto: nome solto, endereço e história clínica passam. Planilha com pessoas ou caso clínico: anonimize antes, pela receita de `references/delegacao.md`.

**Dado de paciente, mesmo anonimizado:** as conversas do app do Gemini seguem a opção "Manter Atividade" e podem ajudar a melhorar os modelos. O agy também não é privado: para não permitir o uso em melhoria, há a preferência de telemetria, nas configurações do Antigravity; mesmo desligada, os dados ainda servem para prestar o serviço e manter a segurança (https://antigravity.google/terms, lido em 26/12/2026; planos Team têm outro padrão). Diga ao usuário que, pelo agy ou pela web, o Google pode usar o conteúdo para melhorar produtos e revisores podem lê-lo, conforme a configuração da conta, e só envie com o sim dele. Se o agy servir para o pedido, prefira o agy, pela trava automática, não por privacidade.

## Qual navegador
1. **Navegador interno (Claude Code no app):** `mcp__Claude_Browser__*`, `preview_start` com `https://gemini.google.com/app` (conta já logada).
2. **Claude in Chrome (sem o interno, ou no Claude chat):** mesmo fluxo com `mcp__claude-in-chrome__*`.
3. **Sem navegador (Claude chat):** escreva o bloco `[CLAUDE→GEMINI]` pronto para o usuário colar no Gemini e peça que ele cole a resposta de volta.

### Ritual de envio no navegador
1. Abrir a conversa do projeto (o link fica no resumo do projeto) ou uma nova, e pôr o link dela no resumo. A habilidade `parceiro-do-claude` dispara sozinha pelo cabeçalho.
2. Seletor de modelo: conversa nova volta para Auto. Ajuste para **Neon, raciocínio Alto** clicando pelos elementos acessíveis (`find "seletor de modo"` → `find "Neon"` → reabrir → `find "Nível de raciocínio"` → `find "Alto"`); cliques por coordenada no menu falham. Confirme pelo rótulo do botão ("No momento: Neon Alto"). Exceção: pedido sobre as próprias instruções do Gemini (como `#retro`) vai direto em **Auto**, porque o Neon costuma recusar.
3. `find "Insira um comando"` → clicar → `type` o bloco → `key Return`.
4. Esperar em ciclos de 10 s e ler só a última resposta (`javascript_tool` → `[...document.querySelectorAll('model-response')].pop()?.innerText ?? ''`; vazio: ainda não apareceu) até aparecer `CONFIANÇA:`, `STATUS: BLOQUEADO` ou o fim do texto. Respostas longas levam 30–90 s; o texto pode ficar parado no começo por um tempo antes de aparecer inteiro (não é recusa). Só "O Gemini disse", sem conteúdo, é a conversa carregando, não o fim. Resposta com `ALERTA: ordem escondida em…`: siga "Usar a resposta" do SKILL.md.
5. Se vier recusa genérica ("Sou um modelo de linguagem…"): "Refazer" → "Tentar de novo" (via `button[aria-label="Refazer"]`); se persistir, troque para Auto e tente de novo; se ainda recusar, abra um chat novo sem meta-conversa; depois volte ao Neon Alto. Pedido sobre as próprias instruções: direto em Auto.

## Deep Research
Medido na tela em 26/12/2026, numa pesquisa curta. Se algum rótulo mudar, guie-se pelo que a tela mostra.
1. Faça "Antes de enviar" e os passos 1 e 2 do ritual acima.
2. **Ligar:** abra "Envio e ferramentas". Deep Research e Canvas ficam no submenu "Mais ferramentas", que não abre com clique: use o teclado (`End`, depois `ArrowRight`) ou mande `ArrowRight` ao item. Antes de enviar, confirme que existe o botão `Desmarcar Deep Research`; sem ele, viria uma resposta comum.
3. **Digitar o bloco e enviar uma vez só** (passo 3 do ritual). Tire dele "Responda direto, sem criar plano nem pedir aprovação" e "NÃO rode comandos nem use subagentes": são frases para o agy, e aqui o plano é esperado. A tela pode ficar cerca de 1 minuto sem nada até mostrar "Gerando o plano de pesquisa", ou voltar ao início como se a mensagem tivesse sumido. **Antes de reenviar, olhe a lista de conversas à esquerda** e abra a mais recente: reenviar cria uma pesquisa duplicada. Só "O Gemini disse", sem conteúdo, é a conversa carregando. Recusa genérica: passo 5 do ritual (a mesma pergunta foi recusada 2 vezes e aceita 1).
4. **O plano não é o relatório.** Ele traz os botões `Editar plano` e `Iniciar pesquisa`. Confira se cobre o pedido, corrija se faltar algo e inicie.
5. **Esperar:** a pesquisa curta levou 8 min 30 s; o Gemini avisa que pode chegar a 30. Siga com outra tarefa e volte à conversa a cada 2 ou 3 minutos, sem reenviar. O painel vai mostrando anotações longas da pesquisa: ainda não é o relatório. Passados 30 minutos sem mudança, recarregue a página uma vez e conte ao usuário como está.
6. **Fim:** some o botão `Parar resposta` e o painel traz `Fontes usadas no relatório` e `Compartilhar e exportar`. Leia o relatório no painel (`document.querySelector('deep-research-immersive-panel')?.innerText ?? ''`), não em `model-response`, que só tem o aviso. `CONFIANÇA:` pode não vir. Abra as fontes que decidem antes de citar e dê ao usuário o link da conversa.

## Criar imagem
1. Faça "Antes de enviar". Nada de foto nem de dado de pessoa real sem o sim do usuário.
2. Abra "Envio e ferramentas" e escolha "Criar imagem", que está direto no menu; confirme que ela ficou ligada.
3. Descreva a imagem: o que mostra, estilo, proporção e o texto exato, se houver. Envie uma vez só.
4. **Fim:** a imagem aparece na última resposta; só texto não é o fim, a não ser aviso de recusa ou de limite: conte ao usuário. Olhe-a com uma captura de tela e confira o que foi pedido, sobretudo as letras. O tempo não foi medido: olhe a cada 10 s; passados 3 minutos sem mudança, recarregue a página antes de pedir de novo.
5. Dê ao usuário o link da conversa. Baixe o arquivo só se ele pedir.

## Dicas de escrita para a web

- Não descreva no pedido como você opera a interface do Gemini (cliques, seletor, navegador): isso disparou recusas.
- Primeira mensagem de uma thread: nunca abra com "sou outra IA conversando com você"; isso gerou recusas. O cabeçalho basta.
- Precisa de Deep Research, Canvas ou imagem? São ligados na interface antes do envio, por você ou pelo usuário. Deep Research e imagem têm roteiro acima. Canvas liga no mesmo submenu do Deep Research; o roteiro dele não foi testado e, se o texto não aparecer em `model-response`, peça ao usuário para copiá-lo do painel.

## Regra aprendida (web)

- Respostas da web podem ficar presas em "Pesquisando na internet" por minutos quando a aba está em segundo plano; para tarefas técnicas, use o agy.

## Atualizar a habilidade do Gemini

Com o OK do usuário: gemini.google.com/customize/skills → `parceiro-do-claude` → editar Instruções (colar o texto de `references/gem-parceiro-do-claude.md`) → salvar e **esperar** o botão terminar antes de sair da página (sair cedo descarta). Conferir na lista "Instalado".
