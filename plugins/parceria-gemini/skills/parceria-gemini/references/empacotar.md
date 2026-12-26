# Empacotar para o Claude chat

O Claude chat (claude.ai / app) não tem disco local nem navegador interno. A versão chat é a mesma skill com as seções "Acesso" e "Autoaprimoramento" adaptadas; ela fica no repositório em `claude-ai/SKILL.md`.

Para regenerar após uma consolidação (no clone do repositório, bash):

```
bash tests/build-zip.sh     # gera claude-ai/parceria-gemini-chat.zip (claude-ai/SKILL.md + gemini-web/parceiro-do-claude.md)
bash tests/check-zip.sh     # confere estrutura e conteúdo do zip commitado
```
(Não usar Compress-Archive: grava caminhos com "\\" dentro do zip.)

Ao mudar a SKILL.md do Code, atualize a versão no título de `claude-ai/SKILL.md` antes de empacotar (o smoke exige versões alinhadas). Replique texto e acrescente linha no changelog só quando o chat mudar de verdade: nada de entrada "sem mudança".
Envio no claude.ai (feito pelo usuário): Plugins → Adicionar → "Fazer upload de plugin" → escolher `claude-ai/parceria-gemini-chat.zip` (substitui a versão anterior).
