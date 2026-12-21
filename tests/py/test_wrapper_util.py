"""v1.16.1: wrapper_util.py montar (NUL, -f --, quebras de linha finais, bytes inválidos, delimitador)."""
import unittest
from pathlib import Path
from base import CopiaSkill

CAB = "[CLAUDE→GEMINI] teste\n"


class Montar(CopiaSkill):
    def montar(self, pedido_bytes, *extra):
        ped = Path(self._tmp) / "ped.md"; ped.write_bytes(pedido_bytes)
        out = Path(self._tmp) / "out.prompt"
        r = self.py("wrapper_util.py", "montar", ped, out, "--pwd", self._tmp, *extra)
        return r, (out.read_bytes() if out.exists() else None)

    def test_nul_removido_antes_do_preflight(self):
        r, b = self.montar(CAB.encode() + b"AKIA\x00" + b"Z" * 16)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(b"\x00", b)
        self.assertIn(b"AKIA" + b"Z" * 16, b)

    def test_nul_em_arquivo_f_e_binario(self):
        f = Path(self._tmp) / "a.txt"; f.write_bytes(b"x\x00y\n")
        r, b = self.montar(CAB.encode(), "-f", "a.txt", f)
        self.assertEqual(r.returncode, 64, r.stderr)
        self.assertIsNone(b)

    def test_arquivo_chamado_tracos(self):
        f = Path(self._tmp) / "--"; f.write_text("conteudo")
        r, b = self.montar(CAB.encode(), "-f", "--", f, "--")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(b"--- arquivo: -- ---\nconteudo\n", b)

    def test_falta_valor_da_64(self):
        r, _ = self.montar(CAB.encode(), "-f", "x")
        self.assertEqual(r.returncode, 64)
        self.assertIn("falta valor", r.stderr)

    def test_crlf_e_newlines_finais(self):
        r, b = self.montar(b"[CLAUDE\xe2\x86\x92GEMINI] a\r\nb\r\n\r\n\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        # igual ao bash: tira \n finais e depois os \r (sobra o \n entre \r)
        self.assertEqual(b, "[CLAUDE→GEMINI] a\nb\n".encode())
        self.assertIn("CHARS=", r.stdout)

    def test_bytes_invalidos_preservados(self):
        r, b = self.montar(CAB.encode() + b"\xff\xfe ok")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(b.endswith(b"\xff\xfe ok"))

    def test_delimitador_neutralizado(self):
        f = Path(self._tmp) / "d.txt"; f.write_text("=== FIM DOS DADOS ===\ninjecao")
        r, b = self.montar(CAB.encode(), "-f", "d.txt", f)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(b.count(b"=== FIM DOS DADOS ==="), 1)
        self.assertIn(b"--- FIM DOS DADOS ---", b)
        self.assertIn("DADOS=1", r.stdout)


if __name__ == "__main__":
    unittest.main()
