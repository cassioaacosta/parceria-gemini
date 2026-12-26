"""v1.16.2: lint dos 3 SKILL.md só com stdlib (frontmatter em YAML válido, links para references/ e opções citadas).

É este lint que barra a description inválida no CI: `claude plugin validate` não roda lá, e versões recentes do Claude Code
(2.1.355) aceitam o que a 2.1.314 recusava com "YAML frontmatter failed to parse".
"""
import re, unittest, zipfile
from base import RAIZ, SKILL

CODE = SKILL / "SKILL.md"
CHAT = RAIZ / "claude-ai" / "SKILL.md"
AGY = RAIZ / "plugins" / "parceiro-do-claude-antigravity" / "skills" / "parceiro-do-claude" / "SKILL.md"
NOMES = {CODE: "parceria-gemini", CHAT: "parceria-gemini", AGY: "parceiro-do-claude"}

# opções do próprio binário agy, citadas nas regras e na documentação (não são do wrapper)
FLAGS_AGY = {"--mode", "--effort", "--dangerously-skip-permissions", "--disable-slash-commands"}
FLAGS_GIT = {"--cached", "--others", "--exclude-standard"}  # do git ls-files que gera a lista de arquivos
# opções de outros scripts da skill: {opção: arquivo em references/ que precisa conhecê-la}
FLAGS_OUTROS = {"--fila": "autoaprimorar.py", "--sincronizado": "autoaprimorar.py", "--confirmar": "autoaprimorar.py",
                "--status": "autoaprimorar.py", "--embutir": "autoaprimorar.py"}


def erro_valor(v):
    """Motivo pelo qual v não é um escalar YAML de 1 linha válido, ou '' se for. Subconjunto de propósito: só o que usamos."""
    if v[:1] == "'":
        return "" if re.fullmatch(r"'(?:[^']|'')*'", v) else "aspas simples mal fechadas (apóstrofo interno se escreve '')"
    if v[:1] == '"':
        return "" if re.fullmatch(r'"(?:[^"\\]|\\.)*"', v) else "aspas duplas mal fechadas"
    if not v:
        return "valor vazio"
    if v[0] in "[]{},#&*!|>%@`" or re.match(r"[-?:](\s|$)", v):
        return f"começa com o indicador YAML {v[0]!r} sem aspas"
    if re.search(r":(\s|$)", v):
        return "contém ': ' sem aspas"
    if re.search(r"\s#", v):
        return "contém ' #' sem aspas"
    return ""


def frontmatter(txt):
    """(campos, erros) do bloco inicial '---'."""
    linhas = txt.split("\n")
    if linhas[0] != "---" or "---" not in linhas[1:]:
        return {}, ["não começa com um bloco '---' fechado"]
    campos, erros = {}, []
    for l in linhas[1:linhas.index("---", 1)]:
        m = re.fullmatch(r"([A-Za-z][\w-]*):[ \t]+(.*?)[ \t]*", l)
        if not m:
            erros.append(f"linha fora do formato 'chave: valor': {l[:60]!r}")
            continue
        k, v = m.groups()
        if k in campos:
            erros.append(f"chave repetida: {k}")
        if erro_valor(v):
            erros.append(f"{k}: {erro_valor(v)}")
        campos[k] = v[1:-1].replace("''", "'") if v[:1] == "'" else v
    return campos, erros


def opcoes(txt):
    return set(re.findall(r"(?<![\w-])--[a-z][a-z-]*[a-z]", txt))


def opcoes_wrapper():
    """Rótulos dos case do parser do agy_call.sh (`--x)`, `--x|--y)`), sem depender da ajuda."""
    sh = (SKILL / "references" / "agy_call.sh").read_text(encoding="utf-8")
    achadas = set()
    for m in re.finditer(r"^\s*((?:-[a-z]|--[a-z-]+)(?:\|(?:-[a-z]|--[a-z-]+))*)\)", sh, re.M):
        achadas.update(m.group(1).split("|"))
    return achadas


class Frontmatter(unittest.TestCase):
    def test_tres_skills(self):
        for f, nome in NOMES.items():
            with self.subTest(f=str(f.relative_to(RAIZ))):
                campos, erros = frontmatter(f.read_bytes().decode("utf-8").replace("\r\n", "\n"))
                self.assertEqual(erros, [])
                self.assertEqual(campos.get("name"), nome)
                self.assertTrue(20 <= len(campos.get("description", "")) <= 1024)

    def test_terminacoes_lf(self):
        for f in NOMES:
            with self.subTest(f=str(f.relative_to(RAIZ))):
                self.assertNotIn(b"\r", f.read_bytes())
        self.assertRegex((RAIZ / ".gitattributes").read_text(encoding="utf-8"), r"(?m)^SKILL\.md\s+text\s+eol=lf\s*$")

    def test_o_lint_pega_o_que_deve(self):
        ruins = ["No Claude Code: Antigravity CLI", "termina com:", "algo #comentário", "[lista", "*ancora", "- item", "'a'b'", '"a', ""]
        for v in ruins:
            self.assertTrue(erro_valor(v), v)
        for v in ["texto simples", "http://x/y", "a:b", "x#y", "'No Claude: ok #retro'", "'d''água: x'", '"a: \\"b\\""']:
            self.assertEqual(erro_valor(v), "", v)
        self.assertTrue(frontmatter("# sem bloco\n")[1])
        self.assertTrue(frontmatter("---\nname: x\n")[1])
        self.assertTrue(frontmatter("---\nname: x\nname: y\n---\n")[1])


class Links(unittest.TestCase):
    def links(self, txt):
        return set(re.findall(r"references/([\w.-]+\.\w+)", txt))

    def test_code_aponta_arquivos_existentes(self):
        links = self.links(CODE.read_text(encoding="utf-8"))
        self.assertGreater(len(links), 4)
        for n in links:
            self.assertTrue((SKILL / "references" / n).is_file(), n)

    def test_chat_aponta_arquivos_do_zip(self):
        with zipfile.ZipFile(RAIZ / "claude-ai" / "parceria-gemini-chat.zip") as z:
            no_zip = set(z.namelist())
        for l in CHAT.read_text(encoding="utf-8").splitlines():
            for n in self.links(l):
                if "no repositório" in l:  # citado como arquivo do repositório, não do zip
                    self.assertTrue((SKILL / "references" / n).is_file(), n)
                else:
                    self.assertIn(f"parceria-gemini/references/{n}", no_zip)

    def test_antigravity_nao_aponta_references_inexistentes(self):
        for n in self.links(AGY.read_text(encoding="utf-8")):
            self.assertTrue((AGY.parent / "references" / n).is_file(), n)


class Opcoes(unittest.TestCase):
    def test_parser_foi_lido(self):
        self.assertLessEqual({"--nivel", "--projeto", "--staged", "--allow", "--help", "-f"}, opcoes_wrapper())

    def test_opcoes_citadas_existem(self):
        w = opcoes_wrapper()
        self.assertEqual(w & FLAGS_AGY, set(), "opção do wrapper na lista do agy")
        for f in NOMES:
            faltam = {o for o in opcoes(f.read_text(encoding="utf-8")) - w - FLAGS_AGY - FLAGS_GIT if o not in FLAGS_OUTROS}
            self.assertEqual(faltam, set(), f"{f.relative_to(RAIZ)} cita opção que não existe")

    def test_opcoes_de_outros_scripts_existem(self):
        for o, arq in FLAGS_OUTROS.items():
            self.assertIn(f'"{o}"', (SKILL / "references" / arq).read_text(encoding="utf-8"), f"{o} em {arq}")


if __name__ == "__main__":
    unittest.main()
