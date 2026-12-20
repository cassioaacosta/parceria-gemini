# Empacotar para o Claude chat

O Claude chat (claude.ai / app) não tem disco local nem navegador interno. A versão chat é a mesma skill com a seção "Acesso" e "Autoaprimoramento" adaptadas (arquivo `SKILL.chat.md`).

Para regenerar após uma consolidação (no Claude Code, bash):

```
cd ~/.claude/skills/parceria-gemini && python -c "
import zipfile
z=zipfile.ZipFile(r'D:/skills-parceria-gemini/parceria-gemini-chat.zip','w',zipfile.ZIP_DEFLATED)
z.write(r'D:/skills-parceria-gemini/SKILL.chat.md','parceria-gemini/SKILL.md')
z.write('references/gem-parceiro-do-claude.md','parceria-gemini/references/gem-parceiro-do-claude.md')
z.close()"
cp SKILL.md references/*.md "D:/skills-parceria-gemini/"
```
(Não usar Compress-Archive: grava caminhos com "\\" dentro do zip.)
Envio no claude.ai: Plugins → Adicionar → "Fazer upload de plugin" → aceita .zip de skill. Pelo navegador interno, injetar o arquivo no input[type=file] via DataTransfer (base64).

Ao mudar a SKILL.md do Code, replique a mudança equivalente em `D:/skills-parceria-gemini/SKILL.chat.md` antes de empacotar.
Upload: claude.ai → Configurações → Capacidades → Skills → Enviar skill → escolher o .zip (substitui a versão anterior).
