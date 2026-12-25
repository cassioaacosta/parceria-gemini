# Delegação: pedidos prontos (carregar ao revisar às cegas ou editar com o agy)

Quem recebe não viu a conversa. Todo pedido leva objetivo e motivo, caminhos absolutos, o que já foi verificado com o resultado, limites e formato da entrega.

## Revisão em par, às cegas
Para release, segurança, perda de dados e concorrência. O ganho vem de dois revisores chegarem às conclusões separados.

1. Congele o alvo: um commit e um arquivo de diff. Não edite até os dois pareceres chegarem.
2. Escreva um pedido só, sem a sua opinião, nota ou suspeita.
3. Dispare os dois antes de ler qualquer um, e grave os pareceres fora das pastas que os revisores leem.
   - agy: `--nivel caro --modo adversarial --cego --projeto <nome> --add-dir <pasta do diff> --add-dir <pasta do código>`. O agy só lê o que você passar: sem a pasta do diff, ele não o abre; sem a lista de arquivos no pedido, ele não acha os que você não citou. O `--cego` deixa de fora a conversa e o resumo do projeto, que trazem a sua opinião.
   - Claude: um subagente novo com o mesmo pedido, sem o cabeçalho, e com a ordem de só ler. Um fork não serve, porque herda a conversa. Se o ambiente não permitir subagentes, siga só com o agy e diga isso no relato.
4. Junte os achados numa lista, inclusive os que só um viu. Rode o exemplo de cada bloqueador na versão nova e na anterior: assim você separa defeito, piora e alarme falso. Parâmetro de API externa: confira na documentação oficial antes de aplicar. Guarde como teste o que se confirmar.
5. Segunda rodada: com `--resume <id>` e sem `--cego` (o wrapper lembra que a conversa é da revisão cega e não a mistura à do projeto), mande ao mesmo revisor só as correções e os achados que você recusou, com a evidência. Depois dela, decida ou leve ao usuário.

```
[CLAUDE→GEMINI] PROJETO: <nome> | PROFUNDIDADE: completa
TAREFA: Revise o diff <caminho> (commit <sha>) e o código em volta, em <pasta>. Ache o que quebraria em uso real.
CONTEXTO: A mudança serve para <objetivo>. Regras que ela não pode violar: <lista>. Testes: <comando> deu <resultado>; eles não cobrem <lacuna>. Limites já aceitos: <lista>. Arquivos da pasta: <saída de `git ls-files`>. NÃO rode comandos nem use subagentes.
FORMATO: 1ª linha "[GEMINI→CLAUDE] VEREDITO: APROVADO|REPROVADO". Reprove só por bloqueador. Por achado: BLOQUEADOR ou MENOR; arquivo:linha; exemplo literal que eu possa executar e o resultado esperado; correção; confirmado na leitura ou suspeita. CONFIANÇA e FONTES no fim absoluto.
PRONTO QUANDO: todo o diff foi lido e está dito o que não deu para conferir.
```

## Edição pelo agy (`--editar`)
Para tarefa fechada, com a lista de arquivos conhecida. Mudança em vários arquivos ou etapas: `--nivel orquestrado`, em segundo plano; se voltar ruim, `--nivel caro --timeout 1200`. Limite os arquivos repetindo `--allow`, com caminhos relativos ao worktree: `--allow src/a.py --allow "docs/**/*.md"`. Vírgula e caminho absoluto dão 64 antes da chamada; `*.py` para um arquivo em subpasta dá 68 depois de gastá-la.

```
[CLAUDE→GEMINI] PROJETO: <nome> | PROFUNDIDADE: padrão
TAREFA: Implemente <mudança> no worktree <caminho>, editando só: <arquivos>.
CONTEXTO: <motivo e regras>. Faça você mesmo todas as edições, sem subagentes, e responda só depois de gravá-las. NÃO rode comandos: os testes rodam depois. Leia só o worktree; o que você precisa de fora está abaixo: <trechos>.
FORMATO: [GEMINI→CLAUDE]; por arquivo, o que mudou; o que ficou por fazer; CONFIANÇA no fim absoluto.
PRONTO QUANDO: <comportamento observável> e todos os arquivos gravados.
```
`status=SUCCESS` não prova que houve edição: leia os avisos do stderr, confira `git status` e o diff, rode os testes e só então faça commit. Se vários executores trabalharem em paralelo, dê um dono a cada arquivo, junte tudo e rode a suíte completa antes da revisão: partes verdes separadas não provam o conjunto.
