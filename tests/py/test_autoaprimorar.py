"""D6 (.estado.json corrompido, nome único de pedido) e D7 (timeout fora do gatilho)."""
import re, unittest
from base import CopiaSkill


class Estado(CopiaSkill):
    def test_estado_corrompido_renomeado_e_segue(self):
        (self.st / ".estado.json").write_text("{quebrado", encoding="utf-8")
        r = self.py("autoaprimorar.py", "--check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("corrompido", r.stderr)
        self.assertEqual(len(list(self.st.glob(".estado.corrompido-*.json"))), 1)
        self.assertFalse((self.st / ".estado.json").exists())

    def test_dois_pedidos_no_mesmo_segundo(self):
        r1 = self.py("autoaprimorar.py", "--force", "--embutir")
        r2 = self.py("autoaprimorar.py", "--force", "--embutir")
        self.assertEqual((r1.returncode, r2.returncode), (2, 2), r1.stderr + r2.stderr)
        p1 = re.search(r"^PEDIDO: (.+)$", r1.stdout, re.M).group(1)
        p2 = re.search(r"^PEDIDO: (.+)$", r2.stdout, re.M).group(1)
        self.assertNotEqual(p1, p2)
        self.assertRegex(p1, r"pedido-\d{8}-\d{6}(-\d+)?\.md$")
        self.assertEqual(len(list((self.st / "propostas").glob("pedido-*.md"))), 2)


class GatilhoTimeout(CopiaSkill):
    def _licoes(self, problema):
        linhas = [f"- 2026-12-0{i} | agy [auto] | {problema} | [pendente]" for i in range(1, 4)]
        (self.st / "licoes.md").write_text("# Lições\n\n" + "\n".join(linhas) + "\n", encoding="utf-8")

    def test_tres_timeouts_nao_disparam(self):
        self._licoes("tempo esgotado (90s) com gemini-4-neon-low: aumentar --timeout ou dividir a tarefa.")
        r = self.py("autoaprimorar.py", "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_tres_erros_de_outro_tipo_disparam(self):
        self._licoes("falha (status=ERRO, exit=1): x")
        r = self.py("autoaprimorar.py", "--check")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


class Staging(CopiaSkill):
    def test_staging_leva_8_arquivos(self):
        r = self.py("autoaprimorar.py", "--force")
        self.assertEqual(r.returncode, 2, r.stderr)
        rev = self.st / "propostas" / "revisao-atual"
        nomes = sorted(p.name for p in rev.iterdir())
        self.assertEqual(nomes, sorted(["SKILL.md", "gem-parceiro-do-claude.md", "agy-detalhes.md", "web-ritual.md", "notebook.md",
                                        "autoaprimoramento.md", "delegacao.md", "empacotar.md"]))
        pedido = re.search(r"^PEDIDO: (.+)$", r.stdout, re.M).group(1).strip()
        txt = open(pedido, encoding="utf-8").read()
        self.assertEqual(sum(1 for n in nomes if (rev / n).as_posix() in txt), 8)
        self.assertIn("(4) PATCH DAS REFERENCES", txt)
        self.assertIn("Leia os 8 arquivos", txt)
        self.assertIn("NÃO rode comandos nem use subagentes", txt)
        self.assertIn("enfraqueça, remova ou abra exceção nas regras inegociáveis 1 a 9 da SKILL.md", txt)
        self.assertIn("Responda direto, sem criar plano nem pedir aprovação.", txt)

    def test_embutir_so_skill_e_gem_abaixo_do_teto(self):
        lic = [f"- 2026-12-01 | feedback (p{i}) | {'x' * 190} | [pendente]" for i in range(30)]
        (self.st / "licoes.md").write_text("# Lições\n\n" + "\n".join(lic) + "\n", encoding="utf-8")
        r = self.py("autoaprimorar.py", "--force", "--embutir")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("references não serão revisados", r.stderr)
        txt = open(re.search(r"^PEDIDO: (.+)$", r.stdout, re.M).group(1).strip(), encoding="utf-8").read()
        self.assertIn("=== SKILL.md ===", txt)
        self.assertNotIn("revisao-atual", txt)
        self.assertNotIn("DIR:", r.stdout)
        self.assertLess(len(txt.encode("utf-8")), 30000)
        self.assertIn("NÃO rode comandos nem use subagentes", txt)
        self.assertIn("regras inegociáveis 1 a 9", txt)


if __name__ == "__main__":
    unittest.main()


class TestImportSemEfeito(CopiaSkill):
    def test_import_e_check_nao_criam_licoes(self):
        r = self.py("autoaprimorar.py", "--status")
        self.assertFalse((self.st / "licoes.md").exists(), r.stderr)
        r = self.py("autoaprimorar.py", "--check")
        self.assertFalse((self.st / "licoes.md").exists(), r.stderr)
