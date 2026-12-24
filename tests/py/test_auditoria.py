"""Auditoria de 24/12/2026: resumo vazio, nomes de projeto que colidem, revisão em dobro, leitura concorrente e linha de uso estranha."""
import os, time, unittest
from pathlib import Path
from unittest import mock

from base import CopiaSkill


class Auditoria(CopiaSkill):
    def projetos(self, *args, stdin=None):
        return self.py("projetos.py", *args, stdin=stdin)

    def test_resumo_vazio_nao_apaga_o_anterior(self):
        self.assertEqual(self.projetos("resumir", "alfa", "importante").returncode, 0)
        for args, stdin in ((("resumir", "alfa", "-"), ""), (("resumir", "alfa", "-"), " \n"), (("resumir", "alfa", ""), None)):
            r = self.projetos(*args, stdin=stdin)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((self.st / "projetos" / "alfa.resumo.md").read_text(encoding="utf-8"), "importante")

    def test_nomes_que_dariam_no_mesmo_arquivo(self):
        for i, primeiro in enumerate((("feedback", "x++", "nota"), ("resumir", "y++", "texto"))):  # um grava só o .md, o outro só o .json
            self.assertEqual(self.projetos(*primeiro).returncode, 0)
            outro = primeiro[1][0] + "#"
            for cmd in (("contexto", outro), ("inicio", outro), ("feedback", outro, "z"), ("resumir", outro, "z")):
                r = self.projetos(*cmd)
                self.assertEqual(r.returncode, 64, cmd)
                self.assertIn(primeiro[1], r.stderr)
                self.assertNotIn("nota", r.stdout)
        self.assertEqual(self.projetos("feedback", "Meu Projeto", "a").returncode, 0)
        self.assertIn("| a", self.projetos("contexto", "meu-projeto").stdout)

    def test_nome_longo_da_erro_claro(self):
        r = self.projetos("feedback", "a" * 300, "x")
        self.assertEqual(r.returncode, 64)
        self.assertNotIn("Traceback", r.stderr)

    def test_revisao_nao_comeca_duas_vezes(self):
        for i in range(5):
            self.projetos("feedback", "z", f"lição {i}")
        self.assertEqual(self.py("autoaprimorar.py", "--check").returncode, 2)
        ps = [self.popen("autoaprimorar.py") for _ in range(3)]
        saidas = [p.communicate() for p in ps]
        self.assertEqual(sorted(p.returncode for p in ps), [0, 0, 2], saidas)
        pedidos = list((self.st / "propostas").glob("pedido-*.md"))
        self.assertEqual(len(pedidos), 1)
        self.assertEqual(self.py("autoaprimorar.py", "--check").returncode, 0)
        self.assertEqual(self.py("autoaprimorar.py", "--force").returncode, 2, "--force continua valendo")
        for p in (self.st / "propostas").glob("pedido-*.md"):  # revisão que falhou: o gatilho volta depois do prazo
            os.utime(p, (time.time() - 1000,) * 2)
        self.assertEqual(self.py("autoaprimorar.py", "--check").returncode, 2)

    def test_linha_de_uso_com_tipos_errados_nao_derruba(self):
        (self.st / "uso.jsonl").write_text('{"quando": 5, "projeto": 3}\n' * 50, encoding="utf-8")
        r = self.py("autoaprimorar.py", "--check")
        self.assertEqual(r.returncode, 0, "linha sem data válida não conta como uso: " + r.stderr)

    def test_ler_texto_espera_a_troca_do_arquivo(self):
        import sys
        sys.path.insert(0, str(self.ref))
        self.addCleanup(sys.path.remove, str(self.ref))
        import projetos
        with mock.patch.object(projetos.time, "sleep"), mock.patch.object(Path, "read_text", side_effect=[PermissionError(), "ok"]):
            self.assertEqual(projetos.ler_texto("x"), "ok")
        with mock.patch.object(projetos.time, "sleep"), mock.patch.object(Path, "read_text", side_effect=PermissionError()):
            self.assertRaises(PermissionError, projetos.ler_texto, "x", 3)


if __name__ == "__main__":
    unittest.main()
